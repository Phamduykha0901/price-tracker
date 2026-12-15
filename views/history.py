import streamlit as st

from database import crud
from processing import stats
from views.helpers import (empty_state, flash, metric_card, money, page_header, percent, product_labels,
                           show_chart, show_flash, show_table)
from visualization import charts


def render():
    page_header("show_chart", "Lịch sử giá", "Theo dõi biến động giá theo thời gian và mức tăng giảm.")
    show_flash()
    products = crud.get_products()
    products = products[products["price_records"] > 0]
    if products.empty:
        empty_state(
            "show_chart", "Chưa có lịch sử giá",
            "Biểu đồ biến động giá cần ít nhất vài lần ghi giá theo thời gian.",
            steps=["Vào trang **Thu thập dữ liệu** để nhập giá.",
                   "Nhập giá ở nhiều thời điểm khác nhau để thấy đường biến động."],
            button=("Đi tới Thu thập dữ liệu", "Thu thập dữ liệu"),
        )
        return

    labels = product_labels(products)
    full_history = None
    with st.container(border=True):
        col0, col1, col2 = st.columns([2, 2, 2])
        product_id = col0.selectbox("Sản phẩm", list(labels.keys()), format_func=lambda i: labels[i])
        full_history = crud.get_price_history(product_id=product_id)
        store_names = dict(zip(full_history["store_id"], full_history["store_name"]))
        chosen_stores = col1.multiselect("Cửa hàng", list(store_names.keys()), default=list(store_names.keys()),
                                         format_func=lambda i: store_names[i], placeholder="Chọn cửa hàng")
        min_date = full_history["collected_at"].min().date()
        max_date = full_history["collected_at"].max().date()
        date_range = col2.date_input("Khoảng thời gian", value=(min_date, max_date), format="DD/MM/YYYY")

    if len(date_range) != 2:
        st.info("Chọn cả ngày bắt đầu và ngày kết thúc.")
        return
    if not chosen_stores:
        st.warning("Chọn ít nhất một cửa hàng.")
        return

    history = crud.get_price_history(product_id=product_id, store_ids=chosen_stores,
                                     start=date_range[0], end=date_range[1])
    if history.empty:
        st.warning("Không có dữ liệu trong khoảng thời gian này.")
        return

    # % tăng giảm từng cửa hàng
    change = stats.history_change(history)
    columns = st.columns(min(len(change), 4))
    for i, (_, row) in enumerate(change.iterrows()):
        with columns[i % len(columns)]:
            changed = abs(row["change_pct"]) >= 0.05
            metric_card(row["store_name"], money(row["last_price"]),
                        f"Giá đầu kỳ: {money(row['first_price'])}" if changed else "Không đổi trong khoảng đã chọn",
                        delta=percent(row["change_pct"]) if changed else None, delta_color="inverse")

    with st.container(border=True):
        show_chart(charts.price_line(history, title=f"Giá của {labels[product_id]}"))

    st.subheader("Các lần ghi giá")
    show_table(history, ["id", "store_name", "price", "collected_at", "source"])
    edit_record(history)


def edit_record(history):
    with st.expander("Sửa / xóa một lần ghi giá"):
        rows = {int(r["id"]): f"{r['collected_at']:%d/%m/%Y %H:%M} - {r['store_name']} - {money(r['price'])}"
                for _, r in history.iterrows()}
        record_id = st.selectbox("Chọn bản ghi", list(rows.keys()), format_func=lambda i: rows[i])
        current_price = float(history[history["id"] == record_id].iloc[0]["price"])
        new_price = st.number_input("Giá mới (₫)", min_value=0.0, value=current_price, step=1000.0)

        col1, col2, _ = st.columns([1, 1, 3])
        if col1.button("Cập nhật giá", type="primary", icon=":material/edit:"):
            try:
                crud.update_price(record_id, new_price)
            except ValueError as e:
                st.error(str(e))
            else:
                flash("success", "Đã cập nhật giá")
                st.rerun()
        if col2.button("Xóa bản ghi", icon=":material/delete:"):
            crud.delete_price(record_id)
            flash("success", "Đã xóa bản ghi")
            st.rerun()
