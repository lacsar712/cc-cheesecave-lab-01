#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""源边凭证对账 · 跨表双写联查（合罐复核附页）。

把 milk_merge（合罐主行）、milk_merge_edge（两源注销边）、
milk_merge_ledger（切流账册）、milk_merge_voucher（旁路凭证）、
milk_tank（合后主行/源罐状态）五张表按 merge_no 联查，逐笔给出：
  期望源代号 / 实落注销边 / 缺源代号 / 徽记（正式|未齐）/ 同面拒因码。

用法：
  python3 scripts/merge_edge_reconcile.py --data /tmp/cc-e2e/data
  python3 scripts/merge_edge_reconcile.py --check   # 有半边/未齐则退出码 1（可接值班巡检）
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1] / "backend"
if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))


def main() -> int:
    ap = argparse.ArgumentParser(description="合罐源边凭证跨表双写联查")
    ap.add_argument("--data", default=os.environ.get("CHEESECAVE_DATA", "/data"),
                    help="SQLite 数据目录（默认读 CHEESECAVE_DATA 或 /data）")
    ap.add_argument("--check", action="store_true", help="存在未齐/半边合罐时以退出码 1 失败")
    ap.add_argument("--json", action="store_true", help="只输出 JSON 对账结果")
    args = ap.parse_args()

    os.environ["CHEESECAVE_DATA"] = str(args.data)
    import db
    db.ensure_db()
    from services import milks_svc

    report = milks_svc.reconcile_merges()

    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2, default=str))
    else:
        print("=" * 78)
        print("合罐源边凭证对账 · 复核附页（跨表双写联查）")
        print(f"数据目录: {args.data}")
        print("-" * 78)
        if not report["items"]:
            print("暂无合罐记录。")
        for it in report["items"]:
            flag = "✅正式齐套" if it["complete"] else "❌合罐未齐"
            print(f"[{flag}] {it['merge_no']}  mode={it['mode']}  status={it['status']}  "
                  f"code={it['code']}  边数={it['edge_count']}")
            print(f"    期望源: {it['source_tank_nos']}")
            print(f"    实落边: {it['edge_sources']}")
            if it["missing_sources"]:
                print(f"    缺源代号: {it['missing_sources']}  ← 列表/详情/进度/灯同码 "
                      f"{it['reason_code']}")
            print(f"    合后主罐: {it['has_main_tank']} / 状态={it['main_tank_status']}")
        print("-" * 78)
        print(f"正式计数={report['formal_count']}  未齐/半边笔数={report['half_edge_count']}  "
              f"平衡={report['balanced']}  拒因码={report['reject_code']}")
        print("跨表联查明细（主账 ⋈ 注销边 ⋈ 账册 ⋈ 凭证 ⋈ 奶罐）：")
        for row in report["joint"]:
            print("  " + json.dumps(row, ensure_ascii=False, sort_keys=True, default=str))
        print("=" * 78)

    if args.check and not report["balanced"]:
        print("CHECK FAIL：存在源边缺失的合罐/凭证，正式计数不得上涨。", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
