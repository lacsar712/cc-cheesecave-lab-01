#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""阿尔普合罐班 · 并发双请求 / 双会话抢同一源对复现脚本。

用法：
  # 进程内全链路（http_core 路由 + 会话 + 服务事务 + 线程争用），无需起服务：
  python3 scripts/alp_merge_race.py --inproc

  # 打真实运行中的服务（两个收奶工会话走 HTTP 并发）：
  CHEESECAVE_DATA=/tmp/cc-e2e/data python3 -m backend.main &   # 或 docker compose up
  python3 scripts/alp_merge_race.py --http http://127.0.0.1:14100 --data /tmp/cc-e2e/data

验收（四条过关之争用条）：两名收奶工抢同一对源罐，恰好一路 200，另一路 409
且带 MERGE_RACE_LOST / MERGE_SOURCE_NOT_MERGEABLE / MERGE_SOURCE_EDGE_MISSING 码；
库里只有一条正式合罐、两条注销边、源罐各注销一次，对账无半边。
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import threading
import urllib.error
import urllib.request
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1] / "backend"
if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))

PAIR_A = "TANK-ALP-RACE-A"
PAIR_B = "TANK-ALP-RACE-B"
WORKERS = [("alp_worker_1", "cheesecave"), ("alp_worker_2", "cheesecave")]
LOSER_CODES = {"MERGE_RACE_LOST", "MERGE_SOURCE_NOT_MERGEABLE", "MERGE_SOURCE_EDGE_MISSING"}


def prepare_data(data_dir: Path) -> None:
    """建库、建两个收奶工账号、造同一对源罐（已存在则复用）。"""
    os.environ["CHEESECAVE_DATA"] = str(data_dir)
    import db
    db.resolve_data_dir()  # 确保环境变量路径生效
    db.ensure_db()
    with db.connect() as conn:
        for username, password in WORKERS:
            conn.execute(
                "INSERT OR IGNORE INTO users(username,password,role) VALUES (?,?,?)",
                (username, password, "dispatcher"),
            )
        conn.commit()
        existing = {
            r["tank_no"] for r in conn.execute(
                "SELECT tank_no FROM milk_tank WHERE tank_no IN (?,?)", (PAIR_A, PAIR_B)
            ).fetchall()
        }
    from services import milks_svc
    if PAIR_A not in existing:
        milks_svc.create_item(
            {"tank_no": PAIR_A, "farm": "FARM-ALP", "liters": 12.5,
             "status": "待并", "note": "阿尔普并发抢合源A"}, "alp_worker_1",
        )
    if PAIR_B not in existing:
        milks_svc.create_item(
            {"tank_no": PAIR_B, "farm": "FARM-ALP", "liters": 7.5,
             "status": "待并", "note": "阿尔普并发抢合源B"}, "alp_worker_2",
        )


def run_inproc() -> tuple[int, list[tuple[int, dict]]]:
    import auth
    import http_core

    tokens = [auth.login(u, p) for u, p in WORKERS]
    assert all(tokens), "双会话登录失败"
    barrier = threading.Barrier(2)
    results: list[tuple[int, dict]] = []

    def job(token: str):
        barrier.wait(timeout=20)
        st, body, _ct, *_ = http_core.handle(
            "POST", "/api/milks/merge",
            {"source_tank_nos": [PAIR_A, PAIR_B]},
            {},
            {"X-Cheesecave-Token": token},
        )
        results.append((st, json.loads(body.decode("utf-8"))))

    threads = [threading.Thread(target=job, args=(t,), name=f"alp-{u}")
               for (u, _p), t in zip(WORKERS, tokens)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=60)
    return _report(results, mode="inproc")


def _http_json(method: str, url: str, token: str | None = None, payload: dict | None = None):
    data = json.dumps(payload or {}).encode("utf-8")
    req = urllib.request.Request(url, data=data, method=method)
    req.add_header("Content-Type", "application/json")
    if token:
        req.add_header("X-Cheesecave-Token", token)
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.loads(e.read().decode("utf-8"))
        except Exception:
            return e.code, {"error": str(e)}


def run_http(base_url: str) -> tuple[int, list[tuple[int, dict]]]:
    tokens = []
    for username, password in WORKERS:
        st, body = _http_json("POST", f"{base_url}/api/login", payload={
            "username": username, "password": password})
        if st != 200 or not body.get("token"):
            raise SystemExit(f"登录 {username} 失败: HTTP {st} {body}")
        tokens.append(body["token"])
    barrier = threading.Barrier(2)
    results: list[tuple[int, dict]] = []

    def job(token: str):
        barrier.wait(timeout=20)
        st, body = _http_json(
            "POST", f"{base_url}/api/milks/merge", token=token,
            payload={"source_tank_nos": [PAIR_A, PAIR_B]},
        )
        results.append((st, body))

    threads = [threading.Thread(target=job, args=(t,), name=f"alp-http-{u}")
               for (u, _p), t in zip(WORKERS, tokens)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=60)
    return _report(results, mode=f"http:{base_url}")


def _collect_invariants() -> dict:
    import db
    from services import milks_svc
    with db.connect() as conn:
        n_merge = conn.execute("SELECT COUNT(*) AS c FROM milk_merge").fetchone()["c"]
        n_edge = conn.execute("SELECT COUNT(*) AS c FROM milk_merge_edge").fetchone()["c"]
        dup = conn.execute(
            "SELECT source_tank_no, COUNT(*) AS c FROM milk_merge_edge"
            " GROUP BY source_tank_no HAVING c>1"
        ).fetchall()
        srcs = {
            r["tank_no"]: r["status"]
            for r in conn.execute(
                "SELECT tank_no,status FROM milk_tank WHERE tank_no IN (?,?)", (PAIR_A, PAIR_B)
            ).fetchall()
        }
    recon = milks_svc.reconcile_merges()
    return {
        "merge_rows": n_merge,
        "edge_rows": n_edge,
        "duplicate_source_edges": [dict(r) for r in dup],
        "source_status": srcs,
        "formal_count": recon["formal_count"],
        "half_edge_count": recon["half_edge_count"],
        "balanced": recon["balanced"],
        "joint": recon["joint"],
    }


def _report(results: list[tuple[int, dict]], mode: str) -> int:
    print("=" * 72)
    print(f"阿尔普合罐并发抢合复现 · 模式={mode} · 源对={PAIR_A}+{PAIR_B} · 双会话={[u for u,_ in WORKERS]}")
    print("-" * 72)
    for idx, (st, body) in enumerate(results, 1):
        code = body.get("code") or body.get("reason_code") or "-"
        missing = body.get("missing_sources") or []
        print(f"会话{idx}: HTTP {st}  code={code}  missing={missing}  error={body.get('error','')}")
    wins = [r for r in results if r[0] == 200]
    loses = [r for r in results if r[0] == 409 and (r[1].get("code") in LOSER_CODES)]
    print("-" * 72)
    inv = _collect_invariants()
    print(f"合罐主行={inv['merge_rows']}  注销边={inv['edge_rows']}  "
          f"正式计数={inv['formal_count']}  半边={inv['half_edge_count']}  对账平衡={inv['balanced']}")
    print(f"源罐状态={inv['source_status']}  重复源边={inv['duplicate_source_edges']}")
    print("跨表双写联查：")
    for row in inv["joint"]:
        if row.get("merge_no") and (row.get("edge_source") or row.get("merge_status") or row.get("ledger_state")):
            print("  " + json.dumps(row, ensure_ascii=False, sort_keys=True))

    ok = (
        len(results) == 2 and len(wins) == 1 and len(loses) == 1
        and inv["merge_rows"] == 1 and inv["edge_rows"] == 2
        and not inv["duplicate_source_edges"] and inv["balanced"]
        and all(v == "已注销" for v in inv["source_status"].values())
    )
    print("=" * 72)
    if ok:
        print("PASS：双会话抢同一源对只许一路；主行+两源边齐套，无半边、无双合罐。")
        return 0
    print("FAIL：争用 invariants 未过关（见上）。")
    return 1


def main() -> int:
    ap = argparse.ArgumentParser(description="阿尔普合罐并发双请求脚本")
    ap.add_argument("--inproc", action="store_true", help="进程内 http_core 全链路并发（默认）")
    ap.add_argument("--http", metavar="BASE_URL", help="对运行中的服务发真实 HTTP 双会话并发")
    ap.add_argument("--data", default=os.environ.get("CHEESECAVE_DATA", "/tmp/cc-alp-race-data"),
                    help="SQLite 数据目录（与服务共用时指向同一目录）")
    args = ap.parse_args()

    data_dir = Path(args.data)
    data_dir.mkdir(parents=True, exist_ok=True)
    prepare_data(data_dir)

    if args.http:
        return run_http(args.http.rstrip("/"))
    return run_inproc()


if __name__ == "__main__":
    sys.exit(main())
