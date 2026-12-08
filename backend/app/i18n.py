"""Bot and customer-notification texts in Uzbek (uz) and Russian (ru).
The language is chosen once in the bot (/start or /language) and stored on the customer row."""
from .db import read, tx

LANGS = ("uz", "ru")
DEFAULT_LANG = "uz"

TEXT = {
    "uz": {
        "choose": "Tilni tanlang / Выберите язык",
        "lang_set": "Til o‘rnatildi: O‘zbekcha ✅",
        "welcome": "Assalomu alaykum! {store} do‘koniga xush kelibsiz.\nDo‘konni ochish uchun tugmani bosing.",
        "open_btn": "🛍 Do‘konni ochish",
        "not_configured": "Do‘kon hozircha sozlanmagan (WEBAPP_URL HTTPS bo‘lishi kerak). Administratorga murojaat qiling.",
        "help": "/start — do‘konni ochish\n/language — tilni o‘zgartirish\nSavollar uchun do‘kon ilovasidagi «Profil» bo‘limidagi chatdan yozing.",
        "your_id": "Sizning Telegram ID: {id}",
        "receipt_ok": "✅ {no}: to‘lovingiz tasdiqlandi.",
        "receipt_rejected": "❌ {no}: chek rad etildi. Sabab: {reason}\nIltimos, to‘g‘ri chekni qayta yuboring.",
        "status": "📦 {no}: holat — {status}",
        "eta": "⏱ Taxminiy yetib borish vaqti: {eta} (taxminiy, kafolat emas)",
        "delivered": "🎉 {no}: buyurtmangiz yetkazildi. Xaridingiz uchun rahmat!",
    },
    "ru": {
        "choose": "Tilni tanlang / Выберите язык",
        "lang_set": "Язык установлен: Русский ✅",
        "welcome": "Здравствуйте! Добро пожаловать в магазин {store}.\nНажмите кнопку, чтобы открыть магазин.",
        "open_btn": "🛍 Открыть магазин",
        "not_configured": "Магазин пока не настроен (WEBAPP_URL должен быть HTTPS). Обратитесь к администратору.",
        "help": "/start — открыть магазин\n/language — сменить язык\nВопросы пишите в чат в разделе «Профиль» в приложении магазина.",
        "your_id": "Ваш Telegram ID: {id}",
        "receipt_ok": "✅ {no}: оплата подтверждена.",
        "receipt_rejected": "❌ {no}: чек отклонён. Причина: {reason}\nПожалуйста, отправьте правильный чек ещё раз.",
        "status": "📦 {no}: статус — {status}",
        "eta": "⏱ Ориентировочное время доставки: {eta} (примерно, без гарантии)",
        "delivered": "🎉 {no}: заказ доставлен. Спасибо за покупку!",
    },
}

STATUS_RU = {
    "new": "Новый", "confirmed": "Подтверждён", "preparing": "Собирается",
    "on_the_way": "В пути", "delivered": "Доставлен", "cancelled": "Отменён",
}


def t(lang: str, key: str, **kw) -> str:
    lang = lang if lang in TEXT else DEFAULT_LANG
    return TEXT[lang][key].format(**kw)


def get_lang(tg_id: int) -> str | None:
    with read() as con:
        r = con.execute("SELECT language FROM customers WHERE telegram_id=?", (tg_id,)).fetchone()
    return r["language"] if r and r["language"] in LANGS else None


def customer_lang(tg_id: int) -> str:
    return get_lang(tg_id) or DEFAULT_LANG


def set_lang(tg_id: int, lang: str) -> None:
    if lang not in LANGS:
        raise ValueError("unsupported language")
    with tx() as con:
        con.execute("INSERT INTO customers(telegram_id, first_name, language) VALUES (?, '', ?) "
                    "ON CONFLICT(telegram_id) DO UPDATE SET language=excluded.language", (tg_id, lang))
