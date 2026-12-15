# chạy thử các trang bằng AppTest
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from database import crud

APP_PATH = str(Path(__file__).resolve().parent.parent / "app.py")
PAGE_NAMES = [
    "Dashboard", "Quản lý sản phẩm", "Thu thập dữ liệu", "So sánh giá",
    "Lịch sử giá", "Phân tích dữ liệu", "Cảnh báo giá",
]


def open_page(page_name):
    at = AppTest.from_file(APP_PATH, default_timeout=30).run()
    at.sidebar.radio[0].set_value(page_name).run()
    return at


@pytest.mark.parametrize("page_name", PAGE_NAMES)
def test_pages_with_empty_database(db_path, page_name):
    at = open_page(page_name)
    assert not at.exception


@pytest.fixture
def seeded_db(db_path):
    # dữ liệu để test giao diện
    records = []
    for day, (price_a, price_b) in enumerate([(100, 120), (101, 118), (99, 121), (100, 119), (102, 120), (400, 118)], 1):
        records.append({"product_name": "SP test", "brand": "H", "category": "C", "store_name": "Shop A",
                        "price": float(price_a), "collected_at": f"2026-01-{day:02d} 08:00:00"})
        records.append({"product_name": "SP test", "brand": "H", "category": "C", "store_name": "Shop B",
                        "price": float(price_b), "collected_at": f"2026-01-{day:02d} 08:00:00"})
    crud.save_records(records)
    crud.add_alert(1, 120)  # giá thấp nhất hiện tại là 118 nên sẽ đạt mục tiêu
    return db_path


@pytest.mark.parametrize("page_name", PAGE_NAMES)
def test_pages_with_data(seeded_db, page_name):
    at = open_page(page_name)
    assert not at.exception


def test_add_product_from_ui(db_path):
    at = open_page("Quản lý sản phẩm")
    name_box = next(t for t in at.text_input if t.label == "Tên sản phẩm")
    name_box.set_value("Sản phẩm nhập từ giao diện")
    next(b for b in at.button if b.label == "Lưu sản phẩm").click().run()
    assert not at.exception
    assert crud.get_products().iloc[0]["name"] == "Sản phẩm nhập từ giao diện"


def test_alert_triggered_message_on_page(seeded_db):
    at = open_page("Cảnh báo giá")
    assert not at.exception
    assert any("thấp hơn hoặc bằng mục tiêu" in w.value for w in at.warning)


def test_manual_price_from_ui(db_path):
    product_id = crud.add_product("SP thủ công", "H", "C")
    crud.add_store("Shop thủ công")
    at = open_page("Thu thập dữ liệu")
    next(t for t in at.text_input if t.label == "Giá (đ)").set_value("1.250.000")
    next(b for b in at.button if b.label == "Lưu giá").click().run()
    assert not at.exception
    history = crud.get_price_history(product_id=product_id)
    assert len(history) == 1 and history.iloc[0]["price"] == 1250000.0


def test_manual_price_invalid_shows_error(db_path):
    crud.add_product("SP thủ công", "H", "C")
    crud.add_store("Shop thủ công")
    at = open_page("Thu thập dữ liệu")
    next(t for t in at.text_input if t.label == "Giá (đ)").set_value("abc")
    next(b for b in at.button if b.label == "Lưu giá").click().run()
    assert len(at.error) == 1
    assert crud.get_price_history().empty


def test_api_tab_fetch_and_save(db_path, monkeypatch):
    from collectors import api_collector

    class FakeResponse:
        status_code = 200

        def raise_for_status(self):
            pass

        def json(self):
            return {"items": [{"name": "SP từ API", "price": 150000}, {"name": "SP lỗi", "price": "abc"}]}

    monkeypatch.setattr(api_collector.requests, "get", lambda url, **kw: FakeResponse())
    crud.add_store("Nguồn API")
    at = open_page("Thu thập dữ liệu")
    next(t for t in at.text_input if t.label == "URL của API (trả về JSON)").set_value("https://api.test/x")
    next(t for t in at.text_input if t.label == "Đường dẫn tới danh sách").set_value("items")
    next(t for t in at.text_input if t.label == "Khóa tên sản phẩm").set_value("name")
    next(t for t in at.text_input if t.label == "Khóa giá").set_value("price")
    at.button(key="fetch_api").click().run()
    assert not at.exception
    at.button(key="save_api").click().run()
    assert not at.exception
    history = crud.get_price_history()
    assert len(history) == 1 and history.iloc[0]["price"] == 150000.0 and history.iloc[0]["source"] == "web"


def test_api_tab_shows_error_for_bad_url(db_path):
    crud.add_store("Nguồn API")
    at = open_page("Thu thập dữ liệu")
    next(t for t in at.text_input if t.label == "URL của API (trả về JSON)").set_value("khong-phai-url")
    at.button(key="fetch_api").click().run()
    assert len(at.error) == 1


def test_edit_alert_target_from_ui(seeded_db):
    at = open_page("Cảnh báo giá")
    alert_id = int(crud.get_alerts().iloc[-1]["id"])
    at.number_input(key=f"target_{alert_id}").set_value(77000)
    at.button(key=f"save_target_{alert_id}").click().run()
    assert not at.exception
    assert crud.get_alerts().set_index("id").loc[alert_id, "target_price"] == 77000


def test_analysis_store_outliers_with_three_stores(db_path):
    records = [{"product_name": "SP ba shop", "brand": "H", "category": "C", "store_name": f"Shop {s}",
                "price": float(p), "collected_at": "2026-01-01 08:00:00"}
               for s, p in (("A", 100000), ("B", 105000), ("C", 160000))]
    crud.save_records(records)
    at = open_page("Phân tích dữ liệu")
    assert not at.exception
    assert any("Số giá bất thường" in m.label for m in at.metric)
