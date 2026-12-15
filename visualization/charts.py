import plotly.express as px
import plotly.graph_objects as go
import plotly.io as pio

# màu chung, khớp với theme trong config.toml
PALETTE = ["#0f766e", "#2563eb", "#f59e0b", "#7c3aed", "#db2777", "#64748b"]
MAIN_COLOR = PALETTE[0]
MUTED_COLOR = "#cbd5e1"
ALERT_COLOR = "#dc2626"
WARN_COLOR = "#f59e0b"
FONT_FAMILY = "Segoe UI, Roboto, Helvetica, Arial, sans-serif"
GRID_COLOR = "#e8edf2"

LABELS = {
    "price": "Giá (₫)",
    "collected_at": "Thời gian",
    "store_name": "Cửa hàng",
    "product_name": "Sản phẩm",
    "count": "Số lượng",
}

# template chung cho mọi biểu đồ
pio.templates["price_tracker"] = go.layout.Template(
    layout=go.Layout(
        colorway=PALETTE,
        font=dict(family=FONT_FAMILY, size=13, color="#334155"),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        separators=",.",  # số hiện dạng 1.250.000
        xaxis=dict(showgrid=False, gridcolor=GRID_COLOR, linecolor="#cbd5e1", zeroline=False, ticks="outside",
                   tickcolor="#cbd5e1", title=dict(standoff=10)),
        yaxis=dict(gridcolor=GRID_COLOR, linecolor="rgba(0,0,0,0)", zeroline=False,
                   title=dict(standoff=10)),
        hoverlabel=dict(bgcolor="white", bordercolor="#cbd5e1", font=dict(color="#1e293b", size=13)),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0, title=dict(text="")),
        title=dict(font=dict(size=16, color="#1e293b")),
    )
)


def apply_theme(fig, title, x_title=None, y_title=None, money_x=False, money_y=True, height=380):
    fig.update_layout(
        template=pio.templates["price_tracker"],
        title=dict(text=title, x=0, xanchor="left", y=0.97),
        height=height,
        margin=dict(l=10, r=10, t=80, b=10),
        legend_title_text="",
    )
    # automargin kẻo nhãn trục bị cắt
    fig.update_xaxes(title_text=x_title, automargin=True)
    fig.update_yaxes(title_text=y_title, automargin=True)
    if money_x:
        fig.update_xaxes(tickformat=",.0f")
    if money_y:
        fig.update_yaxes(tickformat=",.0f")
    return fig


def price_histogram(latest):
    fig = px.histogram(latest, x="price", nbins=20, labels=LABELS, color_discrete_sequence=[MAIN_COLOR])
    fig.update_traces(hovertemplate="Khoảng giá: %{x} ₫<br>Số lượng: %{y}<extra></extra>")
    fig.update_layout(bargap=0.06)
    return apply_theme(fig, "Phân bố giá hiện tại", "Giá (₫)", "Số lượng", money_x=True, money_y=False)


def avg_price_by_store(latest):
    data = latest.groupby("store_name", as_index=False)["price"].mean()
    fig = px.bar(data, x="store_name", y="price", labels=LABELS, color_discrete_sequence=[MAIN_COLOR])
    fig.update_traces(hovertemplate="%{x}<br>Giá trung bình: %{y:,.0f} ₫<extra></extra>")
    fig.update_layout(bargap=0.4)
    return apply_theme(fig, "Giá trung bình theo cửa hàng", "Cửa hàng", "Giá trung bình (₫)")


def compare_bar(compare_df):
    # cửa hàng rẻ nhất tô màu đậm
    data = compare_df.copy()
    data["Nhóm"] = (data["price"] == data["price"].min()).map({True: "Rẻ nhất", False: "Khác"})
    if data["price"].nunique() == 1:
        data["Nhóm"] = "Cùng giá"
    fig = px.bar(
        data, x="store_name", y="price", color="Nhóm", labels=LABELS, text="price",
        color_discrete_map={"Rẻ nhất": MAIN_COLOR, "Khác": MUTED_COLOR, "Cùng giá": MAIN_COLOR},
    )
    fig.update_traces(texttemplate="%{y:,.0f}", textposition="outside", cliponaxis=False,
                      hovertemplate="%{x}<br>Giá: %{y:,.0f} ₫<extra></extra>")
    fig.update_layout(bargap=0.4)
    return apply_theme(fig, "Giá của sản phẩm theo cửa hàng", "Cửa hàng", "Giá (₫)")


def price_line(history, title="Biến động giá theo thời gian"):
    fig = px.line(history, x="collected_at", y="price", color="store_name", markers=True, labels=LABELS,
                  color_discrete_sequence=PALETTE)
    fig.update_traces(hovertemplate="%{y:,.0f} ₫<extra>%{fullData.name}</extra>", line=dict(width=2.5))
    fig.update_layout(hovermode="x unified")
    # dữ liệu trong 1-2 ngày thì hiện cả giờ, nếu không các mốc trục bị trùng ngày
    span = history["collected_at"].max() - history["collected_at"].min()
    tick = "%d/%m %H:%M" if span.total_seconds() < 2 * 86400 else "%d/%m/%Y"
    fig.update_xaxes(tickformat=tick, hoverformat="%d/%m/%Y %H:%M")
    return apply_theme(fig, title, "Thời gian", "Giá (₫)")


def box_by_store(history):
    fig = px.box(history, x="store_name", y="price", labels=LABELS, color_discrete_sequence=[MAIN_COLOR])
    return apply_theme(fig, "Phân bố giá theo cửa hàng", "Cửa hàng", "Giá (₫)")


def outlier_chart(flagged):
    # flagged lấy từ stats.find_outliers
    data = flagged.copy()
    if "outlier_type" not in data.columns:
        data["outlier_type"] = "Bất thường"
    data["Loại"] = data["outlier_type"].where(data["is_outlier"], "Bình thường")
    fig = px.scatter(
        data, x="collected_at", y="price", color="Loại", symbol="store_name", labels=LABELS,
        color_discrete_map={"Bình thường": MAIN_COLOR, "Giá cao": ALERT_COLOR, "Giá thấp": WARN_COLOR,
                            "Bất thường": ALERT_COLOR},
    )
    fig.update_traces(marker=dict(size=10), hovertemplate="%{x|%d/%m/%Y %H:%M}<br>%{y:,.0f} ₫<extra>%{fullData.name}</extra>")
    fig.update_xaxes(tickformat="%d/%m/%Y")
    return apply_theme(fig, "Giá và các điểm bất thường", "Thời gian", "Giá (₫)")


def deviation_chart(table, threshold_pct=30.0):
    # table lấy từ stats.cross_store_table
    data = table.copy()
    data["Nhãn"] = data["store_name"] + " (" + data["product_name"] + ")"
    data["Loại"] = data["outlier_type"].where(data["is_outlier"], "Bình thường")
    data = data.sort_values("deviation_pct")
    fig = px.bar(
        data, x="deviation_pct", y="Nhãn", color="Loại", orientation="h", labels=LABELS,
        color_discrete_map={"Bình thường": MAIN_COLOR, "Giá cao": ALERT_COLOR, "Giá thấp": WARN_COLOR},
    )
    fig.update_traces(hovertemplate="%{y}<br>Lệch so với trung vị: %{x:+.1f}%<extra></extra>")
    for x in (-threshold_pct, threshold_pct):
        fig.add_vline(x=x, line_dash="dash", line_color="#94a3b8")
    fig.update_layout(bargap=0.3)
    fig = apply_theme(fig, "Độ lệch giá so với trung vị của cùng sản phẩm", "Độ lệch (%)", None,
                      money_y=False, height=max(380, 26 * len(data) + 140))
    fig.update_xaxes(ticksuffix="%")
    return fig
