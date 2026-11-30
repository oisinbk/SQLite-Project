-- Database structure. Edit this to define your own tables,
-- then run:  uv run python db.py
-- (it creates data/app.db and applies this file).

CREATE TABLE IF NOT EXISTS products (
    id        INTEGER PRIMARY KEY,
    name      TEXT    NOT NULL,
    category  TEXT    NOT NULL,
    price     REAL    NOT NULL
);

-- Indexes make filtering/joining on these columns fast on large tables.
CREATE INDEX IF NOT EXISTS idx_products_category ON products(category);
CREATE INDEX IF NOT EXISTS idx_products_price    ON products(price);
