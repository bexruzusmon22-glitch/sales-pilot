import json
import logging
from fastapi import HTTPException
from .config import settings
from .db import tx, read
from .notify import notify_seller, notify_customer
from .catalog import sync_product, variant_title
from .i18n import t, customer_lang, STATUS_RU

log = logging.getLogger("salespilot.orders")
ORDER_STATUSES = {"new", "confirmed", "preparing", "on_the_way", "delivered", "cancelled"}
PAYMENT_STATUSES = {"pending", "review", "approved", "rejected"}
TERMINAL = {"delivered", "cancelled"}
STATUS_LABEL = {
    "new": "Yangi", "confirmed": "Tasdiqlandi", "preparing": "Tayyorlanmoqda",
    "on_the_way": "Yo'lda", "delivered": "Yetkazildi", "cancelled": "Bekor qilindi",
}
MAX_QTY_PER_LINE = 99
DELIVERY_METHODS = {"yandex": "Yandex (Toshkent)", "bts": "BTS (viloyatlar)"}
PAYMENT_METHODS = {"card": "Karta", "click": "Click", "payme": "Payme"}


def order_number(order_id: int) -> str:
    return f"SP{order_id:06d}"


def _money(n: int) -> str:
    return f"{n:,}".replace(",", " ") + " " + settings.currency


def _audit(con, action: str, entity_id: int | str, detail: str = "") -> None:
    con.execute("INSERT INTO audit_log(action, entity, entity_id, detail) VALUES (?,?,?,?)",
                (action, "order", str(entity_id), detail))


def _row_to_order(row) -> dict:
    d = dict(row)
    d["items"] = json.loads(d.pop("items_json"))
    d["order_number"] = order_number(d["id"])
    return d


def create_order(customer: dict, body: dict, idem_key: str = "") -> dict:
    """Create an order. Prices and stock are read from the DB; any client-sent total is ignored.
    Items are variants (product + volume), so stock and price are per volume."""
    raw_items = body.get("items") or []
    if not raw_items:
        raise HTTPException(400, "Savat bo'sh")
    delivery = body.get("delivery_method") or "yandex"
    payment = body.get("payment_method") or "card"
    if delivery not in DELIVERY_METHODS:
        raise HTTPException(400, "Yetkazib berish usuli noto'g'ri")
    if payment not in PAYMENT_METHODS:
        raise HTTPException(400, "To'lov usuli noto'g'ri")

    wanted: dict[int, int] = {}
    for item in raw_items:
        try:
            vid = int(item.get("variant_id"))
            qty = int(item.get("quantity", 1))
        except (TypeError, ValueError):
            raise HTTPException(400, "Mahsulot ma'lumoti noto'g'ri")
        if qty < 1 or qty > MAX_QTY_PER_LINE:
            raise HTTPException(400, f"Miqdor 1 dan {MAX_QTY_PER_LINE} gacha bo'lishi kerak")
        wanted[vid] = wanted.get(vid, 0) + qty

    with tx() as con:
        if idem_key:
            prev = con.execute("SELECT order_id FROM idempotency WHERE key=?", (idem_key,)).fetchone()
            if prev:
                row = con.execute("SELECT * FROM orders WHERE id=?", (prev["order_id"],)).fetchone()
                return _row_to_order(row)

        lines, subtotal = [], 0
        for vid, qty in wanted.items():
            v = con.execute(
                """SELECT v.*, p.name AS pname, p.stock_status AS pstatus, p.active AS pactive
                   FROM product_variants v JOIN products p ON p.id = v.product_id WHERE v.id=?""",
                (vid,)).fetchone()
            if not v or not v["active"] or not v["pactive"]:
                raise HTTPException(400, "Mahsulot topilmadi")
            title = f"{v['pname']} {variant_title(dict(v))}"
            if v["pstatus"] != "available":
                raise HTTPException(400, f"{title} hozir mavjud emas")
            if qty > v["stock_qty"]:
                raise HTTPException(400, f"{title} yetarli miqdorda emas (qoldiq: {v['stock_qty']})")
            lines.append({"variant_id": vid, "product_id": v["product_id"], "name": v["pname"],
                          "volume_ml": v["volume_ml"], "title": title,
                          "price": v["price"], "quantity": qty})
            subtotal += v["price"] * qty

        # Decrement stock atomically; the WHERE guard protects against any concurrent change.
        for line in lines:
            cur = con.execute(
                "UPDATE product_variants SET stock_qty = stock_qty - ? WHERE id=? AND stock_qty >= ?",
                (line["quantity"], line["variant_id"], line["quantity"]),
            )
            if cur.rowcount != 1:
                raise HTTPException(409, f"{line['title']} uchun qoldiq o'zgardi, qayta urinib ko'ring")
            sync_product(con, line["product_id"])
            con.execute(
                "UPDATE products SET stock_status='out_of_stock' WHERE id=? AND stock_qty=0 AND stock_status='available'",
                (line["product_id"],),
            )

        # Yandex delivery is charged by the store fee; BTS parcels are paid by the customer on arrival.
        fee = settings.delivery_fee if delivery == "yandex" else 0
        total = subtotal + fee
        cur = con.execute(
            """INSERT INTO orders(telegram_user_id, customer_name, phone, address, latitude, longitude,
               items_json, subtotal, delivery_fee, total, customer_note, delivery_method, payment_method)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (customer["id"], body["customer_name"], body["phone"], body["address"],
             body.get("latitude"), body.get("longitude"), json.dumps(lines, ensure_ascii=False),
             subtotal, fee, total, body.get("customer_note", ""), delivery, payment),
        )
        oid = cur.lastrowid
        con.execute("UPDATE orders SET order_number=? WHERE id=?", (order_number(oid), oid))
        con.execute("INSERT INTO customers(telegram_id, first_name) VALUES (?,?) "
                    "ON CONFLICT(telegram_id) DO UPDATE SET last_seen=CURRENT_TIMESTAMP",
                    (customer["id"], customer.get("first_name", "")))
        if idem_key:
            con.execute("INSERT INTO idempotency(key, order_id) VALUES (?,?)", (idem_key, oid))
        _audit(con, "order_created", oid, f"total={total}")
        row = con.execute("SELECT * FROM orders WHERE id=?", (oid,)).fetchone()

    order = _row_to_order(row)
    items_text = "\n".join(f"• {l['title']} × {l['quantity']} = {_money(l['price'] * l['quantity'])}" for l in lines)
    loc = ""
    if order["latitude"] is not None and order["longitude"] is not None:
        loc = f"\n📍 https://maps.google.com/?q={order['latitude']},{order['longitude']}"
    notify_seller(
        f"🛒 Yangi buyurtma {order['order_number']}\n"
        f"Mijoz: {order['customer_name']} ({order['phone']})\n"
        f"Manzil: {order['address']}{loc}\n"
        f"Yetkazish: {DELIVERY_METHODS[delivery]}\n"
        f"To'lov usuli: {PAYMENT_METHODS[payment]}\n\n{items_text}\n\n"
        f"Jami: {_money(total)}\nIzoh: {order['customer_note'] or '—'}\n"
        f"To'lov: chek kutilmoqda"
    )
    return order


def get_order_for_customer(oid: int, customer_id: int) -> dict:
    with read() as con:
        row = con.execute("SELECT * FROM orders WHERE id=?", (oid,)).fetchone()
    if not row or row["telegram_user_id"] != customer_id:
        # Same 404 for "not yours" and "missing" so ids can't be probed.
        raise HTTPException(404, "Buyurtma topilmadi")
    return _row_to_order(row)


def list_customer_orders(customer_id: int) -> list[dict]:
    with read() as con:
        rows = con.execute("SELECT * FROM orders WHERE telegram_user_id=? ORDER BY id DESC", (customer_id,)).fetchall()
    return [_row_to_order(r) for r in rows]


def attach_receipt(oid: int, customer_id: int, file_name: str, rel_path: str) -> dict:
    with tx() as con:
        row = con.execute("SELECT * FROM orders WHERE id=?", (oid,)).fetchone()
        if not row or row["telegram_user_id"] != customer_id:
            raise HTTPException(404, "Buyurtma topilmadi")
        if row["status"] in TERMINAL:
            raise HTTPException(400, "Bu buyurtmaga chek yuklab bo'lmaydi")
        con.execute("UPDATE orders SET receipt_path=?, payment_status='review', payment_reject_reason='', "
                    "updated_at=CURRENT_TIMESTAMP WHERE id=?", (rel_path, oid))
        _audit(con, "receipt_uploaded", oid, file_name)
    order_no = order_number(oid)
    notify_seller(f"🧾 {order_no} uchun chek yuklandi. Admin panelda tekshiring.",
                  file_path=str(_upload_abs(rel_path)))
    return {"ok": True, "payment_status": "review"}


def _upload_abs(rel_path: str):
    from .config import settings as s
    return s.upload_dir / rel_path


def receipt_path_for(oid: int) -> tuple[str, str]:
    with read() as con:
        row = con.execute("SELECT receipt_path FROM orders WHERE id=?", (oid,)).fetchone()
    if not row or not row["receipt_path"]:
        raise HTTPException(404, "Chek topilmadi")
    return row["receipt_path"], str(_upload_abs(row["receipt_path"]))


def update_order_admin(oid: int, status: str | None, eta_text: str | None,
                       payment_status: str | None, reject_reason: str = "") -> dict:
    if status is not None and status not in ORDER_STATUSES:
        raise HTTPException(400, "Noto'g'ri status")
    if payment_status is not None and payment_status not in PAYMENT_STATUSES:
        raise HTTPException(400, "Noto'g'ri to'lov statusi")
    if payment_status == "rejected" and not reject_reason.strip():
        raise HTTPException(400, "Rad etish sababini yozing")

    with tx() as con:
        row = con.execute("SELECT * FROM orders WHERE id=?", (oid,)).fetchone()
        if not row:
            raise HTTPException(404, "Buyurtma topilmadi")
        old_status = row["status"]
        if old_status in TERMINAL and status is not None and status != old_status:
            raise HTTPException(400, f"Yakunlangan buyurtma statusini o'zgartirib bo'lmaydi ({STATUS_LABEL[old_status]})")
        new_status = status or old_status
        new_eta = row["eta_text"] if eta_text is None else eta_text.strip()[:120]
        new_pay = payment_status or row["payment_status"]
        new_reason = reject_reason.strip() if payment_status == "rejected" else (
            "" if payment_status == "approved" else row["payment_reject_reason"])

        con.execute(
            "UPDATE orders SET status=?, eta_text=?, payment_status=?, payment_reject_reason=?, "
            "updated_at=CURRENT_TIMESTAMP WHERE id=?",
            (new_status, new_eta, new_pay, new_reason, oid),
        )
        # Cancelling returns reserved stock to the shelf (only once).
        if new_status == "cancelled" and old_status != "cancelled":
            for line in json.loads(row["items_json"]):
                vid = line.get("variant_id")
                if not vid:  # order placed before variants existed: use the product's first variant
                    vr = con.execute("SELECT id FROM product_variants WHERE product_id=? ORDER BY id LIMIT 1",
                                     (line["product_id"],)).fetchone()
                    vid = vr["id"] if vr else None
                if vid:
                    con.execute("UPDATE product_variants SET stock_qty = stock_qty + ? WHERE id=?",
                                (line["quantity"], vid))
                sync_product(con, line["product_id"])
                con.execute("UPDATE products SET stock_status='available' "
                            "WHERE id=? AND stock_status='out_of_stock' AND stock_qty > 0", (line["product_id"],))
        _audit(con, "order_updated", oid,
               f"status {old_status}->{new_status}; payment {row['payment_status']}->{new_pay}")
        updated = con.execute("SELECT * FROM orders WHERE id=?", (oid,)).fetchone()

    customer_id = updated["telegram_user_id"]
    no = order_number(oid)
    lang = customer_lang(customer_id)
    if payment_status is not None and payment_status != row["payment_status"]:
        if new_pay == "approved":
            notify_customer(customer_id, t(lang, "receipt_ok", no=no))
        elif new_pay == "rejected":
            notify_customer(customer_id, t(lang, "receipt_rejected", no=no, reason=new_reason))
    if new_status != old_status:
        if new_status == "delivered":
            msg = t(lang, "delivered", no=no)
        else:
            status_name = STATUS_RU[new_status] if lang == "ru" else STATUS_LABEL[new_status]
            msg = t(lang, "status", no=no, status=status_name)
            if new_eta and new_status not in TERMINAL:
                msg += "\n" + t(lang, "eta", eta=new_eta)
        notify_customer(customer_id, msg)
    return _row_to_order(updated)
