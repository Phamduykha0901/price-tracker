import pytest

from database import crud
from database.connection import init_db


@pytest.fixture
def db_path(tmp_path, monkeypatch):
    # mỗi test một db tạm riêng
    path = tmp_path / "test.db"
    monkeypatch.setenv("PRICE_TRACKER_DB", str(path))
    init_db(path)
    return path


@pytest.fixture
def sample_ids(db_path):
    # dữ liệu chỉ dùng cho test, nằm trong db tạm
    product_id = crud.add_product("Sản phẩm test", "Hãng test", "Loại test")
    store_a = crud.add_store("Cửa hàng A")
    store_b = crud.add_store("Cửa hàng B")
    return product_id, store_a, store_b
