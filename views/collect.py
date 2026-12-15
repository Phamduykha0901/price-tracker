from datetime import datetime
from pathlib import Path

import pandas as pd
import streamlit as st

from collectors import api_collector, file_importer, web_scraper
from database import crud
from processing.cleaning import TIME_FORMAT, parse_datetime, parse_price
from views.helpers import empty_state, flash, page_header, product_labels, show_flash, show_table

TEMPLATE_PATH = Path(__file__).resolve().parent.parent / "data" / "sample_template.csv"

# mô tả cột cho người dùng
COLUMN_GUIDE = pd.DataFrame([
    ("product_name", "Bắt buộc", "Tên sản phẩm", "Chữ, tối đa 200 ký tự"),
    ("store_name", "Bắt buộc", "Tên cửa hàng (chưa có sẽ được tự tạo)", "Chữ, tối đa 100 ký tự"),
    ("price", "Bắt buộc", "Giá sản phẩm, phải lớn hơn 0", "1250000 hoặc 1.250.000 hoặc 1.250.000đ"),
    ("brand", "Không bắt buộc", "Thương hiệu", "Chữ"),
    ("category", "Không bắt buộc", "Danh mục", "Chữ"),
    ("collected_at", "Không bắt buộc", "Thời điểm ghi nhận giá (để trống = thời điểm nhập)",
     "2026-01-31 08:00:00 hoặc 31/01/2026"),
], columns=["Tên cột", "Yêu cầu", "Ý nghĩa", "Định dạng"])


def render():
    page_header("cloud_upload", "Thu thập dữ liệu",
                "Đưa giá sản phẩm vào hệ thống bằng file, nhập tay, lấy từ trang web hoặc từ API.")
    show_flash()
    tab_file, tab_manual, tab_web, tab_api = st.tabs(
        ["Nhập từ file", "Cập nhật giá thủ công", "Lấy giá từ web", "Lấy dữ liệu từ API"]
    )
    with tab_file:
        import_file_tab()
    with tab_manual:
        manual_tab()
    with tab_web:
        web_tab()
    with tab_api:
        api_tab()

    st.subheader("Các lần ghi giá gần đây")
    recent = crud.get_recent_prices(20)
    if recent.empty:
        st.caption("Chưa có lần ghi giá nào. Dữ liệu bạn nhập sẽ hiện ở đây.")
    else:
        show_table(recent, ["product_name", "store_name", "price", "collected_at", "source", "created_at"])


def summary_message(result):
    return (f"Đã thêm {result['added']} bản ghi, bỏ qua {result['unchanged']} bản ghi giá không đổi, "
            f"{result['duplicate']} bản ghi trùng thời điểm")


def notify_alerts():
    # có giá mới thì kiểm tra cảnh báo luôn
    triggered = crud.check_alerts()
    if triggered:
        flash("warning", f"Có {len(triggered)} cảnh báo giá đã đạt mục tiêu, xem ở trang Cảnh báo giá")


def import_file_tab():
    with st.container(border=True):
        st.markdown("**Các cột của file**")
        st.dataframe(COLUMN_GUIDE, hide_index=True)
        st.caption("File mẫu chỉ là mẫu định dạng, không phải dữ liệu thực tế. "
                   "Hãy xóa các dòng mẫu và điền dữ liệu thật của nhóm.")
        if TEMPLATE_PATH.exists():
            st.download_button("Tải file mẫu", TEMPLATE_PATH.read_bytes(), file_name="sample_template.csv",
                               mime="text/csv", icon=":material/download:")

    uploaded = st.file_uploader("Chọn file CSV hoặc Excel (.xlsx)", type=["csv", "xlsx"])
    if uploaded is None:
        return
    try:
        records, errors, total = file_importer.load_records(uploaded, uploaded.name)
    except ValueError as e:
        st.error(str(e))
        return

    col1, col2, col3 = st.columns(3)
    col1.metric("Số dòng đọc được", total)
    col2.metric("Dòng hợp lệ", len(records))
    col3.metric("Dòng lỗi", len(errors))
    if errors:
        with st.expander("Xem các dòng lỗi"):
            for message in errors[:100]:
                st.write(message)
    if not records:
        st.warning("Không có dòng nào hợp lệ để lưu.")
        return

    st.markdown("**Xem trước dữ liệu hợp lệ**")
    show_table(pd.DataFrame(records).head(50))
    if st.button("Lưu vào CSDL", key="save_file", type="primary", icon=":material/save:"):
        try:
            result = crud.save_records(records, source="file")
        except Exception as e:
            st.error(f"Không lưu được: {e}")
            return
        flash("success", summary_message(result))
        notify_alerts()
        st.rerun()


def manual_tab():
    products = crud.get_products()
    stores = crud.get_stores()
    if products.empty or stores.empty:
        empty_state(
            "edit_note", "Chưa thể nhập giá thủ công",
            "Cần có ít nhất 1 sản phẩm và 1 cửa hàng trước.",
            steps=["Thêm cửa hàng và sản phẩm ở trang **Quản lý sản phẩm**.", "Quay lại đây để nhập giá."],
            button=("Đi tới Quản lý sản phẩm", "Quản lý sản phẩm"),
        )
        return

    labels = product_labels(products)
    store_names = dict(zip(stores["id"], stores["name"]))
    with st.form("manual_price", border=True):
        col1, col2 = st.columns(2)
        product_id = col1.selectbox("Sản phẩm", list(labels.keys()), format_func=lambda i: labels[i])
        store_id = col2.selectbox("Cửa hàng", list(store_names.keys()), format_func=lambda i: store_names[i])
        col3, col4, col5 = st.columns([2, 1, 1])
        price_text = col3.text_input("Giá (đ)", placeholder="ví dụ 1250000 hoặc 1.250.000")
        date_value = col4.date_input("Ngày ghi nhận", value=datetime.now().date(), format="DD/MM/YYYY")
        time_value = col5.time_input("Giờ ghi nhận", value=datetime.now().time().replace(second=0, microsecond=0))
        submitted = st.form_submit_button("Lưu giá", type="primary", icon=":material/save:")

    if submitted:
        try:
            price = parse_price(price_text)
            collected_at = parse_datetime(datetime.combine(date_value, time_value))
            status = crud.add_price(product_id, store_id, price, collected_at, source="manual")
        except ValueError as e:
            st.error(str(e))
            return
        messages = {
            "added": "Đã lưu giá",
            "unchanged": "Giá không đổi so với lần trước nên không lưu thêm",
            "duplicate": "Đã có giá ở đúng thời điểm này, không lưu thêm",
        }
        flash("success" if status == "added" else "info", messages[status])
        if status == "added":
            notify_alerts()
        st.rerun()


def web_tab():
    st.info("Chỉ dùng với trang web cho phép thu thập dữ liệu. Chương trình tự kiểm tra robots.txt "
            "và chờ giữa các request.", icon=":material/info:")
    stores = crud.get_stores()
    if stores.empty:
        empty_state(
            "storefront", "Chưa có cửa hàng",
            "Cần chọn cửa hàng cho giá lấy về.",
            steps=["Thêm cửa hàng ở trang **Quản lý sản phẩm**, tab **Cửa hàng**."],
            button=("Đi tới Quản lý sản phẩm", "Quản lý sản phẩm"),
        )
        return
    store_names = dict(zip(stores["id"], stores["name"]))

    with st.container(border=True):
        urls_text = st.text_area("Danh sách URL sản phẩm (mỗi dòng một URL)")
        col1, col2 = st.columns(2)
        name_selector = col1.text_input("CSS selector của tên sản phẩm", placeholder="h1.product-title")
        price_selector = col2.text_input("CSS selector của giá", placeholder="span.price")
        col3, col4, col5 = st.columns(3)
        store_id = col3.selectbox("Cửa hàng", list(store_names.keys()), format_func=lambda i: store_names[i])
        brand = col4.text_input("Thương hiệu (không bắt buộc)")
        category = col5.text_input("Danh mục (không bắt buộc)")
        delay = st.slider("Thời gian chờ giữa các request (giây)", 1, 10, 2)
        fetch_clicked = st.button("Lấy giá", type="primary", icon=":material/travel_explore:")

    if fetch_clicked:
        urls = [line.strip() for line in urls_text.splitlines() if line.strip()]
        if not urls:
            st.error("Chưa nhập URL")
        else:
            with st.spinner("Đang lấy dữ liệu..."):
                results, errors = web_scraper.scrape_many(urls, name_selector, price_selector, delay)
            st.session_state["scrape_results"] = results
            st.session_state["scrape_errors"] = errors

    results = st.session_state.get("scrape_results", [])
    for url, message in st.session_state.get("scrape_errors", []):
        st.error(f"{url}: {message}")
    if not results:
        return

    st.markdown("**Kết quả lấy được**")
    show_table(pd.DataFrame(results).rename(columns={"url": "Địa chỉ"}))
    if st.button("Lưu kết quả vào CSDL", key="save_web", type="primary", icon=":material/save:"):
        now = datetime.now().strftime(TIME_FORMAT)
        records = [{
            "product_name": r["product_name"], "brand": brand.strip(), "category": category.strip(),
            "store_name": store_names[store_id], "price": r["price"], "collected_at": now,
        } for r in results]
        try:
            result = crud.save_records(records, source="web")
        except Exception as e:
            st.error(f"Không lưu được: {e}")
            return
        st.session_state.pop("scrape_results", None)
        st.session_state.pop("scrape_errors", None)
        flash("success", summary_message(result))
        notify_alerts()
        st.rerun()


def api_tab():
    st.info("Dùng cho API hoặc file JSON công khai (Open Data) trả về danh sách sản phẩm kèm giá. "
            "Chỉ gọi những API cho phép sử dụng dữ liệu.", icon=":material/info:")
    stores = crud.get_stores()
    if stores.empty:
        empty_state(
            "storefront", "Chưa có cửa hàng",
            "Cần chọn cửa hàng (nguồn) cho dữ liệu lấy về.",
            steps=["Thêm cửa hàng ở trang **Quản lý sản phẩm**, tab **Cửa hàng**."],
            button=("Đi tới Quản lý sản phẩm", "Quản lý sản phẩm"),
            key="goto_stores_from_api",
        )
        return
    store_names = dict(zip(stores["id"], stores["name"]))

    with st.container(border=True):
        url = st.text_input("URL của API (trả về JSON)", placeholder="https://tên-miền/api/san-pham")
        col1, col2, col3 = st.columns(3)
        items_path = col1.text_input("Đường dẫn tới danh sách", placeholder="data.items",
                                     help="Để trống nếu JSON là một danh sách ở ngoài cùng. Dùng dấu chấm để đi sâu vào.")
        name_key = col2.text_input("Khóa tên sản phẩm", placeholder="name")
        price_key = col3.text_input("Khóa giá", placeholder="price")
        col4, col5, col6 = st.columns(3)
        brand_key = col4.text_input("Khóa thương hiệu (không bắt buộc)")
        category_key = col5.text_input("Khóa danh mục (không bắt buộc)")
        store_id = col6.selectbox("Cửa hàng / nguồn", list(store_names.keys()), format_func=lambda i: store_names[i],
                                  key="api_store")
        fetch_clicked = st.button("Lấy dữ liệu", key="fetch_api", type="primary", icon=":material/cloud_download:")

    if fetch_clicked:
        try:
            with st.spinner("Đang gọi API..."):
                results, errors = api_collector.fetch_items(url, items_path, name_key, price_key, brand_key, category_key)
        except api_collector.ApiError as e:
            st.error(str(e))
            st.session_state.pop("api_results", None)
            return
        st.session_state["api_results"] = results
        st.session_state["api_errors"] = errors

    results = st.session_state.get("api_results", [])
    errors = st.session_state.get("api_errors", [])
    if errors:
        with st.expander(f"Có {len(errors)} mục bị bỏ qua"):
            for message in errors[:100]:
                st.write(message)
    if not results:
        return

    st.markdown(f"**Lấy được {len(results)} sản phẩm**")
    show_table(pd.DataFrame(results).head(50))
    if st.button("Lưu kết quả vào CSDL", key="save_api", type="primary", icon=":material/save:"):
        now = datetime.now().strftime(TIME_FORMAT)
        records = [{
            "product_name": r["product_name"], "brand": r["brand"], "category": r["category"],
            "store_name": store_names[store_id], "price": r["price"], "collected_at": now,
        } for r in results]
        try:
            result = crud.save_records(records, source="web")
        except Exception as e:
            st.error(f"Không lưu được: {e}")
            return
        st.session_state.pop("api_results", None)
        st.session_state.pop("api_errors", None)
        flash("success", summary_message(result))
        notify_alerts()
        st.rerun()
