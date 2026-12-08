"""Telegram bot: inline menu (Mini App, orders, language, help), seller /admin and /id.
Order and payment notifications are sent by the API process from the notifications outbox
(see notify.py). Both processes share one database file."""
import logging
from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update, WebAppInfo
from telegram.ext import Application, CallbackQueryHandler, CommandHandler, ContextTypes
from .config import settings
from .db import init_db, read
from .i18n import LANGS, t, customer_lang, get_lang, set_lang, status_name

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

# Button colours (Bot API "style"): success = green, primary = blue, danger = red.
STYLE_OPEN = {"style": "success"}
STYLE_MAIN = {"style": "primary"}


def _https_ok() -> bool:
    return settings.webapp_url.startswith("https://")


def lang_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([[
        InlineKeyboardButton("🇺🇿 O‘zbekcha", callback_data="lang:uz", api_kwargs=STYLE_MAIN),
        InlineKeyboardButton("🇷🇺 Русский", callback_data="lang:ru", api_kwargs=STYLE_MAIN),
    ]])


def menu_markup(lang: str) -> InlineKeyboardMarkup:
    rows = []
    if _https_ok():
        rows.append([InlineKeyboardButton(t(lang, "open_btn"), web_app=WebAppInfo(url=settings.webapp_url),
                                          api_kwargs=STYLE_OPEN)])
    rows.append([
        InlineKeyboardButton(t(lang, "orders_btn"), callback_data="menu:orders", api_kwargs=STYLE_MAIN),
        InlineKeyboardButton(t(lang, "lang_btn"), callback_data="menu:lang", api_kwargs=STYLE_MAIN),
    ])
    rows.append([InlineKeyboardButton(t(lang, "help_btn"), callback_data="menu:help", api_kwargs=STYLE_MAIN)])
    return InlineKeyboardMarkup(rows)


async def send_menu(message, lang: str):
    if not _https_ok():
        await message.reply_text(t(lang, "not_configured"))
        return
    await message.reply_text(t(lang, "menu_text", store=settings.store_name), reply_markup=menu_markup(lang))


def orders_text(tg_id: int, lang: str) -> str:
    """Last 5 orders of this customer, as plain text."""
    with read() as con:
        rows = con.execute(
            "SELECT order_number, status, total FROM orders WHERE telegram_user_id=? ORDER BY id DESC LIMIT 5",
            (tg_id,)).fetchall()
    if not rows:
        return t(lang, "no_orders")
    lines = [t(lang, "orders_title")]
    for r in rows:
        total = f"{int(r['total']):,}".replace(",", " ")
        lines.append(f"• {r['order_number']} — {status_name(lang, r['status'])} — {total} UZS")
    return "\n".join(lines)


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    lang = get_lang(update.effective_user.id)
    if lang is None:
        await update.message.reply_text(t("uz", "choose"), reply_markup=lang_keyboard())
        return
    await send_menu(update.message, lang)


async def language_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(t("uz", "choose"), reply_markup=lang_keyboard())


async def lang_chosen(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    lang = query.data.split(":", 1)[1]
    if lang not in LANGS:
        return
    set_lang(query.from_user.id, lang)
    await query.message.reply_text(t(lang, "lang_set"))
    await send_menu(query.message, lang)


async def menu_pressed(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id
    lang = customer_lang(user_id)
    action = query.data.split(":", 1)[1]
    if action == "orders":
        await query.message.reply_text(orders_text(user_id, lang))
    elif action == "lang":
        await query.message.reply_text(t("uz", "choose"), reply_markup=lang_keyboard())
    elif action == "help":
        await query.message.reply_text(t(lang, "help"))


async def help_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(t(customer_lang(update.effective_user.id), "help"))


def is_seller(user_id: int) -> bool:
    return bool(settings.seller_chat_id) and str(user_id) == settings.seller_chat_id


async def id_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Shows the caller's Telegram ID (used to fill SELLER_CHAT_ID)."""
    await update.message.reply_text(t(customer_lang(update.effective_user.id), "your_id", id=update.effective_user.id))


async def admin_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Seller-only: opens the admin panel inside Telegram. Admin still requires ADMIN_PASSWORD."""
    if not is_seller(update.effective_user.id):
        await update.message.reply_text("Bu buyruq faqat sotuvchi uchun.")
        return
    if not _https_ok():
        await update.message.reply_text("Admin panel hozir ochilmaydi: WEBAPP_URL HTTPS bo'lishi kerak.")
        return
    # Query string, not "#admin": Telegram replaces the URL fragment when it opens a Mini App.
    url = settings.webapp_url.rstrip("/") + "/?admin=1"
    keyboard = [[InlineKeyboardButton("🔐 Admin panelni ochish", web_app=WebAppInfo(url=url), api_kwargs=STYLE_OPEN)]]
    await update.message.reply_text(
        "Admin panel. Kirish uchun admin parolini kiriting.",
        reply_markup=InlineKeyboardMarkup(keyboard),
    )


def main():
    if not settings.bot_token:
        raise RuntimeError("BOT_TOKEN .env faylida ko'rsatilmagan")
    init_db()
    app = Application.builder().token(settings.bot_token).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("language", language_cmd))
    app.add_handler(CommandHandler("help", help_cmd))
    app.add_handler(CommandHandler("id", id_cmd))
    app.add_handler(CommandHandler("admin", admin_cmd))
    app.add_handler(CallbackQueryHandler(lang_chosen, pattern=r"^lang:(uz|ru)$"))
    app.add_handler(CallbackQueryHandler(menu_pressed, pattern=r"^menu:(orders|lang|help)$"))
    print("SalesPilot Telegram bot ishga tushdi")
    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
