import logging
import secrets
import uuid
from contextlib import asynccontextmanager
from pathlib import Path
import asyncio
from fastapi import Depends, FastAPI, File, Form, Header, HTTPException, Query, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, field_validator
from .config import settings, BACKEND_DIR
from .db import init_db, read, tx
from . import auth, orders as svc, notify, catalog as cat

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("salespilot")

MAX_RECEIPT_BYTES = 5 * 1024 * 1024
MAGIC = {  # content sniffing: declared MIME type alone is not trusted
    b"\xff\xd8\xff": (".jpg", "image/jpeg"),
    b"\x89PNG\r\n\x1a\n": (".png", "image/png"),
    b"%PDF-": (".pdf", "application/pdf"),
}


async def _notifier_loop():
    while True:
        try:
            await asyncio.to_thread(notify.send_pending)
        except Exception:
            log.exception("notifier loop xato")
        await asyncio.sleep(20)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    task = asyncio.create_task(_notifier_loop())
    yield
    task.cancel()


app = FastAPI(title="SalesPilot AI Store API", version="0.2.0", lifespan=lifespan)
# Mini App is served from another origin; the API is protected by headers, not cookies, so CORS is open.
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_credentials=False,
                   allow_methods=["*"], allow_headers=["*"])


# ---------- schemas ----------
class CategoryIn(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    description: str = Field(default="", max_length=300)
    active: bool = True


class VariantIn(BaseModel):
    id: int | None = None
    volume_ml: int = Field(default=0, ge=0, le=5000)
    price: int = Field(ge=0, le=1_000_000_000)
    stock_qty: int = Field(default=0, ge=0, le=1_000_000)
    active: bool = True


class ProductIn(BaseModel):
    category_id: int | None = None
    name: str = Field(min_length=1, max_length=120)
    brand: str = Field(default="", max_length=80)
    gender: str = "unisex"
    description: str = Field(default="", max_length=2000)
    notes_top: str = Field(default="", max_length=200)
    notes_heart: str = Field(default="", max_length=200)
    notes_base: str = Field(default="", max_length=200)
    image_url: str = Field(default="", max_length=500)
    stock_status: str = "available"
    restock_date: str = Field(default="", max_length=10)
    active: bool = True
    variants: list[VariantIn] = Field(min_length=1, max_length=20)

    @field_validator("stock_status")
    @classmethod
    def _status(cls, v):
        if v not in cat.STOCK_STATUSES:
            raise ValueError("stock_status noto'g'ri")
        return v

    @field_validator("gender")
    @classmethod
    def _gender(cls, v):
        if v not in cat.GENDERS:
            raise ValueError("gender noto'g'ri")
        return v


class OrderItem(BaseModel):
    variant_id: int
    quantity: int = Field(default=1, ge=1, le=99)


class OrderIn(BaseModel):
    customer_name: str = Field(min_length=2, max_length=100)
    phone: str = Field(min_length=7, max_length=20)
    address: str = Field(min_length=5, max_length=300)
    latitude: float | None = None
    longitude: float | None = None
    items: list[OrderItem] = Field(min_length=1, max_length=50)
    customer_note: str = Field(default="", max_length=500)
    delivery_method: str = Field(default="yandex", max_length=20)
    payment_method: str = Field(default="card", max_length=20)


class StatusIn(BaseModel):
    status: str | None = None
    eta_text: str | None = Field(default=None, max_length=120)
    payment_status: str | None = None
    reject_reason: str = Field(default="", max_length=300)


class LoginIn(BaseModel):
    password: str


class MessageIn(BaseModel):
    body: str = Field(min_length=1, max_length=1000)


class SettingsIn(BaseModel):
    store_name: str = Field(min_length=1, max_length=80)
    payment_instructions: str = Field(max_length=1000)
    delivery_fee: int = Field(ge=0, le=1_000_000)
    contact_phone: str = Field(default="", max_length=30)
    working_hours: str = Field(default="", max_length=80)
    instagram_url: str = Field(default="", max_length=200)
    channel_url: str = Field(default="", max_length=200)
    support_username: str = Field(default="", max_length=60)


def admin_required(x_admin_token: str = Header(default="")):
    auth.verify_admin(x_admin_token)


def store_config() -> dict:
    defaults = {
        "store_name": settings.store_name,
        "payment_instructions": settings.payment_instructions,
        "delivery_fee": str(settings.delivery_fee),
        "contact_phone": "",
        "working_hours": "",
        "instagram_url": "",
        "channel_url": "",
        "support_username": "",
    }
    with read() as con:
        for r in con.execute("SELECT key, value FROM store_kv"):
            defaults[r["key"]] = r["value"]
    return {
        "store_name": defaults["store_name"],
        "payment_instructions": defaults["payment_instructions"],
        "delivery_fee": int(defaults["delivery_fee"] or 0),
        "contact_phone": defaults["contact_phone"],
        "working_hours": defaults["working_hours"],
        "instagram_url": defaults["instagram_url"],
        "channel_url": defaults["channel_url"],
        "support_username": defaults["support_username"],
        "currency": settings.currency,
    }


# ---------- public / customer ----------
@app.get("/api/health")
def health():
    return {"ok": True, "service": "SalesPilot AI", "telegram_configured": bool(settings.bot_token)}


@app.get("/api/store")
def store():
    return store_config()


@app.get("/api/categories")
def categories():
    with read() as con:
        return [dict(r) for r in con.execute(
            "SELECT id, name, description FROM categories WHERE active=1 ORDER BY sort_order, id")]


@app.get("/api/products")
def products(category_id: int | None = None, q: str = "", status: str = "", gender: str = "",
             sort: str = "new", limit: int = Query(default=100, ge=1, le=200)):
    return cat.list_products(category_id=category_id, q=q, status=status, gender=gender,
                             sort=sort, limit=limit)


@app.get("/api/products/{pid}")
def product_detail(pid: int):
    """Opening a product counts as a view (used for the 'popular' ranking)."""
    with tx() as con:
        cur = con.execute("UPDATE products SET views = views + 1 WHERE id=? AND active=1", (pid,))
        if not cur.rowcount:
            raise HTTPException(404, "Mahsulot topilmadi")
    return cat.get_product(pid)


@app.get("/api/recommend")
def recommend(gender: str = "", mood: str = "", max_price: int = Query(default=0, ge=0, le=1_000_000_000)):
    return cat.recommend(gender=gender, mood=mood, max_price=max_price)


@app.post("/api/orders")
def create_order(body: OrderIn, customer=Depends(auth.current_customer),
                 idempotency_key: str = Header(default="", alias="Idempotency-Key")):
    payload = body.model_dump()
    payload["items"] = [i.model_dump() for i in body.items]
    return svc.create_order(customer, payload, idempotency_key[:100])


@app.get("/api/orders")
def my_orders(customer=Depends(auth.current_customer)):
    return svc.list_customer_orders(customer["id"])


@app.get("/api/orders/{oid}")
def my_order(oid: int, customer=Depends(auth.current_customer)):
    return svc.get_order_for_customer(oid, customer["id"])


ALLOWED_RECEIPT_EXT = {".jpg", ".jpeg", ".png", ".pdf", ".webp"}


@app.post("/api/orders/{oid}/receipt")
async def upload_receipt(oid: int, file: UploadFile = File(...), customer=Depends(auth.current_customer)):
    data = await file.read(MAX_RECEIPT_BYTES + 1)
    if not data:
        raise HTTPException(400, "Fayl bo'sh")
    if len(data) > MAX_RECEIPT_BYTES:
        raise HTTPException(413, "Chek hajmi 5 MB dan oshmasligi kerak")
    ext = None
    if data[:3] == b"\xff\xd8\xff":
        ext = ".jpg"
    elif data[:8] == b"\x89PNG\r\n\x1a\n":
        ext = ".png"
    elif data[:5] == b"%PDF-":
        ext = ".pdf"
    elif data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        ext = ".webp"
    if ext is None:
        raise HTTPException(400, "Chek JPG, PNG, WEBP yoki PDF bo'lishi kerak")
    # Ownership is checked before the file is written to disk.
    svc.get_order_for_customer(oid, customer["id"])
    name = f"receipt_{oid}_{uuid.uuid4().hex}{ext}"
    dest = settings.upload_dir / name
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(data)
    try:
        return svc.attach_receipt(oid, customer["id"], Path(file.filename or "receipt").name[:80], name)
    except HTTPException:
        dest.unlink(missing_ok=True)
        raise


@app.get("/api/messages")
def my_messages(customer=Depends(auth.current_customer)):
    with read() as con:
        return [dict(r) for r in con.execute(
            "SELECT id, sender, body, created_at FROM messages WHERE telegram_user_id=? ORDER BY id",
            (customer["id"],))]


@app.post("/api/messages")
def send_to_store(body: MessageIn, customer=Depends(auth.current_customer)):
    with tx() as con:
        con.execute("INSERT INTO messages(telegram_user_id, sender, body) VALUES (?,?,?)",
                    (customer["id"], "customer", body.body.strip()))
    notify.notify_seller(f"💬 Mijoz ({customer.get('id')}): {body.body.strip()}\nJavob berish: Admin → Chats")
    return {"ok": True}


# ---------- admin auth ----------
@app.post("/api/admin/login")
def admin_login(body: LoginIn, request: Request):
    ip = request.client.host if request.client else "unknown"
    return {"token": auth.admin_login(body.password, ip)}


@app.post("/api/admin/logout", dependencies=[Depends(admin_required)])
def admin_logout(x_admin_token: str = Header(default="")):
    auth.admin_logout(x_admin_token)
    return {"ok": True}


# ---------- admin: categories ----------
@app.get("/api/admin/categories", dependencies=[Depends(admin_required)])
def admin_categories():
    with read() as con:
        return [dict(r) for r in con.execute("SELECT * FROM categories ORDER BY sort_order, id")]


@app.post("/api/admin/categories", dependencies=[Depends(admin_required)])
def add_category(body: CategoryIn):
    with tx() as con:
        cur = con.execute("INSERT INTO categories(name, description, active) VALUES (?,?,?)",
                          (body.name.strip(), body.description, int(body.active)))
        return {"id": cur.lastrowid}


@app.put("/api/admin/categories/{cid}", dependencies=[Depends(admin_required)])
def edit_category(cid: int, body: CategoryIn):
    with tx() as con:
        cur = con.execute("UPDATE categories SET name=?, description=?, active=? WHERE id=?",
                          (body.name.strip(), body.description, int(body.active), cid))
        if not cur.rowcount:
            raise HTTPException(404, "Kategoriya topilmadi")
    return {"ok": True}


@app.delete("/api/admin/categories/{cid}", dependencies=[Depends(admin_required)])
def delete_category(cid: int):
    with tx() as con:
        cur = con.execute("DELETE FROM categories WHERE id=?", (cid,))
        if not cur.rowcount:
            raise HTTPException(404, "Kategoriya topilmadi")
    return {"ok": True}


# ---------- admin: products ----------
@app.get("/api/admin/products", dependencies=[Depends(admin_required)])
def admin_products():
    with read() as con:
        rows = [dict(r) for r in con.execute("SELECT * FROM products ORDER BY id DESC")]
        return cat._attach(con, rows, public=False)


@app.post("/api/admin/products", dependencies=[Depends(admin_required)])
def add_product(body: ProductIn):
    with tx() as con:
        cur = con.execute(
            """INSERT INTO products(category_id, name, brand, gender, description, notes_top, notes_heart,
               notes_base, image_url, stock_status, restock_date, active) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
            (body.category_id, body.name.strip(), body.brand.strip(), body.gender, body.description,
             body.notes_top, body.notes_heart, body.notes_base, body.image_url,
             body.stock_status, body.restock_date, int(body.active)))
        pid = cur.lastrowid
        cat.save_variants(con, pid, body.variants)
        return {"id": pid}


@app.put("/api/admin/products/{pid}", dependencies=[Depends(admin_required)])
def edit_product(pid: int, body: ProductIn):
    with tx() as con:
        cur = con.execute(
            """UPDATE products SET category_id=?, name=?, brand=?, gender=?, description=?, notes_top=?,
               notes_heart=?, notes_base=?, image_url=?, stock_status=?, restock_date=?, active=?
               WHERE id=?""",
            (body.category_id, body.name.strip(), body.brand.strip(), body.gender, body.description,
             body.notes_top, body.notes_heart, body.notes_base, body.image_url,
             body.stock_status, body.restock_date, int(body.active), pid))
        if not cur.rowcount:
            raise HTTPException(404, "Mahsulot topilmadi")
        cat.save_variants(con, pid, body.variants)
    return {"ok": True}


@app.delete("/api/admin/products/{pid}", dependencies=[Depends(admin_required)])
def archive_product(pid: int):
    """Archive (hide from store). Past orders keep their product snapshot, so no hard delete."""
    with tx() as con:
        cur = con.execute("UPDATE products SET active=0 WHERE id=?", (pid,))
        if not cur.rowcount:
            raise HTTPException(404, "Mahsulot topilmadi")
    return {"ok": True}


@app.post("/api/admin/products/{pid}/image", dependencies=[Depends(admin_required)])
async def upload_product_image(pid: int, file: UploadFile = File(...)):
    data = await file.read(3 * 1024 * 1024 + 1)
    if len(data) > 3 * 1024 * 1024:
        raise HTTPException(413, "Rasm 3 MB dan oshmasligi kerak")
    ext = None
    if data[:3] == b"\xff\xd8\xff":
        ext = ".jpg"
    elif data[:8] == b"\x89PNG\r\n\x1a\n":
        ext = ".png"
    elif data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        ext = ".webp"
    if ext is None:
        raise HTTPException(400, "Rasm JPG, PNG yoki WEBP bo'lishi kerak")
    name = f"product_{pid}_{uuid.uuid4().hex}{ext}"
    dest = settings.upload_dir / "products" / name
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(data)
    url = f"/uploads/products/{name}"
    with tx() as con:
        cur = con.execute("UPDATE products SET image_url=? WHERE id=?", (url, pid))
        if not cur.rowcount:
            dest.unlink(missing_ok=True)
            raise HTTPException(404, "Mahsulot topilmadi")
    return {"image_url": url}


# ---------- admin: orders & payments ----------
@app.get("/api/admin/summary", dependencies=[Depends(admin_required)])
def summary():
    with read() as con:
        o = con.execute("SELECT COUNT(*) n, COALESCE(SUM(CASE WHEN payment_status='approved' OR status='delivered' "
                        "THEN total END),0) revenue FROM orders WHERE status!='cancelled'").fetchone()
        today = con.execute("SELECT COUNT(*) n, COALESCE(SUM(total),0) s FROM orders "
                            "WHERE date(created_at)=date('now') AND status!='cancelled'").fetchone()
        pending = con.execute("SELECT COUNT(*) FROM orders WHERE status='new'").fetchone()[0]
        review = con.execute("SELECT COUNT(*) FROM orders WHERE payment_status='review'").fetchone()[0]
        products_n = con.execute("SELECT COUNT(*) FROM products WHERE active=1").fetchone()[0]
        low = [dict(r) for r in con.execute(
            "SELECT id, name, stock_qty, stock_status FROM products WHERE active=1 AND "
            "(stock_status!='available' OR stock_qty<=3) ORDER BY stock_qty LIMIT 20")]
        customers_n = con.execute("SELECT COUNT(*) FROM customers").fetchone()[0]
    return {"orders": o["n"], "revenue": o["revenue"], "today_orders": today["n"], "today_sales": today["s"],
            "pending": pending, "payment_review": review, "products": products_n,
            "customers": customers_n, "low_stock": low}


@app.get("/api/admin/orders", dependencies=[Depends(admin_required)])
def admin_orders(status: str = "", payment: str = "", q: str = ""):
    sql, args = "SELECT * FROM orders WHERE 1=1", []
    if status:
        sql += " AND status=?"; args.append(status)
    if payment:
        sql += " AND payment_status=?"; args.append(payment)
    if q.strip():
        sql += " AND (customer_name LIKE ? OR phone LIKE ? OR CAST(id AS TEXT)=?)"
        term = q.strip()
        args += [f"%{term}%", f"%{term}%", term.lstrip("#").lstrip("SP").lstrip("0") or "0"]
    sql += " ORDER BY id DESC LIMIT 300"
    with read() as con:
        rows = con.execute(sql, args).fetchall()
    return [svc._row_to_order(r) for r in rows]


@app.get("/api/admin/orders/{oid}", dependencies=[Depends(admin_required)])
def admin_order(oid: int):
    with read() as con:
        row = con.execute("SELECT * FROM orders WHERE id=?", (oid,)).fetchone()
    if not row:
        raise HTTPException(404, "Buyurtma topilmadi")
    return svc._row_to_order(row)


@app.patch("/api/admin/orders/{oid}", dependencies=[Depends(admin_required)])
def admin_update_order(oid: int, body: StatusIn):
    return svc.update_order_admin(oid, body.status, body.eta_text, body.payment_status, body.reject_reason)


@app.get("/api/admin/orders/{oid}/receipt", dependencies=[Depends(admin_required)])
def admin_receipt(oid: int):
    rel, absolute = svc.receipt_path_for(oid)
    if not Path(absolute).exists():
        raise HTTPException(404, "Chek fayli topilmadi")
    return FileResponse(absolute, filename=rel)


# ---------- admin: customers, chats, notifications, settings ----------
@app.get("/api/admin/customers", dependencies=[Depends(admin_required)])
def admin_customers():
    with read() as con:
        return [dict(r) for r in con.execute("""
            SELECT c.telegram_id, c.first_name, c.last_seen,
                   (SELECT COUNT(*) FROM orders o WHERE o.telegram_user_id=c.telegram_id) AS orders_count,
                   (SELECT COALESCE(SUM(total),0) FROM orders o WHERE o.telegram_user_id=c.telegram_id
                        AND o.status!='cancelled') AS spent
            FROM customers c ORDER BY c.last_seen DESC LIMIT 500""")]


@app.get("/api/admin/chats", dependencies=[Depends(admin_required)])
def admin_chats():
    with read() as con:
        return [dict(r) for r in con.execute("""
            SELECT g.telegram_user_id, g.last_id, last.body AS last_body, last.created_at AS last_at,
                   g.unread,
                   (SELECT first_name FROM customers c WHERE c.telegram_id=g.telegram_user_id) AS first_name
            FROM (SELECT telegram_user_id, MAX(id) AS last_id,
                         SUM(CASE WHEN sender='customer' AND read_by_admin=0 THEN 1 ELSE 0 END) AS unread
                  FROM messages GROUP BY telegram_user_id) g
            JOIN messages last ON last.id = g.last_id
            ORDER BY g.last_id DESC""")]


@app.get("/api/admin/chats/{tg_id}", dependencies=[Depends(admin_required)])
def admin_chat(tg_id: int):
    with tx() as con:
        con.execute("UPDATE messages SET read_by_admin=1 WHERE telegram_user_id=? AND sender='customer'", (tg_id,))
        return [dict(r) for r in con.execute(
            "SELECT id, sender, body, created_at FROM messages WHERE telegram_user_id=? ORDER BY id", (tg_id,))]


@app.post("/api/admin/chats/{tg_id}", dependencies=[Depends(admin_required)])
def admin_reply(tg_id: int, body: MessageIn):
    with tx() as con:
        con.execute("INSERT INTO messages(telegram_user_id, sender, body, read_by_admin) VALUES (?,?,?,1)",
                    (tg_id, "admin", body.body.strip()))
    notify.notify_customer(tg_id, f"💬 Do'kon javobi:\n{body.body.strip()}")
    return {"ok": True}


@app.get("/api/admin/notifications", dependencies=[Depends(admin_required)])
def admin_notifications():
    with read() as con:
        return [dict(r) for r in con.execute(
            "SELECT id, recipient, message, status, attempts, last_error, created_at FROM notifications "
            "ORDER BY id DESC LIMIT 200")]


@app.post("/api/admin/notifications/retry", dependencies=[Depends(admin_required)])
def retry_notifications():
    return notify.send_pending()


@app.get("/api/admin/audit", dependencies=[Depends(admin_required)])
def audit():
    with read() as con:
        return [dict(r) for r in con.execute("SELECT * FROM audit_log ORDER BY id DESC LIMIT 200")]


@app.get("/api/admin/settings", dependencies=[Depends(admin_required)])
def get_settings():
    return store_config()


@app.put("/api/admin/settings", dependencies=[Depends(admin_required)])
def put_settings(body: SettingsIn):
    values = {"store_name": body.store_name.strip(), "payment_instructions": body.payment_instructions,
              "delivery_fee": str(body.delivery_fee), "contact_phone": body.contact_phone,
              "working_hours": body.working_hours, "instagram_url": body.instagram_url.strip(),
              "channel_url": body.channel_url.strip(), "support_username": body.support_username.strip().lstrip("@")}
    with tx() as con:
        for k, v in values.items():
            con.execute("INSERT INTO store_kv(key, value) VALUES (?,?) "
                        "ON CONFLICT(key) DO UPDATE SET value=excluded.value", (k, v))
    return store_config()


# Product images are public (store catalog). Receipts are NOT served statically; see admin_receipt.
settings.upload_dir.mkdir(parents=True, exist_ok=True)
(settings.upload_dir / "products").mkdir(parents=True, exist_ok=True)
app.mount("/uploads/products", StaticFiles(directory=str(settings.upload_dir / "products")), name="product-images")

# Production: the built Mini App / admin (frontend/dist) is served by the same process, so one
# Railway service gives both the site and the API. Mounted LAST so /api routes take precedence.
_WEB_DIST = BACKEND_DIR.parent / "frontend" / "dist"
if (_WEB_DIST / "index.html").exists():
    app.mount("/", StaticFiles(directory=str(_WEB_DIST), html=True), name="web")
