import time
from tests.conftest import variant_of, make_init_data, cust, TOKEN
from app.auth import verify_password, hash_password


def test_admin_wrong_password_rejected(client):
    r = client.post("/api/admin/login", json={"password": "wrong"})
    assert r.status_code == 401


def test_admin_routes_need_token(client, admin):
    assert client.get("/api/admin/orders").status_code == 401
    assert client.get("/api/admin/orders", headers={"X-Admin-Token": "forged"}).status_code == 401
    assert client.get("/api/admin/orders", headers=admin).status_code == 200


def test_admin_logout_invalidates_token(client, admin):
    client.post("/api/admin/logout", headers=admin)
    assert client.get("/api/admin/orders", headers=admin).status_code == 401


def test_admin_login_rate_limited(client):
    for _ in range(10):
        client.post("/api/admin/login", json={"password": "x"})
    r = client.post("/api/admin/login", json={"password": "x"})
    assert r.status_code == 429


def test_password_hash_roundtrip():
    h = hash_password("secret")
    assert verify_password("secret", h)
    assert not verify_password("other", h)
    assert "secret" not in h


def test_customer_needs_telegram_initdata(client):
    r = client.post("/api/orders", json={"customer_name": "Ali", "phone": "+998901112233",
                                         "address": "Toshkent 1", "items": [{"variant_id": 1}]})
    assert r.status_code == 401


def test_tampered_initdata_rejected(client):
    good = make_init_data(42)
    tampered = good.replace("%22id%22%3A42", "%22id%22%3A43")
    r = client.get("/api/orders", headers={"X-Telegram-Init-Data": tampered})
    assert r.status_code == 401


def test_initdata_with_wrong_bot_token_rejected(client):
    r = client.get("/api/orders", headers={"X-Telegram-Init-Data": make_init_data(42, token="999:FAKE")})
    assert r.status_code == 401


def test_stale_initdata_rejected(client):
    r = client.get("/api/orders", headers={"X-Telegram-Init-Data": make_init_data(42, auth_date=int(time.time()) - 90000)})
    assert r.status_code == 401


def test_valid_initdata_accepted(client):
    r = client.get("/api/orders", headers=cust(42))
    assert r.status_code == 200 and r.json() == []


def test_dev_mode_bypass_only_when_enabled(client, monkeypatch):
    monkeypatch.setenv("DEVELOPMENT_MODE", "1")
    assert client.get("/api/orders").status_code == 200
    monkeypatch.setenv("DEVELOPMENT_MODE", "0")
    assert client.get("/api/orders").status_code == 401
