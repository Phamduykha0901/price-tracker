import numpy as np
import pandas as pd


def summary_stats(prices):
    s = pd.Series(prices, dtype="float64").dropna()
    if s.empty:
        return {"count": 0, "mean": np.nan, "median": np.nan, "min": np.nan, "max": np.nan, "std": np.nan}
    return {
        "count": int(s.count()),
        "mean": float(s.mean()),
        "median": float(s.median()),
        "min": float(s.min()),
        "max": float(s.max()),
        "std": float(s.std()) if s.count() > 1 else 0.0,
    }


def percent_change(old_price, new_price):
    if old_price is None or old_price == 0 or pd.isna(old_price):
        return 0.0
    return (new_price - old_price) / old_price * 100


def stats_by_group(history, by):
    if history.empty:
        return pd.DataFrame(columns=[by, "count", "mean", "median", "min", "max", "std"])
    result = history.groupby(by).agg(
        count=("price", "count"),
        mean=("price", "mean"),
        median=("price", "median"),
        min=("price", "min"),
        max=("price", "max"),
        std=("price", "std"),
    )
    return result.round(2).reset_index()


def history_change(history):
    columns = ["store_name", "first_price", "last_price", "change", "change_pct", "records"]
    if history.empty:
        return pd.DataFrame(columns=columns)
    rows = []
    ordered = history.sort_values("collected_at")
    for store_name, group in ordered.groupby("store_name"):
        first = float(group["price"].iloc[0])
        last = float(group["price"].iloc[-1])
        rows.append({
            "store_name": store_name,
            "first_price": first,
            "last_price": last,
            "change": last - first,
            "change_pct": percent_change(first, last),
            "records": len(group),
        })
    return pd.DataFrame(rows, columns=columns)


def biggest_discounts(history):
    # so giá mới nhất với lần liền trước của từng cặp sản phẩm - cửa hàng
    columns = ["product_name", "store_name", "prev_price", "price", "change_pct"]
    if history.empty:
        return pd.DataFrame(columns=columns)
    df = history.sort_values("collected_at").copy()
    group = df.groupby(["product_id", "store_id"])
    df["prev_price"] = group["price"].shift()
    last_rows = df.groupby(["product_id", "store_id"]).tail(1)
    last_rows = last_rows.dropna(subset=["prev_price"]).copy()
    last_rows["change_pct"] = (last_rows["price"] - last_rows["prev_price"]) / last_rows["prev_price"] * 100
    discounts = last_rows[last_rows["change_pct"] < 0].sort_values("change_pct")
    return discounts[columns].reset_index(drop=True)


def compare_table(latest):
    columns = ["store_name", "price", "diff", "diff_pct", "collected_at"]
    if latest.empty:
        return pd.DataFrame(columns=columns)
    df = latest.sort_values("price").copy()
    lowest = df["price"].min()
    df["diff"] = df["price"] - lowest
    df["diff_pct"] = df["diff"] / lowest * 100
    return df[columns].reset_index(drop=True)


def compare_all(latest):
    columns = ["product_name", "brand", "store_count", "min_price", "max_price", "diff", "diff_pct", "cheapest_store"]
    if latest.empty:
        return pd.DataFrame(columns=columns)
    summary = latest.groupby(["product_id", "product_name", "brand"], as_index=False).agg(
        store_count=("store_id", "nunique"),
        min_price=("price", "min"),
        max_price=("price", "max"),
    )
    cheapest_idx = latest.groupby("product_id")["price"].idxmin()
    cheapest = latest.loc[cheapest_idx, ["product_id", "store_name"]]
    cheapest = cheapest.rename(columns={"store_name": "cheapest_store"})
    summary = summary.merge(cheapest, on="product_id")
    summary["diff"] = summary["max_price"] - summary["min_price"]
    summary["diff_pct"] = summary["diff"] / summary["min_price"] * 100
    return summary[columns]


def iqr_outliers(prices, k=1.5):
    s = pd.Series(prices, dtype="float64").reset_index(drop=True)
    if len(s) < 4:  # ít hơn 4 điểm thì không xét
        return pd.Series(False, index=s.index)
    q1 = s.quantile(0.25)
    q3 = s.quantile(0.75)
    iqr = q3 - q1
    return (s < q1 - k * iqr) | (s > q3 + k * iqr)


def zscore_outliers(prices, threshold=3.0):
    s = pd.Series(prices, dtype="float64").reset_index(drop=True)
    if len(s) < 4:
        return pd.Series(False, index=s.index)
    std = s.std()
    if std == 0 or pd.isna(std):
        return pd.Series(False, index=s.index)
    z = (s - s.mean()) / std
    return z.abs() > threshold


def find_outliers(history, method="iqr", param=None):
    # tính riêng cho từng cặp sản phẩm - cửa hàng
    result = history.reset_index(drop=True).copy()
    result["is_outlier"] = False
    result["outlier_type"] = ""
    if result.empty:
        return result
    for _, idx in result.groupby(["product_id", "store_id"]).groups.items():
        prices = result.loc[idx, "price"]
        if method == "zscore":
            mask = zscore_outliers(prices, param if param is not None else 3.0)
        else:
            mask = iqr_outliers(prices, param if param is not None else 1.5)
        result.loc[idx, "is_outlier"] = mask.values
        kind = np.where(prices > prices.median(), "Giá cao", "Giá thấp")
        result.loc[idx, "outlier_type"] = np.where(mask.values, kind, "")
    return result


def cross_store_table(latest, threshold_pct=30.0, min_stores=3):
    # so giá mới nhất của từng cửa hàng với trung vị giá của cùng sản phẩm
    columns = ["product_name", "store_name", "price", "median_price", "deviation_pct",
               "is_outlier", "outlier_type", "collected_at"]
    if latest.empty:
        return pd.DataFrame(columns=columns)
    df = latest.copy()
    # ít hơn 3 cửa hàng thì không biết cửa hàng nào mới là bất thường
    df = df[df.groupby("product_id")["store_id"].transform("nunique") >= min_stores].copy()
    if df.empty:
        return pd.DataFrame(columns=columns)
    df["median_price"] = df.groupby("product_id")["price"].transform("median")
    df["deviation_pct"] = (df["price"] - df["median_price"]) / df["median_price"] * 100
    df["is_outlier"] = df["deviation_pct"].abs() >= threshold_pct
    df["outlier_type"] = np.where(df["is_outlier"], np.where(df["deviation_pct"] > 0, "Giá cao", "Giá thấp"), "")
    df = df.sort_values("deviation_pct", key=lambda s: s.abs(), ascending=False)
    return df[columns].reset_index(drop=True)


def detect_trend(dates, prices, threshold_pct=2.0):
    # hồi quy tuyến tính, cần ít nhất 3 điểm
    dates = pd.to_datetime(pd.Series(dates).reset_index(drop=True))
    prices = pd.Series(prices, dtype="float64").reset_index(drop=True)
    if len(prices) < 3:
        return "Chưa đủ dữ liệu"
    days = (dates - dates.min()).dt.total_seconds() / 86400
    if days.max() == 0:
        return "Chưa đủ dữ liệu"
    slope = np.polyfit(days, prices, 1)[0]
    change_pct = slope * days.max() / prices.mean() * 100
    if change_pct > threshold_pct:
        return "Tăng"
    if change_pct < -threshold_pct:
        return "Giảm"
    return "Ổn định"


def trend_table(history):
    columns = ["product_name", "store_name", "records", "first_price", "last_price", "change_pct", "trend"]
    if history.empty:
        return pd.DataFrame(columns=columns)
    rows = []
    ordered = history.sort_values("collected_at")
    for (product_name, store_name), group in ordered.groupby(["product_name", "store_name"]):
        first = float(group["price"].iloc[0])
        last = float(group["price"].iloc[-1])
        rows.append({
            "product_name": product_name,
            "store_name": store_name,
            "records": len(group),
            "first_price": first,
            "last_price": last,
            "change_pct": percent_change(first, last),
            "trend": detect_trend(group["collected_at"], group["price"]),
        })
    return pd.DataFrame(rows, columns=columns)


def alert_best_prices(alerts, latest):
    # giá thấp nhất hiện tại của từng cảnh báo (1 cửa hàng hoặc mọi cửa hàng)
    empty = pd.DataFrame({"best_price": np.nan, "best_store": None}, index=alerts["id"])
    if alerts.empty or latest.empty:
        return empty

    parts = []
    specific = alerts[alerts["store_id"].notna()][["id", "product_id", "store_id"]].copy()
    specific["store_id"] = specific["store_id"].astype(int)
    merged = specific.merge(
        latest[["product_id", "store_id", "price", "store_name"]], on=["product_id", "store_id"], how="left"
    )
    parts.append(merged[["id", "price", "store_name"]])

    any_store = alerts[alerts["store_id"].isna()][["id", "product_id"]]
    cheapest_idx = latest.groupby("product_id")["price"].idxmin()
    cheapest = latest.loc[cheapest_idx, ["product_id", "price", "store_name"]]
    merged_any = any_store.merge(cheapest, on="product_id", how="left")
    parts.append(merged_any[["id", "price", "store_name"]])

    result = pd.concat(parts).rename(columns={"price": "best_price", "store_name": "best_store"})
    return result.set_index("id").reindex(alerts["id"])
