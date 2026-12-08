import sqlite3
from contextlib import contextmanager
from .config import settings

SCHEMA = """
CREATE TABLE IF NOT EXISTS categories(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  name TEXT NOT NULL,
  description TEXT NOT NULL DEFAULT '',
  sort_order INTEGER NOT NULL DEFAULT 0,
  active INTEGER NOT NULL DEFAULT 1,
  created_at TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS products(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  category_id INTEGER REFERENCES categories(id) ON DELETE SET NULL,
  name TEXT NOT NULL,
  description TEXT NOT NULL DEFAULT '',
  price INTEGER NOT NULL DEFAULT 0 CHECK(price >= 0),
  image_url TEXT NOT NULL DEFAULT '',
  stock_status TEXT NOT NULL DEFAULT 'available',
  stock_qty INTEGER NOT NULL DEFAULT 0 CHECK(stock_qty >= 0),
  restock_date TEXT NOT NULL DEFAULT '',
  active INTEGER NOT NULL DEFAULT 1,
  created_at TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS product_variants(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  product_id INTEGER NOT NULL REFERENCES products(id) ON DELETE CASCADE,
  volume_ml INTEGER NOT NULL DEFAULT 0,
  price INTEGER NOT NULL DEFAULT 0 CHECK(price >= 0),
  stock_qty INTEGER NOT NULL DEFAULT 0 CHECK(stock_qty >= 0),
  active INTEGER NOT NULL DEFAULT 1,
  sort_order INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS customers(
  telegram_id INTEGER PRIMARY KEY,
  first_name TEXT NOT NULL DEFAULT '',
  last_seen TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS orders(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  order_number TEXT NOT NULL DEFAULT '',
  telegram_user_id INTEGER NOT NULL DEFAULT 0,
  customer_name TEXT NOT NULL,
  phone TEXT NOT NULL,
  address TEXT NOT NULL,
  latitude REAL,
  longitude REAL,
  items_json TEXT NOT NULL,
  subtotal INTEGER NOT NULL,
  delivery_fee INTEGER NOT NULL DEFAULT 0,
  total INTEGER NOT NULL,
  receipt_path TEXT NOT NULL DEFAULT '',
  payment_status TEXT NOT NULL DEFAULT 'pending',
  payment_reject_reason TEXT NOT NULL DEFAULT '',
  status TEXT NOT NULL DEFAULT 'new',
  eta_text TEXT NOT NULL DEFAULT '',
  customer_note TEXT NOT NULL DEFAULT '',
  created_at TEXT DEFAULT CURRENT_TIMESTAMP,
  updated_at TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS idempotency(
  key TEXT PRIMARY KEY,
  order_id INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS audit_log(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  action TEXT NOT NULL,
  entity TEXT NOT NULL,
  entity_id TEXT NOT NULL,
  detail TEXT NOT NULL DEFAULT '',
  created_at TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS notifications(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  recipient TEXT NOT NULL,
  message TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'pending',
  attempts INTEGER NOT NULL DEFAULT 0,
  last_error TEXT NOT NULL DEFAULT '',
  created_at TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS messages(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  telegram_user_id INTEGER NOT NULL,
  sender TEXT NOT NULL,            -- 'customer' | 'admin'
  body TEXT NOT NULL,
  read_by_admin INTEGER NOT NULL DEFAULT 0,
  created_at TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS store_kv(
  key TEXT PRIMARY KEY,
  value TEXT NOT NULL DEFAULT ''
);
"""


def connect() -> sqlite3.Connection:
    con = sqlite3.connect(settings.db_path, timeout=10)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys=ON")
    con.execute("PRAGMA journal_mode=WAL")
    return con


@contextmanager
def tx():
    """Yield a connection inside a transaction; commit on success, rollback on error; always close."""
    con = connect()
    try:
        con.execute("BEGIN IMMEDIATE")
        yield con
        con.commit()
    except Exception:
        con.rollback()
        raise
    finally:
        con.close()


@contextmanager
def read():
    con = connect()
    try:
        yield con
    finally:
        con.close()


# Columns added after the first release. Existing databases get them via ALTER TABLE.
PRODUCT_NEW_COLS = {
    "brand": "TEXT NOT NULL DEFAULT ''",
    "gender": "TEXT NOT NULL DEFAULT 'unisex'",
    "notes_top": "TEXT NOT NULL DEFAULT ''",
    "notes_heart": "TEXT NOT NULL DEFAULT ''",
    "notes_base": "TEXT NOT NULL DEFAULT ''",
    "views": "INTEGER NOT NULL DEFAULT 0",
}
CUSTOMER_NEW_COLS = {
    "language": "TEXT NOT NULL DEFAULT ''",
}
ORDER_NEW_COLS = {
    "delivery_method": "TEXT NOT NULL DEFAULT 'yandex'",
    "payment_method": "TEXT NOT NULL DEFAULT 'card'",
}


def _add_missing_columns(con, table: str, cols: dict) -> None:
    existing = {r[1] for r in con.execute(f"PRAGMA table_info({table})")}
    for name, ddl in cols.items():
        if name not in existing:
            con.execute(f"ALTER TABLE {table} ADD COLUMN {name} {ddl}")


def migrate(con) -> None:
    _add_missing_columns(con, "products", PRODUCT_NEW_COLS)
    _add_missing_columns(con, "orders", ORDER_NEW_COLS)
    _add_missing_columns(con, "customers", CUSTOMER_NEW_COLS)
    # Every product must have at least one purchasable variant. Old products get a single
    # variant (volume 0 = "standart") carrying their old price and stock.
    con.execute("""INSERT INTO product_variants(product_id, volume_ml, price, stock_qty)
                   SELECT id, 0, price, stock_qty FROM products
                   WHERE id NOT IN (SELECT product_id FROM product_variants)""")


def init_db(seed: bool = True) -> None:
    settings.upload_dir.mkdir(parents=True, exist_ok=True)
    con0 = connect()
    con0.executescript(SCHEMA)
    con0.close()
    with tx() as con:
        migrate(con)
        count = con.execute("SELECT COUNT(*) FROM categories").fetchone()[0]
        if seed and count == 0:
            for name, desc in [("Kiyimlar", "Kiyim va poyabzal"),
                               ("Elektronika", "Gadjetlar va texnika"),
                               ("Aksessuarlar", "Qo'shimcha buyumlar")]:
                con.execute("INSERT INTO categories(name, description) VALUES (?,?)", (name, desc))
