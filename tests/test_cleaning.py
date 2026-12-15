import pandas as pd
import pytest

from processing import cleaning


@pytest.mark.parametrize("text, expected", [
    ("1.250.000đ", 1250000.0),
    ("1,250,000 VND", 1250000.0),
    ("12.500", 12500.0),
    ("12.50", 12.5),
    ("1.250.000,50", 1250000.5),
    ("$1,299.99", 1299.99),
    ("  250000 ", 250000.0),
    (350000, 350000.0),
    (99.5, 99.5),
])
def test_parse_price_ok(text, expected):
    assert cleaning.parse_price(text) == expected


@pytest.mark.parametrize("bad", ["", None, "abc", "-5000", 0, -3, float("nan"), float("inf"), True])
def test_parse_price_invalid(bad):
    with pytest.raises(ValueError):
        cleaning.parse_price(bad)


def test_parse_datetime_formats():
    assert cleaning.parse_datetime("2026-03-05 10:30:00") == "2026-03-05 10:30:00"
    assert cleaning.parse_datetime("25/12/2025") == "2025-12-25 00:00:00"  # ngày/tháng/năm
    assert cleaning.parse_datetime(pd.Timestamp("2026-01-02 03:04:05")) == "2026-01-02 03:04:05"


def test_parse_datetime_invalid():
    with pytest.raises(ValueError):
        cleaning.parse_datetime("không phải ngày")
    with pytest.raises(ValueError):
        cleaning.parse_datetime("")
    with pytest.raises(ValueError):
        cleaning.parse_datetime("2999-01-01")  # tương lai


def test_validate_dataframe_mixed_rows():
    df = pd.DataFrame({
        "product_name": ["  Chuột   A ", "", "Bàn phím B", "Tai nghe C", "[MAU] Dòng mẫu", "Chuột   A"],
        "store_name": ["Shop 1", "Shop 1", "Shop 1", "", "Shop 1", "Shop 1"],
        "price": ["100.000", "5000", "abc", "5000", "5000", "120.000"],
        "collected_at": ["2026-01-01", "2026-01-01", "2026-01-01", "2026-01-01", "2026-01-01", "2026-01-01"],
    })
    records, errors = cleaning.validate_dataframe(df)
    assert len(errors) == 4
    # Dòng 0 và dòng 5 trùng (sản phẩm + cửa hàng + thời điểm) -> giữ dòng cuối
    assert len(records) == 1
    assert records[0]["product_name"] == "Chuột A"
    assert records[0]["price"] == 120000.0


def test_validate_dataframe_missing_columns():
    with pytest.raises(ValueError):
        cleaning.validate_dataframe(pd.DataFrame({"product_name": ["a"], "price": [1]}))


def test_validate_dataframe_default_time_and_alias():
    df = pd.DataFrame({"ten_san_pham": ["A"], "cua_hang": ["S"], "gia": ["1000"]})
    records, errors = cleaning.validate_dataframe(df)
    assert errors == []
    assert records[0]["collected_at"]  # tự lấy thời điểm hiện tại
