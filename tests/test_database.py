import sqlite3

import pytest

from database import crud
from database.connection import connect


def test_tables_and_indexes_created(db_path):
    with connect(db_path) as conn:
        tables = {r["name"] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        indexes = {r["name"] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='index'")}
    assert {"products", "stores", "price_history", "price_alerts"} <= tables
    assert "idx_price_history_product_time" in indexes


def test_database_starts_empty(db_path):
    assert crud.get_counts() == {"products": 0, "stores": 0, "price_records": 0}


def test_product_crud(db_path):
    pid = crud.add_product("  Laptop   X ", "Hãng 1", "Laptop")
    assert crud.get_products().iloc[0]["name"] == "Laptop X"
    crud.update_product(pid, "Laptop X2", "Hãng 1", "Laptop")
    assert crud.get_products().iloc[0]["name"] == "Laptop X2"
    crud.delete_product(pid)
    assert crud.get_products().empty


def test_product_validation_and_duplicate(db_path):
    with pytest.raises(ValueError):
        crud.add_product("   ")
    crud.add_product("Chuột", "Hãng 1")
    with pytest.raises(ValueError):
        crud.add_product("chuột", "hãng 1")  # không phân biệt hoa thường
    crud.add_product("Chuột", "Hãng 2")  # khác thương hiệu thì được
    with pytest.raises(ValueError):
        crud.update_product(9999, "Gì đó")


def test_product_search_and_filters(db_path):
    crud.add_product("Chuột không dây", "Hãng 1", "Phụ kiện")
    crud.add_product("Bàn phím cơ", "Hãng 2", "Phụ kiện")
    crud.add_product("Màn hình 24 inch", "Hãng 1", "Màn hình")
    assert len(crud.get_products(keyword="bàn")) == 1
    assert len(crud.get_products(brand="Hãng 1")) == 2
    assert len(crud.get_products(brand="Hãng 1", category="Màn hình")) == 1
    assert crud.get_brands() == ["Hãng 1", "Hãng 2"]
    assert crud.get_categories() == ["Màn hình", "Phụ kiện"]


def test_store_crud(db_path):
    sid = crud.add_store("Shop 1", "https://example.com")
    with pytest.raises(ValueError):
        crud.add_store("shop 1")
    crud.update_store(sid, "Shop 1 mới", "")
    assert crud.get_stores().iloc[0]["name"] == "Shop 1 mới"
    crud.delete_store(sid)
    assert crud.get_stores().empty


def test_add_price_rules(sample_ids):
    pid, sa, sb = sample_ids
    assert crud.add_price(pid, sa, 100000, "2026-01-01 08:00:00") == "added"
    assert crud.add_price(pid, sa, 100000, "2026-01-02 08:00:00") == "unchanged"  # giá không đổi
    assert crud.add_price(pid, sa, 90000, "2026-01-01 08:00:00") == "duplicate"  # trùng thời điểm
    assert crud.add_price(pid, sa, 90000, "2026-01-03 08:00:00") == "added"
    assert crud.add_price(pid, sb, 100000, "2026-01-02 08:00:00") == "added"  # cửa hàng khác
    assert len(crud.get_price_history()) == 3


def test_add_price_invalid(sample_ids):
    pid, sa, _ = sample_ids
    with pytest.raises(ValueError):
        crud.add_price(pid, sa, 0)
    with pytest.raises(ValueError):
        crud.add_price(pid, sa, "abc")
    with pytest.raises(ValueError):
        crud.add_price(pid, sa, 1000, source="khác")
    with pytest.raises(ValueError):
        crud.add_price(9999, sa, 1000)  # sản phẩm không tồn tại


def test_check_constraint_blocks_bad_price(sample_ids, db_path):
    pid, sa, _ = sample_ids
    with pytest.raises(sqlite3.IntegrityError):
        with connect(db_path) as conn:
            conn.execute(
                "INSERT INTO price_history (product_id, store_id, price, collected_at) VALUES (?, ?, -5, '2026-01-01')",
                (pid, sa),
            )


def test_foreign_key_enforced(db_path):
    with pytest.raises(sqlite3.IntegrityError):
        with connect(db_path) as conn:
            conn.execute("INSERT INTO price_history (product_id, store_id, price, collected_at) VALUES (1, 1, 10, 'x')")


def test_delete_product_cascades(sample_ids):
    pid, sa, _ = sample_ids
    crud.add_price(pid, sa, 100, "2026-01-01 00:00:00")
    crud.add_alert(pid, 50)
    crud.delete_product(pid)
    assert crud.get_price_history().empty
    assert crud.get_alerts().empty


def test_history_filters(sample_ids):
    pid, sa, sb = sample_ids
    crud.add_price(pid, sa, 100, "2026-01-01 08:00:00")
    crud.add_price(pid, sa, 110, "2026-01-10 08:00:00")
    crud.add_price(pid, sb, 120, "2026-01-05 08:00:00")
    assert len(crud.get_price_history(product_id=pid, store_ids=[sa])) == 2
    assert len(crud.get_price_history(start="2026-01-02", end="2026-01-10")) == 2  # gồm cả ngày cuối
    assert len(crud.get_price_history(start="2026-02-01")) == 0
    latest = crud.get_latest_prices(pid)
    assert len(latest) == 2
    assert latest[latest["store_id"] == sa].iloc[0]["price"] == 110


def test_update_and_delete_price(sample_ids):
    pid, sa, _ = sample_ids
    crud.add_price(pid, sa, 100, "2026-01-01 08:00:00")
    price_id = int(crud.get_price_history().iloc[0]["id"])
    crud.update_price(price_id, 150)
    assert crud.get_price_history().iloc[0]["price"] == 150
    with pytest.raises(ValueError):
        crud.update_price(price_id, -1)
    crud.delete_price(price_id)
    assert crud.get_price_history().empty


def test_save_records_creates_and_dedupes(db_path):
    records = [
        {"product_name": "SP 1", "brand": "H", "category": "C", "store_name": "S1",
         "price": 100.0, "collected_at": "2026-01-01 08:00:00"},
        {"product_name": "SP 1", "brand": "H", "category": "C", "store_name": "S1",
         "price": 100.0, "collected_at": "2026-01-02 08:00:00"},
        {"product_name": "SP 1", "brand": "H", "category": "C", "store_name": "S2",
         "price": 90.0, "collected_at": "2026-01-01 08:00:00"},
    ]
    first = crud.save_records(records)
    assert first == {"added": 2, "unchanged": 1, "duplicate": 0}
    # Nhập lại cùng file: không thêm bản ghi nào
    second = crud.save_records(records)
    assert second["added"] == 0
    counts = crud.get_counts()
    assert counts == {"products": 1, "stores": 2, "price_records": 2}


def test_alerts_flow(sample_ids):
    pid, sa, sb = sample_ids
    crud.add_price(pid, sa, 120, "2026-01-01 08:00:00")
    crud.add_price(pid, sb, 100, "2026-01-01 08:00:00")
    a_all = crud.add_alert(pid, 95)  # mọi cửa hàng
    a_store = crud.add_alert(pid, 110, store_id=sa)  # chỉ cửa hàng A
    a_ok = crud.add_alert(pid, 105)  # đã đạt giá (100 <= 105)

    triggered = crud.check_alerts()
    assert [t["alert_id"] for t in triggered] == [a_ok]
    assert triggered[0]["store_name"] == "Cửa hàng B"

    crud.add_price(pid, sa, 90, "2026-01-02 08:00:00")
    triggered_ids = {t["alert_id"] for t in crud.check_alerts()}
    assert triggered_ids == {a_all, a_store}
    assert crud.check_alerts() == []  # đã kích hoạt rồi thì không báo lại

    alerts = crud.get_alerts("triggered")
    assert len(alerts) == 3 and alerts["triggered_at"].notna().all()

    crud.set_alert_status(a_all, "active")
    assert crud.get_alerts("active").iloc[0]["id"] == a_all
    crud.delete_alert(a_all)
    assert len(crud.get_alerts()) == 2


def test_alert_validation(sample_ids):
    pid, _, _ = sample_ids
    with pytest.raises(ValueError):
        crud.add_alert(pid, 0)
    with pytest.raises(ValueError):
        crud.add_alert(9999, 100)
    with pytest.raises(ValueError):
        crud.set_alert_status(1, "sai")


def test_update_alert(sample_ids):
    pid, sa, _ = sample_ids
    crud.add_price(pid, sa, 100, "2026-01-01 08:00:00")
    alert_id = crud.add_alert(pid, 120)
    assert len(crud.check_alerts()) == 1  # 100 <= 120 nên đã đạt

    crud.update_alert(alert_id, 80)  # hạ mục tiêu thì phải theo dõi lại
    row = crud.get_alerts().iloc[0]
    assert row["target_price"] == 80 and row["status"] == "active" and row["triggered_at"] is None
    assert crud.check_alerts() == []

    with pytest.raises(ValueError):
        crud.update_alert(alert_id, 0)
    with pytest.raises(ValueError):
        crud.update_alert(9999, 100)
