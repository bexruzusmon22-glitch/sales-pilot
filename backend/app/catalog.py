"""Catalog helpers: products with ml variants, filters, sorting and the mood recommender."""
from fastapi import HTTPException
from .db import read

GENDERS = {"male", "female", "unisex"}
STOCK_STATUSES = {"available", "out_of_stock", "coming_soon"}
SORTS = {
    "popular": "views DESC, id DESC",
    "new": "id DESC",
    "price_asc": "price ASC, id DESC",
    "price_desc": "price DESC, id DESC",
}
# Words searched in notes and description for each mood (Russian, as shown in the store).
MOOD_WORDS = {
    "fresh": ["цитрус", "свеж", "бергамот", "лимон", "мята", "морск", "грейпфрут", "зелен"],
    "sweet": ["ваниль", "карамел", "мёд", "мед", "сладк", "персик", "груш", "тонка"],
    "woody": ["дерев", "сандал", "ветив", "пачул", "кедр", "амбр", "вет"],
    "floral": ["роз", "жасмин", "цвет", "пион", "ирис", "фиалк", "орхид"],
    "spicy": ["перец", "корица", "кардам", "шафран", "имбир", "гвоздик"],
}


def load_variants(con, pids) -> dict[int, list[dict]]:
    pids = list(pids)
    out: dict[int, list[dict]] = {p: [] for p in pids}
    if not pids:
        return out
    marks = ",".join("?" * len(pids))
    rows = con.execute(
        f"SELECT * FROM product_variants WHERE product_id IN ({marks}) "
        "ORDER BY product_id, sort_order, volume_ml, id", pids).fetchall()
    for r in rows:
        out[r["product_id"]].append(dict(r))
    return out


def sync_product(con, pid: int) -> None:
    """Keep products.price (lowest active variant price) and stock_qty (sum) in step with variants."""
    r = con.execute("SELECT MIN(price) AS mn, COALESCE(SUM(stock_qty), 0) AS st FROM product_variants "
                    "WHERE product_id=? AND active=1", (pid,)).fetchone()
    con.execute("UPDATE products SET price=?, stock_qty=? WHERE id=?", (r["mn"] or 0, r["st"], pid))


def save_variants(con, pid: int, variants: list) -> None:
    """Update existing variants by id, insert new ones, and archive (not delete) the ones left out.
    Deleting would break the foreign key links that old orders rely on."""
    keep = set()
    for v in variants:
        if v.id:
            cur = con.execute("UPDATE product_variants SET volume_ml=?, price=?, stock_qty=?, active=?, "
                              "sort_order=? WHERE id=? AND product_id=?",
                              (v.volume_ml, v.price, v.stock_qty, int(v.active), len(keep), v.id, pid))
            if cur.rowcount:
                keep.add(v.id)
                continue
        cur = con.execute("INSERT INTO product_variants(product_id, volume_ml, price, stock_qty, active, sort_order) "
                          "VALUES (?,?,?,?,?,?)",
                          (pid, v.volume_ml, v.price, v.stock_qty, int(v.active), len(keep)))
        keep.add(cur.lastrowid)
    marks = ",".join("?" * len(keep))
    con.execute(f"UPDATE product_variants SET active=0 WHERE product_id=? AND id NOT IN ({marks})",
                [pid, *keep])
    sync_product(con, pid)


def variant_title(v: dict) -> str:
    return f"{v['volume_ml']} ml" if v.get("volume_ml") else "standart"


def _attach(con, rows: list[dict], public: bool = True) -> list[dict]:
    variants = load_variants(con, [r["id"] for r in rows])
    for r in rows:
        vs = variants.get(r["id"], [])
        active = [v for v in vs if v["active"]]
        r["variants"] = active if public else vs
        r["min_price"] = min((v["price"] for v in active), default=0)
        r["in_stock"] = r["stock_status"] == "available" and any(v["stock_qty"] > 0 for v in active)
    return rows


def list_products(category_id=None, q: str = "", status: str = "", gender: str = "",
                  sort: str = "new", limit: int = 100) -> list[dict]:
    sql = "SELECT * FROM products WHERE active=1"
    args: list = []
    if category_id:
        sql += " AND category_id=?"
        args.append(category_id)
    if q.strip():
        sql += " AND (name LIKE ? OR brand LIKE ? OR description LIKE ?)"
        args += [f"%{q.strip()}%"] * 3
    if status in STOCK_STATUSES:
        sql += " AND stock_status=?"
        args.append(status)
    if gender in GENDERS:
        sql += " AND gender=?"
        args.append(gender)
    sql += f" ORDER BY {SORTS.get(sort, SORTS['new'])} LIMIT ?"
    args.append(limit)
    with read() as con:
        rows = [dict(r) for r in con.execute(sql, args)]
        return _attach(con, rows)


def get_product(pid: int, public: bool = True) -> dict:
    with read() as con:
        row = con.execute("SELECT * FROM products WHERE id=? AND active=1", (pid,)).fetchone()
        if not row:
            raise HTTPException(404, "Mahsulot topilmadi")
        return _attach(con, [dict(row)], public)[0]


def recommend(gender: str = "", mood: str = "", max_price: int = 0) -> list[dict]:
    """Rule-based picker (no AI): filters by gender and budget, ranks by mood keywords in the notes."""
    words = MOOD_WORDS.get(mood, [])
    items = list_products(sort="popular", limit=200)
    scored = []
    for p in items:
        if not p["variants"] or not p["in_stock"]:
            continue
        if gender in ("male", "female") and p["gender"] not in (gender, "unisex"):
            continue
        if max_price and p["min_price"] > max_price:
            continue
        text = " ".join([p["notes_top"], p["notes_heart"], p["notes_base"], p["description"]]).lower()
        score = sum(1 for w in words if w in text)
        scored.append((score, p["views"], p))
    scored.sort(key=lambda t: (t[0], t[1]), reverse=True)
    return [p for _, _, p in scored[:5]]
