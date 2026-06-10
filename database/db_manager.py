"""Database connection, schema creation, migrations and seeding.

إدارة قاعدة البيانات: الاتصال، إنشاء الجداول، الترقية، والبيانات الأولية.

A single SQLite database is used for all stores. Every store-scoped table
carries a ``store_id`` column so that each store's data is isolated through
partitioning while still living in one file (easy to back up / restore).
"""

from __future__ import annotations

import os
import sqlite3
from contextlib import contextmanager
from typing import Iterator

# Current schema version. Bump this when adding a migration below.
SCHEMA_VERSION = 1


def default_data_dir() -> str:
    """Return a per-user writable directory for application data.

    يحدد المجلد الذي تُحفظ فيه قاعدة البيانات حسب نظام التشغيل.
    """
    override = os.environ.get("POS_APP_DATA_DIR")
    if override:
        return override
    home = os.path.expanduser("~")
    if os.name == "nt":  # Windows
        base = os.environ.get("APPDATA", home)
    else:  # Linux / macOS
        base = os.path.join(home, ".local", "share")
    return os.path.join(base, "pos_app")


def default_db_path() -> str:
    """Full path to the SQLite database file."""
    return os.path.join(default_data_dir(), "pos.db")


class DBManager:
    """Owns the SQLite connection and schema lifecycle."""

    def __init__(self, db_path: str | None = None) -> None:
        self.db_path = db_path or default_db_path()
        os.makedirs(os.path.dirname(os.path.abspath(self.db_path)), exist_ok=True)
        self._conn = sqlite3.connect(self.db_path)
        self._conn.row_factory = sqlite3.Row
        # Enforce foreign keys and use WAL for better concurrency/durability.
        self._conn.execute("PRAGMA foreign_keys = ON;")
        self._conn.execute("PRAGMA journal_mode = WAL;")
        self.init_db()

    @property
    def conn(self) -> sqlite3.Connection:
        return self._conn

    @contextmanager
    def transaction(self) -> Iterator[sqlite3.Connection]:
        """Context manager wrapping a unit of work in a transaction.

        يضمن تنفيذ العمليات (مثل البيع والشراء) ككتلة واحدة (atomicity).
        """
        try:
            yield self._conn
            self._conn.commit()
        except Exception:
            self._conn.rollback()
            raise

    def close(self) -> None:
        try:
            self._conn.close()
        except sqlite3.Error:
            pass

    # ------------------------------------------------------------------
    # Schema
    # ------------------------------------------------------------------
    def init_db(self) -> None:
        """Create tables if they do not exist and run migrations."""
        self._conn.executescript(SCHEMA_SQL)
        self._run_migrations()
        self._conn.commit()

    def _run_migrations(self) -> None:
        """Apply incremental migrations based on ``PRAGMA user_version``."""
        cur = self._conn.execute("PRAGMA user_version;")
        version = cur.fetchone()[0]
        # Future migrations go here, e.g.:
        # if version < 2: self._conn.executescript(MIGRATION_2); version = 2
        if version < SCHEMA_VERSION:
            self._conn.execute(f"PRAGMA user_version = {SCHEMA_VERSION};")


SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS stores (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    name        TEXT    NOT NULL,
    address     TEXT    DEFAULT '',
    phone       TEXT    DEFAULT '',
    currency    TEXT    NOT NULL DEFAULT '$',
    tax_rate    REAL    NOT NULL DEFAULT 0,        -- percentage, e.g. 19.0
    created_at  TEXT    NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS categories (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    store_id    INTEGER NOT NULL,
    name        TEXT    NOT NULL,
    FOREIGN KEY (store_id) REFERENCES stores(id) ON DELETE CASCADE,
    UNIQUE (store_id, name)
);

CREATE TABLE IF NOT EXISTS products (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    store_id            INTEGER NOT NULL,
    category_id         INTEGER,
    name                TEXT    NOT NULL,
    description         TEXT    DEFAULT '',
    barcode             TEXT,
    unit                TEXT    DEFAULT 'pcs',
    cost_price          INTEGER NOT NULL DEFAULT 0,   -- stored in minor units (cents)
    sell_price          INTEGER NOT NULL DEFAULT 0,   -- stored in minor units (cents)
    stock_quantity      REAL    NOT NULL DEFAULT 0,
    low_stock_threshold REAL    NOT NULL DEFAULT 0,
    created_at          TEXT    NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (store_id) REFERENCES stores(id) ON DELETE CASCADE,
    FOREIGN KEY (category_id) REFERENCES categories(id) ON DELETE SET NULL,
    UNIQUE (store_id, barcode)
);

CREATE TABLE IF NOT EXISTS suppliers (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    store_id    INTEGER NOT NULL,
    name        TEXT    NOT NULL,
    phone       TEXT    DEFAULT '',
    email       TEXT    DEFAULT '',
    address     TEXT    DEFAULT '',
    FOREIGN KEY (store_id) REFERENCES stores(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS purchases (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    store_id      INTEGER NOT NULL,
    supplier_id   INTEGER,
    date          TEXT    NOT NULL DEFAULT (datetime('now')),
    total_amount  INTEGER NOT NULL DEFAULT 0,   -- minor units
    notes         TEXT    DEFAULT '',
    FOREIGN KEY (store_id) REFERENCES stores(id) ON DELETE CASCADE,
    FOREIGN KEY (supplier_id) REFERENCES suppliers(id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS purchase_items (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    purchase_id  INTEGER NOT NULL,
    product_id   INTEGER NOT NULL,
    quantity     REAL    NOT NULL,
    unit_cost    INTEGER NOT NULL,             -- minor units
    FOREIGN KEY (purchase_id) REFERENCES purchases(id) ON DELETE CASCADE,
    FOREIGN KEY (product_id) REFERENCES products(id) ON DELETE RESTRICT
);

CREATE TABLE IF NOT EXISTS sales (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    store_id       INTEGER NOT NULL,
    user_id        INTEGER,
    date           TEXT    NOT NULL DEFAULT (datetime('now')),
    subtotal       INTEGER NOT NULL DEFAULT 0,  -- minor units
    discount       INTEGER NOT NULL DEFAULT 0,  -- minor units
    tax_amount     INTEGER NOT NULL DEFAULT 0,  -- minor units
    total_amount   INTEGER NOT NULL DEFAULT 0,  -- minor units
    payment_method TEXT    NOT NULL DEFAULT 'cash',
    notes          TEXT    DEFAULT '',
    FOREIGN KEY (store_id) REFERENCES stores(id) ON DELETE CASCADE,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS sale_items (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    sale_id     INTEGER NOT NULL,
    product_id  INTEGER NOT NULL,
    quantity    REAL    NOT NULL,
    unit_price  INTEGER NOT NULL,              -- minor units
    FOREIGN KEY (sale_id) REFERENCES sales(id) ON DELETE CASCADE,
    FOREIGN KEY (product_id) REFERENCES products(id) ON DELETE RESTRICT
);

CREATE TABLE IF NOT EXISTS users (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    store_id      INTEGER NOT NULL,
    username      TEXT    NOT NULL,
    password_hash TEXT    NOT NULL,
    role          TEXT    NOT NULL DEFAULT 'cashier',  -- admin / cashier
    FOREIGN KEY (store_id) REFERENCES stores(id) ON DELETE CASCADE,
    UNIQUE (store_id, username)
);

CREATE INDEX IF NOT EXISTS idx_products_store    ON products(store_id);
CREATE INDEX IF NOT EXISTS idx_products_barcode  ON products(store_id, barcode);
CREATE INDEX IF NOT EXISTS idx_sales_store_date  ON sales(store_id, date);
CREATE INDEX IF NOT EXISTS idx_purch_store_date  ON purchases(store_id, date);
"""
