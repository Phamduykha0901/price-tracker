import pandas as pd
import streamlit as st

from database import crud
from processing import stats
from views.helpers import badge, empty_state, flash, metric_card, money, page_header, product_labels, show_flash

STATUS_TEXT = {"active": "Đang theo dõi", "triggered": "Đã đạt mục tiêu", "cancelled": "Đã hủy"}
STATUS_BADGE = {"active": "warning", "triggered": "success", "cancelled": "muted"}


def render():
    page_header("notifications_active", "Cảnh báo giá",
                "Đặt giá mục tiêu và được báo khi giá hiện tại thấp hơn hoặc bằng mục tiêu.")
    show_flash()

    # mở trang là kiểm tra lại cảnh báo luôn
    for item in crud.check_alerts():
        st.warning(f"{item['product_name']} đang có giá {money(item['price'])} tại {item['store_name']}, "
                   f"thấp hơn hoặc bằng mục tiêu {money(item['target_price'])}")

    all_alerts = crud.get_alerts()
    if not all_alerts.empty:
        counts = all_alerts["status"].value_counts()
        col1, col2, col3 = st.columns(3)
        with col1:
            metric_card("Đang theo dõi", int(counts.get("active", 0)))
        with col2:
            metric_card("Đã đạt mục tiêu", int(counts.get("triggered", 0)))
        with col3:
            metric_card("Đã hủy", int(counts.get("cancelled", 0)))

    add_form()
    st.subheader("Danh sách cảnh báo")
    show_alert_list(all_alerts)


def add_form():
    products = crud.get_products()
    if products.empty:
        empty_state(
            "notifications_active", "Chưa thể đặt cảnh báo",
            "Cần có sản phẩm trước khi đặt giá mục tiêu.",
            steps=["Thêm sản phẩm ở trang **Quản lý sản phẩm** hoặc nhập file ở trang **Thu thập dữ liệu**.",
                   "Quay lại đây để đặt cảnh báo."],
            button=("Đi tới Quản lý sản phẩm", "Quản lý sản phẩm"),
        )
        return
    labels = product_labels(products)
    stores = crud.get_stores()
    store_names = {0: "Tất cả cửa hàng"}
    store_names.update(dict(zip(stores["id"], stores["name"])))

    with st.form("add_alert", clear_on_submit=True, border=True):
        st.markdown("**Đặt cảnh báo mới**")
        col1, col2, col3 = st.columns(3)
        product_id = col1.selectbox("Sản phẩm", list(labels.keys()), format_func=lambda i: labels[i])
        store_id = col2.selectbox("Cửa hàng", list(store_names.keys()), format_func=lambda i: store_names[i])
        target = col3.number_input("Giá mục tiêu (đ)", min_value=0.0, step=1000.0, format="%.0f")
        submitted = st.form_submit_button("Đặt cảnh báo", type="primary", icon=":material/add_alert:")
    if submitted:
        try:
            crud.add_alert(product_id, target, store_id or None)
        except ValueError as e:
            st.error(str(e))
        else:
            flash("success", "Đã đặt cảnh báo")
            st.rerun()


def show_alert_list(all_alerts):
    if all_alerts.empty:
        empty_state("notifications_off", "Chưa có cảnh báo nào",
                    "Đặt giá mục tiêu ở biểu mẫu phía trên, hệ thống sẽ báo khi giá xuống bằng hoặc thấp hơn mục tiêu.")
        return

    status_filter = st.selectbox("Lọc theo trạng thái", ["Tất cả"] + list(STATUS_TEXT.values()))
    alerts = all_alerts.copy()
    for key, text in STATUS_TEXT.items():
        if text == status_filter:
            alerts = alerts[alerts["status"] == key]
    if alerts.empty:
        st.caption("Không có cảnh báo nào ở trạng thái này.")
        return

    best = stats.alert_best_prices(all_alerts, crud.get_latest_prices())
    for _, alert in alerts.iterrows():
        alert_id = int(alert["id"])
        current = best.loc[alert_id, "best_price"]
        store = alert["store_name"] if pd.notna(alert["store_name"]) else "Tất cả cửa hàng"
        with st.container(border=True):
            col1, col2, col3, col4 = st.columns([3, 2, 2, 3])
            col1.markdown(f"**{alert['product_name']}**")
            col1.caption(store)
            col2.caption("Giá mục tiêu")
            col2.markdown(f"**{money(alert['target_price'])}**")
            col3.caption("Giá hiện tại")
            col3.markdown(f"**{money(current)}**")
            col4.markdown(badge(STATUS_TEXT[alert["status"]], STATUS_BADGE[alert["status"]]), unsafe_allow_html=True)
            if alert["status"] == "triggered" and pd.notna(alert["triggered_at"]):
                col4.caption(f"Đạt giá lúc {alert['triggered_at'][8:10]}/{alert['triggered_at'][5:7]}/"
                             f"{alert['triggered_at'][:4]} {alert['triggered_at'][11:16]}")

            btn1, btn2, btn3, _ = st.columns([1.1, 0.8, 1.3, 3])
            if alert["status"] == "active":
                if btn1.button("Hủy theo dõi", key=f"cancel_{alert_id}", icon=":material/notifications_off:"):
                    crud.set_alert_status(alert_id, "cancelled")
                    flash("success", "Đã hủy cảnh báo")
                    st.rerun()
            elif btn1.button("Theo dõi lại", key=f"reactivate_{alert_id}", icon=":material/refresh:"):
                crud.set_alert_status(alert_id, "active")
                flash("success", "Đã bật theo dõi lại")
                st.rerun()
            if btn2.button("Xóa", key=f"delete_{alert_id}", icon=":material/delete:"):
                crud.delete_alert(alert_id)
                flash("success", "Đã xóa cảnh báo")
                st.rerun()
            with btn3.popover("Sửa mục tiêu", icon=":material/edit:"):
                new_target = st.number_input("Giá mục tiêu mới (đ)", min_value=0.0, step=1000.0, format="%.0f",
                                             value=float(alert["target_price"]), key=f"target_{alert_id}")
                if st.button("Lưu", key=f"save_target_{alert_id}", type="primary"):
                    try:
                        crud.update_alert(alert_id, new_target)
                    except ValueError as e:
                        st.error(str(e))
                    else:
                        flash("success", "Đã cập nhật giá mục tiêu")
                        st.rerun()
