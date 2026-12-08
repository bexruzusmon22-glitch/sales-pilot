from tests.conftest import variant_of, add_product, cust, order_body, pending_notifications
from app.db import connect


def test_server_ignores_client_total_and_uses_db_prices(client, admin):
    pid = add_product(client, admin, price=299000, qty=5)
    body = order_body([{"variant_id": variant_of(pid), "quantity": 2}])
    body["total"] = 1  # client-sent total must be ignored
    r = client.post("/api/orders", json=body, headers=cust(1))
    assert r.status_code == 200, r.text
    o = r.json()
    assert o["subtotal"] == 598000
    assert o["total"] == 598000 + 15000  # DELIVERY_FEE from settings
    assert o["order_number"] == f"SP{o['id']:06d}"


def test_client_cannot_change_price_in_items(client, admin):
    pid = add_product(client, admin, price=100000, qty=5)
    r = client.post("/api/orders", headers=cust(1),
                    json=order_body([{"variant_id": variant_of(pid), "quantity": 1, "price": 1}]))
    assert r.status_code == 200
    assert r.json()["subtotal"] == 100000


def test_stock_decremented_and_insufficient_stock_rejected(client, admin):
    pid = add_product(client, admin, qty=3)
    assert client.post("/api/orders", headers=cust(1), json=order_body([{"variant_id": variant_of(pid), "quantity": 2}])).status_code == 200
    r = client.post("/api/orders", headers=cust(1), json=order_body([{"variant_id": variant_of(pid), "quantity": 2}]))
    assert r.status_code == 400
    assert "yetarli" in r.json()["detail"]
    with connect() as con:
        assert con.execute("SELECT stock_qty FROM products WHERE id=?", (pid,)).fetchone()[0] == 1


def test_selling_last_unit_marks_out_of_stock(client, admin):
    pid = add_product(client, admin, qty=1)
    client.post("/api/orders", headers=cust(1), json=order_body([{"variant_id": variant_of(pid), "quantity": 1}]))
    with connect() as con:
        row = con.execute("SELECT stock_qty, stock_status FROM products WHERE id=?", (pid,)).fetchone()
    assert row["stock_qty"] == 0 and row["stock_status"] == "out_of_stock"


def test_unavailable_product_cannot_be_ordered(client, admin):
    pid = add_product(client, admin, qty=5, status="coming_soon")
    r = client.post("/api/orders", headers=cust(1), json=order_body([{"variant_id": variant_of(pid), "quantity": 1}]))
    assert r.status_code == 400


def test_cancel_restores_stock_once(client, admin):
    pid = add_product(client, admin, qty=4)
    oid = client.post("/api/orders", headers=cust(1), json=order_body([{"variant_id": variant_of(pid), "quantity": 3}])).json()["id"]
    client.patch(f"/api/admin/orders/{oid}", headers=admin, json={"status": "cancelled"})
    client.patch(f"/api/admin/orders/{oid}", headers=admin, json={"status": "cancelled"})
    with connect() as con:
        assert con.execute("SELECT stock_qty FROM products WHERE id=?", (pid,)).fetchone()[0] == 4


def test_idempotency_key_prevents_duplicate_orders(client, admin):
    pid = add_product(client, admin, qty=5)
    h = {**cust(1), "Idempotency-Key": "abc-123"}
    a = client.post("/api/orders", headers=h, json=order_body([{"variant_id": variant_of(pid), "quantity": 1}])).json()
    b = client.post("/api/orders", headers=h, json=order_body([{"variant_id": variant_of(pid), "quantity": 1}])).json()
    assert a["id"] == b["id"]
    with connect() as con:
        assert con.execute("SELECT stock_qty FROM products WHERE id=?", (pid,)).fetchone()[0] == 4


def test_seller_notified_on_new_order(client, admin):
    pid = add_product(client, admin, qty=5)
    client.post("/api/orders", headers=cust(1), json=order_body([{"variant_id": variant_of(pid), "quantity": 1}]))
    rows = pending_notifications("Yangi buyurtma")
    assert rows and rows[0]["recipient"].startswith("999|")


def test_customer_sees_only_own_orders(client, admin):
    pid = add_product(client, admin, qty=10)
    oid = client.post("/api/orders", headers=cust(1), json=order_body([{"variant_id": variant_of(pid), "quantity": 1}])).json()["id"]
    assert client.get(f"/api/orders/{oid}", headers=cust(2)).status_code == 404
    assert client.get(f"/api/orders/{oid}", headers=cust(1)).status_code == 200
    assert client.get("/api/orders", headers=cust(2)).json() == []
