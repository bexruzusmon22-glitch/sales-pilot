from app.i18n import t, set_lang, get_lang, customer_lang
from tests.conftest import add_product, cust, order_body, variant_of, pending_notifications, admin  # noqa: F401


def test_texts_fall_back_to_uzbek_for_unknown_language():
    assert "xush kelibsiz" in t("xx", "welcome", store="A")
    assert "Добро пожаловать" in t("ru", "welcome", store="A")


def test_language_is_stored_per_customer(client):
    assert get_lang(42) is None and customer_lang(42) == "uz"
    set_lang(42, "ru")
    assert get_lang(42) == "ru" and customer_lang(42) == "ru"


def test_customer_gets_notifications_in_chosen_language(client, admin):
    pid = add_product(client, admin)
    set_lang(7, "ru")
    oid = client.post("/api/orders", headers=cust(7), json=order_body(
        [{"variant_id": variant_of(pid), "quantity": 1}])).json()["id"]
    r = client.patch(f"/api/admin/orders/{oid}", headers=admin, json={"payment_status": "approved", "status": "on_the_way"})
    assert r.status_code == 200, r.text
    texts = [n["message"] for n in pending_notifications("")]
    assert any("оплата подтверждена" in m for m in texts)
    assert any("В пути" in m for m in texts)
