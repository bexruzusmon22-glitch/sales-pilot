import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock
from app import bot


def _update(user_id: int):
    msg = SimpleNamespace(reply_text=AsyncMock())
    return SimpleNamespace(effective_user=SimpleNamespace(id=user_id), message=msg), msg


def test_admin_command_only_for_seller(monkeypatch):
    monkeypatch.setenv("SELLER_CHAT_ID", "999")
    monkeypatch.setenv("WEBAPP_URL", "https://shop.example.com")
    upd, msg = _update(12345)
    asyncio.run(bot.admin_cmd(upd, None))
    assert "faqat sotuvchi" in msg.reply_text.call_args.args[0]


def test_admin_command_opens_panel_for_seller(monkeypatch):
    monkeypatch.setenv("SELLER_CHAT_ID", "999")
    monkeypatch.setenv("WEBAPP_URL", "https://shop.example.com/")
    upd, msg = _update(999)
    asyncio.run(bot.admin_cmd(upd, None))
    markup = msg.reply_text.call_args.kwargs["reply_markup"]
    assert markup.inline_keyboard[0][0].web_app.url == "https://shop.example.com/#admin"


def test_admin_command_refuses_without_https(monkeypatch):
    monkeypatch.setenv("SELLER_CHAT_ID", "999")
    monkeypatch.setenv("WEBAPP_URL", "http://localhost:5173")
    upd, msg = _update(999)
    asyncio.run(bot.admin_cmd(upd, None))
    assert "HTTPS" in msg.reply_text.call_args.args[0]


def test_id_command_shows_user_id():
    upd, msg = _update(777)
    asyncio.run(bot.id_cmd(upd, None))
    assert "777" in msg.reply_text.call_args.args[0]
