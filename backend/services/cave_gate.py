# -*- coding: utf-8 -*-
"""联读门闩 · 奶酪成熟窖。"""
from __future__ import annotations
from typing import Any
from db import connect


def merge_lamp(ref: str = "") -> dict[str, Any]:
    """合罐门闩灯：只认真实跨表源边对账，不信凭证自报标志。

    red=存在缺源边的合罐/凭证（同码 MERGE_SOURCE_EDGE_MISSING）；
    green=主行与两源边齐套可转凝乳；idle=尚无合罐记录。
    """
    from services import milks_svc
    lamp = milks_svc.merge_lamp_data()
    if ref:
        lamp["ref"] = ref
    return lamp


def snapshot(ref: str = "") -> dict[str, Any]:
    with connect() as conn:
        packs = {
        "milks": conn.execute("SELECT * FROM milk_tank ORDER BY id DESC LIMIT 8").fetchall(),
        "curds": conn.execute("SELECT * FROM curd_cut ORDER BY id DESC LIMIT 8").fetchall(),
        "presses": conn.execute("SELECT * FROM press_form ORDER BY id DESC LIMIT 8").fetchall(),
        "brines": conn.execute("SELECT * FROM brine_bath ORDER BY id DESC LIMIT 8").fetchall(),
        "racks": conn.execute("SELECT * FROM cave_rack ORDER BY id DESC LIMIT 8").fetchall(),
        "flips": conn.execute("SELECT * FROM flip_patrol ORDER BY id DESC LIMIT 8").fetchall(),
        "ripenings": conn.execute("SELECT * FROM ripen_judge ORDER BY id DESC LIMIT 8").fetchall(),
        "crates": conn.execute("SELECT * FROM crate_seal ORDER BY id DESC LIMIT 8").fetchall(),
        }
    out = {k: [dict(r) for r in rows] for k, rows in packs.items()}
    checks = []
    for k, rows in out.items():
        ok = bool(rows)
        checks.append({
            "title": k,
            "ok": ok,
            "detail": ("已有记录" if ok else "尚无记录") + (f" · 引用={ref}" if ref else ""),
        })
    from services import milks_svc
    lamp = milks_svc.merge_lamp_data()
    checks.append({
        "title": "合罐门闩",
        "ok": lamp["lamp"] != "red",
        "code": lamp["code"],
        "detail": f"灯={lamp['lamp']} · 码={lamp['code']} · {lamp['reason']}"
                  + (f" · 引用={ref}" if ref else ""),
    })
    from services.rules import rules_bundle
    return {
        "ref": ref,
        "pages": out,
        "rules": rules_bundle(),
        "merge_lamp": lamp,
        "readiness": {
            "summary_zh": "联读齐套概览（合罐源边门闩已钉死；其余工序基线占位）",
            "checks": checks,
        },
    }


def triage() -> dict[str, Any]:
    items = []
    snap = snapshot()
    for c in snap["readiness"]["checks"]:
        if not c["ok"] and c.get("title") != "合罐门闩":
            items.append({"kind": "缺册", "ref": c["title"], "text": c["detail"]})
    lamp = snap.get("merge_lamp") or {}
    if lamp.get("lamp") == "red":
        for it in lamp.get("items", []):
            if not it.get("complete"):
                missing = ",".join(it.get("missing_sources") or []) or "边数不足"
                items.append({
                    "kind": "合罐未齐",
                    "ref": it["merge_no"],
                    "code": it["reason_code"],
                    "text": f"{it['reason_code']} 缺源代号={missing}；列表/详情/进度同码，凝乳不得读合后批",
                })
    from services.rules import all_rule_entries
    for e in all_rule_entries():
        if e.get("status") in {"草稿", "试焙", "试煮", "试凝", "试拆", "试配", "失败"}:
            items.append({"kind": "规则提示", "ref": e["slug"], "text": e["hint"]})
    return {"count": len(items), "items": items}


def board() -> dict[str, Any]:
    t = triage()
    from services.rules import rules_bundle
    return {"title": '奶酪成熟窖', "triage": t, "chain": '鲜奶收罐 → 凝乳切割 → 压榨成型 → 盐渍 → 上架入窖 → 翻转巡检 → 成熟终点 → 出窖封箱', "rules": rules_bundle()}
