"""Pytest fixtures: an in-memory-style temp database for the logic layer."""

from __future__ import annotations

import os
import sys

import pytest

# Ensure the project root is importable when running `pytest` from anywhere.
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from database import models  # noqa: E402
from database.db_manager import DBManager  # noqa: E402


@pytest.fixture()
def db(tmp_path):
    manager = DBManager(db_path=str(tmp_path / "test.db"))
    yield manager
    manager.close()


@pytest.fixture()
def store(db):
    store_id = models.create_store(db.conn, "Test Store", currency="$", tax_rate=10.0)
    return store_id
