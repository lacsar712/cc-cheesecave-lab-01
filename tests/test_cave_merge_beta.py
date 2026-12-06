# -*- coding: utf-8 -*-
"""红灯测试 · 乙案（切流账册 + 旁路凭证 + 原子升正 + 读引用分叉）。

任务卡要点：
- 乙案合罐意图先沉切流账册（milk_merge_ledger）并物化旁路凭证（milk_merge_voucher），
  正式表（milk_tank / milk_merge / milk_merge_edge）零改；
- cave_gate 合罐灯不得把『缺边凭证』刷成可转凝乳绿：灯必须红，且与列表/详情同拒因码
  MERGE_SOURCE_EDGE_MISSING，点出缺源代号；即便凭证自报 edge_complete=1/PROMOTED 也不信；
- 升正前凝乳切割读不到合后批；原子升正后凝乳改读合后集合、源罐改读已注销集合；
- 假绿分属 milks_svc / curds_svc / cave_gate 三层：只给 milks_svc 加非空校验救不了
  乙灯与争用——本文件直接钉死 cave_gate 灯与 curds 读集合两处独立判据。

当前实现尚未提供乙案口与合罐灯，本文件应整体先红。
"""
from __future__ import annotations

import json

import pytest

import auth
import http_core
from db import connect
from services import cave_gate, curds_svc, milks_svc

CODE_MISSING = "MERGE_SOURCE_EDGE_MISSING"
CODE_READY = "MERGE_READY"


@pytest.fixture
def beta_pair(merge_db):
    a = milks_svc.create_item(
        {"tank_no": "TANK-BETA-A", "farm": "FARM-BETA", "liters": 11.0,
         "status": "待并", "note": "乙案源A"}, "alp_worker_1"
    )
    b = milks_svc.create_item(
        {"tank_no": "TANK-BETA-B", "farm": "FARM-BETA", "liters": 9.0,
         "status": "待并", "note": "乙案源B"}, "alp_worker_2"
    )
    return {"a": a["tank_no"], "b": b["tank_no"], "liters": 20.0}


def _token(username="dispatcher"):
    return auth.login(username, "cheesecave")


def test_beta_intent_sinks_ledger_and_voucher_but_formal_tables_unchanged(beta_pair):
    """乙案第一步：意图沉账册、物凭证；正式三表零改，源罐仍待并。"""
    out = milks_svc.propose_merge_intent(
        [beta_pair["a"], beta_pair["b"]], "alp_worker_1", merge_no="MG-BETA-INTENT-01"
    )
    no = out["merge_no"]
    assert out["mode"] == "beta"
    assert out["state"] == "INTENT"
    assert out["ledger_no"] and out["voucher_no"]

    with connect() as conn:
        assert conn.execute("SELECT COUNT(*) AS c FROM milk_merge").fetchone()["c"] == 0
        assert conn.execute("SELECT COUNT(*) AS c FROM milk_merge_edge").fetchone()["c"] == 0
        led = conn.execute("SELECT * FROM milk_merge_ledger WHERE merge_no=?", (no,)).fetchone()
        vou = conn.execute("SELECT * FROM milk_merge_voucher WHERE merge_no=?", (no,)).fetchone()
        tanks = [dict(r) for r in conn.execute("SELECT * FROM milk_tank ORDER BY tank_no")]

    assert led is not None and led["state"] == "INTENT"
    assert json.loads(led["source_tank_nos"]) == [beta_pair["a"], beta_pair["b"]]
    assert vou is not None
    assert vou["state"] == "ISSUED"
    assert int(vou["edge_count"]) == 0 and int(vou["edge_complete"]) == 0
    assert {t["tank_no"] for t in tanks} == {beta_pair["a"], beta_pair["b"]}
    assert all(t["status"] == "待并" for t in tanks)


def test_beta_gate_lamp_red_for_missing_edge_voucher_and_ignores_self_green_flag(beta_pair):
    """失败测乙：cave_gate 合罐灯把缺边凭证刷成可转凝乳绿 —— 必须钉红、同码、点缺源。"""
    no = "MG-BETA-LAMP-01"
    milks_svc.propose_merge_intent(
        [beta_pair["a"], beta_pair["b"]], "alp_worker_1", merge_no=no
    )

    lamp = cave_gate.merge_lamp()
    assert lamp["lamp"] == "red"
    assert lamp["code"] == CODE_MISSING
    item = next(i for i in lamp["items"] if i["merge_no"] == no)
    assert item["complete"] is False
    assert set(item["missing_sources"]) == {beta_pair["a"], beta_pair["b"]}

    # 联读快照里的合罐灯位与就绪检查同码。
    snap = cave_gate.snapshot()
    assert snap["merge_lamp"]["lamp"] == "red"
    assert snap["merge_lamp"]["code"] == CODE_MISSING
    gate_check = next(c for c in snap["readiness"]["checks"] if c["title"] == "合罐门闩")
    assert gate_check["ok"] is False
    assert CODE_MISSING in gate_check["detail"]

    # 阻断队列（五个页面共用的 triage-hint）出现同码条目。
    tri = cave_gate.triage()
    assert any(i["ref"] == no and CODE_MISSING in i["text"] for i in tri["items"])

    # 事故变体：旁路凭证自我刷绿（state=PROMOTED / edge_complete=1 / edge_count=2），
    # 但跨表联查 milk_merge_edge 仍无两源边 —— 门闩只认真实边，不许被凭证自报带绿。
    with connect() as conn:
        conn.execute(
            "UPDATE milk_merge_voucher SET state='PROMOTED', edge_complete=1, edge_count=2"
            " WHERE merge_no=?",
            (no,),
        )
        conn.commit()

    lamp2 = cave_gate.merge_lamp()
    assert lamp2["lamp"] == "red"
    assert lamp2["code"] == CODE_MISSING
    item2 = next(i for i in lamp2["items"] if i["merge_no"] == no)
    assert set(item2["missing_sources"]) == {beta_pair["a"], beta_pair["b"]}

    # HTTP 灯口同样红。
    st, body, _ct, *_ = http_core.handle(
        "GET", "/api/gate/merge-lamp", {}, {}, {"X-Cheesecave-Token": _token()}
    )
    assert st == 200
    payload = json.loads(body.decode("utf-8"))
    assert payload["lamp"] == "red" and payload["code"] == CODE_MISSING


def test_beta_curds_cannot_read_unpromoted_or_half_merge_batch(beta_pair):
    """凝乳切割读集合：升正前/缺边合后批一律读不到，写切也被同码拒。"""
    no = "MG-BETA-CURD-01"
    milks_svc.propose_merge_intent(
        [beta_pair["a"], beta_pair["b"]], "alp_worker_1", merge_no=no
    )

    nos = curds_svc.readable_tank_nos()
    assert beta_pair["a"] in nos and beta_pair["b"] in nos
    assert no not in nos

    with pytest.raises(ValueError) as ei:
        curds_svc.create_item(
            {"curd_no": "CURD-BETA-INTENT", "tank_no": no, "cut_min": 12.0, "status": "试凝"},
            "alp_curds",
        )
    assert CODE_MISSING in str(ei.value)

    # 假绿来源之二：旧口已把『合后批主行』写进 milk_tank 且标正式，但源边仍缺。
    # curds 若只直读 milk_tank.status 就会放行 —— 必须经合罐对账读集合拦截。
    ts = milks_svc.now_iso()
    with connect() as conn:
        conn.execute(
            "INSERT INTO milk_tank(tank_no,farm,liters,status,note,actor,created_at,updated_at)"
            " VALUES (?,?,?,?,?,?,?,?)",
            (no, "FARM-BETA", 20.0, "正式", "缺边合后主行-假正式", "legacy_bug", ts, ts),
        )
        conn.commit()

    assert no not in curds_svc.readable_tank_nos()
    with pytest.raises(ValueError) as ei2:
        curds_svc.create_item(
            {"curd_no": "CURD-BETA-HALF", "tank_no": no, "cut_min": 12.0, "status": "试凝"},
            "alp_curds",
        )
    assert CODE_MISSING in str(ei2.value)

    # 被拒后 curd_cut 不得落任何记录。
    with connect() as conn:
        assert conn.execute("SELECT COUNT(*) AS c FROM curd_cut").fetchone()["c"] == 0


def test_beta_promote_is_atomic_and_read_fork_switches_to_merged_set(beta_pair):
    """原子升正：账册/凭证转 PROMOTED，正式主行+两边+源注销同事务；读引用分叉切换。"""
    no = "MG-BETA-PROMO-01"
    milks_svc.propose_merge_intent(
        [beta_pair["a"], beta_pair["b"]], "alp_worker_1", merge_no=no
    )

    promoted = milks_svc.promote_merge(no, "alp_worker_1")
    assert promoted["ok"] is True and promoted["code"] == CODE_READY

    with connect() as conn:
        m = conn.execute("SELECT * FROM milk_merge WHERE merge_no=?", (no,)).fetchone()
        edges = conn.execute("SELECT * FROM milk_merge_edge WHERE merge_no=? ORDER BY source_tank_no", (no,)).fetchall()
        led = conn.execute("SELECT * FROM milk_merge_ledger WHERE merge_no=?", (no,)).fetchone()
        vou = conn.execute("SELECT * FROM milk_merge_voucher WHERE merge_no=?", (no,)).fetchone()
        main = conn.execute("SELECT * FROM milk_tank WHERE tank_no=?", (no,)).fetchone()
        srcs = {r["tank_no"]: dict(r) for r in conn.execute(
            "SELECT * FROM milk_tank WHERE tank_no IN (?,?)", (beta_pair["a"], beta_pair["b"]))}

    assert m["status"] == "正式" and m["mode"] == "beta"
    assert len(edges) == 2
    assert [e["source_tank_no"] for e in edges] == sorted([beta_pair["a"], beta_pair["b"]])
    assert led["state"] == "PROMOTED" and led["promoted_at"]
    assert vou["state"] == "PROMOTED" and int(vou["edge_complete"]) == 1 and int(vou["edge_count"]) == 2
    assert main["status"] == "正式" and abs(float(main["liters"]) - beta_pair["liters"]) < 1e-9
    assert srcs[beta_pair["a"]]["status"] == "已注销"
    assert srcs[beta_pair["b"]]["status"] == "已注销"

    # 门闩转绿，码 READY。
    lamp = cave_gate.merge_lamp()
    assert lamp["lamp"] == "green" and lamp["code"] == CODE_READY

    # 两套读引用分叉：凝乳改读合后集合；源罐进入已注销集合，不可再切。
    nos = curds_svc.readable_tank_nos()
    assert no in nos
    assert beta_pair["a"] not in nos and beta_pair["b"] not in nos

    curd = curds_svc.create_item(
        {"curd_no": "CURD-BETA-OK", "tank_no": no, "cut_min": 12.5, "status": "试凝"},
        "alp_curds",
    )
    assert curd["tank_no"] == no

    with pytest.raises(ValueError) as ei:
        curds_svc.create_item(
            {"curd_no": "CURD-BETA-SRC", "tank_no": beta_pair["a"], "cut_min": 12.5, "status": "试凝"},
            "alp_curds",
        )
    assert "MERGE_SOURCE_CANCELLED" in str(ei.value)

    # 重复升正不得二次落账。
    with pytest.raises(milks_svc.MergeRejected):
        milks_svc.promote_merge(no, "alp_worker_1")
    with connect() as conn:
        assert conn.execute("SELECT COUNT(*) AS c FROM milk_merge").fetchone()["c"] == 1
        assert conn.execute("SELECT COUNT(*) AS c FROM milk_merge_edge").fetchone()["c"] == 2


def test_beta_http_intent_and_lamp_routes_share_code(beta_pair):
    """HTTP 双会话链路口径：意图口与灯口都返回同一套码。"""
    token = _token("dispatcher")
    st, body, _ct, *_ = http_core.handle(
        "POST", "/api/milks/merge/intent",
        {"source_tank_nos": [beta_pair["a"], beta_pair["b"]], "merge_no": "MG-BETA-HTTP-01"},
        {}, {"X-Cheesecave-Token": token},
    )
    assert st == 200
    payload = json.loads(body.decode("utf-8"))
    assert payload["merge"]["merge_no"] == "MG-BETA-HTTP-01"
    assert payload["merge"]["state"] == "INTENT"

    st, body, _ct, *_ = http_core.handle(
        "GET", "/api/milks/merges/MG-BETA-HTTP-01", {}, {},
        {"X-Cheesecave-Token": token},
    )
    assert st == 200
    detail = json.loads(body.decode("utf-8"))["merge"]
    assert detail["reason_code"] == CODE_MISSING
    assert set(detail["missing_sources"]) == {beta_pair["a"], beta_pair["b"]}
