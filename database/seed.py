"""Seed helper to populate a demo store with sample data.

أداة لإضافة بيانات تجريبية (متجر، فئات، منتجات، مورّد، مبيعات) لتسهيل
الاختبار والعرض. شغّلها عبر: ``python -m database.seed``
"""

from __future__ import annotations

from database import models
from database.db_manager import DBManager
from utils.money import to_cents


def seed_demo(db: DBManager) -> int:
    """Create a demo store with sample data; returns the store id."""
    conn = db.conn
    store_id = models.create_store(
        conn, "Demo Mart", address="123 Main St", phone="555-0100", currency="$", tax_rate=10.0
    )
    models.create_user(conn, store_id, "admin", "admin", "admin")
    models.create_user(conn, store_id, "cashier", "cashier", "cashier")

    cat_drinks = models.create_category(conn, store_id, "Drinks")
    cat_snacks = models.create_category(conn, store_id, "Snacks")

    p_water = models.create_product(
        conn, store_id, "Water 500ml", category_id=cat_drinks, barcode="6111000000017",
        cost_price=to_cents("0.20"), sell_price=to_cents("0.50"), stock_quantity=100,
        low_stock_threshold=20,
    )
    p_cola = models.create_product(
        conn, store_id, "Cola Can", category_id=cat_drinks, barcode="6111000000024",
        cost_price=to_cents("0.40"), sell_price=to_cents("1.00"), stock_quantity=8,
        low_stock_threshold=15,
    )
    p_chips = models.create_product(
        conn, store_id, "Potato Chips", category_id=cat_snacks, barcode="6111000000031",
        cost_price=to_cents("0.60"), sell_price=to_cents("1.50"), stock_quantity=0,
        low_stock_threshold=10,
    )

    supplier_id = models.create_supplier(
        conn, store_id, "Global Distributors", phone="555-0200", email="sales@global.example"
    )
    models.record_purchase(
        conn, store_id,
        [{"product_id": p_chips, "quantity": 50, "unit_cost": to_cents("0.60")}],
        supplier_id=supplier_id,
    )
    models.record_sale(
        conn, store_id,
        [
            {"product_id": p_water, "quantity": 4, "unit_price": to_cents("0.50")},
            {"product_id": p_cola, "quantity": 2, "unit_price": to_cents("1.00")},
        ],
        tax_amount=to_cents("0.40"),
        payment_method="cash",
    )
    return store_id


def main() -> None:
    db = DBManager()
    store_id = seed_demo(db)
    print(f"Seeded demo store id={store_id}. Login with admin/admin or cashier/cashier.")
    db.close()


if __name__ == "__main__":
    main()
