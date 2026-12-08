"""Telegram bot: /start shows the Mini App button. Order/payment notifications are sent by the
API process from the notifications outbox (see notify.py), so this process only handles commands."""
import logging
from telegram import InlineKeyboardButton, InlineKeyboardMarkup, KeyboardButton, ReplyKeyboardMarkup, Update, WebAppInfo
from telegram.ext import Application, CallbackQueryHandler, CommandHandler, ContextTypes
from .config import settings
from .db import init_db
from .i18n import LANGS, t, customer_lang, get_lang, set_lang

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")


def lang_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([[
        InlineKeyboardButton("🇺🇿 O‘zbekcha", callback_data="lang:uz"),
        InlineKeyboardButton("🇷🇺 Русский", callback_data="lang:ru"),
    ]])


async def send_welcome(message, lang: str):
    if not settings.webapp_url.startswith("https://"):
        await message.reply_text(t(lang, "not_configured"))
        return
    keyboard = [[KeyboardButton(t(lang, "open_btn"), web_app=WebAppInfo(url=settings.webapp_url))]]
    await message.reply_text(t(lang, "welcome", store=settings.store_name),
                             reply_markup=ReplyKeyboardMarkup(keyboard, resize_keyboard=True))


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    lang = get_lang(update.effective_user.id)
    if lang is None:
        await update.message.reply_text(t("uz", "choose"), reply_markup=lang_keyboard())
        return
    await send_welcome(update.message, lang)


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
    await send_welcome(query.message, lang)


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
    if not settings.webapp_url.startswith("https://"):
        await update.message.reply_text("Admin panel hozir ochilmaydi: WEBAPP_URL HTTPS bo'lishi kerak.")
        return
    url = settings.webapp_url.rstrip("/") + "/?admin=1"
    keyboard = [[InlineKeyboardButton("🔐 Admin panelni ochish", web_app=WebAppInfo(url=url))]]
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
    app.add_handler(CallbackQueryHandler(lang_chosen, pattern=r"^lang:(uz|ru)$"))
    app.add_handler(CommandHandler("help", help_cmd))
    app.add_handler(CommandHandler("id", id_cmd))
    app.add_handler(CommandHandler("admin", admin_cmd))
    print("SalesPilot Telegram bot ishga tushdi")
    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
