"""Shared application state passed between UI screens.

الحالة المشتركة للتطبيق: قاعدة البيانات، المتجر الحالي، والمستخدم الحالي.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from typing import Optional

from database.db_manager import DBManager


@dataclass
class AppState:
    db: DBManager
    store_id: Optional[int] = None
    store: Optional[sqlite3.Row] = None
    user_id: Optional[int] = None
    username: Optional[str] = None
    role: Optional[str] = None

    @property
    def conn(self) -> sqlite3.Connection:
        return self.db.conn

    @property
    def currency(self) -> str:
        return self.store["currency"] if self.store else "$"

    @property
    def tax_rate(self) -> float:
        return float(self.store["tax_rate"]) if self.store else 0.0

    @property
    def is_admin(self) -> bool:
        return self.role == "admin"

    def clear_session(self) -> None:
        self.user_id = None
        self.username = None
        self.role = None
