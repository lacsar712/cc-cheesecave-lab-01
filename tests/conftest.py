# -*- coding: utf-8 -*-
"""奶酪成熟窖 · 合罐红灯测试公共夹具。

把 backend/ 挂上 sys.path（与 Docker 的 PYTHONPATH=/app/backend 对齐），
并为每个合罐测试提供独立临时 SQLite（monkeypatch db.DB_PATH，避免污染 /data）。
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))


@pytest.fixture
def merge_db(tmp_path, monkeypatch):
    """每个测试一套独立库：建表 + 确保登录用户。"""
    data_dir = tmp_path / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("CHEESECAVE_DATA", str(data_dir))
    monkeypatch.setenv("LAB_FRONTEND", str(ROOT / "frontend"))

    import db
    monkeypatch.setattr(db, "DATA", data_dir)
    monkeypatch.setattr(db, "DB_PATH", data_dir / "cheesecave.sqlite3")

    db.ensure_db()
    from auth import ensure_users
    ensure_users()
    return data_dir
