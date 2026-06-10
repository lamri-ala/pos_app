"""Tests for the data-access layer: stores, products, sales, purchases, reports."""

import pytest

from database import models
from utils.dates import preset_range


def test_store_isolation(db):
    s1 = models.create_store(db.conn, "Store A")
    s2 = models.create_store(db.conn, "Store B")
    models.create_product(db.conn, s1, "Apple", barcode="111", sell_price=100, stock_quantity=5)
    models.create_product(db.conn, s2, "Banana", barcode="222", sell_price=200, stock_quantity=5)
    a = models.list_products(db.conn, s1)
    b = models.list_products(db.conn, s2)
    assert [p["name"] for p in a] == ["Apple"]
    assert [p["name"] for p in b] == ["Banana"]


def test_same_barcode_allowed_across_stores(db):
    s1 = models.create_store(db.conn, "A")
    s2 = models.create_store(db.conn, "B")
    models.create_product(db.conn, s1, "P1", barcode="DUP", sell_price=100)
    # Same barcode in a different store must be allowed.
    models.create_product(db.conn, s2, "P2", barcode="DUP", sell_price=100)
    assert models.get_product_by_barcode(db.conn, s1, "DUP")["name"] == "P1"
    assert models.get_product_by_barcode(db.conn, s2, "DUP")["name"] == "P2"


def test_duplicate_barcode_same_store_fails(db, store):
    models.create_product(db.conn, store, "P1", barcode="X", sell_price=100)
    with pytest.raises(Exception):
        models.create_product(db.conn, store, "P2", barcode="X", sell_price=100)


def test_authentication(db, store):
    models.create_user(db.conn, store, "admin", "admin", "admin")
    assert models.authenticate(db.conn, store, "admin", "admin") is not None
    assert models.authenticate(db.conn, store, "admin", "bad") is None
    assert models.authenticate(db.conn, store, "ghost", "admin") is None


def test_record_sale_updates_stock_and_totals(db, store):
    pid = models.create_product(
        db.conn, store, "Widget", sell_price=1000, cost_price=600, stock_quantity=10
    )
    sale_id = models.record_sale(
        db.conn,
        store,
        [{"product_id": pid, "quantity": 3, "unit_price": 1000}],
        discount=200,
        tax_amount=280,
    )
    sale = models.get_sale(db.conn, sale_id)
    assert sale["subtotal"] == 3000
    assert sale["discount"] == 200
    assert sale["tax_amount"] == 280
    assert sale["total_amount"] == 3000 - 200 + 280
    assert models.get_product(db.conn, pid)["stock_quantity"] == 7


def test_record_sale_is_atomic_on_failure(db, store):
    pid = models.create_product(db.conn, store, "W", sell_price=1000, stock_quantity=5)
    # Bad item (missing product) should roll back the whole sale.
    with pytest.raises(Exception):
        models.record_sale(
            db.conn,
            store,
            [
                {"product_id": pid, "quantity": 1, "unit_price": 1000},
                {"product_id": 99999, "quantity": 1, "unit_price": 500},
            ],
        )
    # Stock untouched and no sale persisted.
    assert models.get_product(db.conn, pid)["stock_quantity"] == 5
    start, end = preset_range("year")
    assert models.sales_summary(db.conn, store, start, end)["num_sales"] == 0


def test_record_purchase_increases_stock(db, store):
    pid = models.create_product(db.conn, store, "W", cost_price=500, stock_quantity=2)
    models.record_purchase(
        db.conn, store, [{"product_id": pid, "quantity": 8, "unit_cost": 500}]
    )
    assert models.get_product(db.conn, pid)["stock_quantity"] == 10


def test_low_and_zero_stock(db, store):
    models.create_product(db.conn, store, "Low", stock_quantity=1, low_stock_threshold=5)
    models.create_product(db.conn, store, "Zero", stock_quantity=0, low_stock_threshold=2)
    models.create_product(db.conn, store, "OK", stock_quantity=50, low_stock_threshold=5)
    low = {p["name"] for p in models.low_stock_products(db.conn, store)}
    zero = {p["name"] for p in models.zero_stock_products(db.conn, store)}
    assert low == {"Low", "Zero"}
    assert zero == {"Zero"}


def test_profit_report(db, store):
    pid = models.create_product(
        db.conn, store, "W", sell_price=1000, cost_price=600, stock_quantity=10
    )
    models.record_sale(db.conn, store, [{"product_id": pid, "quantity": 5, "unit_price": 1000}])
    start, end = preset_range("year")
    row = models.profit_report(db.conn, store, start, end)
    assert int(row["revenue"]) == 5000
    assert int(row["cost"]) == 3000


def test_empty_sale_rejected(db, store):
    with pytest.raises(ValueError):
        models.record_sale(db.conn, store, [])
