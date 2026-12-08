import hashlib
import hmac
import json
import secrets
import time
from urllib.parse import parse_qsl
from fastapi import Header, HTTPException
from .config import settings

INITDATA_MAX_AGE = 24 * 3600
SESSION_TTL = 8 * 3600
_sessions: dict[str, float] = {}          # token -> expiry (in-memory; admin re-logs after restart)
_login_attempts: dict[str, list[float]] = {}
LOGIN_WINDOW = 15 * 60
LOGIN_MAX = 10

# ---- password hashing (stdlib PBKDF2, no extra deps) ----
def hash_password(password: str, salt: bytes | None = None) -> str:
    salt = salt or secrets.token_bytes(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 200_000)
    return f"pbkdf2_sha256${salt.hex()}${dk.hex()}"

def verify_password(password: str, stored: str) -> bool:
    try:
        _, salt_hex, hash_hex = stored.split("$")
    except ValueError:
        return False
    candidate = hash_password(password, bytes.fromhex(salt_hex))
    return hmac.compare_digest(candidate, stored)

_ADMIN_HASH: str | None = None

def admin_hash() -> str:
    global _ADMIN_HASH
    if _ADMIN_HASH is None or not verify_password(settings.admin_password, _ADMIN_HASH):
        _ADMIN_HASH = hash_password(settings.admin_password) if settings.admin_password else ""
    return _ADMIN_HASH

# ---- admin login / sessions ----
def check_login_rate(ip: str) -> None:
    now = time.time()
    attempts = [t for t in _login_attempts.get(ip, []) if now - t < LOGIN_WINDOW]
    if len(attempts) >= LOGIN_MAX:
        _login_attempts[ip] = attempts
        raise HTTPException(429, "Juda ko'p urinish. Keyinroq qayta urining.")
    attempts.append(now)
    _login_attempts[ip] = attempts

def admin_login(password: str, ip: str) -> str:
    check_login_rate(ip)
    if not settings.admin_password or not verify_password(password, admin_hash()):
        raise HTTPException(401, "Parol noto'g'ri")
    token = secrets.token_urlsafe(32)
    _sessions[token] = time.time() + SESSION_TTL
    _login_attempts.pop(ip, None)
    return token

def admin_logout(token: str) -> None:
    _sessions.pop(token, None)

def verify_admin(x_admin_token: str = Header(default="")) -> None:
    expiry = _sessions.get(x_admin_token)
    if not expiry or expiry < time.time():
        _sessions.pop(x_admin_token, None)
        raise HTTPException(401, "Admin ruxsati yo'q")

# ---- Telegram WebApp initData ----
def verify_telegram_init_data(init_data: str) -> dict:
    token = settings.bot_token
    if not token:
        raise HTTPException(500, "BOT_TOKEN sozlanmagan")
    data = dict(parse_qsl(init_data, keep_blank_values=True))
    received_hash = data.pop("hash", None)
    if not received_hash:
        raise HTTPException(401, "Telegram initData noto'g'ri")
    secret = hmac.new(b"WebAppData", token.encode(), hashlib.sha256).digest()
    check_string = "\n".join(f"{k}={v}" for k, v in sorted(data.items()))
    calculated = hmac.new(secret, check_string.encode(), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(calculated, received_hash):
        raise HTTPException(401, "Telegram imzosi tekshiruvdan o'tmadi")
    try:
        auth_date = int(data.get("auth_date", "0"))
    except ValueError:
        auth_date = 0
    if time.time() - auth_date > INITDATA_MAX_AGE:
        raise HTTPException(401, "Telegram sessiyasi eskirgan")
    user = json.loads(data.get("user", "{}") or "{}")
    if not user.get("id"):
        raise HTTPException(401, "Telegram foydalanuvchisi aniqlanmadi")
    return user

def current_customer(x_telegram_init_data: str = Header(default="")) -> dict:
    """Customer identity comes ONLY from a verified Telegram initData (or dev preview when enabled)."""
    if x_telegram_init_data:
        return verify_telegram_init_data(x_telegram_init_data)
    if settings.development_mode:
        return {"id": 0, "first_name": "Preview"}
    raise HTTPException(401, "Telegram ichidan oching (initData yo'q)")
