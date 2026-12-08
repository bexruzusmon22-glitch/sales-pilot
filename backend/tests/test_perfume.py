import os
from tests.conftest import add_product, cust, order_body, variant_of, connect, admin  # noqa: F401

VARIANTS = [{"volume_ml": 2, "price": 40000, "stock_qty": 3},
            {"volume_ml": 5, "price": 90000, "stock_qty": 2},
            {"volume_ml": 10, "price": 160000, "stock_qty": 1}]


def test_each_volume_has_own_price_and_stock(client, admin):
    pid = add_product(client, admin, name="Oud", variants=VARIANTS, brand="Maison")
    p = client.get(f"/api/products/{pid}").json()
    assert [v["volume_ml"] for v in p["variants"]] == [2, 5, 10]
    assert p["min_price"] == 40000
    assert p["brand"] == "Maison"
    r = client.post("/api/orders", headers=cust(1), json=order_body([
        {"variant_id": p["variants"][1]["id"], "quantity": 2}]))
    assert r.status_code == 200, r.text
    assert r.json()["subtotal"] == 180000
    # 5 ml sold out; 2 ml still has stock
    assert client.post("/api/orders", headers=cust(1), json=order_body([
        {"variant_id": p["variants"][1]["id"], "quantity": 1}])).status_code == 400
    assert client.post("/api/orders", headers=cust(1), json=order_body([
        {"variant_id": p["variants"][0]["id"], "quantity": 3}])).status_code == 200


def test_product_stock_is_sum_of_variants(client, admin):
    pid = add_product(client, admin, variants=VARIANTS)
    with connect() as con:
        row = con.execute("SELECT price, stock_qty FROM products WHERE id=?", (pid,)).fetchone()
    assert row["price"] == 40000 and row["stock_qty"] == 6


def test_cancel_restores_only_that_variant(client, admin):
    pid = add_product(client, admin, variants=VARIANTS)
    oid = client.post("/api/orders", headers=cust(1), json=order_body([
        {"variant_id": variant_of(pid, 10), "quantity": 1}])).json()["id"]
    assert client.get(f"/api/products/{pid}").json()["in_stock"] is True
    client.patch(f"/api/admin/orders/{oid}", headers=admin, json={"status": "cancelled"})
    with connect() as con:
        assert con.execute("SELECT stock_qty FROM product_variants WHERE id=?",
                           (variant_of(pid, 10),)).fetchone()[0] == 1


def test_editing_variants_archives_removed_ones(client, admin):
    pid = add_product(client, admin, variants=VARIANTS)
    keep = variant_of(pid, 5)
    r = client.put(f"/api/admin/products/{pid}", headers=admin, json={
        "name": "Oud", "variants": [{"id": keep, "volume_ml": 5, "price": 95000, "stock_qty": 7}]})
    assert r.status_code == 200, r.text
    p = client.get(f"/api/products/{pid}").json()
    assert [(v["volume_ml"], v["price"], v["stock_qty"]) for v in p["variants"]] == [(5, 95000, 7)]


def test_gender_filter_and_sort(client, admin):
    add_product(client, admin, name="A", gender="male", variants=[{"volume_ml": 5, "price": 50000, "stock_qty": 1}])
    add_product(client, admin, name="B", gender="female", variants=[{"volume_ml": 5, "price": 20000, "stock_qty": 1}])
    add_product(client, admin, name="C", gender="unisex", variants=[{"volume_ml": 5, "price": 30000, "stock_qty": 1}])
    names = lambda url: [p["name"] for p in client.get(url).json()]
    assert names("/api/products?gender=male") == ["A"]
    assert names("/api/products?gender=unisex") == ["C"]
    assert names("/api/products?sort=price_asc") == ["B", "C", "A"]
    assert names("/api/products?sort=price_desc") == ["A", "C", "B"]


def test_popular_sorts_by_views(client, admin):
    a = add_product(client, admin, name="A")
    b = add_product(client, admin, name="B")
    client.get(f"/api/products/{b}")
    client.get(f"/api/products/{b}")
    client.get(f"/api/products/{a}")
    names = [p["name"] for p in client.get("/api/products?sort=popular").json()]
    assert names == ["B", "A"]


def test_recommend_filters_gender_budget_and_ranks_by_mood(client, admin):
    add_product(client, admin, name="Sweet", gender="female", notes_top="", notes_heart="",
                notes_base="ваниль, карамель", variants=[{"volume_ml": 5, "price": 60000, "stock_qty": 1}])
    add_product(client, admin, name="Citrus", gender="unisex", notes_top="бергамот, лимон",
                variants=[{"volume_ml": 5, "price": 40000, "stock_qty": 1}])
    add_product(client, admin, name="Dear", gender="male", variants=[{"volume_ml": 5, "price": 500000, "stock_qty": 1}])
    names = [p["name"] for p in client.get("/api/recommend?gender=female&mood=fresh").json()]
    assert names == ["Citrus", "Sweet"]
    names = [p["name"] for p in client.get("/api/recommend?max_price=50000").json()]
    assert names == ["Citrus"]


def test_delivery_and_payment_methods(client, admin):
    pid = add_product(client, admin, variants=VARIANTS)
    vid = variant_of(pid, 2)
    r = client.post("/api/orders", headers=cust(1), json=order_body(
        [{"variant_id": vid, "quantity": 1}], delivery_method="bts", payment_method="payme"))
    assert r.status_code == 200
    assert r.json()["delivery_fee"] == 0 and r.json()["payment_method"] == "payme"
    r = client.post("/api/orders", headers=cust(1), json=order_body(
        [{"variant_id": vid, "quantity": 1}], payment_method="cash"))
    assert r.status_code == 400
    r = client.post("/api/orders", headers=cust(1), json=order_body(
        [{"variant_id": vid, "quantity": 1}], delivery_method="drone"))
    assert r.status_code == 400


def test_settings_contact_links_roundtrip(client, admin):
    r = client.put("/api/admin/settings", headers=admin, json={
        "store_name": "Aroma", "payment_instructions": "x", "delivery_fee": 15000,
        "instagram_url": "https://instagram.com/aroma", "channel_url": "https://t.me/aroma",
        "support_username": "@aroma_support"})
    assert r.status_code == 200
    s = client.get("/api/store").json()
    assert s["instagram_url"] == "https://instagram.com/aroma"
    assert s["support_username"] == "aroma_support"


def test_migration_gives_old_products_a_variant(tmp_path, monkeypatch):
    """A database from the first release (single price on products) gets a standard variant."""
    import sqlite3
    from app import db as dbmod
    old = tmp_path / "old.db"
    con = sqlite3.connect(old)
    con.executescript("""
      CREATE TABLE products(id INTEGER PRIMARY KEY, name TEXT, price INTEGER, stock_qty INTEGER, active INTEGER DEFAULT 1);
      INSERT INTO products(name, price, stock_qty) VALUES ('Old', 77000, 4);
      CREATE TABLE orders(id INTEGER PRIMARY KEY, items_json TEXT);
      CREATE TABLE customers(telegram_id INTEGER PRIMARY KEY, first_name TEXT NOT NULL DEFAULT '', last_seen TEXT);
      CREATE TABLE product_variants(id INTEGER PRIMARY KEY, product_id INTEGER, volume_ml INTEGER,
                                    price INTEGER, stock_qty INTEGER, active INTEGER DEFAULT 1, sort_order INTEGER DEFAULT 0);
    """)
    con.commit()
    con.close()
    con = sqlite3.connect(old)
    con.row_factory = sqlite3.Row
    dbmod.migrate(con)
    con.commit()
    row = con.execute("SELECT volume_ml, price, stock_qty FROM product_variants").fetchone()
    assert (row["volume_ml"], row["price"], row["stock_qty"]) == (0, 77000, 4)
    cols = {r[1] for r in con.execute("PRAGMA table_info(products)")}
    assert {"brand", "gender", "notes_top", "views"} <= cols
