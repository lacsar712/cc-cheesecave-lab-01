# -*- coding: utf-8 -*-
"""红灯测试 · 争用（两名收奶工双会话抢同一对源罐，只许一路合罐）。

任务卡要点：
- 阿尔普合罐并发双请求、双会话抢同一源对；
- 修复前的失败测争用形态：双会话各自写出一套合罐主行 + 源边 → 双合罐、四条边；
- 修复后：SQLite 写锁 + 事务内状态复核 + 源边唯一约束，恰好一路 200，
  另一路 409 且带争用/已注销拒因码；库里只有一条正式合罐、两条源边、源罐各注销一次。

当前实现尚未提供合罐口，本文件应整体先红。
"""
from __future__ import annotations

import json
import threading

import pytest

import auth
import http_core
from db import connect
from services import milks_svc

CODE_MISSING = "MERGE_SOURCE_EDGE_MISSING"
CODE_RACE_LOST = "MERGE_RACE_LOST"
CODE_NOT_MERGEABLE = "MERGE_SOURCE_NOT_MERGEABLE"
LOSER_CODES = {CODE_RACE_LOST, CODE_NOT_MERGEABLE, CODE_MISSING}


@pytest.fixture
def race_pair(merge_db):
    """两个收奶工账号（dispatcher 写角色）+ 同一对源罐 + 两个独立会话令牌。"""
    with connect() as conn:
        conn.execute(
            "INSERT OR IGNORE INTO users(username,password,role) VALUES (?,?,?)",
            ("alp_worker_1", "cheesecave", "dispatcher"),
        )
        conn.execute(
            "INSERT OR IGNORE INTO users(username,password,role) VALUES (?,?,?)",
            ("alp_worker_2", "cheesecave", "dispatcher"),
        )
        conn.commit()

    a = milks_svc.create_item(
        {"tank_no": "TANK-RACE-A", "farm": "FARM-RACE", "liters": 10.0,
         "status": "待并", "note": "争用源A"}, "alp_worker_1"
    )
    b = milks_svc.create_item(
        {"tank_no": "TANK-RACE-B", "farm": "FARM-RACE", "liters": 10.0,
         "status": "待并", "note": "争用源B"}, "alp_worker_2"
    )
    t1 = auth.login("alp_worker_1", "cheesecave")
    t2 = auth.login("alp_worker_2", "cheesecave")
    assert t1 and t2 and t1 != t2  # 双会话
    return {"a": a["tank_no"], "b": b["tank_no"], "t1": t1, "t2": t2}


def _http_merge(token: str, keys: list[str]):
    st, body, _ct, _setc, _delc, _redir = http_core.handle(
        "POST", "/api/milks/merge",
        {"source_tank_nos": keys},
        {},
        {"X-Cheesecave-Token": token},
    )
    try:
        payload = json.loads(body.decode("utf-8"))
    except Exception:
        payload = {"_raw": body.decode("utf-8", "replace")}
    return st, payload


def _assert_single_merge_invariants(pair):
    """跨表双写联查：只许一路合罐、两源边各一行、源罐各注销一次。"""
    with connect() as conn:
        n_merge = conn.execute("SELECT COUNT(*) AS c FROM milk_merge").fetchone()["c"]
        n_edge = conn.execute("SELECT COUNT(*) AS c FROM milk_merge_edge").fetchone()["c"]
        dup = conn.execute(
            "SELECT source_tank_no, COUNT(*) AS c FROM milk_merge_edge"
            " GROUP BY source_tank_no HAVING c > 1"
        ).fetchall()
        merge_rows = [dict(r) for r in conn.execute("SELECT merge_no,status FROM milk_merge")]
        edges = [dict(r) for r in conn.execute("SELECT merge_no,source_tank_no FROM milk_merge_edge")]
        srcs = {
            r["tank_no"]: dict(r)
            for r in conn.execute(
                "SELECT tank_no,status FROM milk_tank WHERE tank_no IN (?,?)",
                (pair["a"], pair["b"]),
            )
        }
    assert n_merge == 1, merge_rows
    assert n_edge == 2, edges
    assert dup == []
    assert merge_rows[0]["status"] == "正式"
    assert {e["source_tank_no"] for e in edges} == {pair["a"], pair["b"]}
    assert srcs[pair["a"]]["status"] == "已注销"
    assert srcs[pair["b"]]["status"] == "已注销"
    assert milks_svc.formal_merge_count() == 1
    recon = milks_svc.reconcile_merges()
    assert recon["formal_count"] == 1
    assert recon["half_edge_count"] == 0
    assert recon["balanced"] is True


def test_race_dual_sessions_same_pair_only_one_path_wins(race_pair):
    """阿尔普合罐并发双请求脚本的 pytest 版：双会话 + 屏障齐发抢同一源对。"""
    pair = race_pair
    barrier = threading.Barrier(2)
    results: list[tuple[int, dict]] = []
    errors: list[BaseException] = []

    def job(token: str):
        try:
            barrier.wait(timeout=15)
            results.append(_http_merge(token, [pair["a"], pair["b"]]))
        except BaseException as exc:  # 线程内异常回传，避免静默
            errors.append(exc)

    threads = [
        threading.Thread(target=job, args=(pair["t1"],), name="alp-receiver-1"),
        threading.Thread(target=job, args=(pair["t2"],), name="alp-receiver-2"),
    ]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=40)

    assert errors == [], errors
    assert len(results) == 2, results

    wins = [r for r in results if r[0] == 200]
    loses = [r for r in results if r[0] == 409]
    others = [r for r in results if r[0] not in (200, 409)]
    assert others == [], results
    assert len(wins) == 1, f"必须恰好一路成功: {results}"
    assert len(loses) == 1, f"必须恰好一路被拒: {results}"
    assert loses[0][1].get("code") in LOSER_CODES, loses[0]
    assert loses[0][1].get("reason_code") == loses[0][1].get("code")

    _assert_single_merge_invariants(pair)


def test_race_service_layer_two_threads_same_pair(race_pair):
    """服务层直连争用（不经 HTTP），同样只许一路落账。"""
    pair = race_pair
    barrier = threading.Barrier(2)
    outcomes: list[tuple[str, str]] = []

    def job(actor: str):
        barrier.wait(timeout=15)
        try:
            out = milks_svc.merge_tanks([pair["a"], pair["b"]], actor)
            outcomes.append(("ok", out["code"]))
        except milks_svc.MergeRejected as exc:
            outcomes.append(("reject", exc.code))

    threads = [
        threading.Thread(target=job, args=("alp_worker_1",)),
        threading.Thread(target=job, args=("alp_worker_2",)),
    ]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=40)

    assert len(outcomes) == 2
    assert sorted(kind for kind, _ in outcomes) == ["ok", "reject"], outcomes
    reject_codes = [code for kind, code in outcomes if kind == "reject"]
    assert all(code in LOSER_CODES for code in reject_codes), outcomes

    _assert_single_merge_invariants(pair)


def test_race_loser_can_still_merge_a_different_pair(race_pair):
    """争用落败不连累其他源对：同一会话/工人换一对未占源罐仍可合罐成功。"""
    pair = race_pair
    # 先让第一路正常合掉 race_pair。
    first = milks_svc.merge_tanks([pair["a"], pair["b"]], "alp_worker_1", merge_no="MG-RACE-FIRST-01")
    assert first["code"] == "MERGE_READY"

    # 落败工人的会话再抢同一对 → 明确被拒（不产生第二套账）。
    st, payload = _http_merge(pair["t2"], [pair["a"], pair["b"]])
    assert st == 409
    assert payload["code"] in LOSER_CODES

    # 新一对源罐不受影响，可由第二工人合罐。
    c = milks_svc.create_item(
        {"tank_no": "TANK-RACE-C", "farm": "FARM-RACE", "liters": 4.0, "status": "待并"},
        "alp_worker_2",
    )
    d = milks_svc.create_item(
        {"tank_no": "TANK-RACE-D", "farm": "FARM-RACE", "liters": 6.0, "status": "待并"},
        "alp_worker_2",
    )
    out = milks_svc.merge_tanks([c["tank_no"], d["tank_no"]], "alp_worker_2", merge_no="MG-RACE-SECOND-01")
    assert out["ok"] is True
    assert milks_svc.formal_merge_count() == 2
    with connect() as conn:
        assert conn.execute("SELECT COUNT(*) AS c FROM milk_merge_edge").fetchone()["c"] == 4
