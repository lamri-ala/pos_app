"""All SQL query functions (data-access layer).

طبقة الوصول إلى البيانات: جميع الاستعلامات تستخدم باراميترات (parameterized)
لمنع حقن SQL. تتلقى كل دالة اتصال قاعدة البيانات كأول وسيط.
"""

from __future__ import annotations

import sqlite3
from typing import Any, Optional, Sequence

from utils.security import hash_password, verify_password

Row = sqlite3.Row


# ======================================================================
# Stores
# ======================================================================
def create_store(
    conn: sqlite3.Connection,
    name: str,
    address: str = "",
    phone: str = "",
    currency: str = "$",
    tax_rate: float = 0.0,
) -> int:
    """Create a store and return its id."""
    cur = conn.execute(
        "INSERT INTO stores (name, address, phone, currency, tax_rate) "
        "VALUES (?, ?, ?, ?, ?)",
        (name, address, phone, currency, tax_rate),
    )
    conn.commit()
    return int(cur.lastrowid)


def update_store(
    conn: sqlite3.Connection,
    store_id: int,
    name: str,
    address: str,
    phone: str,
    currency: str,
    tax_rate: float,
) -> None:
    conn.execute(
        "UPDATE stores SET name=?, address=?, phone=?, currency=?, tax_rate=? "
        "WHERE id=?",
        (name, address, phone, currency, tax_rate, store_id),
    )
    conn.commit()


def delete_store(conn: sqlite3.Connection, store_id: int) -> None:
    conn.execute("DELETE FROM stores WHERE id=?", (store_id,))
    conn.commit()


def list_stores(conn: sqlite3.Connection) -> list[Row]:
    return conn.execute("SELECT * FROM stores ORDER BY name").fetchall()


def get_store(conn: sqlite3.Connection, store_id: int) -> Optional[Row]:
    return conn.execute("SELECT * FROM stores WHERE id=?", (store_id,)).fetchone()


# ======================================================================
# Users / authentication
# ======================================================================
def create_user(
    conn: sqlite3.Connection,
    store_id: int,
    username: str,
    password: str,
    role: str = "cashier",
) -> int:
    if role not in ("admin", "cashier"):
        raise ValueError("role must be 'admin' or 'cashier'")
    cur = conn.execute(
        "INSERT INTO users (store_id, username, password_hash, role) "
        "VALUES (?, ?, ?, ?)",
        (store_id, username, hash_password(password), role),
    )
    conn.commit()
    return int(cur.lastrowid)


def update_user(
    conn: sqlite3.Connection,
    user_id: int,
    username: str,
    role: str,
    password: Optional[str] = None,
) -> None:
    if password:
        conn.execute(
            "UPDATE users SET username=?, role=?, password_hash=? WHERE id=?",
            (username, role, hash_password(password), user_id),
        )
    else:
        conn.execute(
            "UPDATE users SET username=?, role=? WHERE id=?",
            (username, role, user_id),
        )
    conn.commit()


def delete_user(conn: sqlite3.Connection, user_id: int) -> None:
    conn.execute("DELETE FROM users WHERE id=?", (user_id,))
    conn.commit()


def list_users(conn: sqlite3.Connection, store_id: int) -> list[Row]:
    return conn.execute(
        "SELECT * FROM users WHERE store_id=? ORDER BY username", (store_id,)
    ).fetchall()


def count_users(conn: sqlite3.Connection, store_id: int) -> int:
    return int(
        conn.execute(
            "SELECT COUNT(*) FROM users WHERE store_id=?", (store_id,)
        ).fetchone()[0]
    )


def authenticate(
    conn: sqlite3.Connection, store_id: int, username: str, password: str
) -> Optional[Row]:
    """Return the user row when credentials are valid, otherwise ``None``."""
    row = conn.execute(
        "SELECT * FROM users WHERE store_id=? AND username=?",
        (store_id, username),
    ).fetchone()
    if row and verify_password(password, row["password_hash"]):
        return row
    return None


# ======================================================================
# Categories
# ======================================================================
def create_category(conn: sqlite3.Connection, store_id: int, name: str) -> int:
    cur = conn.execute(
        "INSERT INTO categories (store_id, name) VALUES (?, ?)", (store_id, name)
    )
    conn.commit()
    return int(cur.lastrowid)


def rename_category(conn: sqlite3.Connection, category_id: int, name: str) -> None:
    conn.execute("UPDATE categories SET name=? WHERE id=?", (name, category_id))
    conn.commit()


def delete_category(conn: sqlite3.Connection, category_id: int) -> None:
    conn.execute("DELETE FROM categories WHERE id=?", (category_id,))
    conn.commit()


def list_categories(conn: sqlite3.Connection, store_id: int) -> list[Row]:
    return conn.execute(
        "SELECT * FROM categories WHERE store_id=? ORDER BY name", (store_id,)
    ).fetchall()


# ======================================================================
# Products
# ======================================================================
def create_product(
    conn: sqlite3.Connection,
    store_id: int,
    name: str,
    *,
    category_id: Optional[int] = None,
    description: str = "",
    barcode: Optional[str] = None,
    unit: str = "pcs",
    cost_price: int = 0,
    sell_price: int = 0,
    stock_quantity: float = 0,
    low_stock_threshold: float = 0,
) -> int:
    cur = conn.execute(
        "INSERT INTO products (store_id, category_id, name, description, barcode, "
        "unit, cost_price, sell_price, stock_quantity, low_stock_threshold) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (
            store_id,
            category_id,
            name,
            description,
            barcode or None,
            unit,
            int(cost_price),
            int(sell_price),
            stock_quantity,
            low_stock_threshold,
        ),
    )
    conn.commit()
    return int(cur.lastrowid)


def update_product(
    conn: sqlite3.Connection,
    product_id: int,
    *,
    name: str,
    category_id: Optional[int],
    description: str,
    barcode: Optional[str],
    unit: str,
    cost_price: int,
    sell_price: int,
    stock_quantity: float,
    low_stock_threshold: float,
) -> None:
    conn.execute(
        "UPDATE products SET name=?, category_id=?, description=?, barcode=?, "
        "unit=?, cost_price=?, sell_price=?, stock_quantity=?, low_stock_threshold=? "
        "WHERE id=?",
        (
            name,
            category_id,
            description,
            barcode or None,
            unit,
            int(cost_price),
            int(sell_price),
            stock_quantity,
            low_stock_threshold,
            product_id,
        ),
    )
    conn.commit()


def delete_product(conn: sqlite3.Connection, product_id: int) -> None:
    conn.execute("DELETE FROM products WHERE id=?", (product_id,))
    conn.commit()


def get_product(conn: sqlite3.Connection, product_id: int) -> Optional[Row]:
    return conn.execute(
        "SELECT * FROM products WHERE id=?", (product_id,)
    ).fetchone()


def get_product_by_barcode(
    conn: sqlite3.Connection, store_id: int, barcode: str
) -> Optional[Row]:
    return conn.execute(
        "SELECT * FROM products WHERE store_id=? AND barcode=?",
        (store_id, barcode),
    ).fetchone()


def list_products(
    conn: sqlite3.Connection,
    store_id: int,
    search: str = "",
    category_id: Optional[int] = None,
) -> list[Row]:
    sql = (
        "SELECT p.*, c.name AS category_name FROM products p "
        "LEFT JOIN categories c ON c.id = p.category_id WHERE p.store_id=?"
    )
    params: list[Any] = [store_id]
    if search:
        sql += " AND (p.name LIKE ? OR p.barcode LIKE ?)"
        like = f"%{search}%"
        params.extend([like, like])
    if category_id is not None:
        sql += " AND p.category_id=?"
        params.append(category_id)
    sql += " ORDER BY p.name"
    return conn.execute(sql, params).fetchall()


def adjust_stock(
    conn: sqlite3.Connection, product_id: int, delta: float
) -> None:
    """Increment (or decrement) a product's stock by ``delta``."""
    conn.execute(
        "UPDATE products SET stock_quantity = stock_quantity + ? WHERE id=?",
        (delta, product_id),
    )


def low_stock_products(conn: sqlite3.Connection, store_id: int) -> list[Row]:
    return conn.execute(
        "SELECT * FROM products WHERE store_id=? "
        "AND stock_quantity <= low_stock_threshold ORDER BY stock_quantity",
        (store_id,),
    ).fetchall()


# ======================================================================
# Suppliers
# ======================================================================
def create_supplier(
    conn: sqlite3.Connection,
    store_id: int,
    name: str,
    phone: str = "",
    email: str = "",
    address: str = "",
) -> int:
    cur = conn.execute(
        "INSERT INTO suppliers (store_id, name, phone, email, address) "
        "VALUES (?, ?, ?, ?, ?)",
        (store_id, name, phone, email, address),
    )
    conn.commit()
    return int(cur.lastrowid)


def update_supplier(
    conn: sqlite3.Connection,
    supplier_id: int,
    name: str,
    phone: str,
    email: str,
    address: str,
) -> None:
    conn.execute(
        "UPDATE suppliers SET name=?, phone=?, email=?, address=? WHERE id=?",
        (name, phone, email, address, supplier_id),
    )
    conn.commit()


def delete_supplier(conn: sqlite3.Connection, supplier_id: int) -> None:
    conn.execute("DELETE FROM suppliers WHERE id=?", (supplier_id,))
    conn.commit()


def list_suppliers(conn: sqlite3.Connection, store_id: int) -> list[Row]:
    return conn.execute(
        "SELECT * FROM suppliers WHERE store_id=? ORDER BY name", (store_id,)
    ).fetchall()


def supplier_purchase_history(
    conn: sqlite3.Connection, supplier_id: int
) -> list[Row]:
    return conn.execute(
        "SELECT * FROM purchases WHERE supplier_id=? ORDER BY date DESC",
        (supplier_id,),
    ).fetchall()


# ======================================================================
# Sales (transactional)
# ======================================================================
def record_sale(
    conn: sqlite3.Connection,
    store_id: int,
    items: Sequence[dict],
    *,
    discount: int = 0,
    tax_amount: int = 0,
    payment_method: str = "cash",
    user_id: Optional[int] = None,
    notes: str = "",
) -> int:
    """Persist a sale and its items atomically; decrements stock.

    ``items`` is a sequence of dicts: {product_id, quantity, unit_price (cents)}.
    تُنفذ كامل العملية ضمن معاملة واحدة لضمان التكامل.
    """
    if not items:
        raise ValueError("Cannot record a sale with no items")
    subtotal = sum(int(i["unit_price"]) * float(i["quantity"]) for i in items)
    subtotal = int(round(subtotal))
    total = subtotal - int(discount) + int(tax_amount)
    try:
        cur = conn.execute(
            "INSERT INTO sales (store_id, user_id, subtotal, discount, tax_amount, "
            "total_amount, payment_method, notes) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (
                store_id,
                user_id,
                subtotal,
                int(discount),
                int(tax_amount),
                total,
                payment_method,
                notes,
            ),
        )
        sale_id = int(cur.lastrowid)
        for it in items:
            conn.execute(
                "INSERT INTO sale_items (sale_id, product_id, quantity, unit_price) "
                "VALUES (?, ?, ?, ?)",
                (sale_id, it["product_id"], it["quantity"], int(it["unit_price"])),
            )
            adjust_stock(conn, it["product_id"], -float(it["quantity"]))
        conn.commit()
        return sale_id
    except Exception:
        conn.rollback()
        raise


def get_sale(conn: sqlite3.Connection, sale_id: int) -> Optional[Row]:
    return conn.execute("SELECT * FROM sales WHERE id=?", (sale_id,)).fetchone()


def get_sale_items(conn: sqlite3.Connection, sale_id: int) -> list[Row]:
    return conn.execute(
        "SELECT si.*, p.name AS product_name FROM sale_items si "
        "JOIN products p ON p.id = si.product_id WHERE si.sale_id=?",
        (sale_id,),
    ).fetchall()


# ======================================================================
# Purchases (transactional)
# ======================================================================
def record_purchase(
    conn: sqlite3.Connection,
    store_id: int,
    items: Sequence[dict],
    *,
    supplier_id: Optional[int] = None,
    notes: str = "",
) -> int:
    """Persist a purchase and its items atomically; increments stock."""
    if not items:
        raise ValueError("Cannot record a purchase with no items")
    total = int(round(sum(int(i["unit_cost"]) * float(i["quantity"]) for i in items)))
    try:
        cur = conn.execute(
            "INSERT INTO purchases (store_id, supplier_id, total_amount, notes) "
            "VALUES (?, ?, ?, ?)",
            (store_id, supplier_id, total, notes),
        )
        purchase_id = int(cur.lastrowid)
        for it in items:
            conn.execute(
                "INSERT INTO purchase_items (purchase_id, product_id, quantity, "
                "unit_cost) VALUES (?, ?, ?, ?)",
                (purchase_id, it["product_id"], it["quantity"], int(it["unit_cost"])),
            )
            adjust_stock(conn, it["product_id"], float(it["quantity"]))
        conn.commit()
        return purchase_id
    except Exception:
        conn.rollback()
        raise


# ======================================================================
# Reports / aggregations
# ======================================================================
def sales_summary(
    conn: sqlite3.Connection, store_id: int, start: str, end: str
) -> Row:
    return conn.execute(
        "SELECT COUNT(*) AS num_sales, "
        "COALESCE(SUM(total_amount),0) AS revenue, "
        "COALESCE(AVG(total_amount),0) AS avg_sale "
        "FROM sales WHERE store_id=? AND date BETWEEN ? AND ?",
        (store_id, start, end),
    ).fetchone()


def best_selling_products(
    conn: sqlite3.Connection, store_id: int, start: str, end: str, limit: int = 10
) -> list[Row]:
    return conn.execute(
        "SELECT p.name AS name, SUM(si.quantity) AS qty, "
        "SUM(si.quantity * si.unit_price) AS revenue "
        "FROM sale_items si JOIN sales s ON s.id = si.sale_id "
        "JOIN products p ON p.id = si.product_id "
        "WHERE s.store_id=? AND s.date BETWEEN ? AND ? "
        "GROUP BY si.product_id ORDER BY qty DESC LIMIT ?",
        (store_id, start, end, limit),
    ).fetchall()


def payment_method_breakdown(
    conn: sqlite3.Connection, store_id: int, start: str, end: str
) -> list[Row]:
    return conn.execute(
        "SELECT payment_method, COUNT(*) AS num, SUM(total_amount) AS total "
        "FROM sales WHERE store_id=? AND date BETWEEN ? AND ? "
        "GROUP BY payment_method",
        (store_id, start, end),
    ).fetchall()


def purchases_summary(
    conn: sqlite3.Connection, store_id: int, start: str, end: str
) -> Row:
    return conn.execute(
        "SELECT COUNT(*) AS num_purchases, "
        "COALESCE(SUM(total_amount),0) AS spent "
        "FROM purchases WHERE store_id=? AND date BETWEEN ? AND ?",
        (store_id, start, end),
    ).fetchone()


def supplier_breakdown(
    conn: sqlite3.Connection, store_id: int, start: str, end: str
) -> list[Row]:
    return conn.execute(
        "SELECT COALESCE(sup.name, 'N/A') AS name, COUNT(*) AS num, "
        "SUM(pu.total_amount) AS total FROM purchases pu "
        "LEFT JOIN suppliers sup ON sup.id = pu.supplier_id "
        "WHERE pu.store_id=? AND pu.date BETWEEN ? AND ? "
        "GROUP BY pu.supplier_id ORDER BY total DESC",
        (store_id, start, end),
    ).fetchall()


def most_purchased_products(
    conn: sqlite3.Connection, store_id: int, start: str, end: str, limit: int = 10
) -> list[Row]:
    return conn.execute(
        "SELECT p.name AS name, SUM(pi.quantity) AS qty "
        "FROM purchase_items pi JOIN purchases pu ON pu.id = pi.purchase_id "
        "JOIN products p ON p.id = pi.product_id "
        "WHERE pu.store_id=? AND pu.date BETWEEN ? AND ? "
        "GROUP BY pi.product_id ORDER BY qty DESC LIMIT ?",
        (store_id, start, end, limit),
    ).fetchall()


def profit_report(
    conn: sqlite3.Connection, store_id: int, start: str, end: str
) -> Row:
    """Revenue and cost-of-goods-sold for sold items within the range."""
    return conn.execute(
        "SELECT COALESCE(SUM(si.quantity * si.unit_price),0) AS revenue, "
        "COALESCE(SUM(si.quantity * p.cost_price),0) AS cost "
        "FROM sale_items si JOIN sales s ON s.id = si.sale_id "
        "JOIN products p ON p.id = si.product_id "
        "WHERE s.store_id=? AND s.date BETWEEN ? AND ?",
        (store_id, start, end),
    ).fetchone()


def inventory_value(conn: sqlite3.Connection, store_id: int) -> Row:
    return conn.execute(
        "SELECT COALESCE(SUM(stock_quantity * cost_price),0) AS cost_value, "
        "COALESCE(SUM(stock_quantity * sell_price),0) AS retail_value "
        "FROM products WHERE store_id=?",
        (store_id,),
    ).fetchone()


def zero_stock_products(conn: sqlite3.Connection, store_id: int) -> list[Row]:
    return conn.execute(
        "SELECT * FROM products WHERE store_id=? AND stock_quantity <= 0 "
        "ORDER BY name",
        (store_id,),
    ).fetchall()


def today_sales_total(conn: sqlite3.Connection, store_id: int) -> Row:
    return conn.execute(
        "SELECT COUNT(*) AS num, COALESCE(SUM(total_amount),0) AS total "
        "FROM sales WHERE store_id=? AND date(date)=date('now','localtime')",
        (store_id,),
    ).fetchone()
