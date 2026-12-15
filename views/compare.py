import streamlit as st

from database import crud
from processing import stats
from views.helpers import (badge, empty_state, metric_card, money, page_header, product_labels, show_chart,
                           show_table)
from visualization import charts


def render():
    page_header("compare_arrows", "So sánh giá", "So sánh giá của cùng một sản phẩm giữa các cửa hàng.")
    latest = crud.get_latest_prices()
    if latest.empty:
        empty_state(
            "compare_arrows", "Chưa có dữ liệu để so sánh",
            "Cần có giá của sản phẩm ở ít nhất 2 cửa hàng.",
            steps=["Vào trang **Thu thập dữ liệu** và nhập giá của cùng một sản phẩm ở nhiều cửa hàng.",
                   "Quay lại đây để xem cửa hàng nào rẻ nhất."],
            button=("Đi tới Thu thập dữ liệu", "Thu thập dữ liệu"),
        )
        return

    tab_one, tab_all = st.tabs(["Một sản phẩm", "Tất cả sản phẩm"])

    with tab_one:
        products = crud.get_products()
        products = products[products["price_records"] > 0]
        labels = product_labels(products)
        product_id = st.selectbox("Chọn sản phẩm", list(labels.keys()), format_func=lambda i: labels[i])

        table = stats.compare_table(latest[latest["product_id"] == product_id])
        if len(table) < 2:
            st.warning("Sản phẩm này mới có giá ở 1 cửa hàng nên chưa so sánh được.")
        lowest, highest = table.iloc[0], table.iloc[-1]
        diff = highest["price"] - lowest["price"]
        cheapest_names = ", ".join(table[table["price"] == lowest["price"]]["store_name"])
        priciest_names = ", ".join(table[table["price"] == highest["price"]]["store_name"])
        all_equal = len(table) > 1 and diff == 0

        # khung cửa hàng rẻ nhất (nếu mọi cửa hàng cùng giá thì không có cửa hàng nào rẻ hơn)
        with st.container(border=True):
            if all_equal:
                st.markdown(badge(f"Cả {len(table)} cửa hàng cùng giá", "info"), unsafe_allow_html=True)
            else:
                st.markdown(badge("Rẻ nhất", "success"), unsafe_allow_html=True)
            col1, col2 = st.columns([2, 1])
            col1.markdown(f"### {'Không cửa hàng nào rẻ hơn' if all_equal else cheapest_names}")
            col2.markdown(f"### {money(lowest['price'])}")

        col1, col2, col3 = st.columns(3)
        with col1:
            metric_card("Giá thấp nhất", money(lowest["price"]), cheapest_names)
        with col2:
            metric_card("Giá cao nhất", money(highest["price"]), priciest_names)
        with col3:
            note = f"{diff / lowest['price'] * 100:.1f}% so với giá thấp nhất" if lowest["price"] > 0 else None
            metric_card("Chênh lệch", money(diff), note)

        with st.container(border=True):
            st.markdown("**Bảng giá (tăng dần)**")
            show_table(table, ["store_name", "price", "diff", "diff_pct", "collected_at"],
                       highlight_min=None if all_equal else "price")
        with st.container(border=True):
            show_chart(charts.compare_bar(table))

    with tab_all:
        overview = stats.compare_all(latest).sort_values("diff_pct", ascending=False)
        st.caption("Sắp xếp theo mức chênh lệch giảm dần. Sản phẩm chỉ có 1 cửa hàng sẽ có chênh lệch bằng 0.")
        show_table(overview)
