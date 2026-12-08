import hashlib
import hmac
import json
import os
import time
from urllib.parse import urlencode
import pytest

TOKEN = "123456:TEST_TOKEN_NOT_REAL"
os.environ["BOT_TOKEN"] = TOKEN
os.environ["ADMIN_PASSWORD"] = "test-admin-pass-123"
os.environ["DEVELOPMENT_MODE"] = "0"
os.environ["SELLER_CHAT_ID"] = "999"
os.environ["DELIVERY_FEE"] = "15000"

import tempfile
from pathlib import Path
_tmp = Path(tempfile.mkdtemp(prefix="sp_test_"))
os.environ["DB_PATH"] = str(_tmp / "test.db")
os.environ["UPLOAD_DIR"] = str(_tmp / "uploads")

from fastapi.testclient import TestClient  # noqa: E402
from app import main as app_main  # noqa: E402
from app.db import connect, init_db  # noqa: E402
from app import notify, auth  # noqa: E402


def make_init_data(user_id: int, name: str = "Ali", auth_date: int | None = None, token: str = TOKEN) -> str:
    params = {
        "auth_date": str(auth_date or int(time.time())),
        "query_id": "AAH",
        "user": json.dumps({"id": user_id, "first_name": name}, separators=(",", ":")),
    }
    check = "\n".join(f"{k}={v}" for k, v in sorted(params.items()))
    secret = hmac.new(b"WebAppData", token.encode(), hashlib.sha256).digest()
    params["hash"] = hmac.new(secret, check.encode(), hashlib.sha256).hexdigest()
    return urlencode(params)


@pytest.fixture()
def client():
    db = Path(os.environ["DB_PATH"])
    for suffix in ("", "-wal", "-shm"):
        Path(str(db) + suffix).unlink(missing_ok=True)
    with TestClient(app_main.app) as c:  # runs lifespan -> init_db
        init_db()
        auth._sessions.clear()
        auth._login_attempts.clear()
        yield c


@pytest.fixture()
def admin(client):
    r = client.post("/api/admin/login", json={"password": os.environ["ADMIN_PASSWORD"]})
    assert r.status_code == 200, r.text
    return {"X-Admin-Token": r.json()["token"]}


def cust(uid: int, name: str = "Ali"):
    return {"X-Telegram-Init-Data": make_init_data(uid, name)}


def add_product(client, admin, name="Nike Hoodie", price=299000, qty=5, status="available", category_id=None,
                variants=None, gender="unisex", brand="", **extra):
    """Creates a product. Without `variants` it gets one 'standart' variant with price and qty."""
    if variants is None:
        variants = [{"volume_ml": 0, "price": price, "stock_qty": qty}]
    r = client.post("/api/admin/products", headers=admin, json={
        "name": name, "brand": brand, "gender": gender, "stock_status": status,
        "category_id": category_id, "variants": variants, **extra})
    assert r.status_code == 200, r.text
    return r.json()["id"]


def variant_of(pid: int, volume_ml: int = 0) -> int:
    with connect() as con:
        row = con.execute("SELECT id FROM product_variants WHERE product_id=? AND volume_ml=? ORDER BY id LIMIT 1",
                          (pid, volume_ml)).fetchone()
    return row["id"]


ORDER = {"customer_name": "Ali Valiyev", "phone": "+998901234567", "address": "Toshkent, Chilonzor 1",
         "latitude": 41.28, "longitude": 69.2, "customer_note": ""}


def order_body(items, **extra):
    body = dict(ORDER)
    body["items"] = items
    body.update(extra)
    return body


def pending_notifications(message_part: str = ""):
    with connect() as con:
        rows = con.execute("SELECT recipient, message FROM notifications").fetchall()
    return [dict(r) for r in rows if message_part in r["message"]]
