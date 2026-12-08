from tests.conftest import variant_of, add_product, cust, order_body, pending_notifications

JPEG = b"\xff\xd8\xff\xe0" + b"0" * 200
PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 200


def make_order(client, admin, uid=1):
    pid = add_product(client, admin, qty=10)
    return client.post("/api/orders", headers=cust(uid), json=order_body([{"variant_id": variant_of(pid), "quantity": 1}])).json()["id"]


def upload(client, oid, headers, data=JPEG, name="chek.jpg", mime="image/jpeg"):
    return client.post(f"/api/orders/{oid}/receipt", headers=headers, files={"file": (name, data, mime)})


def test_customer_uploads_receipt_and_status_becomes_review(client, admin):
    oid = make_order(client, admin)
    r = upload(client, oid, cust(1))
    assert r.status_code == 200, r.text
    assert client.get(f"/api/orders/{oid}", headers=cust(1)).json()["payment_status"] == "review"


def test_other_customer_cannot_upload_receipt(client, admin):
    oid = make_order(client, admin, uid=1)
    assert upload(client, oid, cust(2)).status_code == 404


def test_fake_file_rejected_even_if_mime_claims_image(client, admin):
    oid = make_order(client, admin)
    r = upload(client, oid, cust(1), data=b"<script>alert(1)</script>" * 5)
    assert r.status_code == 400


def test_receipt_hidden_from_customer_and_public_static(client, admin):
    oid = make_order(client, admin)
    upload(client, oid, cust(1))
    assert client.get(f"/api/admin/orders/{oid}/receipt").status_code == 401
    assert client.get(f"/api/admin/orders/{oid}/receipt", headers=cust(1)).status_code == 401
    assert client.get(f"/api/admin/orders/{oid}/receipt", headers=admin).status_code == 200
    assert client.get("/uploads/receipt_1_x.jpg").status_code == 404


def test_reject_requires_reason_and_notifies_customer(client, admin):
    oid = make_order(client, admin)
    upload(client, oid, cust(1))
    assert client.patch(f"/api/admin/orders/{oid}", headers=admin, json={"payment_status": "rejected"}).status_code == 400
    r = client.patch(f"/api/admin/orders/{oid}", headers=admin,
                     json={"payment_status": "rejected", "reject_reason": "Summa mos emas"})
    assert r.status_code == 200
    assert r.json()["payment_reject_reason"] == "Summa mos emas"
    msgs = pending_notifications("chek rad etildi")
    assert msgs and msgs[0]["recipient"].startswith("1|")


def test_approve_notifies_customer(client, admin):
    oid = make_order(client, admin)
    upload(client, oid, cust(1))
    client.patch(f"/api/admin/orders/{oid}", headers=admin, json={"payment_status": "approved"})
    assert pending_notifications("tasdiqlandi")


def test_status_and_eta_change_notifies_customer(client, admin):
    oid = make_order(client, admin)
    client.patch(f"/api/admin/orders/{oid}", headers=admin, json={"status": "on_the_way", "eta_text": "1-2 soat"})
    msgs = pending_notifications("Yo'lda")
    assert msgs and "taxminiy" in msgs[0]["message"]
    client.patch(f"/api/admin/orders/{oid}", headers=admin, json={"status": "delivered"})
    assert pending_notifications("yetkazildi")


def test_delivered_order_status_is_final(client, admin):
    oid = make_order(client, admin)
    client.patch(f"/api/admin/orders/{oid}", headers=admin, json={"status": "delivered"})
    r = client.patch(f"/api/admin/orders/{oid}", headers=admin, json={"status": "preparing"})
    assert r.status_code == 400


def test_receipt_not_accepted_after_cancel(client, admin):
    oid = make_order(client, admin)
    client.patch(f"/api/admin/orders/{oid}", headers=admin, json={"status": "cancelled"})
    assert upload(client, oid, cust(1)).status_code == 400


def test_chat_customer_to_admin_and_back(client, admin):
    client.post("/api/messages", headers=cust(5), json={"body": "Salom, buyurtmam qayerda?"})
    assert pending_notifications("Salom, buyurtmam")
    chats = client.get("/api/admin/chats", headers=admin).json()
    assert chats[0]["telegram_user_id"] == 5 and chats[0]["unread"] == 1
    client.post("/api/admin/chats/5", headers=admin, json={"body": "Yo'lda."})
    assert pending_notifications("Do'kon javobi")
    thread = client.get("/api/messages", headers=cust(5)).json()
    assert [m["sender"] for m in thread] == ["customer", "admin"]
    client.get("/api/admin/chats/5", headers=admin)  # admin opens the thread -> marked read
    assert client.get("/api/admin/chats", headers=admin).json()[0]["unread"] == 0
