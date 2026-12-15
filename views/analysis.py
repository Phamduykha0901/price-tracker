import streamlit as st

from database import crud
from processing import stats
from views.helpers import empty_state, metric_card, page_header, show_chart, show_table
from visualization import charts


def render():
    page_header("analytics", "Phân tích dữ liệu",
                "Thống kê giá, xu hướng biến động và phát hiện giá bất thường.")
    history = crud.get_price_history()
    if history.empty:
        empty_state(
            "analytics", "Chưa có dữ liệu để phân tích",
            "Các thống kê cần có lịch sử giá. Để phát hiện giá bất thường, mỗi cặp sản phẩm - cửa hàng "
            "nên có từ 4 lần ghi giá trở lên.",
            steps=["Vào trang **Thu thập dữ liệu** để nhập giá.", "Quay lại đây để xem thống kê."],
            button=("Đi tới Thu thập dữ liệu", "Thu thập dữ liệu"),
        )
        return

    tab_product, tab_store, tab_trend, tab_outlier = st.tabs(
        ["Theo sản phẩm", "Theo cửa hàng", "Xu hướng", "Giá bất thường"]
    )

    with tab_product:
        st.caption("Thống kê trên toàn bộ lịch sử giá của từng sản phẩm.")
        show_table(stats.stats_by_group(history, "product_name"))

    with tab_store:
        st.caption("Thống kê trên toàn bộ lịch sử giá của từng cửa hàng.")
        show_table(stats.stats_by_group(history, "store_name"))
        with st.container(border=True):
            show_chart(charts.box_by_store(history))

    with tab_trend:
        st.caption("Xu hướng tính bằng đường hồi quy tuyến tính trên các lần ghi giá "
                   "(cần ít nhất 3 lần ghi). Thay đổi dưới 2% được xem là ổn định.")
        show_table(stats.trend_table(history))

    with tab_outlier:
        outlier_tab(history)


def outlier_tab(history):
    mode = st.radio("Cách phát hiện", ["Giữa các cửa hàng", "Theo thời gian"], horizontal=True)
    if mode == "Giữa các cửa hàng":
        store_outlier_view()
    else:
        time_outlier_view(history)


def store_outlier_view():
    latest = crud.get_latest_prices()
    with st.container(border=True):
        col1, col2 = st.columns(2)
        threshold = col1.number_input("Ngưỡng lệch so với trung vị (%)", min_value=5, max_value=200, value=30, step=5)
        min_stores = col2.number_input("Số cửa hàng tối thiểu của một sản phẩm", min_value=3, max_value=10, value=3)
    st.caption("So giá mới nhất của từng cửa hàng với trung vị giá của cùng sản phẩm. Chỉ xét sản phẩm có đủ số "
               "cửa hàng tối thiểu, vì với 2 cửa hàng thì không biết cửa hàng nào mới là bất thường.")

    table = stats.cross_store_table(latest, threshold, min_stores)
    if table.empty:
        st.info("Chưa có sản phẩm nào đủ số cửa hàng để so sánh.")
        return
    flagged = table[table["is_outlier"]]
    col1, col2, _ = st.columns([1, 1, 2])
    with col1:
        metric_card("Số sản phẩm được xét", table["product_name"].nunique())
    with col2:
        metric_card("Số giá bất thường", len(flagged))
    with st.container(border=True):
        show_chart(charts.deviation_chart(table, threshold))
    if flagged.empty:
        st.success("Không có cửa hàng nào lệch quá ngưỡng so với trung vị.")
    else:
        show_table(flagged, ["product_name", "store_name", "price", "median_price", "deviation_pct",
                             "outlier_type", "collected_at"])


def time_outlier_view(history):
    with st.container(border=True):
        col1, col2, col3 = st.columns(3)
        names = ["Tất cả sản phẩm"] + sorted(history["product_name"].unique())
        chosen = col1.selectbox("Sản phẩm", names)
        method = col2.radio("Phương pháp", ["IQR", "Z-score"], horizontal=True)
        if method == "IQR":
            param = col3.number_input("Hệ số k", min_value=0.5, max_value=5.0, value=1.5, step=0.5)
        else:
            param = col3.number_input("Ngưỡng Z", min_value=1.0, max_value=5.0, value=3.0, step=0.5)
    if method == "Z-score":
        st.caption("Với ít điểm dữ liệu, Z-score khó vượt ngưỡng 3 (cần khoảng 11 điểm trở lên). "
                   "Có thể hạ ngưỡng xuống 2 hoặc dùng IQR.")
    st.caption("Giá bất thường được tính riêng cho từng cặp sản phẩm - cửa hàng, cần ít nhất 4 lần ghi giá.")

    data = history if chosen == "Tất cả sản phẩm" else history[history["product_name"] == chosen]
    flagged = stats.find_outliers(data, "iqr" if method == "IQR" else "zscore", param)
    outliers = flagged[flagged["is_outlier"]]

    col1, col2, _ = st.columns([1, 1, 2])
    with col1:
        metric_card("Số giá bất thường", len(outliers))
    with col2:
        metric_card("Tổng số lần ghi giá", len(flagged))
    with st.container(border=True):
        show_chart(charts.outlier_chart(flagged))
    if outliers.empty:
        st.success("Không phát hiện giá bất thường.")
    else:
        show_table(outliers, ["product_name", "store_name", "price", "collected_at", "outlier_type"])
