# -*- coding: utf-8 -*-
"""红灯测试 · 甲案（合罐同事务原子落账）。

任务卡要点：
- 夹具『合罐漏源边』先挂红再动手；
- 合罐落账必须同事务写出合罐主行，并把两源罐注销边各落一行；
- 任一源边缺失：甲案整笔回滚，milk_tank 合罐主行与注销边皆零改，合罐正式计数一律不涨；
- 进度响应 / 合罐列表 / 合罐详情三面同一个拒因码 MERGE_SOURCE_EDGE_MISSING，详情点出缺源代号；
- 注销边表不得出现半边；被拒后两源罐详情仍显示可并、可重新合罐。

当前实现尚未提供合罐口，本文件应整体先红。
"""
from __future__ import annotations

import json

import pytest

import auth
import http_core
from db import connect
from services import milks_svc

CODE_MISSING = "MERGE_SOURCE_EDGE_MISSING"
CODE_READY = "MERGE_READY"


@pytest.fixture
def pair(merge_db):
    """阿尔普合罐班的两桶鲜奶源罐。"""
    a = milks_svc.create_item(
        {"tank_no": "TANK-ALP-A", "farm": "FARM-ALP", "liters": 12.5,
         "status": "待并", "note": "阿尔普合罐源A"},
        "alp_worker_1",
    )
    b = milks_svc.create_item(
        {"tank_no": "TANK-ALP-B", "farm": "FARM-ALP", "liters": 7.5,
         "status": "待并", "note": "阿尔普合罐源B"},
        "alp_worker_2",
    )
    return {"a": a["tank_no"], "b": b["tank_no"], "liters": 20.0}


@pytest.fixture
def 合罐漏源边(merge_db, pair, monkeypatch):
    """夹具『合罐漏源边』：故障注入——源边写入缝只落第一条注销边，第二条缺失。

    用来复现事故形态「只见合罐主行、两源注销边全空/缺一、计数却已涨」。
    测试结束可调用 bundle['recover']() 恢复真实写边缝，验证拒后仍可正常合罐。
    """
    real_writer = getattr(milks_svc, "_write_merge_edges", None)

    def partial_edge_writer(conn, merge_id, merge_no, sources, actor):
        # 故意只写 sources[0] 一条注销边；sources[1] 的边缺失（半边）。
        first = sources[0]
        conn.execute(
            "INSERT INTO milk_merge_edge(merge_id, merge_no, source_tank_no, edge_kind,"
            " status, actor, created_at) VALUES (?,?,?, 'source_cancel','已注销', ?, ?)",
            (merge_id, merge_no, first, actor, milks_svc.now_iso()),
        )

    monkeypatch.setattr(milks_svc, "_write_merge_edges", partial_edge_writer, raising=False)

    def recover():
        if real_writer is not None:
            monkeypatch.setattr(milks_svc, "_write_merge_edges", real_writer)
        else:
            # 红灯阶段实现尚不存在；绿后不会走到这里。
            monkeypatch.delattr(milks_svc, "_write_merge_edges", raising=False)

    return {"pair": pair, "recover": recover}


def _http_merge(token: str, source_nos: list[str]):
    st, body, _ct, _setc, _delc, _redir = http_core.handle(
        "POST", "/api/milks/merge",
        {"source_tank_nos": source_nos},
        {},
        {"X-Cheesecave-Token": token},
    )
    return st, json.loads(body.decode("utf-8"))


def test_合罐漏源边_甲案缺任一边整笔回滚且三面同拒因码(合罐漏源边):
    """核心红灯：缺一条源边 → 整笔回滚、零改、零计数；HTTP 进度面同码点缺源。"""
    fx = 合罐漏源边
    pair = fx["pair"]
    no = "MG-ALP-LEAK-01"

    with pytest.raises(milks_svc.MergeRejected) as ei:
        milks_svc.merge_tanks([pair["a"], pair["b"]], "alp_worker_1", merge_no=no)

    err = ei.value
    assert err.code == CODE_MISSING
    assert err.missing_sources == [pair["b"]]
    assert no in (err.merge_no or "") or err.merge_no == no

    # 甲案：milk_tank 合罐主行、合罐主账、注销边、账册、凭证全部零改。
    with connect() as conn:
        assert conn.execute("SELECT COUNT(*) AS c FROM milk_merge").fetchone()["c"] == 0
        assert conn.execute("SELECT COUNT(*) AS c FROM milk_merge_edge").fetchone()["c"] == 0
        assert conn.execute("SELECT COUNT(*) AS c FROM milk_merge_ledger").fetchone()["c"] == 0
        assert conn.execute("SELECT COUNT(*) AS c FROM milk_merge_voucher").fetchone()["c"] == 0
        tanks = {r["tank_no"]: dict(r) for r in conn.execute("SELECT * FROM milk_tank").fetchall()}

    assert set(tanks.keys()) == {pair["a"], pair["b"]}
    assert tanks[pair["a"]]["status"] == "待并"
    assert tanks[pair["b"]]["status"] == "待并"

    # 合罐正式计数一律不涨；对账联查无半边。
    assert milks_svc.formal_merge_count() == 0
    recon = milks_svc.reconcile_merges()
    assert recon["formal_count"] == 0
    assert recon["half_edge_count"] == 0
    assert recon["balanced"] is True

    # 源罐页仍显示两源可并（没有任何注销边/状态抢占）。
    mergeable = {t["tank_no"]: t for t in milks_svc.list_mergeable_tanks()}
    for code in (pair["a"], pair["b"]):
        assert code in mergeable
        assert mergeable[code]["mergeable"] is True
        assert mergeable[code]["block_code"] is None

    # 进度面（HTTP 写口响应）同样是同一拒因码 + 缺源代号。
    token = auth.login("dispatcher", "cheesecave")
    st, payload = _http_merge(token, [pair["a"], pair["b"]])
    assert st == 409
    assert payload["code"] == CODE_MISSING
    assert payload["reason_code"] == CODE_MISSING
    assert payload["missing_sources"] == [pair["b"]]

    # 故障拆除后，同一对源罐走真实写边缝必须一路成功（拒后可并）。
    fx["recover"]()
    out = milks_svc.merge_tanks([pair["a"], pair["b"]], "alp_worker_1", merge_no="MG-ALP-RETRY-01")
    assert out["ok"] is True and out["code"] == CODE_READY
    assert milks_svc.formal_merge_count() == 1
    detail = milks_svc.get_merge(out["merge_no"])
    assert {e["source_tank_no"] for e in detail["edges"]} == {pair["a"], pair["b"]}


def test_alpha_happy_path_main_row_and_two_edges_in_one_commit(pair):
    """正常甲案：主行 + 两源注销边同事务落齐，合后奶量为两源之和。"""
    out = milks_svc.merge_tanks([pair["a"], pair["b"]], "alp_worker_1", merge_no="MG-ALP-OK-01")
    no = out["merge_no"]
    assert out["ok"] is True and out["code"] == CODE_READY
    assert no == "MG-ALP-OK-01"

    with connect() as conn:
        m = conn.execute("SELECT * FROM milk_merge WHERE merge_no=?", (no,)).fetchone()
        edges = conn.execute(
            "SELECT * FROM milk_merge_edge WHERE merge_no=? ORDER BY source_tank_no", (no,)
        ).fetchall()
        main = conn.execute("SELECT * FROM milk_tank WHERE tank_no=?", (no,)).fetchone()
        srcs = {
            r["tank_no"]: dict(r)
            for r in conn.execute("SELECT * FROM milk_tank WHERE tank_no IN (?,?)", (pair["a"], pair["b"]))
        }

    assert m["status"] == "正式"
    assert m["reason_code"] is None
    assert len(edges) == 2
    assert [e["source_tank_no"] for e in edges] == sorted([pair["a"], pair["b"]])
    assert all(e["edge_kind"] == "source_cancel" and e["status"] == "已注销" for e in edges)
    assert main is not None
    assert main["status"] == "正式"
    assert abs(float(main["liters"]) - pair["liters"]) < 1e-9
    assert srcs[pair["a"]]["status"] == "已注销"
    assert srcs[pair["b"]]["status"] == "已注销"

    # 列表徽标为正式；详情复核附页核两源边；三面码一致（成功面为 READY/空拒因）。
    assert milks_svc.formal_merge_count() == 1
    row = next(r for r in milks_svc.list_merges() if r["merge_no"] == no)
    assert row["badge"] == "正式"
    assert row["complete"] is True
    assert row["reason_code"] is None
    detail = milks_svc.get_merge(no)
    assert detail["reason_code"] is None
    assert len(detail["edges"]) == 2
    progress = milks_svc.merge_progress(no)
    assert progress["code"] == CODE_READY


def test_alpha_legacy_half_main_row_count_inflated_is_flagged_not_counted(merge_db, pair):
    """失败测甲复现：旧口只写合罐主行（正式）、源边空、计数已涨。

    修复后的读/账面层必须把它判为『合罐未齐』：正式计数不涨，
    列表、详情、进度、对账联查四面同码 MERGE_SOURCE_EDGE_MISSING 且点出两缺源。
    """
    no = "MG-LEGACY-HALF-01"
    ts = milks_svc.now_iso()
    with connect() as conn:
        conn.execute(
            "INSERT INTO milk_tank(tank_no,farm,liters,status,note,actor,created_at,updated_at)"
            " VALUES (?,?,?,?,?,?,?,?)",
            (no, "FARM-ALP", 20.0, "正式", "旧口合罐主行-缺源边", "legacy_bug", ts, ts),
        )
        conn.execute(
            "INSERT INTO milk_merge(merge_no,mode,main_tank_no,source_tank_nos,liters,status,"
            "reason_code,missing_sources,actor,created_at,updated_at)"
            " VALUES (?,?,?,?,?,?,?,?,?,?,?)",
            (no, "alpha", no, json.dumps([pair["a"], pair["b"]], ensure_ascii=False),
             20.0, "正式", None, None, "legacy_bug", ts, ts),
        )
        conn.commit()

    # 正式计数一律不涨（旧主行虽标正式，但缺两源边）。
    assert milks_svc.formal_merge_count() == 0

    row = next(r for r in milks_svc.list_merges() if r["merge_no"] == no)
    assert row["badge"] == "未齐"
    assert row["complete"] is False
    assert row["reason_code"] == CODE_MISSING
    assert row["missing_sources"] == [pair["a"], pair["b"]]

    detail = milks_svc.get_merge(no)
    assert detail["reason_code"] == CODE_MISSING
    assert detail["missing_sources"] == [pair["a"], pair["b"]]
    assert detail["edges"] == []  # 复核附页：两源边皆无

    progress = milks_svc.merge_progress(no)
    assert progress["reason_code"] == CODE_MISSING
    assert progress["missing_sources"] == [pair["a"], pair["b"]]

    recon = milks_svc.reconcile_merges()
    item = next(i for i in recon["items"] if i["merge_no"] == no)
    assert item["balanced"] is False
    assert item["missing_sources"] == [pair["a"], pair["b"]]
    assert recon["formal_count"] == 0
    assert recon["half_edge_count"] >= 1

    # HTTP 列表/详情面同码。
    token = auth.login("dispatcher", "cheesecave")
    st, body, _ct, *_ = http_core.handle(
        "GET", f"/api/milks/merges/{no}", {}, {}, {"X-Cheesecave-Token": token}
    )
    assert st == 200
    payload = json.loads(body.decode("utf-8"))
    assert payload["merge"]["reason_code"] == CODE_MISSING
    assert payload["merge"]["missing_sources"] == [pair["a"], pair["b"]]

    st, body, _ct, *_ = http_core.handle(
        "GET", "/api/milks/merges", {}, {}, {"X-Cheesecave-Token": token}
    )
    assert st == 200
    rows = json.loads(body.decode("utf-8"))["items"]
    assert next(r for r in rows if r["merge_no"] == no)["reason_code"] == CODE_MISSING


def test_alpha_pair_must_be_two_distinct_existing_tanks(pair):
    """源对非法（同罐/不存在）直接拒因码 MERGE_PAIR_INVALID，且不落任何账。"""
    with pytest.raises(milks_svc.MergeRejected) as ei:
        milks_svc.merge_tanks([pair["a"], pair["a"]], "alp_worker_1")
    assert ei.value.code == "MERGE_PAIR_INVALID"

    with pytest.raises(milks_svc.MergeRejected) as ei:
        milks_svc.merge_tanks([pair["a"], "TANK-DOES-NOT-EXIST"], "alp_worker_1")
    assert ei.value.code == "MERGE_PAIR_INVALID"

    assert milks_svc.formal_merge_count() == 0
    with connect() as conn:
        assert conn.execute("SELECT COUNT(*) AS c FROM milk_merge").fetchone()["c"] == 0
        assert conn.execute("SELECT COUNT(*) AS c FROM milk_merge_edge").fetchone()["c"] == 0
