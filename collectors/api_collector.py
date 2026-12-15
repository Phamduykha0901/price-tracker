import requests

from processing.cleaning import clean_text, parse_price

USER_AGENT = "PriceTrackerStudentProject/1.0"
MAX_ITEMS = 2000


class ApiError(Exception):
    pass


def get_by_path(data, path):
    # path kiểu "data.items" hoặc "prices.0.value", số là vị trí trong danh sách
    for key in path.split("."):
        if isinstance(data, list):
            try:
                data = data[int(key)]
            except (ValueError, IndexError):
                raise KeyError(path) from None
        elif isinstance(data, dict) and key in data:
            data = data[key]
        else:
            raise KeyError(path)
    return data


def parse_items(data, items_path, name_key, price_key, brand_key="", category_key=""):
    if not clean_text(name_key) or not clean_text(price_key):
        raise ApiError("Cần nhập khóa tên sản phẩm và khóa giá")
    items = data
    if clean_text(items_path):
        try:
            items = get_by_path(data, items_path.strip())
        except KeyError:
            raise ApiError(f"Không tìm thấy '{items_path}' trong dữ liệu JSON") from None
    if not isinstance(items, list):
        raise ApiError("Đường dẫn danh sách phải trỏ tới một mảng JSON")

    results, errors = [], []
    for i, item in enumerate(items[:MAX_ITEMS], start=1):
        try:
            name = clean_text(get_by_path(item, name_key.strip()))
            price = parse_price(get_by_path(item, price_key.strip()))
        except KeyError:
            errors.append(f"Mục {i}: thiếu khóa tên hoặc khóa giá")
            continue
        except ValueError as e:
            errors.append(f"Mục {i}: {e}")
            continue
        if not name:
            errors.append(f"Mục {i}: tên sản phẩm rỗng")
            continue

        row = {"product_name": name, "price": price, "brand": "", "category": ""}
        for field, key in (("brand", brand_key), ("category", category_key)):
            if clean_text(key):
                try:
                    row[field] = clean_text(get_by_path(item, key.strip()))
                except KeyError:
                    pass
        results.append(row)
    return results, errors


def fetch_items(url, items_path, name_key, price_key, brand_key="", category_key="", timeout=10):
    url = clean_text(url)
    if not url.startswith(("http://", "https://")):
        raise ApiError("URL không hợp lệ (cần bắt đầu bằng http:// hoặc https://)")
    try:
        resp = requests.get(url, headers={"User-Agent": USER_AGENT}, timeout=timeout)
        resp.raise_for_status()
    except requests.Timeout:
        raise ApiError("Hết thời gian chờ khi gọi API") from None
    except requests.RequestException as e:
        raise ApiError(f"Không gọi được API: {e}") from None
    try:
        data = resp.json()
    except ValueError:
        raise ApiError("Phản hồi không phải JSON") from None
    return parse_items(data, items_path, name_key, price_key, brand_key, category_key)
