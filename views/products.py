import streamlit as st

from database import crud
from views.helpers import empty_state, flash, page_header, product_labels, show_flash, show_table


def render():
    page_header("inventory_2", "Quản lý sản phẩm", "Thêm, sửa, xóa và tìm kiếm sản phẩm; quản lý danh sách cửa hàng.")
    show_flash()
    tab_list, tab_add, tab_edit, tab_store = st.tabs(
        ["Danh sách sản phẩm", "Thêm sản phẩm", "Sửa / xóa", "Cửa hàng"]
    )
    with tab_list:
        show_list()
    with tab_add:
        show_add_form()
    with tab_edit:
        show_edit_form()
    with tab_store:
        show_stores()


def show_list():
    if crud.get_counts()["products"] == 0:
        empty_state(
            "inventory_2", "Chưa có sản phẩm nào",
            "Danh sách sản phẩm đang trống.",
            steps=["Mở tab **Thêm sản phẩm** để thêm từng sản phẩm.",
                   "Hoặc nhập file CSV/Excel ở trang **Thu thập dữ liệu**, sản phẩm sẽ được tạo tự động."],
            button=("Đi tới Thu thập dữ liệu", "Thu thập dữ liệu"),
        )
        return

    with st.container(border=True):
        col1, col2, col3 = st.columns([2, 1, 1])
        keyword = col1.text_input("Tìm theo tên", placeholder="Nhập một phần tên sản phẩm")
        brand = col2.selectbox("Thương hiệu", ["Tất cả"] + crud.get_brands())
        category = col3.selectbox("Danh mục", ["Tất cả"] + crud.get_categories())

    products = crud.get_products(
        keyword=keyword,
        brand="" if brand == "Tất cả" else brand,
        category="" if category == "Tất cả" else category,
    )
    st.caption(f"Có {len(products)} sản phẩm")
    if products.empty:
        st.info("Không có sản phẩm nào khớp với bộ lọc.")
    else:
        show_table(products, ["id", "name", "brand", "category", "price_records", "created_at"])


def show_add_form():
    left, right = st.columns([3, 2])
    with left:
        with st.form("add_product", clear_on_submit=True, border=True):
            st.markdown("**Thông tin sản phẩm**")
            name = st.text_input("Tên sản phẩm")
            col1, col2 = st.columns(2)
            brand = col1.text_input("Thương hiệu")
            category = col2.text_input("Danh mục")
            submitted = st.form_submit_button("Lưu sản phẩm", type="primary", icon=":material/save:")
    with right:
        with st.container(border=True):
            st.markdown("**Lưu ý**")
            st.caption("Tên sản phẩm là bắt buộc. Hai sản phẩm không được trùng cả tên lẫn thương hiệu. "
                       "Sau khi thêm, vào trang Thu thập dữ liệu để nhập giá.")
    if submitted:
        try:
            crud.add_product(name, brand, category)
        except ValueError as e:
            st.error(str(e))
        else:
            flash("success", "Đã lưu sản phẩm")
            st.rerun()


def show_edit_form():
    products = crud.get_products()
    if products.empty:
        st.info("Chưa có sản phẩm để sửa.")
        return
    labels = product_labels(products)
    product_id = st.selectbox("Chọn sản phẩm", list(labels.keys()), format_func=lambda i: labels[i], key="edit_product")
    current = products[products["id"] == product_id].iloc[0]

    with st.form(f"edit_product_{product_id}", border=True):
        name = st.text_input("Tên sản phẩm", value=current["name"])
        col1, col2 = st.columns(2)
        brand = col1.text_input("Thương hiệu", value=current["brand"])
        category = col2.text_input("Danh mục", value=current["category"])
        saved = st.form_submit_button("Cập nhật", type="primary", icon=":material/edit:")
    if saved:
        try:
            crud.update_product(product_id, name, brand, category)
        except ValueError as e:
            st.error(str(e))
        else:
            flash("success", "Đã cập nhật sản phẩm")
            st.rerun()

    with st.expander("Xóa sản phẩm"):
        st.write("Xóa sản phẩm sẽ xóa luôn lịch sử giá và cảnh báo của sản phẩm đó.")
        confirm = st.checkbox("Tôi chắc chắn muốn xóa", key=f"confirm_delete_{product_id}")
        if st.button("Xóa sản phẩm", disabled=not confirm, icon=":material/delete:"):
            try:
                crud.delete_product(product_id)
            except ValueError as e:
                st.error(str(e))
            else:
                flash("success", "Đã xóa sản phẩm")
                st.rerun()


def show_stores():
    stores = crud.get_stores()
    left, right = st.columns([3, 2])
    with left:
        if stores.empty:
            empty_state("storefront", "Chưa có cửa hàng nào",
                        "Thêm cửa hàng ở khung bên cạnh. Cửa hàng cũng được tự tạo khi nhập file.")
        else:
            show_table(stores, ["id", "name", "website", "price_records"])
    with right:
        with st.form("add_store", clear_on_submit=True, border=True):
            st.markdown("**Thêm cửa hàng**")
            name = st.text_input("Tên cửa hàng")
            website = st.text_input("Website (không bắt buộc)")
            submitted = st.form_submit_button("Lưu cửa hàng", type="primary", icon=":material/save:")
    if submitted:
        try:
            crud.add_store(name, website)
        except ValueError as e:
            st.error(str(e))
        else:
            flash("success", "Đã lưu cửa hàng")
            st.rerun()

    if stores.empty:
        return
    st.subheader("Sửa / xóa cửa hàng")
    store_names = dict(zip(stores["id"], stores["name"]))
    store_id = st.selectbox("Chọn cửa hàng", list(store_names.keys()), format_func=lambda i: store_names[i])
    current = stores[stores["id"] == store_id].iloc[0]
    with st.form(f"edit_store_{store_id}", border=True):
        col1, col2 = st.columns(2)
        new_name = col1.text_input("Tên cửa hàng", value=current["name"])
        new_website = col2.text_input("Website", value=current["website"])
        saved = st.form_submit_button("Cập nhật cửa hàng", type="primary", icon=":material/edit:")
    if saved:
        try:
            crud.update_store(store_id, new_name, new_website)
        except ValueError as e:
            st.error(str(e))
        else:
            flash("success", "Đã cập nhật cửa hàng")
            st.rerun()

    with st.expander("Xóa cửa hàng"):
        st.write("Xóa cửa hàng sẽ xóa luôn lịch sử giá của cửa hàng đó.")
        confirm = st.checkbox("Tôi chắc chắn muốn xóa cửa hàng", key=f"confirm_delete_store_{store_id}")
        if st.button("Xóa cửa hàng", disabled=not confirm, icon=":material/delete:"):
            try:
                crud.delete_store(store_id)
            except ValueError as e:
                st.error(str(e))
            else:
                flash("success", "Đã xóa cửa hàng")
                st.rerun()
