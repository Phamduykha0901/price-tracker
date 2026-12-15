import math
import re
from datetime import datetime, timedelta

import pandas as pd

TIME_FORMAT = "%Y-%m-%d %H:%M:%S"
REQUIRED_COLUMNS = ["product_name", "store_name", "price"]
SAMPLE_PREFIX = "[MAU]"  # dòng mẫu trong sample_template.csv

# vài tên cột tiếng Việt không dấu hay gặp
COLUMN_ALIASES = {
    "ten_san_pham": "product_name",
    "san_pham": "product_name",
    "product": "product_name",
    "name": "product_name",
    "cua_hang": "store_name",
    "store": "store_name",
    "gia": "price",
    "thuong_hieu": "brand",
    "danh_muc": "category",
    "thoi_gian": "collected_at",
    "ngay": "collected_at",
    "date": "collected_at",
}


def clean_text(text):
    if text is None or (not isinstance(text, str) and pd.isna(text)):
        return ""
    return " ".join(str(text).split())


def _normalize_number(text):
    # đưa về dạng 1234.56
    has_dot = "." in text
    has_comma = "," in text
    if has_dot and has_comma:
        decimal = "." if text.rfind(".") > text.rfind(",") else ","
        thousand = "," if decimal == "." else "."
        return text.replace(thousand, "").replace(decimal, ".")
    if has_dot or has_comma:
        sep = "." if has_dot else ","
        parts = text.split(sep)
        if len(parts) > 2:  # dạng 1.250.000
            return text.replace(sep, "")
        before, after = parts
        if len(after) == 3 and before not in ("", "0"):  # dạng 12.500 -> 12500
            return before + after
        return before + "." + after
    return text


def parse_price(value):
    if value is None or (not isinstance(value, str) and pd.isna(value)):
        raise ValueError("Giá đang để trống")
    if isinstance(value, bool):
        raise ValueError("Giá không hợp lệ")

    if isinstance(value, (int, float)):
        number = float(value)
    else:
        text = str(value).strip()
        if text.startswith("-"):
            raise ValueError("Giá không được âm")
        text = re.sub(r"[^\d.,]", "", text).strip(".,")
        if not re.search(r"\d", text):
            raise ValueError("Giá không hợp lệ")
        try:
            number = float(_normalize_number(text))
        except ValueError:
            raise ValueError("Giá không hợp lệ") from None

    if not math.isfinite(number) or number <= 0:
        raise ValueError("Giá phải lớn hơn 0")
    return round(number, 2)


def parse_datetime(value):
    # chuỗi kiểu 25/12/2026 hiểu là ngày/tháng/năm
    if isinstance(value, (datetime, pd.Timestamp)):
        ts = pd.Timestamp(value)
    else:
        text = clean_text(value)
        if not text:
            raise ValueError("Thời gian đang để trống")
        is_iso = re.match(r"^\d{4}-\d{1,2}-\d{1,2}", text) is not None
        try:
            ts = pd.to_datetime(text, dayfirst=not is_iso)
        except (ValueError, TypeError):
            raise ValueError("Thời gian không hợp lệ") from None
    if pd.isna(ts):
        raise ValueError("Thời gian không hợp lệ")
    if ts.tzinfo is not None:
        ts = ts.tz_localize(None)
    if ts.to_pydatetime() > datetime.now() + timedelta(days=1):
        raise ValueError("Thời gian không được ở tương lai")
    return ts.strftime(TIME_FORMAT)


def normalize_columns(df):
    df = df.copy()
    new_names = []
    for col in df.columns:
        key = re.sub(r"\s+", "_", str(col).strip().lower())
        new_names.append(COLUMN_ALIASES.get(key, key))
    df.columns = new_names
    return df


def validate_dataframe(df):
    df = normalize_columns(df)
    missing = [col for col in REQUIRED_COLUMNS if col not in df.columns]
    if missing:
        raise ValueError("File thiếu cột bắt buộc: " + ", ".join(missing))

    df = df.dropna(how="all")
    now = datetime.now().strftime(TIME_FORMAT)
    unique_records = {}
    errors = []

    for idx, row in df.iterrows():
        line = f"Dòng dữ liệu {idx + 1}"
        name = clean_text(row["product_name"])
        store = clean_text(row["store_name"])
        brand = clean_text(row["brand"]) if "brand" in df.columns else ""
        category = clean_text(row["category"]) if "category" in df.columns else ""

        if not name:
            errors.append(f"{line}: thiếu tên sản phẩm")
            continue
        if name.startswith(SAMPLE_PREFIX):
            errors.append(f"{line}: đây là dòng mẫu, hãy thay bằng dữ liệu thật")
            continue
        if not store:
            errors.append(f"{line}: thiếu tên cửa hàng")
            continue
        if len(name) > 200 or len(store) > 100:
            errors.append(f"{line}: tên sản phẩm hoặc cửa hàng quá dài")
            continue

        try:
            price = parse_price(row["price"])
        except ValueError as e:
            errors.append(f"{line}: {e}")
            continue

        raw_time = row["collected_at"] if "collected_at" in df.columns else None
        if raw_time is None or (not isinstance(raw_time, str) and pd.isna(raw_time)) or clean_text(raw_time) == "":
            collected_at = now  # trống thì lấy lúc nhập
        else:
            try:
                collected_at = parse_datetime(raw_time)
            except ValueError as e:
                errors.append(f"{line}: {e}")
                continue

        # trùng trong cùng file thì giữ dòng cuối
        key = (name.lower(), brand.lower(), store.lower(), collected_at)
        unique_records[key] = {
            "product_name": name,
            "brand": brand,
            "category": category,
            "store_name": store,
            "price": price,
            "collected_at": collected_at,
        }

    return list(unique_records.values()), errors
