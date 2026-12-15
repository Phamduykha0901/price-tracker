import time
from urllib.parse import urlparse
from urllib.robotparser import RobotFileParser

import requests
from bs4 import BeautifulSoup

from processing.cleaning import clean_text, parse_price

USER_AGENT = "PriceTrackerStudentProject/1.0"
MIN_DELAY = 1.0  # giây


class ScrapeError(Exception):
    pass


def check_robots(url, timeout=10):
    parts = urlparse(url)
    robots_url = f"{parts.scheme}://{parts.netloc}/robots.txt"
    try:
        resp = requests.get(robots_url, headers={"User-Agent": USER_AGENT}, timeout=timeout)
    except requests.RequestException:
        return False, "Không tải được robots.txt nên không thu thập trang này"
    if resp.status_code >= 500:
        return False, "Máy chủ lỗi khi tải robots.txt nên không thu thập trang này"
    if resp.status_code >= 400:
        return True, "Trang không có robots.txt"
    parser = RobotFileParser()
    parser.parse(resp.text.splitlines())
    if parser.can_fetch(USER_AGENT, url):
        return True, "robots.txt cho phép"
    return False, "robots.txt không cho phép thu thập trang này"


def parse_html(html, name_selector, price_selector):
    soup = BeautifulSoup(html, "html.parser")
    try:
        name_tag = soup.select_one(name_selector)
        price_tag = soup.select_one(price_selector)
    except Exception:
        raise ScrapeError("CSS selector không hợp lệ") from None
    if name_tag is None:
        raise ScrapeError("Không tìm thấy tên sản phẩm với selector đã nhập")
    if price_tag is None:
        raise ScrapeError("Không tìm thấy giá với selector đã nhập")

    name = clean_text(name_tag.get_text(" ", strip=True))
    # có trang để giá trong thẻ meta
    price_text = price_tag.get("content") or price_tag.get_text(" ", strip=True)
    try:
        price = parse_price(price_text)
    except ValueError as e:
        raise ScrapeError(f"Không đọc được giá '{clean_text(price_text)}': {e}") from None
    if not name:
        raise ScrapeError("Tên sản phẩm lấy được bị rỗng")
    return {"product_name": name, "price": price}


def scrape_product(url, name_selector, price_selector, delay=2.0, timeout=10):
    url = clean_text(url)
    if urlparse(url).scheme not in ("http", "https") or not urlparse(url).netloc:
        raise ScrapeError("URL không hợp lệ (cần bắt đầu bằng http:// hoặc https://)")
    if not clean_text(name_selector) or not clean_text(price_selector):
        raise ScrapeError("Cần nhập CSS selector cho tên và giá")

    allowed, message = check_robots(url, timeout)
    if not allowed:
        raise ScrapeError(message)

    time.sleep(max(delay, MIN_DELAY))  # chờ giữa các request
    try:
        resp = requests.get(url, headers={"User-Agent": USER_AGENT}, timeout=timeout)
        resp.raise_for_status()
    except requests.Timeout:
        raise ScrapeError("Hết thời gian chờ khi tải trang") from None
    except requests.RequestException as e:
        raise ScrapeError(f"Không tải được trang: {e}") from None

    result = parse_html(resp.content, name_selector, price_selector)
    result["url"] = url
    return result


def scrape_many(urls, name_selector, price_selector, delay=2.0):
    results, errors = [], []
    for url in urls:
        try:
            results.append(scrape_product(url, name_selector, price_selector, delay))
        except ScrapeError as e:
            errors.append((url, str(e)))
    return results, errors
