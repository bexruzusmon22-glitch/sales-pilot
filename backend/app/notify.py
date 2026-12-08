"""Telegram notification outbox.

Messages are written to the `notifications` table first (so an order is never lost when
Telegram is down), then sent via the Bot API. Failed sends are retried up to MAX_ATTEMPTS.
"""
import logging
from pathlib import Path
import httpx
from .config import settings
from .db import tx, read

log = logging.getLogger("salespilot.notify")
MAX_ATTEMPTS = 5
API = "https://api.telegram.org/bot{token}/{method}"


def enqueue(recipient: str, message: str, file_path: str = "") -> int:
    """Store a message for later delivery. `recipient` is a chat id (seller or customer telegram id).
    `file_path` (optional) is a private upload sent as a document."""
    with tx() as con:
        cur = con.execute(
            "INSERT INTO notifications(recipient, message, status) VALUES (?,?,?)",
            (f"{recipient}|{file_path}", message, "pending"),
        )
        return cur.lastrowid


def _split(recipient: str) -> tuple[str, str]:
    chat, _, file_path = recipient.partition("|")
    return chat, file_path


def send_pending(limit: int = 50) -> dict:
    """Try to deliver pending messages. Returns counts. Safe to call repeatedly."""
    token = settings.bot_token
    result = {"sent": 0, "failed": 0, "skipped": 0}
    if not token:
        log.warning("BOT_TOKEN yo'q: bildirishnomalar yuborilmadi (navbatda qoldi)")
        result["skipped"] = 1
        return result
    with read() as con:
        rows = con.execute(
            "SELECT id, recipient, message, attempts FROM notifications WHERE status='pending' ORDER BY id LIMIT ?",
            (limit,),
        ).fetchall()
    for row in rows:
        chat, file_path = _split(row["recipient"])
        if not chat:
            _mark(row["id"], "failed", row["attempts"] + 1, "Chat ID sozlanmagan")
            result["failed"] += 1
            continue
        ok, error = _deliver(token, chat, row["message"], file_path)
        if ok:
            _mark(row["id"], "sent", row["attempts"] + 1, "")
            result["sent"] += 1
        else:
            attempts = row["attempts"] + 1
            status = "failed" if attempts >= MAX_ATTEMPTS else "pending"
            _mark(row["id"], status, attempts, error)
            result["failed"] += 1
    return result


def _deliver(token: str, chat: str, text: str, file_path: str) -> tuple[bool, str]:
    try:
        with httpx.Client(timeout=15) as client:
            if file_path and Path(file_path).exists():
                with open(file_path, "rb") as f:
                    r = client.post(
                        API.format(token=token, method="sendDocument"),
                        data={"chat_id": chat, "caption": text[:1000]},
                        files={"document": (Path(file_path).name, f)},
                    )
            else:
                r = client.post(
                    API.format(token=token, method="sendMessage"),
                    json={"chat_id": chat, "text": text},
                )
        if r.status_code == 200 and r.json().get("ok"):
            return True, ""
        return False, f"HTTP {r.status_code}: {r.text[:200]}"
    except Exception as exc:  # network errors etc.
        log.exception("Telegram yuborishda xato")
        return False, str(exc)[:200]


def _mark(nid: int, status: str, attempts: int, error: str) -> None:
    with tx() as con:
        con.execute("UPDATE notifications SET status=?, attempts=?, last_error=? WHERE id=?",
                    (status, attempts, error, nid))


def seller_chat() -> str:
    return settings.seller_chat_id


def notify_seller(message: str, file_path: str = "") -> int | None:
    if not settings.seller_chat_id:
        log.warning("SELLER_CHAT_ID sozlanmagan: sotuvchi xabari saqlanmadi")
        return None
    return enqueue(settings.seller_chat_id, message, file_path)


def notify_customer(telegram_id: int, message: str) -> int | None:
    if not telegram_id:  # preview / unknown customer
        return None
    return enqueue(str(telegram_id), message)
