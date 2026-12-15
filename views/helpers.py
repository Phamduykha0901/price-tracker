import pandas as pd
import streamlit as st

# tên cột hiển thị trên bảng
COLUMN_NAMES = {
    "id": "ID",
    "name": "Tên",
    "brand": "Thương hiệu",
    "category": "Danh mục",
    "website": "Website",
    "created_at": "Ngày tạo",
    "price_records": "Số lần ghi giá",
    "product_name": "Sản phẩm",
    "store_name": "Cửa hàng",
    "price": "Giá",
    "collected_at": "Thời gian",
    "source": "Nguồn",
    "prev_price": "Giá trước",
    "change_pct": "% thay đổi",
    "change": "Thay đổi",
    "first_price": "Giá đầu",
    "last_price": "Giá cuối",
    "records": "Số bản ghi",
    "count": "Số lượng",
    "mean": "Trung bình",
    "median": "Trung vị",
    "min": "Thấp nhất",
    "max": "Cao nhất",
    "std": "Độ lệch chuẩn",
    "diff": "Chênh lệch",
    "diff_pct": "Chênh lệch (%)",
    "store_count": "Số cửa hàng",
    "min_price": "Giá thấp nhất",
    "max_price": "Giá cao nhất",
    "cheapest_store": "Cửa hàng rẻ nhất",
    "trend": "Xu hướng",
    "target_price": "Giá mục tiêu",
    "current_price": "Giá hiện tại",
    "status": "Trạng thái",
    "triggered_at": "Thời điểm đạt giá",
    "outlier_type": "Loại bất thường",
    "median_price": "Trung vị giá",
    "deviation_pct": "Lệch so với trung vị",
}

MONEY_COLUMNS = {"median_price", "price", "prev_price", "first_price", "last_price", "change", "mean", "median", "min", "max",
                 "std", "diff", "min_price", "max_price", "target_price", "current_price"}
PERCENT_COLUMNS = {"change_pct", "diff_pct", "deviation_pct"}
TIME_COLUMNS = {"collected_at", "created_at", "triggered_at"}
SOURCE_NAMES = {"file": "File", "manual": "Thủ công", "web": "Web / API"}


def money(value):
    if value is None or pd.isna(value):
        return "-"
    if float(value) == int(value):
        return f"{int(value):,}".replace(",", ".") + " ₫"
    return f"{value:,.2f}".replace(",", "#").replace(".", ",").replace("#", ".") + " ₫"


def percent(value):
    return "-" if value is None or pd.isna(value) else f"{value:+.1f}%".replace(".", ",")


def time_text(value):
    return "-" if value is None or pd.isna(value) else pd.Timestamp(value).strftime("%d/%m/%Y %H:%M")


def show_table(df, columns=None, highlight_min=None):
    data = (df[columns] if columns else df).copy().reset_index(drop=True)
    if "source" in data.columns:
        data["source"] = data["source"].map(SOURCE_NAMES).fillna(data["source"])
    config, formats = {}, {}
    for col in data.columns:
        label = COLUMN_NAMES.get(col, col)
        if col in TIME_COLUMNS:
            data[col] = pd.to_datetime(data[col], errors="coerce")
            formats[col] = time_text
            config[col] = st.column_config.DatetimeColumn(label, format="DD/MM/YYYY HH:mm")
        elif col in MONEY_COLUMNS:
            formats[col] = money
            config[col] = st.column_config.NumberColumn(label)
        elif col in PERCENT_COLUMNS:
            formats[col] = percent
            config[col] = st.column_config.NumberColumn(label)
        elif pd.api.types.is_numeric_dtype(data[col]):
            config[col] = st.column_config.NumberColumn(label, format="%d")
        else:
            config[col] = st.column_config.TextColumn(label)

    # ô trống (ví dụ độ lệch chuẩn khi chỉ có 1 giá) hiện "-" thay vì None
    for col in [c for c in formats if c not in TIME_COLUMNS and data[c].isna().any()]:
        data[col] = data[col].map(formats.pop(col))
        config[col] = st.column_config.TextColumn(COLUMN_NAMES.get(col, col))

    styled = data.style.format(formats)
    if highlight_min and len(data) > 0:
        lowest = data[highlight_min].min()
        styled = styled.apply(
            lambda row: ["background-color: #e6f4f1; font-weight: 600" if row[highlight_min] == lowest else ""
                         for _ in row],
            axis=1,
        )
    st.dataframe(styled, column_config=config, hide_index=True)


def show_chart(fig):
    # theme=None thì mới dùng template trong charts.py
    st.plotly_chart(fig, theme=None)


def page_header(icon, title, description):
    st.title(f":material/{icon}: {title}")
    st.caption(description)


def metric_card(label, value, note=None, delta=None, delta_color="normal"):
    with st.container(border=True):
        st.metric(label, value, delta=delta, delta_color=delta_color)
        st.caption(note or "\u00a0")


def badge(text, kind="info"):
    return f'<span class="badge badge-{kind}">{text}</span>'


def go_to(page):
    # dùng cho on_click để chuyển trang
    st.session_state["nav_page"] = page


def empty_state(icon, title, text, steps=None, button=None, key=None):
    with st.container(border=True):
        st.markdown(f"#### :material/{icon}: {title}")
        st.write(text)
        if steps:
            st.markdown("\n".join(f"{i}. {step}" for i, step in enumerate(steps, 1)))
        if button:
            label, page = button
            st.button(label, key=key or f"goto_{page}_{title}", on_click=go_to, args=(page,), type="primary")


def product_labels(products):
    # id -> "Tên (Thương hiệu)" cho selectbox
    labels = {}
    for _, row in products.iterrows():
        label = row["name"]
        if row["brand"]:
            label += f" ({row['brand']})"
        labels[int(row["id"])] = label
    return labels


def flash(kind, message):
    # lưu lại để hiện sau st.rerun
    st.session_state["flash"] = (kind, message)


def show_flash():
    # st.empty giữ chỗ cố định, nếu chèn thêm thông báo thì các tab bên dưới bị nhảy về tab đầu
    slot = st.empty()
    if "flash" in st.session_state:
        kind, message = st.session_state.pop("flash")
        getattr(slot, kind)(message)