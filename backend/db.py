# -*- coding: utf-8 -*-
from __future__ import annotations
import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

DATA = Path(os.environ.get("CHEESECAVE_DATA") or "/data")
DB_PATH = DATA / "cheesecave.sqlite3"


def resolve_data_dir() -> Path:
    """每次连接按当前环境变量解析数据目录（测试 monkeypatch.setenv 后即时生效）。"""
    return Path(os.environ.get("CHEESECAVE_DATA") or str(DATA))

SCHEMA = """
CREATE TABLE IF NOT EXISTS milk_tank(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  tank_no TEXT NOT NULL,
  farm TEXT NOT NULL,
  liters REAL NOT NULL,
  status TEXT NOT NULL,
  note TEXT,
  actor TEXT,
  created_at TEXT,
  updated_at TEXT
);
CREATE TABLE IF NOT EXISTS curd_cut(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  curd_no TEXT NOT NULL,
  tank_no TEXT NOT NULL,
  cut_min REAL NOT NULL,
  status TEXT NOT NULL,
  note TEXT,
  actor TEXT,
  created_at TEXT,
  updated_at TEXT
);
CREATE TABLE IF NOT EXISTS press_form(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  press_no TEXT NOT NULL,
  curd_no TEXT NOT NULL,
  press_bar REAL NOT NULL,
  status TEXT NOT NULL,
  note TEXT,
  actor TEXT,
  created_at TEXT,
  updated_at TEXT
);
CREATE TABLE IF NOT EXISTS brine_bath(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  brine_no TEXT NOT NULL,
  press_no TEXT NOT NULL,
  salt_pct REAL NOT NULL,
  status TEXT NOT NULL,
  note TEXT,
  actor TEXT,
  created_at TEXT,
  updated_at TEXT
);
CREATE TABLE IF NOT EXISTS cave_rack(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  rack_no TEXT NOT NULL,
  brine_no TEXT NOT NULL,
  shelf TEXT NOT NULL,
  status TEXT NOT NULL,
  note TEXT,
  actor TEXT,
  created_at TEXT,
  updated_at TEXT
);
CREATE TABLE IF NOT EXISTS flip_patrol(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  flip_no TEXT NOT NULL,
  rack_no TEXT NOT NULL,
  flip_n REAL NOT NULL,
  status TEXT NOT NULL,
  note TEXT,
  actor TEXT,
  created_at TEXT,
  updated_at TEXT
);
CREATE TABLE IF NOT EXISTS ripen_judge(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  ripen_no TEXT NOT NULL,
  rack_no TEXT NOT NULL,
  days REAL NOT NULL,
  status TEXT NOT NULL,
  note TEXT,
  actor TEXT,
  created_at TEXT,
  updated_at TEXT
);
CREATE TABLE IF NOT EXISTS crate_seal(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  crate_no TEXT NOT NULL,
  ripen_no TEXT NOT NULL,
  box_code TEXT NOT NULL,
  status TEXT NOT NULL,
  note TEXT,
  actor TEXT,
  created_at TEXT,
  updated_at TEXT
);
CREATE TABLE IF NOT EXISTS users(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  username TEXT UNIQUE NOT NULL,
  password TEXT NOT NULL,
  role TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS audit_log(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  table_name TEXT, row_id INTEGER, action TEXT, detail TEXT, actor TEXT, created_at TEXT
);
CREATE TABLE IF NOT EXISTS milk_merge(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  merge_no TEXT NOT NULL UNIQUE,
  mode TEXT NOT NULL DEFAULT 'alpha',
  main_tank_no TEXT,
  source_tank_nos TEXT NOT NULL,
  liters REAL NOT NULL DEFAULT 0,
  status TEXT NOT NULL,
  reason_code TEXT,
  missing_sources TEXT,
  actor TEXT,
  created_at TEXT,
  updated_at TEXT,
  promoted_at TEXT
);
CREATE TABLE IF NOT EXISTS milk_merge_edge(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  merge_id INTEGER NOT NULL,
  merge_no TEXT NOT NULL,
  source_tank_no TEXT NOT NULL,
  edge_kind TEXT NOT NULL DEFAULT 'source_cancel',
  status TEXT NOT NULL DEFAULT '已注销',
  actor TEXT,
  created_at TEXT,
  UNIQUE(merge_no, source_tank_no)
);
CREATE UNIQUE INDEX IF NOT EXISTS ux_milk_merge_edge_source ON milk_merge_edge(source_tank_no);
CREATE INDEX IF NOT EXISTS idx_milk_merge_edge_merge ON milk_merge_edge(merge_no);
CREATE TABLE IF NOT EXISTS milk_merge_ledger(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  ledger_no TEXT NOT NULL UNIQUE,
  merge_no TEXT NOT NULL UNIQUE,
  source_tank_nos TEXT NOT NULL,
  liters REAL NOT NULL DEFAULT 0,
  state TEXT NOT NULL,
  reason_code TEXT,
  missing_sources TEXT,
  actor TEXT,
  created_at TEXT,
  updated_at TEXT,
  promoted_at TEXT
);
CREATE TABLE IF NOT EXISTS milk_merge_voucher(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  voucher_no TEXT NOT NULL UNIQUE,
  ledger_no TEXT NOT NULL,
  merge_no TEXT NOT NULL,
  source_tank_nos TEXT NOT NULL,
  edge_count INTEGER NOT NULL DEFAULT 0,
  edge_complete INTEGER NOT NULL DEFAULT 0,
  state TEXT NOT NULL,
  reason_code TEXT,
  missing_sources TEXT,
  actor TEXT,
  created_at TEXT,
  updated_at TEXT,
  promoted_at TEXT
);
"""


def now_iso() -> str:
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


def connect() -> sqlite3.Connection:
    data_dir = resolve_data_dir()
    data_dir.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(data_dir / "cheesecave.sqlite3", timeout=15.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA busy_timeout=10000")
    return conn


def ensure_db() -> None:
    with connect() as conn:
        conn.executescript(SCHEMA)
        conn.commit()


def audit(table: str, row_id: int, action: str, detail: str, actor: str) -> None:
    with connect() as conn:
        conn.execute(
            "INSERT INTO audit_log(table_name, row_id, action, detail, actor, created_at) VALUES (?,?,?,?,?,?)",
            (table, row_id, action, detail, actor, now_iso()),
        )
        conn.commit()
