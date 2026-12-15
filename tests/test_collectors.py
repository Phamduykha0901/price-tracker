import io

import openpyxl
import pytest
import requests

from collectors import file_importer, web_scraper

# HTML dùng riêng để test hàm phân tích, không phải dữ liệu thực tế
TEST_HTML = """
<html><body>
  <h1 class="title"> Sản phẩm   thử nghiệm </h1>
  <span class="price">1.250.000đ</span>
  <meta class="meta-price" content="2500000">
  <span class="bad-price">liên hệ</span>
</body></html>
"""


def test_parse_html_ok():
    result = web_scraper.parse_html(TEST_HTML, "h1.title", "span.price")
    assert result == {"product_name": "Sản phẩm thử nghiệm", "price": 1250000.0}
    assert web_scraper.parse_html(TEST_HTML, "h1.title", "meta.meta-price")["price"] == 2500000.0


def test_parse_html_errors():
    with pytest.raises(web_scraper.ScrapeError):
        web_scraper.parse_html(TEST_HTML, "h2.khong-co", "span.price")
    with pytest.raises(web_scraper.ScrapeError):
        web_scraper.parse_html(TEST_HTML, "h1.title", "span.khong-co")
    with pytest.raises(web_scraper.ScrapeError):
        web_scraper.parse_html(TEST_HTML, "h1.title", "span.bad-price")
    with pytest.raises(web_scraper.ScrapeError):
        web_scraper.parse_html(TEST_HTML, "h1[", "span.price")  # selector sai cú pháp


class FakeResponse:
    def __init__(self, status_code=200, text="", content=b""):
        self.status_code = status_code
        self.text = text
        self.content = content or text.encode("utf-8")

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(f"{self.status_code}")


def test_check_robots(monkeypatch):
    def fake_get(url, **kwargs):
        return FakeResponse(200, "User-agent: *\nDisallow: /private/")
    monkeypatch.setattr(web_scraper.requests, "get", fake_get)
    assert web_scraper.check_robots("https://shop.test/san-pham/1")[0] is True
    assert web_scraper.check_robots("https://shop.test/private/1")[0] is False


def test_check_robots_missing_or_error(monkeypatch):
    monkeypatch.setattr(web_scraper.requests, "get", lambda url, **kw: FakeResponse(404))
    assert web_scraper.check_robots("https://shop.test/a")[0] is True
    monkeypatch.setattr(web_scraper.requests, "get", lambda url, **kw: FakeResponse(503))
    assert web_scraper.check_robots("https://shop.test/a")[0] is False

    def raise_error(url, **kwargs):
        raise requests.ConnectionError("lỗi mạng")
    monkeypatch.setattr(web_scraper.requests, "get", raise_error)
    assert web_scraper.check_robots("https://shop.test/a")[0] is False


def test_scrape_product_flow(monkeypatch):
    sleeps = []
    monkeypatch.setattr(web_scraper.time, "sleep", lambda s: sleeps.append(s))

    def fake_get(url, **kwargs):
        if url.endswith("robots.txt"):
            return FakeResponse(404)
        return FakeResponse(200, TEST_HTML)
    monkeypatch.setattr(web_scraper.requests, "get", fake_get)

    result = web_scraper.scrape_product("https://shop.test/p/1", "h1.title", "span.price", delay=0)
    assert result["price"] == 1250000.0 and result["url"] == "https://shop.test/p/1"
    assert sleeps and sleeps[0] >= web_scraper.MIN_DELAY  # luôn có độ trễ tối thiểu


def test_scrape_product_blocked_by_robots(monkeypatch):
    monkeypatch.setattr(web_scraper.time, "sleep", lambda s: None)
    monkeypatch.setattr(web_scraper.requests, "get",
                        lambda url, **kw: FakeResponse(200, "User-agent: *\nDisallow: /"))
    with pytest.raises(web_scraper.ScrapeError):
        web_scraper.scrape_product("https://shop.test/p/1", "h1", ".price")


def test_scrape_product_bad_input():
    with pytest.raises(web_scraper.ScrapeError):
        web_scraper.scrape_product("not-a-url", "h1", ".price")
    with pytest.raises(web_scraper.ScrapeError):
        web_scraper.scrape_product("https://shop.test", "", ".price")


def test_scrape_many_collects_errors(monkeypatch):
    monkeypatch.setattr(web_scraper.time, "sleep", lambda s: None)

    def fake_get(url, **kwargs):
        if url.endswith("robots.txt"):
            return FakeResponse(404)
        if "loi" in url:
            raise requests.Timeout()
        return FakeResponse(200, TEST_HTML)
    monkeypatch.setattr(web_scraper.requests, "get", fake_get)
    results, errors = web_scraper.scrape_many(
        ["https://shop.test/ok", "https://shop.test/loi"], "h1.title", "span.price", delay=0
    )
    assert len(results) == 1 and len(errors) == 1


def test_read_csv_with_comments_and_semicolon():
    csv_bytes = "# ghi chú\nproduct_name;store_name;price\nSP A;Shop 1;1.000.000\n".encode("utf-8-sig")
    records, errors, total = file_importer.load_records(io.BytesIO(csv_bytes), "data.csv")
    assert errors == [] and total == 1
    assert records[0]["price"] == 1000000.0


def test_read_excel(tmp_path):
    path = tmp_path / "gia.xlsx"
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(["product_name", "brand", "store_name", "price", "collected_at"])
    ws.append(["SP A", "Hãng", "Shop 1", 1500000, "2026-01-05"])
    ws.append(["SP B", "Hãng", "Shop 1", "abc", "2026-01-05"])
    wb.save(path)
    records, errors, total = file_importer.load_records(str(path), "gia.xlsx")
    assert total == 2 and len(records) == 1 and len(errors) == 1
    assert records[0]["collected_at"] == "2026-01-05 00:00:00"


def test_unsupported_and_empty_files():
    with pytest.raises(ValueError):
        file_importer.read_table(io.BytesIO(b"abc"), "a.txt")
    with pytest.raises(ValueError):
        file_importer.read_table(io.BytesIO(b""), "a.csv")


def test_sample_template_is_not_importable_as_real_data():
    records, errors, total = file_importer.load_records("data/sample_template.csv", "sample_template.csv")
    assert records == [] and len(errors) == total == 2
