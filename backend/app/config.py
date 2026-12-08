import os
from pathlib import Path
from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parents[1]
load_dotenv(BACKEND_DIR / ".env")


def _bool(name: str, default: bool = False) -> bool:
    return os.getenv(name, "1" if default else "0").strip().lower() in ("1", "true", "yes", "on")


class Settings:
    @property
    def bot_token(self) -> str:
        return os.getenv("BOT_TOKEN", "").strip()

    @property
    def admin_password(self) -> str:
        return os.getenv("ADMIN_PASSWORD", "")

    @property
    def seller_chat_id(self) -> str:
        return os.getenv("SELLER_CHAT_ID", "").strip()

    @property
    def webapp_url(self) -> str:
        return os.getenv("WEBAPP_URL", "").strip()

    @property
    def development_mode(self) -> bool:
        return _bool("DEVELOPMENT_MODE", False)

    @property
    def store_name(self) -> str:
        return os.getenv("STORE_NAME", "SalesPilot Store")

    @property
    def payment_instructions(self) -> str:
        return os.getenv("PAYMENT_INSTRUCTIONS", "To'lov qiling va chekni yuboring.")

    @property
    def currency(self) -> str:
        return os.getenv("CURRENCY", "UZS")

    @property
    def db_path(self) -> Path:
        return Path(os.getenv("DB_PATH", str(BACKEND_DIR / "salespilot.db")))

    @property
    def upload_dir(self) -> Path:
        return Path(os.getenv("UPLOAD_DIR", str(BACKEND_DIR / "uploads")))


settings = Settings()


def _delivery_fee() -> int:
    try:
        return max(0, int(os.getenv("DELIVERY_FEE", "0")))
    except ValueError:
        return 0


settings.delivery_fee = _delivery_fee()  # type: ignore[attr-defined]
