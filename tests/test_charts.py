import pandas as pd
import plotly.graph_objects as go

from processing import stats
from visualization import charts


def make_data():
    df = pd.DataFrame({
        "product_id": [1, 1, 1, 1],
        "store_id": [1, 1, 2, 2],
        "product_name": ["P"] * 4,
        "store_name": ["A", "A", "B", "B"],
        "price": [100.0, 110.0, 120.0, 90.0],
        "collected_at": pd.to_datetime(["2026-01-01", "2026-01-02", "2026-01-01", "2026-01-02"]),
    })
    return df


def test_all_charts_return_figures():
    df = make_data()
    compare = stats.compare_table(df)
    flagged = stats.find_outliers(df)
    figures = [
        charts.price_histogram(df), charts.avg_price_by_store(df), charts.compare_bar(compare),
        charts.price_line(df), charts.box_by_store(df), charts.outlier_chart(flagged),
    ]
    assert all(isinstance(f, go.Figure) for f in figures)


def test_compare_bar_same_price_has_no_cheapest():
    df = pd.DataFrame({"store_name": ["A", "B"], "price": [229000.0, 229000.0]})
    fig = charts.compare_bar(df)
    assert [t.name for t in fig.data] == ["Cùng giá"]


def test_deviation_chart():
    rows = pd.DataFrame({
        "product_id": [1, 1, 1], "store_id": [1, 2, 3], "product_name": ["P"] * 3, "store_name": ["A", "B", "C"],
        "price": [100.0, 105.0, 160.0], "collected_at": pd.to_datetime(["2026-01-01"] * 3),
    })
    table = stats.cross_store_table(rows)
    fig = charts.deviation_chart(table)
    assert isinstance(fig, go.Figure) and len(fig.data) >= 1
