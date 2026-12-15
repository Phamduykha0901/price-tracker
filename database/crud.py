import sqlite3
from datetime import datetime

import pandas as pd

from database.connection import connect
from processing.cleaning import TIME_FORMAT, clean_text, parse_datetime
from processing.stats import alert_best_prices

VALID_SOURCES = ("manual", "file", "web")
VALID_ALERT_STATUS = ("active", "triggered", "cancelled")

HISTORY_COLUMNS = """
    ph.id, ph.product_id, p.name AS product_name, p.brand,
    ph.store_id, s.name AS store_name, ph.price, ph.collected_at, ph.source, ph.created_at
"""
HISTORY_JOINS = """
    FROM price_history ph
    JOIN products p ON p.id = ph.product_id
    JOIN stores s ON s.id = ph.store_id
"""


def now_str():
    return datetime.now().strftime(TIME_FORMAT)


def _read(conn, sql, params=()):
    return pd.read_sql_query(sql, conn, params=params)


def _with_datetime(df):
    df["collected_at"] = pd.to_datetime(df["collected_at"])
    return df


def add_product(name, brand="", category="", db_path=None):
    name, brand, category = clean_text(name), clean_text(brand), clean_text(category)
    if not name:
        raise ValueError("Tên sản phẩm không được để trống")
    try:
        with connect(db_path) as conn:
            cur = conn.execute(
                "INSERT INTO products (name, brand, category) VALUES (?, ?, ?)", (name, brand, category)
            )
            return cur.lastrowid
    except sqlite3.IntegrityError:
        raise ValueError("Sản phẩm này đã có trong danh sách") from None


def update_product(product_id, name, brand="", category="", db_path=None):
    name, brand, category = clean_text(name), clean_text(brand), clean_text(category)
    if not name:
        raise ValueError("Tên sản phẩm không được để trống")
    try:
        with connect(db_path) as conn:
            cur = conn.execute(
                "UPDATE products SET name = ?, brand = ?, category = ? WHERE id = ?",
                (name, brand, category, product_id),
            )
            if cur.rowcount == 0:
                raise ValueError("Không tìm thấy sản phẩm")
    except sqlite3.IntegrityError:
        raise ValueError("Đã có sản phẩm khác trùng tên và thương hiệu") from None


def delete_product(product_id, db_path=None):
    # lịch sử giá và cảnh báo của sản phẩm xóa theo (ON DELETE CASCADE)
    with connect(db_path) as conn:
        cur = conn.execute("DELETE FROM products WHERE id = ?", (product_id,))
        if cur.rowcount == 0:
            raise ValueError("Không tìm thấy sản phẩm")


def get_products(keyword="", brand="", category="", db_path=None):
    sql = """
        SELECT p.id, p.name, p.brand, p.category, p.created_at, COUNT(ph.id) AS price_records
        FROM products p
        LEFT JOIN price_history ph ON ph.product_id = p.id
    """
    where, params = [], []
    keyword = clean_text(keyword)
    if keyword:
        where.append("p.name LIKE ?")
        params.append(f"%{keyword}%")
    if brand:
        where.append("p.brand = ?")
        params.append(brand)
    if category:
        where.append("p.category = ?")
        params.append(category)
    if where:
        sql += " WHERE " + " AND ".join(where)
    sql += " GROUP BY p.id ORDER BY p.name"
    with connect(db_path) as conn:
        return _read(conn, sql, params)


def get_brands(db_path=None):
    with connect(db_path) as conn:
        rows = conn.execute("SELECT DISTINCT brand FROM products WHERE brand != '' ORDER BY brand").fetchall()
    return [r["brand"] for r in rows]


def get_categories(db_path=None):
    with connect(db_path) as conn:
        rows = conn.execute("SELECT DISTINCT category FROM products WHERE category != '' ORDER BY category").fetchall()
    return [r["category"] for r in rows]


def add_store(name, website="", db_path=None):
    name, website = clean_text(name), clean_text(website)
    if not name:
        raise ValueError("Tên cửa hàng không được để trống")
    try:
        with connect(db_path) as conn:
            cur = conn.execute("INSERT INTO stores (name, website) VALUES (?, ?)", (name, website))
            return cur.lastrowid
    except sqlite3.IntegrityError:
        raise ValueError("Cửa hàng này đã có trong danh sách") from None


def update_store(store_id, name, website="", db_path=None):
    name, website = clean_text(name), clean_text(website)
    if not name:
        raise ValueError("Tên cửa hàng không được để trống")
    try:
        with connect(db_path) as conn:
            cur = conn.execute("UPDATE stores SET name = ?, website = ? WHERE id = ?", (name, website, store_id))
            if cur.rowcount == 0:
                raise ValueError("Không tìm thấy cửa hàng")
    except sqlite3.IntegrityError:
        raise ValueError("Đã có cửa hàng khác trùng tên") from None


def delete_store(store_id, db_path=None):
    with connect(db_path) as conn:
        cur = conn.execute("DELETE FROM stores WHERE id = ?", (store_id,))
        if cur.rowcount == 0:
            raise ValueError("Không tìm thấy cửa hàng")


def get_stores(db_path=None):
    sql = """
        SELECT s.id, s.name, s.website, s.created_at, COUNT(ph.id) AS price_records
        FROM stores s
        LEFT JOIN price_history ph ON ph.store_id = s.id
        GROUP BY s.id ORDER BY s.name
    """
    with connect(db_path) as conn:
        return _read(conn, sql)


def add_price(product_id, store_id, price, collected_at=None, source="manual", db_path=None):
    # trả về added / unchanged (giá không đổi) / duplicate (trùng thời điểm)
    try:
        price = float(price)
    except (TypeError, ValueError):
        raise ValueError("Giá không hợp lệ") from None
    if price <= 0:
        raise ValueError("Giá phải lớn hơn 0")
    if source not in VALID_SOURCES:
        raise ValueError("Nguồn dữ liệu không hợp lệ")
    collected_at = parse_datetime(collected_at) if collected_at else now_str()

    try:
        with connect(db_path) as conn:
            last = conn.execute(
                "SELECT price, collected_at FROM price_history "
                "WHERE product_id = ? AND store_id = ? ORDER BY collected_at DESC LIMIT 1",
                (product_id, store_id),
            ).fetchone()
            if last and collected_at >= last["collected_at"] and last["price"] == price:
                return "unchanged"
            cur = conn.execute(
                "INSERT OR IGNORE INTO price_history (product_id, store_id, price, collected_at, source) "
                "VALUES (?, ?, ?, ?, ?)",
                (product_id, store_id, price, collected_at, source),
            )
            return "added" if cur.rowcount else "duplicate"
    except sqlite3.IntegrityError:
        raise ValueError("Sản phẩm hoặc cửa hàng không tồn tại") from None


def save_records(records, source="file", db_path=None):
    # lưu nhiều dòng một lượt, sản phẩm/cửa hàng chưa có thì tự tạo
    result = {"added": 0, "unchanged": 0, "duplicate": 0}
    if not records:
        return result

    with connect(db_path) as conn:
        # load sẵn để khỏi query lại cho từng dòng
        products = {(r["name"].lower(), r["brand"].lower()): r["id"]
                    for r in conn.execute("SELECT id, name, brand FROM products")}
        stores = {r["name"].lower(): r["id"] for r in conn.execute("SELECT id, name FROM stores")}
        last_price = {}
        for r in conn.execute(
            "SELECT ph.product_id, ph.store_id, ph.price, ph.collected_at FROM price_history ph "
            "JOIN (SELECT product_id, store_id, MAX(collected_at) AS t FROM price_history "
            "GROUP BY product_id, store_id) m "
            "ON m.product_id = ph.product_id AND m.store_id = ph.store_id AND m.t = ph.collected_at"
        ):
            last_price[(r["product_id"], r["store_id"])] = (r["collected_at"], r["price"])

        for rec in sorted(records, key=lambda x: x["collected_at"]):
            brand = rec.get("brand", "")
            product_key = (rec["product_name"].lower(), brand.lower())
            if product_key not in products:
                cur = conn.execute(
                    "INSERT INTO products (name, brand, category) VALUES (?, ?, ?)",
                    (rec["product_name"], brand, rec.get("category", "")),
                )
                products[product_key] = cur.lastrowid
            store_key = rec["store_name"].lower()
            if store_key not in stores:
                cur = conn.execute("INSERT INTO stores (name) VALUES (?)", (rec["store_name"],))
                stores[store_key] = cur.lastrowid

            pair = (products[product_key], stores[store_key])
            last = last_price.get(pair)
            if last and rec["collected_at"] >= last[0] and last[1] == rec["price"]:
                result["unchanged"] += 1
                continue

            cur = conn.execute(
                "INSERT OR IGNORE INTO price_history (product_id, store_id, price, collected_at, source) "
                "VALUES (?, ?, ?, ?, ?)",
                (pair[0], pair[1], rec["price"], rec["collected_at"], source),
            )
            if cur.rowcount:
                result["added"] += 1
                if not last or rec["collected_at"] >= last[0]:
                    last_price[pair] = (rec["collected_at"], rec["price"])
            else:
                result["duplicate"] += 1
    return result


def get_price_history(product_id=None, store_ids=None, start=None, end=None, db_path=None):
    where, params = [], []
    if product_id is not None:
        where.append("ph.product_id = ?")
        params.append(int(product_id))
    if store_ids:
        where.append("ph.store_id IN (%s)" % ",".join("?" * len(store_ids)))
        params.extend(int(s) for s in store_ids)
    if start:
        where.append("ph.collected_at >= ?")
        params.append(f"{str(start)[:10]} 00:00:00")
    if end:
        where.append("ph.collected_at <= ?")
        params.append(f"{str(end)[:10]} 23:59:59")

    sql = "SELECT " + HISTORY_COLUMNS + HISTORY_JOINS
    if where:
        sql += " WHERE " + " AND ".join(where)
    sql += " ORDER BY ph.collected_at, ph.id"
    with connect(db_path) as conn:
        return _with_datetime(_read(conn, sql, params))


def get_latest_prices(product_id=None, db_path=None):
    sql = (
        "SELECT " + HISTORY_COLUMNS + HISTORY_JOINS +
        " JOIN (SELECT product_id, store_id, MAX(collected_at) AS max_time FROM price_history "
        "GROUP BY product_id, store_id) last "
        "ON last.product_id = ph.product_id AND last.store_id = ph.store_id AND last.max_time = ph.collected_at"
    )
    params = []
    if product_id is not None:
        sql += " WHERE ph.product_id = ?"
        params.append(int(product_id))
    sql += " ORDER BY p.name, ph.price"
    with connect(db_path) as conn:
        return _with_datetime(_read(conn, sql, params))


def get_recent_prices(limit=20, db_path=None):
    sql = "SELECT " + HISTORY_COLUMNS + HISTORY_JOINS + " ORDER BY ph.id DESC LIMIT ?"
    with connect(db_path) as conn:
        return _with_datetime(_read(conn, sql, [int(limit)]))


def update_price(price_id, price, db_path=None):
    price = float(price)
    if price <= 0:
        raise ValueError("Giá phải lớn hơn 0")
    with connect(db_path) as conn:
        cur = conn.execute("UPDATE price_history SET price = ? WHERE id = ?", (price, price_id))
        if cur.rowcount == 0:
            raise ValueError("Không tìm thấy bản ghi giá")


def delete_price(price_id, db_path=None):
    with connect(db_path) as conn:
        cur = conn.execute("DELETE FROM price_history WHERE id = ?", (price_id,))
        if cur.rowcount == 0:
            raise ValueError("Không tìm thấy bản ghi giá")


def get_counts(db_path=None):
    with connect(db_path) as conn:
        row = conn.execute(
            "SELECT (SELECT COUNT(*) FROM products) AS products, "
            "(SELECT COUNT(*) FROM stores) AS stores, "
            "(SELECT COUNT(*) FROM price_history) AS price_records"
        ).fetchone()
    return dict(row)


def add_alert(product_id, target_price, store_id=None, db_path=None):
    try:
        target_price = float(target_price)
    except (TypeError, ValueError):
        raise ValueError("Giá mục tiêu không hợp lệ") from None
    if target_price <= 0:
        raise ValueError("Giá mục tiêu phải lớn hơn 0")
    try:
        with connect(db_path) as conn:
            cur = conn.execute(
                "INSERT INTO price_alerts (product_id, store_id, target_price) VALUES (?, ?, ?)",
                (product_id, store_id, target_price),
            )
            return cur.lastrowid
    except sqlite3.IntegrityError:
        raise ValueError("Sản phẩm hoặc cửa hàng không tồn tại") from None


def get_alerts(status=None, db_path=None):
    sql = """
        SELECT a.id, a.product_id, p.name AS product_name, a.store_id, s.name AS store_name,
               a.target_price, a.status, a.created_at, a.triggered_at, a.triggered_price
        FROM price_alerts a
        JOIN products p ON p.id = a.product_id
        LEFT JOIN stores s ON s.id = a.store_id
    """
    params = []
    if status:
        sql += " WHERE a.status = ?"
        params.append(status)
    sql += " ORDER BY a.id DESC"
    with connect(db_path) as conn:
        return _read(conn, sql, params)


def update_alert(alert_id, target_price, db_path=None):
    try:
        target_price = float(target_price)
    except (TypeError, ValueError):
        raise ValueError("Giá mục tiêu không hợp lệ") from None
    if target_price <= 0:
        raise ValueError("Giá mục tiêu phải lớn hơn 0")
    with connect(db_path) as conn:
        cur = conn.execute("UPDATE price_alerts SET target_price = ? WHERE id = ?", (target_price, alert_id))
        if cur.rowcount == 0:
            raise ValueError("Không tìm thấy cảnh báo")
        # đổi giá mục tiêu thì cảnh báo đã đạt phải được kiểm tra lại
        conn.execute(
            "UPDATE price_alerts SET status = 'active', triggered_at = NULL, triggered_price = NULL "
            "WHERE id = ? AND status = 'triggered'",
            (alert_id,),
        )


def set_alert_status(alert_id, status, db_path=None):
    if status not in VALID_ALERT_STATUS:
        raise ValueError("Trạng thái không hợp lệ")
    with connect(db_path) as conn:
        cur = conn.execute(
            "UPDATE price_alerts SET status = ?, triggered_at = NULL, triggered_price = NULL WHERE id = ?",
            (status, alert_id),
        )
        if cur.rowcount == 0:
            raise ValueError("Không tìm thấy cảnh báo")


def delete_alert(alert_id, db_path=None):
    with connect(db_path) as conn:
        cur = conn.execute("DELETE FROM price_alerts WHERE id = ?", (alert_id,))
        if cur.rowcount == 0:
            raise ValueError("Không tìm thấy cảnh báo")


def check_alerts(db_path=None):
    alerts = get_alerts("active", db_path)
    if alerts.empty:
        return []
    latest = get_latest_prices(db_path=db_path)
    best = alert_best_prices(alerts, latest)

    triggered, updates = [], []
    now = now_str()
    for _, alert in alerts.iterrows():
        alert_id = int(alert["id"])
        price = best.loc[alert_id, "best_price"]
        if pd.notna(price) and price <= alert["target_price"]:
            updates.append((now, float(price), alert_id))
            triggered.append({
                "alert_id": alert_id,
                "product_name": alert["product_name"],
                "store_name": best.loc[alert_id, "best_store"],
                "price": float(price),
                "target_price": float(alert["target_price"]),
            })
    if updates:
        with connect(db_path) as conn:
            conn.executemany(
                "UPDATE price_alerts SET status = 'triggered', triggered_at = ?, triggered_price = ? WHERE id = ?",
                updates,
            )
    return triggered
