import pytest
import requests

from collectors import api_collector


class FakeResponse:
    def __init__(self, payload=None, status_code=200, bad_json=False):
        self.payload = payload
        self.status_code = status_code
        self.bad_json = bad_json

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(str(self.status_code))

    def json(self):
        if self.bad_json:
            raise ValueError("không phải json")
        return self.payload


# dữ liệu giả chỉ để test hàm đọc JSON
PAYLOAD = {"data": {"items": [
    {"title": " Sản phẩm  A ", "info": {"price": "1.250.000đ"}, "maker": "Hãng 1", "type": "Loại 1"},
    {"title": "Sản phẩm B", "info": {"price": 99000}},
    {"title": "Sản phẩm C", "info": {"price": "liên hệ"}},
    {"title": "Sản phẩm D"},
    {"title": "", "info": {"price": 5000}},
]}}


def test_get_by_path():
    data = {"a": {"b": [10, {"c": 5}]}}
    assert api_collector.get_by_path(data, "a.b.0") == 10
    assert api_collector.get_by_path(data, "a.b.1.c") == 5
    with pytest.raises(KeyError):
        api_collector.get_by_path(data, "a.x")
    with pytest.raises(KeyError):
        api_collector.get_by_path(data, "a.b.9")


def test_parse_items_mixed():
    results, errors = api_collector.parse_items(
        PAYLOAD, "data.items", "title", "info.price", brand_key="maker", category_key="type"
    )
    assert [r["product_name"] for r in results] == ["Sản phẩm A", "Sản phẩm B"]
    assert results[0]["price"] == 1250000.0 and results[0]["brand"] == "Hãng 1"
    assert results[1]["brand"] == ""  # thiếu khóa thương hiệu thì để trống
    assert len(errors) == 3


def test_parse_items_top_level_list():
    results, errors = api_collector.parse_items([{"n": "SP", "p": 100}], "", "n", "p")
    assert len(results) == 1 and errors == []


def test_parse_items_bad_config():
    with pytest.raises(api_collector.ApiError):
        api_collector.parse_items(PAYLOAD, "data.khong_co", "title", "info.price")
    with pytest.raises(api_collector.ApiError):
        api_collector.parse_items(PAYLOAD, "data", "title", "info.price")  # trỏ tới dict, không phải danh sách
    with pytest.raises(api_collector.ApiError):
        api_collector.parse_items(PAYLOAD, "data.items", "", "info.price")


def test_fetch_items_ok(monkeypatch):
    monkeypatch.setattr(api_collector.requests, "get", lambda url, **kw: FakeResponse(PAYLOAD))
    results, errors = api_collector.fetch_items("https://api.test/products", "data.items", "title", "info.price")
    assert len(results) == 2 and len(errors) == 3


def test_fetch_items_failures(monkeypatch):
    with pytest.raises(api_collector.ApiError):
        api_collector.fetch_items("ftp://abc", "", "n", "p")

    monkeypatch.setattr(api_collector.requests, "get", lambda url, **kw: FakeResponse(status_code=500))
    with pytest.raises(api_collector.ApiError):
        api_collector.fetch_items("https://api.test/x", "", "n", "p")

    monkeypatch.setattr(api_collector.requests, "get", lambda url, **kw: FakeResponse(bad_json=True))
    with pytest.raises(api_collector.ApiError):
        api_collector.fetch_items("https://api.test/x", "", "n", "p")

    def timeout(url, **kwargs):
        raise requests.Timeout()
    monkeypatch.setattr(api_collector.requests, "get", timeout)
    with pytest.raises(api_collector.ApiError):
        api_collector.fetch_items("https://api.test/x", "", "n", "p")
