from tests.conftest import add_product, cust


def test_public_catalog_hides_archived_and_filters(client, admin):
    cat = client.post("/api/admin/categories", headers=admin, json={"name": "Kiyimlar"}).json()["id"]
    a = add_product(client, admin, name="Hoodie", category_id=cat)
    add_product(client, admin, name="Kabel", category_id=None)
    client.delete(f"/api/admin/products/{a}", headers=admin)
    names = [p["name"] for p in client.get("/api/products").json()]
    assert names == ["Kabel"]


def test_search_and_category_filter(client, admin):
    cat = client.post("/api/admin/categories", headers=admin, json={"name": "Elektronika"}).json()["id"]
    add_product(client, admin, name="Quloqchin", category_id=cat)
    add_product(client, admin, name="Futbolka", category_id=None)
    assert [p["name"] for p in client.get(f"/api/products?category_id={cat}").json()] == ["Quloqchin"]
    assert [p["name"] for p in client.get("/api/products?q=futbol").json()] == ["Futbolka"]


def test_product_validation(client, admin):
    r = client.post("/api/admin/products", headers=admin, json={"name": "X", "price": -5})
    assert r.status_code == 422


def test_settings_roundtrip_and_public_read(client, admin):
    r = client.put("/api/admin/settings", headers=admin, json={
        "store_name": "Test Do'kon", "payment_instructions": "Karta: 8600 0000",
        "delivery_fee": 20000, "contact_phone": "", "working_hours": "09:00-21:00"})
    assert r.status_code == 200
    pub = client.get("/api/store").json()
    assert pub["store_name"] == "Test Do'kon" and pub["delivery_fee"] == 20000


def test_admin_summary_counts(client, admin):
    add_product(client, admin, qty=2)
    s = client.get("/api/admin/summary", headers=admin).json()
    assert s["products"] == 1 and s["orders"] == 0
