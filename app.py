from pathlib import Path

import streamlit as st

from database.connection import init_db
from views import alerts, analysis, collect, compare, dashboard, history, products

st.set_page_config(page_title="Theo dõi giá sản phẩm", page_icon=":material/monitoring:", layout="wide")
init_db()

# css chung của app
css_path = Path(__file__).parent / "assets" / "style.css"
if css_path.exists():
    st.markdown(f"<style>{css_path.read_text(encoding='utf-8')}</style>", unsafe_allow_html=True)

PAGES = {
    "Dashboard": dashboard,
    "Quản lý sản phẩm": products,
    "Thu thập dữ liệu": collect,
    "So sánh giá": compare,
    "Lịch sử giá": history,
    "Phân tích dữ liệu": analysis,
    "Cảnh báo giá": alerts,
}

with st.sidebar:
    st.markdown(
        """
        <div class="brand">
            <div class="brand-logo">PT</div>
            <div>
                <div class="brand-name">Theo dõi giá</div>
                <div class="brand-sub">Product Price Tracker</div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    page = st.radio("Điều hướng", list(PAGES.keys()), key="nav_page", label_visibility="collapsed")
    st.markdown('<div class="sidebar-note">Thu thập, lưu trữ và phân tích giá sản phẩm theo thời gian.</div>',
                unsafe_allow_html=True)

PAGES[page].render()
