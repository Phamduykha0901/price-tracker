-- Schema CSDL SQLite cho hệ thống theo dõi giá sản phẩm
-- Bảng: products, stores, price_history, price_alerts

CREATE TABLE IF NOT EXISTS products (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    name        TEXT NOT NULL COLLATE NOCASE CHECK (length(trim(name)) > 0),
    brand       TEXT NOT NULL DEFAULT '' COLLATE NOCASE,
    category    TEXT NOT NULL DEFAULT '',
    created_at  TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    UNIQUE (name, brand)
);

CREATE TABLE IF NOT EXISTS stores (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    name        TEXT NOT NULL UNIQUE COLLATE NOCASE CHECK (length(trim(name)) > 0),
    website     TEXT NOT NULL DEFAULT '',
    created_at  TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

-- Mỗi dòng là một lần ghi nhận giá của 1 sản phẩm tại 1 cửa hàng
CREATE TABLE IF NOT EXISTS price_history (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    product_id    INTEGER NOT NULL,
    store_id      INTEGER NOT NULL,
    price         REAL NOT NULL CHECK (price > 0),
    collected_at  TEXT NOT NULL,   -- thời điểm ghi nhận giá (YYYY-MM-DD HH:MM:SS)
    source        TEXT NOT NULL DEFAULT 'manual' CHECK (source IN ('manual', 'file', 'web')),
    created_at    TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),  -- thời điểm lưu vào CSDL
    FOREIGN KEY (product_id) REFERENCES products (id) ON DELETE CASCADE,
    FOREIGN KEY (store_id) REFERENCES stores (id) ON DELETE CASCADE,
    UNIQUE (product_id, store_id, collected_at)
);

-- store_id = NULL nghĩa là theo dõi ở tất cả cửa hàng
CREATE TABLE IF NOT EXISTS price_alerts (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    product_id       INTEGER NOT NULL,
    store_id         INTEGER,
    target_price     REAL NOT NULL CHECK (target_price > 0),
    status           TEXT NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'triggered', 'cancelled')),
    created_at       TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    triggered_at     TEXT,
    triggered_price  REAL,
    FOREIGN KEY (product_id) REFERENCES products (id) ON DELETE CASCADE,
    FOREIGN KEY (store_id) REFERENCES stores (id) ON DELETE CASCADE
);

-- Index cho các cột hay truy vấn
CREATE INDEX IF NOT EXISTS idx_products_brand ON products (brand);
CREATE INDEX IF NOT EXISTS idx_products_category ON products (category);
CREATE INDEX IF NOT EXISTS idx_price_history_product_time ON price_history (product_id, collected_at);
CREATE INDEX IF NOT EXISTS idx_price_history_store ON price_history (store_id);
CREATE INDEX IF NOT EXISTS idx_price_alerts_status ON price_alerts (status);
CREATE INDEX IF NOT EXISTS idx_price_alerts_product ON price_alerts (product_id);
