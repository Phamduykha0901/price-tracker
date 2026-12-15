import streamlit as st

from database import crud
from processing import stats
from views.helpers import empty_state, metric_card, money, page_header, show_chart, show_table
from visualization import charts


def render():
    page_header("dashboard", "Dashboard", "Tổng quan số liệu giá và biến động mới nhất.")
    counts = crud.get_counts()
    latest = crud.get_latest_prices()

    if latest.empty:
        col1, col2, col3 = st.columns(3)
        with col1:
            metric_card("Tổng số sản phẩm", counts["products"])
        with col2:
            metric_card("Tổng số cửa hàng", counts["stores"])
        with col3:
            metric_card("Số lần ghi giá", counts["price_records"])
        empty_state(
            "inbox", "Chưa có dữ liệu giá",
            "Dashboard sẽ hiển thị số liệu và biểu đồ khi hệ thống có lịch sử giá.",
            steps=[
                "Thêm cửa hàng và sản phẩm ở trang **Quản lý sản phẩm** (hoặc để hệ thống tự tạo khi nhập file).",
                "Vào trang **Thu thập dữ liệu** để nhập file CSV/Excel, cập nhật giá thủ công hoặc lấy giá từ web.",
                "Quay lại đây để xem thống kê và biểu đồ.",
            ],
            button=("Đi tới Thu thập dữ liệu", "Thu thập dữ liệu"),
        )
        return

    summary = stats.summary_stats(latest["price"])
    cheapest = latest.loc[latest["price"].idxmin()]
    priciest = latest.loc[latest["price"].idxmax()]

    col1, col2, col3 = st.columns(3)
    with col1:
        metric_card("Tổng số sản phẩm", counts["products"])
    with col2:
        metric_card("Tổng số cửa hàng", counts["stores"])
    with col3:
        metric_card("Số lần ghi giá", counts["price_records"])

    col4, col5, col6 = st.columns(3)
    with col4:
        metric_card("Giá trung bình", money(round(summary["mean"])), "Tính theo giá mới nhất")
    with col5:
        metric_card("Giá thấp nhất", money(summary["min"]), f"{cheapest['product_name']} - {cheapest['store_name']}")
    with col6:
        metric_card("Giá cao nhất", money(summary["max"]), f"{priciest['product_name']} - {priciest['store_name']}")

    st.subheader("Sản phẩm giảm giá nhiều nhất")
    discounts = stats.biggest_discounts(crud.get_price_history())
    with st.container(border=True):
        if discounts.empty:
            st.write("Chưa có sản phẩm nào giảm giá giữa hai lần ghi giá gần nhất.")
        else:
            top = discounts.iloc[0]
            left, right = st.columns([1, 2])
            with left:
                st.metric(f"{top['product_name']} ({top['store_name']})", money(top["price"]),
                          delta=f"{top['change_pct']:.1f}%", delta_color="inverse")
                st.caption(f"Giá trước đó: {money(top['prev_price'])}")
            with right:
                show_table(discounts.head(5))

    st.subheader("Thống kê giá")
    left, right = st.columns(2)
    with left.container(border=True):
        show_chart(charts.price_histogram(latest))
    with right.container(border=True):
        show_chart(charts.avg_price_by_store(latest))
