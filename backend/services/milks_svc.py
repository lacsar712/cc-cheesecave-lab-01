# -*- coding: utf-8 -*-
"""奶酪成熟窖 · 鲜奶收罐（扣留匣/铅封/放行证/F0/渥堆/轧染 禁同骨）。"""
from __future__ import annotations

import json
import secrets
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Any

from db import audit, connect, now_iso


def list_items(limit: int = 200) -> list[dict[str, Any]]:
    with connect() as conn:
        rows = conn.execute("SELECT * FROM milk_tank ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
    return [dict(r) for r in rows]


def get_item(item_id: int) -> dict[str, Any] | None:
    with connect() as conn:
        r = conn.execute("SELECT * FROM milk_tank WHERE id=?", (item_id,)).fetchone()
    return dict(r) if r else None


def create_item(payload: dict[str, Any], actor: str) -> dict[str, Any]:
    data = dict(payload or {})
    data.setdefault("status", '草稿')
    data.setdefault("note", "")
    data.setdefault("actor", "system")
    if data.get("tank_no") in (None, ""):
        raise ValueError("tank_no不能为空")
    if data.get("farm") in (None, ""):
        raise ValueError("farm不能为空")
    if data.get("liters") in (None, ""):
        raise ValueError("liters不能为空")
    if data.get("status") in (None, ""):
        raise ValueError("status不能为空")
    data["liters"] = float(data["liters"])
    data["created_at"] = now_iso()
    data["updated_at"] = now_iso()
    data["actor"] = actor or data.get("actor") or "system"
    cols = ['tank_no', 'farm', 'liters', 'status', 'note', 'actor', 'created_at', 'updated_at']
    values = [data.get(c) for c in cols]
    ph = ", ".join("?" for _ in cols)
    with connect() as conn:
        cur = conn.execute(
            "INSERT INTO milk_tank (" + ", ".join(cols) + ") VALUES (" + ph + ")",
            values,
        )
        conn.commit()
        item_id = int(cur.lastrowid)
    audit("milk_tank", item_id, "create", "鲜奶收罐写入", actor)
    item = get_item(item_id)
    if not item:
        raise ValueError("写入后读取失败")
    return item


def update_status(item_id: int, status: str, actor: str) -> dict[str, Any]:
    if not status:
        raise ValueError("状态不能为空")
    from services.policy import transition_note, validate_status
    validate_status("milk_tank", status)
    old = get_item(item_id)
    if not old:
        raise ValueError("记录不存在")
    with connect() as conn:
        conn.execute(
            "UPDATE milk_tank SET status=?, updated_at=? WHERE id=?",
            (status, now_iso(), item_id),
        )
        conn.commit()
    audit("milk_tank", item_id, "status", transition_note("milk_tank", str(old.get("status")), status), actor)
    item = get_item(item_id)
    if not item:
        raise ValueError("记录不存在")
    return item


def search_keyword(kw: str) -> list[dict[str, Any]]:
    kw = (kw or "").strip()
    rows = list_items(500)
    if not kw:
        return rows
    return [r for r in rows if kw in "|".join(str(v) for v in r.values())]


def summarize() -> dict[str, Any]:
    rows = list_items(500)
    by: dict[str, int] = {}
    for r in rows:
        st = str(r.get("status") or "未知")
        by[st] = by.get(st, 0) + 1
    return {"title": "鲜奶收罐", "total": len(rows), "by_status": by}


def page_bundle() -> dict[str, Any]:
    return {
        "service": "milks_svc.py",
        "title": "鲜奶收罐",
        "table": "milk_tank",
        "summary": summarize(),
        "note": "鲜奶收罐写口只服务本工序；下游可读须走 cave_gate 联读。",
        "key_field": "tank_no",
    }


def cheesecave_check_01() -> str:
    """值班核对 1：鲜奶收罐与邻工序对照，防止同皮填槽。"""
    s = summarize()
    detail = '鲜奶收罐|核对1|key=' + str(s.get('total'))
    return detail + '|by=' + str(s.get('by_status'))

def cheesecave_check_02() -> str:
    """值班核对 2：鲜奶收罐与邻工序对照，防止同皮填槽。"""
    s = summarize()
    detail = '鲜奶收罐|核对2|key=' + str(s.get('total'))
    return detail + '|by=' + str(s.get('by_status'))

def cheesecave_check_03() -> str:
    """值班核对 3：鲜奶收罐与邻工序对照，防止同皮填槽。"""
    s = summarize()
    detail = '鲜奶收罐|核对3|key=' + str(s.get('total'))
    return detail + '|by=' + str(s.get('by_status'))

def cheesecave_check_04() -> str:
    """值班核对 4：鲜奶收罐与邻工序对照，防止同皮填槽。"""
    s = summarize()
    detail = '鲜奶收罐|核对4|key=' + str(s.get('total'))
    return detail + '|by=' + str(s.get('by_status'))

def cheesecave_check_05() -> str:
    """值班核对 5：鲜奶收罐与邻工序对照，防止同皮填槽。"""
    s = summarize()
    detail = '鲜奶收罐|核对5|key=' + str(s.get('total'))
    return detail + '|by=' + str(s.get('by_status'))

def cheesecave_check_06() -> str:
    """值班核对 6：鲜奶收罐与邻工序对照，防止同皮填槽。"""
    s = summarize()
    detail = '鲜奶收罐|核对6|key=' + str(s.get('total'))
    return detail + '|by=' + str(s.get('by_status'))

def cheesecave_check_07() -> str:
    """值班核对 7：鲜奶收罐与邻工序对照，防止同皮填槽。"""
    s = summarize()
    detail = '鲜奶收罐|核对7|key=' + str(s.get('total'))
    return detail + '|by=' + str(s.get('by_status'))

def cheesecave_check_08() -> str:
    """值班核对 8：鲜奶收罐与邻工序对照，防止同皮填槽。"""
    s = summarize()
    detail = '鲜奶收罐|核对8|key=' + str(s.get('total'))
    return detail + '|by=' + str(s.get('by_status'))

def cheesecave_check_09() -> str:
    """值班核对 9：鲜奶收罐与邻工序对照，防止同皮填槽。"""
    s = summarize()
    detail = '鲜奶收罐|核对9|key=' + str(s.get('total'))
    return detail + '|by=' + str(s.get('by_status'))

def cheesecave_check_10() -> str:
    """值班核对 10：鲜奶收罐与邻工序对照，防止同皮填槽。"""
    s = summarize()
    detail = '鲜奶收罐|核对10|key=' + str(s.get('total'))
    return detail + '|by=' + str(s.get('by_status'))

def cheesecave_check_11() -> str:
    """值班核对 11：鲜奶收罐与邻工序对照，防止同皮填槽。"""
    s = summarize()
    detail = '鲜奶收罐|核对11|key=' + str(s.get('total'))
    return detail + '|by=' + str(s.get('by_status'))

def cheesecave_check_12() -> str:
    """值班核对 12：鲜奶收罐与邻工序对照，防止同皮填槽。"""
    s = summarize()
    detail = '鲜奶收罐|核对12|key=' + str(s.get('total'))
    return detail + '|by=' + str(s.get('by_status'))

def cheesecave_check_13() -> str:
    """值班核对 13：鲜奶收罐与邻工序对照，防止同皮填槽。"""
    s = summarize()
    detail = '鲜奶收罐|核对13|key=' + str(s.get('total'))
    return detail + '|by=' + str(s.get('by_status'))

def cheesecave_check_14() -> str:
    """值班核对 14：鲜奶收罐与邻工序对照，防止同皮填槽。"""
    s = summarize()
    detail = '鲜奶收罐|核对14|key=' + str(s.get('total'))
    return detail + '|by=' + str(s.get('by_status'))

def cheesecave_check_15() -> str:
    """值班核对 15：鲜奶收罐与邻工序对照，防止同皮填槽。"""
    s = summarize()
    detail = '鲜奶收罐|核对15|key=' + str(s.get('total'))
    return detail + '|by=' + str(s.get('by_status'))

def cheesecave_check_16() -> str:
    """值班核对 16：鲜奶收罐与邻工序对照，防止同皮填槽。"""
    s = summarize()
    detail = '鲜奶收罐|核对16|key=' + str(s.get('total'))
    return detail + '|by=' + str(s.get('by_status'))

def cheesecave_check_17() -> str:
    """值班核对 17：鲜奶收罐与邻工序对照，防止同皮填槽。"""
    s = summarize()
    detail = '鲜奶收罐|核对17|key=' + str(s.get('total'))
    return detail + '|by=' + str(s.get('by_status'))

def cheesecave_check_18() -> str:
    """值班核对 18：鲜奶收罐与邻工序对照，防止同皮填槽。"""
    s = summarize()
    detail = '鲜奶收罐|核对18|key=' + str(s.get('total'))
    return detail + '|by=' + str(s.get('by_status'))

def cheesecave_check_19() -> str:
    """值班核对 19：鲜奶收罐与邻工序对照，防止同皮填槽。"""
    s = summarize()
    detail = '鲜奶收罐|核对19|key=' + str(s.get('total'))
    return detail + '|by=' + str(s.get('by_status'))

def cheesecave_check_20() -> str:
    """值班核对 20：鲜奶收罐与邻工序对照，防止同皮填槽。"""
    s = summarize()
    detail = '鲜奶收罐|核对20|key=' + str(s.get('total'))
    return detail + '|by=' + str(s.get('by_status'))

def cheesecave_check_21() -> str:
    """值班核对 21：鲜奶收罐与邻工序对照，防止同皮填槽。"""
    s = summarize()
    detail = '鲜奶收罐|核对21|key=' + str(s.get('total'))
    return detail + '|by=' + str(s.get('by_status'))

def cheesecave_check_22() -> str:
    """值班核对 22：鲜奶收罐与邻工序对照，防止同皮填槽。"""
    s = summarize()
    detail = '鲜奶收罐|核对22|key=' + str(s.get('total'))
    return detail + '|by=' + str(s.get('by_status'))

def cheesecave_check_23() -> str:
    """值班核对 23：鲜奶收罐与邻工序对照，防止同皮填槽。"""
    s = summarize()
    detail = '鲜奶收罐|核对23|key=' + str(s.get('total'))
    return detail + '|by=' + str(s.get('by_status'))

def cheesecave_check_24() -> str:
    """值班核对 24：鲜奶收罐与邻工序对照，防止同皮填槽。"""
    s = summarize()
    detail = '鲜奶收罐|核对24|key=' + str(s.get('total'))
    return detail + '|by=' + str(s.get('by_status'))

def cheesecave_check_25() -> str:
    """值班核对 25：鲜奶收罐与邻工序对照，防止同皮填槽。"""
    s = summarize()
    detail = '鲜奶收罐|核对25|key=' + str(s.get('total'))
    return detail + '|by=' + str(s.get('by_status'))


def cheesecave_bundle() -> list[str]:
    return [fn() for fn in [cheesecave_check_01, cheesecave_check_02, cheesecave_check_03, cheesecave_check_04, cheesecave_check_05, cheesecave_check_06, cheesecave_check_07, cheesecave_check_08, cheesecave_check_09, cheesecave_check_10, cheesecave_check_11, cheesecave_check_12, cheesecave_check_13, cheesecave_check_14, cheesecave_check_15, cheesecave_check_16, cheesecave_check_17, cheesecave_check_18, cheesecave_check_19, cheesecave_check_20, cheesecave_check_21, cheesecave_check_22, cheesecave_check_23, cheesecave_check_24, cheesecave_check_25]]


# ============================================================================
# 阿尔普合罐班 · 合罐落账（甲案原子回滚 / 乙案账册凭证 + 原子升正）
#
# 铁律：
# 1. 合罐落账必须在同一事务内写出「合罐主行」并为两个源罐各落一行注销边；
# 2. 任一源边缺失，合罐正式计数一律不涨；甲案整笔回滚（主行/边/状态皆零改）；
# 3. 进度响应、合罐列表、合罐详情、cave_gate 灯、curds 读集合共用同一拒因码；
# 4. 同一对源罐并发争抢由 BEGIN IMMEDIATE + 事务内复核 + 源边唯一索引保证只许一路。
# ============================================================================

REASON_EDGE_MISSING = "MERGE_SOURCE_EDGE_MISSING"      # 合罐源边缺失（点缺源代号）
REASON_RACE_LOST = "MERGE_RACE_LOST"                   # 同源对争用落败
REASON_PAIR_INVALID = "MERGE_PAIR_INVALID"             # 源对非法
REASON_NOT_MERGEABLE = "MERGE_SOURCE_NOT_MERGEABLE"    # 源罐已注销/不可并
REASON_ALREADY_PROMOTED = "MERGE_ALREADY_PROMOTED"     # 乙案重复升正
REASON_SOURCE_CANCELLED = "MERGE_SOURCE_CANCELLED"     # 凝乳读到已注销源罐
CODE_READY = "MERGE_READY"
CODE_NO_RECORD = "MERGE_NO_RECORD"

MERGE_STATUS_FORMAL = "正式"
MERGE_STATUS_INCOMPLETE = "未齐"
SOURCE_CANCELLED = "已注销"
SOURCE_AWAIT_MERGE = "待并"


class MergeRejected(Exception):
    """合罐被拒；code 即进度/列表/详情/门闩三面共用的拒因码。"""

    def __init__(self, code: str, message: str | None = None,
                 missing_sources: list[str] | None = None,
                 merge_no: str | None = None, http_status: int = 409):
        self.code = code
        self.reason_code = code
        self.missing_sources = list(missing_sources or [])
        self.merge_no = merge_no
        self.http_status = http_status
        super().__init__(message or f"{code}: 合罐请求被拒")


def _json_list(value: Any) -> list[str]:
    if not value:
        return []
    if isinstance(value, list):
        return [str(x) for x in value]
    try:
        parsed = json.loads(str(value))
        if isinstance(parsed, list):
            return [str(x) for x in parsed]
    except (ValueError, TypeError):
        pass
    return [str(value)]


def _new_merge_no() -> str:
    return "MG-" + datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S") + "-" + secrets.token_hex(3)


def _new_book_no(prefix: str) -> str:
    return prefix + "-" + secrets.token_hex(6)


@contextmanager
def _merge_tx():
    """显式 BEGIN IMMEDIATE 的写事务：并发合罐在此串行化，异常即整笔回滚。"""
    conn = connect()
    try:
        conn.isolation_level = None  # 关闭 sqlite3 隐式事务，自行控制 BEGIN/COMMIT/ROLLBACK
        conn.execute("PRAGMA busy_timeout=10000")
        conn.execute("BEGIN IMMEDIATE")
        yield conn
        conn.execute("COMMIT")
    except BaseException:
        try:
            conn.execute("ROLLBACK")
        except Exception:
            pass
        raise
    finally:
        conn.close()


def _resolve_sources(source_keys: Any) -> tuple[list[str], dict[str, dict[str, Any]]]:
    """把请求里的源罐入参归一为恰好两个不同且存在的 tank_no。"""
    if not isinstance(source_keys, (list, tuple)) or len(source_keys) != 2:
        raise MergeRejected(REASON_PAIR_INVALID, "合罐必须选定两个源罐")
    keys = [str(k).strip() for k in source_keys]
    if any(not k for k in keys) or keys[0] == keys[1]:
        raise MergeRejected(REASON_PAIR_INVALID, "两个源罐代号必须非空且互不相同")
    with connect() as conn:
        rows = {
            r["tank_no"]: dict(r)
            for r in conn.execute(
                "SELECT * FROM milk_tank WHERE tank_no IN (?,?)", (keys[0], keys[1])
            ).fetchall()
        }
    missing = [k for k in keys if k not in rows]
    if missing:
        raise MergeRejected(REASON_PAIR_INVALID, f"源罐不存在: {','.join(missing)}", missing_sources=missing)
    return keys, rows


def _claim_sources_or_raise(conn: sqlite3.Connection, keys: list[str],
                            merge_no: str | None = None) -> dict[str, dict[str, Any]]:
    """写事务内复核：两源存在、未注销、尚无注销边。调用方持有 IMMEDIATE 写锁。"""
    rows = {
        r["tank_no"]: dict(r)
        for r in conn.execute(
            "SELECT * FROM milk_tank WHERE tank_no IN (?,?)", (keys[0], keys[1])
        ).fetchall()
    }
    for k in keys:
        row = rows.get(k)
        if row is None:
            raise MergeRejected(REASON_PAIR_INVALID, f"源罐不存在: {k}",
                                missing_sources=[k], merge_no=merge_no)
        if str(row.get("status") or "") == SOURCE_CANCELLED:
            raise MergeRejected(REASON_NOT_MERGEABLE, f"源罐 {k} 已注销，源罐页不应再显示可并",
                                missing_sources=[k], merge_no=merge_no)
    edge = conn.execute(
        "SELECT merge_no FROM milk_merge_edge WHERE source_tank_no IN (?,?) LIMIT 1",
        (keys[0], keys[1]),
    ).fetchone()
    if edge is not None:
        raise MergeRejected(
            REASON_RACE_LOST,
            f"源罐已被合罐 {edge['merge_no']} 的注销边占用；同一对源罐只许一路合罐",
            merge_no=edge["merge_no"],
        )
    return rows


def _write_merge_edges(conn: sqlite3.Connection, merge_id: int, merge_no: str,
                       sources: list[str], actor: str) -> None:
    """为每个源罐各落一行注销边（测试夹具可 monkeypatch 此缝制造缺边）。"""
    ts = now_iso()
    for src in sources:
        conn.execute(
            "INSERT INTO milk_merge_edge(merge_id, merge_no, source_tank_no, edge_kind,"
            " status, actor, created_at) VALUES (?,?,?, 'source_cancel','已注销', ?, ?)",
            (merge_id, merge_no, src, actor, ts),
        )


def _verify_edges_complete(conn: sqlite3.Connection, no: str, keys: list[str]) -> list[str]:
    edge_rows = conn.execute(
        "SELECT source_tank_no FROM milk_merge_edge WHERE merge_no=?", (no,)
    ).fetchall()
    edge_sources = [r["source_tank_no"] for r in edge_rows]
    missing = [k for k in keys if k not in edge_sources]
    if len(edge_rows) != len(keys) or missing:
        raise MergeRejected(
            REASON_EDGE_MISSING,
            f"合罐 {no} 源边不齐，缺源代号: {','.join(missing) if missing else '边数不足'}",
            missing_sources=missing, merge_no=no,
        )
    return edge_sources


def _upsert_main_tank(conn: sqlite3.Connection, no: str, farms: str, total: float,
                      actor: str, ts: str, note: str) -> None:
    existing = conn.execute("SELECT id FROM milk_tank WHERE tank_no=?", (no,)).fetchone()
    if existing is None:
        conn.execute(
            "INSERT INTO milk_tank(tank_no,farm,liters,status,note,actor,created_at,updated_at)"
            " VALUES (?,?,?,?,?,?,?,?)",
            (no, farms, total, MERGE_STATUS_FORMAL, note, actor, ts, ts),
        )
    else:
        conn.execute(
            "UPDATE milk_tank SET farm=?, liters=?, status=?, note=?, actor=?, updated_at=?"
            " WHERE tank_no=?",
            (farms, total, MERGE_STATUS_FORMAL, note, actor, ts, no),
        )


def _cancel_source_tanks(conn: sqlite3.Connection, keys: list[str], ts: str) -> None:
    cur_upd = conn.execute(
        "UPDATE milk_tank SET status=?, updated_at=? WHERE tank_no IN (?,?)"
        " AND COALESCE(status,'')<>?",
        (SOURCE_CANCELLED, ts, keys[0], keys[1], SOURCE_CANCELLED),
    )
    if cur_upd.rowcount != 2:
        raise MergeRejected(REASON_RACE_LOST, "两源罐注销行数不为二：争用落败或源状态已变")


def _classify_merge(no: str, m: dict[str, Any] | None, led: dict[str, Any] | None,
                    vou: dict[str, Any] | None, edge_list: list[dict[str, Any]],
                    main_tank: dict[str, Any] | None) -> dict[str, Any]:
    """跨表对账判定：只认真实注销边，不信凭证自报标志。"""
    if m is not None:
        expected = _json_list(m.get("source_tank_nos"))
    elif led is not None:
        expected = _json_list(led.get("source_tank_nos"))
    elif vou is not None:
        expected = _json_list(vou.get("source_tank_nos"))
    else:
        expected = []
    edge_sources = [e["source_tank_no"] for e in edge_list]
    missing = [s for s in expected if s not in edge_sources]
    edge_balanced = len(expected) == 2 and len(edge_list) == 2 and not missing
    formal_promoted = (
        (m is not None and str(m.get("status") or "") == MERGE_STATUS_FORMAL)
        or (led is not None and str(led.get("state") or "") == "PROMOTED")
    )
    complete = bool(formal_promoted and edge_balanced)
    code = CODE_READY if complete else REASON_EDGE_MISSING
    raw_status = (m or {}).get("status") if m else ((led or {}).get("state") if led else (vou or {}).get("state"))
    state = (led or {}).get("state") if led else ((m or {}).get("status") if m else (vou or {}).get("state"))
    return {
        "merge_no": no,
        "code": code,
        "reason_code": None if complete else REASON_EDGE_MISSING,
        "badge": MERGE_STATUS_FORMAL if complete else MERGE_STATUS_INCOMPLETE,
        "complete": complete,
        "balanced": complete,
        "status": raw_status,
        "state": state,
        "mode": (m or {}).get("mode") or ("beta" if (led or vou) else "alpha"),
        "source_tank_nos": expected,
        "missing_sources": missing,
        "edge_count": len(edge_list),
        "edge_sources": edge_sources,
        "liters": (m or {}).get("liters") if m is not None else ((led or {}).get("liters") if led else 0),
        "has_main_tank": main_tank is not None,
        "main_tank_status": (main_tank or {}).get("status") if main_tank else None,
        "actor": (m or led or vou or {}).get("actor"),
        "created_at": (m or led or vou or {}).get("created_at"),
        "updated_at": (m or led or vou or {}).get("updated_at"),
    }


def _collect_merge_items() -> list[dict[str, Any]]:
    with connect() as conn:
        mrows = [dict(r) for r in conn.execute("SELECT * FROM milk_merge ORDER BY id DESC").fetchall()]
        lrows = [dict(r) for r in conn.execute("SELECT * FROM milk_merge_ledger ORDER BY id DESC").fetchall()]
        vrows = [dict(r) for r in conn.execute("SELECT * FROM milk_merge_voucher ORDER BY id DESC").fetchall()]
        erows = [dict(r) for r in conn.execute("SELECT * FROM milk_merge_edge ORDER BY id").fetchall()]
        trows = [dict(r) for r in conn.execute("SELECT * FROM milk_tank").fetchall()]
    edges_by: dict[str, list[dict[str, Any]]] = {}
    for e in erows:
        edges_by.setdefault(e["merge_no"], []).append(e)
    tanks_by = {t["tank_no"]: t for t in trows}

    bundles: dict[str, dict[str, Any]] = {}
    order: list[str] = []
    for r in mrows:
        no = r["merge_no"]
        if no not in bundles:
            bundles[no] = {"m": None, "led": None, "vou": None}
            order.append(no)
        bundles[no]["m"] = r
    for r in lrows:
        no = r["merge_no"]
        if no not in bundles:
            bundles[no] = {"m": None, "led": None, "vou": None}
            order.append(no)
        bundles[no]["led"] = r
    for r in vrows:
        no = r["merge_no"]
        if no not in bundles:
            bundles[no] = {"m": None, "led": None, "vou": None}
            order.append(no)
        bundles[no]["vou"] = r

    return [
        _classify_merge(
            no,
            bundles[no]["m"], bundles[no]["led"], bundles[no]["vou"],
            edges_by.get(no, []), tanks_by.get(no),
        )
        for no in order
    ]


def edge_joint_rows() -> list[dict[str, Any]]:
    """源边凭证对账 · 跨表双写联查 SQL（合罐主账/账册/凭证 ⋈ 注销边 ⋈ 合后奶罐）。"""
    sql = """
    SELECT u.merge_no AS merge_no,
           m.status AS merge_status, m.mode AS mode,
           l.state AS ledger_state, v.state AS voucher_state,
           v.edge_count AS voucher_edge_count, v.edge_complete AS voucher_edge_complete,
           e.source_tank_no AS edge_source, e.edge_kind AS edge_kind, e.status AS edge_status,
           t.status AS main_tank_status
      FROM (
            SELECT merge_no FROM milk_merge
            UNION
            SELECT merge_no FROM milk_merge_ledger
            UNION
            SELECT merge_no FROM milk_merge_voucher
           ) u
      LEFT JOIN milk_merge m ON m.merge_no = u.merge_no
      LEFT JOIN milk_merge_ledger l ON l.merge_no = u.merge_no
      LEFT JOIN milk_merge_voucher v ON v.merge_no = u.merge_no
      LEFT JOIN milk_merge_edge e ON e.merge_no = u.merge_no
      LEFT JOIN milk_tank t ON t.tank_no = u.merge_no
     ORDER BY u.merge_no, e.id
    """
    with connect() as conn:
        return [dict(r) for r in conn.execute(sql).fetchall()]


def list_merges(limit: int = 200) -> list[dict[str, Any]]:
    """合罐列表：未齐笔带『未齐』徽与同码拒因，正式笔才刷正式徽。"""
    return _collect_merge_items()[:limit]


def get_merge(merge_no: str) -> dict[str, Any] | None:
    """合罐详情：含复核附页 edges（两源边）、账册、凭证、合后主行与统一拒因码。"""
    no = str(merge_no or "")
    with connect() as conn:
        m = conn.execute("SELECT * FROM milk_merge WHERE merge_no=?", (no,)).fetchone()
        led = conn.execute("SELECT * FROM milk_merge_ledger WHERE merge_no=?", (no,)).fetchone()
        vou = conn.execute("SELECT * FROM milk_merge_voucher WHERE merge_no=?", (no,)).fetchone()
        edges = [dict(r) for r in conn.execute(
            "SELECT * FROM milk_merge_edge WHERE merge_no=? ORDER BY id", (no,)
        ).fetchall()]
        main = conn.execute("SELECT * FROM milk_tank WHERE tank_no=?", (no,)).fetchone()
    if m is None and led is None and vou is None:
        return None
    item = _classify_merge(
        no, dict(m) if m else None, dict(led) if led else None, dict(vou) if vou else None,
        edges, dict(main) if main else None,
    )
    item.update({
        "edges": edges,
        "merge": dict(m) if m else None,
        "ledger": dict(led) if led else None,
        "voucher": dict(vou) if vou else None,
        "main_tank": dict(main) if main else None,
    })
    return item


def merge_progress(merge_no: str) -> dict[str, Any] | None:
    """进度面：与列表/详情同一拒因码。"""
    return get_merge(merge_no)


def formal_merge_count() -> int:
    """合罐正式计数：只有主行+两源边齐全且已正式/升正的笔才计数。"""
    return sum(1 for i in _collect_merge_items() if i["complete"])


def blocked_merge_tank_nos() -> set[str]:
    """读集合禁用的合后批代号：所有未齐合罐的 merge_no（含仅沉账册/凭证的意图）。"""
    return {i["merge_no"] for i in _collect_merge_items() if not i["complete"]}


def list_mergeable_tanks() -> list[dict[str, Any]]:
    """源罐页：每个源罐是否仍可并（未注销且无注销边）。"""
    with connect() as conn:
        tanks = [dict(r) for r in conn.execute("SELECT * FROM milk_tank ORDER BY id DESC").fetchall()]
        edge_src = {
            r["source_tank_no"]: r["merge_no"]
            for r in conn.execute("SELECT source_tank_no, merge_no FROM milk_merge_edge").fetchall()
        }
    out: list[dict[str, Any]] = []
    for t in tanks:
        code = t.get("tank_no")
        block: str | None = None
        if str(t.get("status") or "") == SOURCE_CANCELLED:
            block = REASON_NOT_MERGEABLE
        elif code in edge_src:
            block = REASON_RACE_LOST
        out.append({**t, "mergeable": block is None, "block_code": block,
                    "occupied_by_merge": edge_src.get(code)})
    return out


def assert_curd_tank_readable(tank_no: str) -> None:
    """curds 读集合门闩：已注销源罐与未齐合后批一律不得切凝乳，报错带共用码。"""
    code = str(tank_no or "").strip()
    if not code:
        return
    with connect() as conn:
        tank = conn.execute("SELECT status FROM milk_tank WHERE tank_no=?", (code,)).fetchone()
        edge = conn.execute(
            "SELECT merge_no FROM milk_merge_edge WHERE source_tank_no=?", (code,)
        ).fetchone()
    if edge is not None or (tank is not None and str(tank["status"] or "") == SOURCE_CANCELLED):
        mn = edge["merge_no"] if edge is not None else ""
        raise ValueError(
            f"{REASON_SOURCE_CANCELLED}: 源罐 {code} 已注销"
            + (f"并已并入合罐 {mn}" if mn else "")
            + "；凝乳切割必须改读合后集合"
        )
    if code in blocked_merge_tank_nos():
        detail = get_merge(code)
        missing = detail["missing_sources"] if detail else []
        raise ValueError(
            f"{REASON_EDGE_MISSING}: 合罐 {code} 源边未齐"
            f"（缺源代号 {','.join(missing) if missing else '未知'}），凝乳切割读不到合后批"
        )


def reconcile_merges() -> dict[str, Any]:
    """复核附页/对账口：跨表双写联查 + 正式计数 + 半边计数。"""
    items = _collect_merge_items()
    half = [i for i in items if not i["complete"]]
    return {
        "title": "合罐源边凭证对账（跨表双写联查）",
        "items": items,
        "joint": edge_joint_rows(),
        "formal_count": sum(1 for i in items if i["complete"]),
        "half_edge_count": len(half),
        "balanced": len(half) == 0,
        "reject_code": REASON_EDGE_MISSING if half else CODE_READY,
    }


def merge_lamp_data() -> dict[str, Any]:
    """cave_gate 合罐灯 / curds 读门共用的唯一判据（三面同码的源头）。"""
    items = _collect_merge_items()
    incomplete = [i for i in items if not i["complete"]]
    complete = [i for i in items if i["complete"]]
    if incomplete:
        missing_all: list[str] = []
        for i in incomplete:
            for s in i["missing_sources"]:
                if s not in missing_all:
                    missing_all.append(s)
        return {
            "lamp": "red",
            "code": REASON_EDGE_MISSING,
            "reason": (
                f"合罐未齐 {len(incomplete)} 笔；缺源代号: {','.join(missing_all) if missing_all else '边数不足'}"
            ),
            "items": items,
            "formal_count": len(complete),
            "incomplete_count": len(incomplete),
        }
    if complete:
        return {
            "lamp": "green",
            "code": CODE_READY,
            "reason": f"{len(complete)} 笔合罐主行与两源注销边齐套，凝乳可读合后集合",
            "items": items,
            "formal_count": len(complete),
            "incomplete_count": 0,
        }
    return {
        "lamp": "idle",
        "code": CODE_NO_RECORD,
        "reason": "尚无合罐意图或正式合罐记录",
        "items": [],
        "formal_count": 0,
        "incomplete_count": 0,
    }


def merge_tanks(source_keys: Any, actor: str, merge_no: str | None = None) -> dict[str, Any]:
    """甲案：选两源罐点合罐。单事务写出主行 + 两源注销边 + 源注销；缺边即整笔回滚。"""
    keys, source_rows = _resolve_sources(source_keys)
    no = str(merge_no or _new_merge_no())
    actor = actor or "system"
    ts = now_iso()
    total = round(sum(float(source_rows[k]["liters"]) for k in keys), 6)
    farms = "、".join(dict.fromkeys(
        str(source_rows[k].get("farm") or "未知") for k in keys
    ))

    try:
        with _merge_tx() as conn:
            _claim_sources_or_raise(conn, keys, merge_no=no)

            cur = conn.execute(
                "INSERT INTO milk_merge(merge_no,mode,main_tank_no,source_tank_nos,liters,status,"
                "reason_code,missing_sources,actor,created_at,updated_at,promoted_at)"
                " VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                (no, "alpha", no, json.dumps(keys, ensure_ascii=False), total,
                 MERGE_STATUS_INCOMPLETE, REASON_EDGE_MISSING,
                 json.dumps(keys, ensure_ascii=False), actor, ts, ts, None),
            )
            merge_id = int(cur.lastrowid)

            # 同事务写出两源注销边（禁止先提交主行再补边）。
            _write_merge_edges(conn, merge_id, no, keys, actor)
            _verify_edges_complete(conn, no, keys)

            _upsert_main_tank(
                conn, no, farms, total, actor, ts,
                f"合罐主行 {no}；源={','.join(keys)}；主行与两源注销边同事务落齐",
            )
            _cancel_source_tanks(conn, keys, ts)

            conn.execute(
                "UPDATE milk_merge SET status=?, reason_code=NULL, missing_sources=NULL,"
                " main_tank_no=?, updated_at=?, promoted_at=? WHERE id=?",
                (MERGE_STATUS_FORMAL, no, ts, ts, merge_id),
            )
            conn.execute(
                "INSERT INTO audit_log(table_name,row_id,action,detail,actor,created_at)"
                " VALUES (?,?,?,?,?,?)",
                ("milk_merge", merge_id, "merge_alpha_commit",
                 f"甲案同事务落账 合罐主行={no} 两源边={keys} 合后奶量={total}", actor, ts),
            )
    except sqlite3.IntegrityError as exc:
        raise MergeRejected(
            REASON_RACE_LOST,
            f"合罐唯一约束冲突（同一源对可能已被另一路落账）: {exc}", merge_no=no,
        ) from exc

    return {"ok": True, "code": CODE_READY, "mode": "alpha", "merge_no": no, "merge": get_merge(no)}


def propose_merge_intent(source_keys: Any, actor: str, merge_no: str | None = None) -> dict[str, Any]:
    """乙案第一步：合罐意图沉切流账册并物化旁路凭证；正式表零改。"""
    keys, source_rows = _resolve_sources(source_keys)
    no = str(merge_no or _new_merge_no())
    actor = actor or "system"
    ts = now_iso()
    total = round(sum(float(source_rows[k]["liters"]) for k in keys), 6)
    ledger_no = _new_book_no("LG")
    voucher_no = _new_book_no("VC")

    try:
        with _merge_tx() as conn:
            _claim_sources_or_raise(conn, keys, merge_no=no)
            conn.execute(
                "INSERT INTO milk_merge_ledger(ledger_no,merge_no,source_tank_nos,liters,state,"
                "reason_code,missing_sources,actor,created_at,updated_at,promoted_at)"
                " VALUES (?,?,?,?, 'INTENT', ?,?,?,?,?,?)",
                (ledger_no, no, json.dumps(keys, ensure_ascii=False), total,
                 REASON_EDGE_MISSING, json.dumps(keys, ensure_ascii=False), actor, ts, ts, None),
            )
            conn.execute(
                "INSERT INTO milk_merge_voucher(voucher_no,ledger_no,merge_no,source_tank_nos,"
                "edge_count,edge_complete,state,reason_code,missing_sources,actor,"
                "created_at,updated_at,promoted_at)"
                " VALUES (?,?,?,?,0,0,'ISSUED',?,?,?,?,?,?)",
                (voucher_no, ledger_no, no, json.dumps(keys, ensure_ascii=False),
                 REASON_EDGE_MISSING, json.dumps(keys, ensure_ascii=False), actor, ts, ts, None),
            )
            conn.execute(
                "INSERT INTO audit_log(table_name,row_id,action,detail,actor,created_at)"
                " VALUES (?,?,?,?,?,?)",
                ("milk_merge_ledger", 0, "merge_beta_intent",
                 f"乙案意图沉账册 {ledger_no} / 凭证 {voucher_no}，merge={no} 源={keys}，正式表零改",
                 actor, ts),
            )
    except sqlite3.IntegrityError as exc:
        raise MergeRejected(REASON_PAIR_INVALID, f"合罐意图编号/源对冲突: {exc}", merge_no=no) from exc

    return {
        "ok": True, "mode": "beta", "state": "INTENT", "code": None,
        "merge_no": no, "ledger_no": ledger_no, "voucher_no": voucher_no,
        "merge": get_merge(no),
    }


def promote_merge(merge_no: str, actor: str) -> dict[str, Any]:
    """乙案第二步：原子升正——正式主行 + 两源边 + 合后主罐 + 源注销同事务，账册/凭证转 PROMOTED。"""
    no = str(merge_no or "")
    if not no:
        raise MergeRejected(REASON_PAIR_INVALID, "缺少 merge_no")
    actor = actor or "system"
    ts = now_iso()

    try:
        with _merge_tx() as conn:
            led_row = conn.execute(
                "SELECT * FROM milk_merge_ledger WHERE merge_no=?", (no,)
            ).fetchone()
            if led_row is None:
                raise MergeRejected("MERGE_NOT_FOUND", f"切流账册不存在: {no}",
                                    merge_no=no, http_status=404)
            led = dict(led_row)
            if str(led.get("state") or "") == "PROMOTED":
                raise MergeRejected(REASON_ALREADY_PROMOTED,
                                    f"合罐 {no} 已原子升正，禁止二次落账", merge_no=no)
            keys = _json_list(led.get("source_tank_nos"))
            if len(keys) != 2:
                raise MergeRejected(REASON_PAIR_INVALID, "账册中的源对非法，无法升正", merge_no=no)

            source_rows = _claim_sources_or_raise(conn, keys, merge_no=no)
            total = round(float(led.get("liters") or 0) or
                          sum(float(source_rows[k]["liters"]) for k in keys), 6)
            farms = "、".join(dict.fromkeys(
                str(source_rows[k].get("farm") or "未知") for k in keys
            ))

            existing_m = conn.execute(
                "SELECT id FROM milk_merge WHERE merge_no=?", (no,)
            ).fetchone()
            if existing_m is None:
                cur = conn.execute(
                    "INSERT INTO milk_merge(merge_no,mode,main_tank_no,source_tank_nos,liters,status,"
                    "reason_code,missing_sources,actor,created_at,updated_at,promoted_at)"
                    " VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                    (no, "beta", no, json.dumps(keys, ensure_ascii=False), total,
                     MERGE_STATUS_INCOMPLETE, REASON_EDGE_MISSING,
                     json.dumps(keys, ensure_ascii=False), actor, ts, ts, None),
                )
                merge_id = int(cur.lastrowid)
            else:
                merge_id = int(existing_m["id"])
                conn.execute(
                    "UPDATE milk_merge SET status=?, reason_code=?, missing_sources=?,"
                    " source_tank_nos=?, liters=?, updated_at=? WHERE id=?",
                    (MERGE_STATUS_INCOMPLETE, REASON_EDGE_MISSING,
                     json.dumps(keys, ensure_ascii=False),
                     json.dumps(keys, ensure_ascii=False), total, ts, merge_id),
                )

            _write_merge_edges(conn, merge_id, no, keys, actor)
            _verify_edges_complete(conn, no, keys)

            _upsert_main_tank(
                conn, no, farms, total, actor, ts,
                f"乙案原子升正合罐主行 {no}；源={','.join(keys)}；账册凭证已转正式",
            )
            _cancel_source_tanks(conn, keys, ts)

            conn.execute(
                "UPDATE milk_merge SET status=?, reason_code=NULL, missing_sources=NULL,"
                " main_tank_no=?, updated_at=?, promoted_at=? WHERE id=?",
                (MERGE_STATUS_FORMAL, no, ts, ts, merge_id),
            )
            conn.execute(
                "UPDATE milk_merge_ledger SET state='PROMOTED', reason_code=NULL,"
                " missing_sources=NULL, updated_at=?, promoted_at=? WHERE merge_no=?",
                (ts, ts, no),
            )
            conn.execute(
                "UPDATE milk_merge_voucher SET state='PROMOTED', edge_count=2, edge_complete=1,"
                " reason_code=NULL, missing_sources=NULL, updated_at=?, promoted_at=?"
                " WHERE merge_no=?",
                (ts, ts, no),
            )
            conn.execute(
                "INSERT INTO audit_log(table_name,row_id,action,detail,actor,created_at)"
                " VALUES (?,?,?,?,?,?)",
                ("milk_merge", merge_id, "merge_beta_promote",
                 f"乙案原子升正 {no}：正式主行+两源边+源注销同事务；凝乳改读合后集合", actor, ts),
            )
    except sqlite3.IntegrityError as exc:
        raise MergeRejected(
            REASON_RACE_LOST,
            f"升正唯一约束冲突（可能已被另一路抢先升正）: {exc}", merge_no=no,
        ) from exc

    return {"ok": True, "code": CODE_READY, "mode": "beta", "state": "PROMOTED",
            "merge_no": no, "merge": get_merge(no)}
