import pandas as pd
import pytest

from processing import stats


def make_history(rows):
    # rows: (product_id, store_id, product_name, store_name, price, collected_at)
    df = pd.DataFrame(rows, columns=["product_id", "store_id", "product_name", "store_name", "price", "collected_at"])
    df["collected_at"] = pd.to_datetime(df["collected_at"])
    return df


def test_summary_stats():
    s = stats.summary_stats([10, 20, 30, 40])
    assert s["mean"] == 25 and s["median"] == 25 and s["min"] == 10 and s["max"] == 40
    assert stats.summary_stats([])["count"] == 0


def test_percent_change():
    assert stats.percent_change(100, 110) == pytest.approx(10)
    assert stats.percent_change(200, 150) == pytest.approx(-25)
    assert stats.percent_change(0, 5) == 0


def test_iqr_outliers():
    mask = stats.iqr_outliers([100, 102, 98, 101, 99, 100, 500])
    assert mask.tolist() == [False] * 6 + [True]
    assert not stats.iqr_outliers([1, 2, 1000]).any()  # quá ít điểm


def test_zscore_outliers():
    prices = [100, 101, 99, 100, 102, 98, 100, 101, 99, 500]
    assert stats.zscore_outliers(prices, threshold=2).iloc[-1]
    # Với 10 điểm, z-score tối đa chỉ khoảng 2.85 nên ngưỡng 3 không bắt được gì
    assert not stats.zscore_outliers(prices, threshold=3).any()
    assert not stats.zscore_outliers([5, 5, 5, 5, 5]).any()  # độ lệch chuẩn bằng 0


def test_find_outliers_per_store():
    rows = [(1, 1, "P", "A", p, f"2026-01-{i + 1:02d}") for i, p in enumerate([100, 101, 99, 100, 100, 900])]
    rows += [(1, 2, "P", "B", p, f"2026-01-{i + 1:02d}") for i, p in enumerate([900, 905, 895, 900, 902, 898])]
    result = stats.find_outliers(make_history(rows), method="iqr")
    flagged = result[result["is_outlier"]]
    assert len(flagged) == 1
    assert flagged.iloc[0]["store_name"] == "A" and flagged.iloc[0]["price"] == 900


def test_biggest_discounts():
    rows = [
        (1, 1, "P1", "A", 100, "2026-01-01"), (1, 1, "P1", "A", 80, "2026-01-05"),
        (2, 1, "P2", "A", 200, "2026-01-01"), (2, 1, "P2", "A", 190, "2026-01-05"),
        (3, 1, "P3", "A", 50, "2026-01-01"), (3, 1, "P3", "A", 60, "2026-01-05"),
        (4, 1, "P4", "A", 70, "2026-01-01"),
    ]
    result = stats.biggest_discounts(make_history(rows))
    assert result["product_name"].tolist() == ["P1", "P2"]
    assert result.iloc[0]["change_pct"] == pytest.approx(-20)


def test_compare_table_and_all():
    rows = [
        (1, 1, "P1", "A", 120, "2026-01-01"), (1, 2, "P1", "B", 100, "2026-01-01"),
        (2, 1, "P2", "A", 50, "2026-01-01"),
    ]
    latest = make_history(rows)
    latest["brand"] = ""
    table = stats.compare_table(latest[latest["product_id"] == 1])
    assert table["store_name"].tolist() == ["B", "A"]
    assert table.iloc[1]["diff"] == 20 and table.iloc[1]["diff_pct"] == pytest.approx(20)

    all_products = stats.compare_all(latest)
    p1 = all_products[all_products["product_name"] == "P1"].iloc[0]
    assert p1["cheapest_store"] == "B" and p1["diff"] == 20 and p1["store_count"] == 2


def test_detect_trend():
    dates = pd.date_range("2026-01-01", periods=5)
    assert stats.detect_trend(dates, [100, 105, 110, 115, 120]) == "Tăng"
    assert stats.detect_trend(dates, [120, 115, 110, 105, 100]) == "Giảm"
    assert stats.detect_trend(dates, [100, 100, 101, 100, 100]) == "Ổn định"
    assert stats.detect_trend(dates[:2], [100, 120]) == "Chưa đủ dữ liệu"


def test_history_change_and_group_stats():
    rows = [(1, 1, "P", "A", 100, "2026-01-01"), (1, 1, "P", "A", 90, "2026-01-10"),
            (1, 2, "P", "B", 50, "2026-01-02")]
    history = make_history(rows)
    change = stats.history_change(history).set_index("store_name")
    assert change.loc["A", "change_pct"] == pytest.approx(-10)
    by_store = stats.stats_by_group(history, "store_name").set_index("store_name")
    assert by_store.loc["A", "mean"] == 95 and by_store.loc["A", "count"] == 2


def test_alert_best_prices():
    latest = make_history([(1, 1, "P", "A", 120, "2026-01-01"), (1, 2, "P", "B", 100, "2026-01-01")])
    alerts = pd.DataFrame({"id": [1, 2, 3], "product_id": [1, 1, 9], "store_id": [1.0, None, None]})
    best = stats.alert_best_prices(alerts, latest)
    assert best.loc[1, "best_price"] == 120 and best.loc[1, "best_store"] == "A"
    assert best.loc[2, "best_price"] == 100 and best.loc[2, "best_store"] == "B"
    assert pd.isna(best.loc[3, "best_price"])


def test_outlier_type_high_and_low():
    prices = [100, 101, 99, 100, 100, 900, 5]
    rows = [(1, 1, "P", "A", p, f"2026-01-{i + 1:02d}") for i, p in enumerate(prices)]
    result = stats.find_outliers(make_history(rows), method="iqr")
    kinds = dict(zip(result["price"], result["outlier_type"]))
    assert kinds[900] == "Giá cao" and kinds[5] == "Giá thấp"
    assert kinds[100] == ""


def test_cross_store_outliers():
    rows = [
        (1, 1, "P1", "A", 100, "2026-01-01"), (1, 2, "P1", "B", 105, "2026-01-01"), (1, 3, "P1", "C", 160, "2026-01-01"),
        (2, 1, "P2", "A", 50, "2026-01-01"), (2, 2, "P2", "B", 500, "2026-01-01"),  # chỉ 2 cửa hàng nên bị bỏ qua
    ]
    table = stats.cross_store_table(make_history(rows), threshold_pct=30)
    assert set(table["product_name"]) == {"P1"}
    flagged = table[table["is_outlier"]]
    assert flagged["store_name"].tolist() == ["C"] and flagged.iloc[0]["outlier_type"] == "Giá cao"
    assert table.set_index("store_name").loc["C", "deviation_pct"] == pytest.approx((160 - 105) / 105 * 100)

    low = stats.cross_store_table(make_history([
        (1, 1, "P1", "A", 100, "2026-01-01"), (1, 2, "P1", "B", 105, "2026-01-01"), (1, 3, "P1", "C", 40, "2026-01-01")]))
    assert low[low["is_outlier"]].iloc[0]["outlier_type"] == "Giá thấp"
    assert stats.cross_store_table(make_history([])).empty
