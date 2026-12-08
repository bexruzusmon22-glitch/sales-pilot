# SalesPilot AI — Telegram Mini App + Admin Panel

Bitta do'konli internet-do'kon: mijozlar Telegram ichidagi Mini App orqali xarid qiladi,
sotuvchi alohida admin panel orqali buyurtma, chek, to'lov, yetkazib berish va chatni boshqaradi.

- **Backend:** FastAPI + SQLite (`backend/`), 35 ta avtomatik test
- **Bot:** python-telegram-bot, `/start` → «🛍 Do'konni ochish» tugmasi (`backend/app/bot.py`)
- **Frontend:** React + Vite (`frontend/`): Mini App (`/`) va admin (`/#admin`)
- **To'lov:** hozircha qo'lda tekshiriladi (chek yuklanadi → sotuvchi tasdiqlaydi/rad etadi).
  Click/Payme/Uzum integratsiyasi rasmiy merchant API va credentials berilgandan keyin qo'shiladi.

## 1. Talablar (Windows)
- Python 3.11+ (python.org, «Add to PATH» belgilang)
- Node.js 20+ (nodejs.org)
- Telegram bot (@BotFather dan token)

## 2. Sozlash
1. `backend\.env.example` faylidan nusxa oling va `backend\.env` deb nomlang.
2. `backend\.env` ichida to'ldiring:
   - `BOT_TOKEN` — BotFather tokeni (faqat shu faylda, hech qayerga yubormang)
   - `ADMIN_PASSWORD` — kuchli parol
   - `SELLER_CHAT_ID` — sotuvchining Telegram chat ID (botga `/start` yozib, ID ni bilib oling)
   - `WEBAPP_URL` — HTTPS manzil (lokal sinovda ngrok/Cloudflare Tunnel orqali)
   - `DEVELOPMENT_MODE=1` — faqat lokal brauzerda sinash uchun. Productionda `0`.
   - `DELIVERY_FEE` — yetkazib berish narxi (so'm)

## 3. Ishga tushirish
Uchta oynada (yoki ketma-ket):
1. `run-backend.bat` — API: http://127.0.0.1:8000/api/health
2. `run-bot.bat` — Telegram bot (`/start`)
3. `run-frontend.bat` — http://localhost:5173 (mijoz), http://localhost:5173/#admin (admin)

Testlar: `backend` papkasida `.venv\Scripts\activate` keyin `pytest -q`.

## 4. Telegram sozlamasi
1. @BotFather → `/newbot` → token oling.
2. Frontend HTTPS manzilga chiqqach, @BotFather da `/setmenubutton` yoki bot orqali `WEBAPP_URL` ni bering.
3. `WEBAPP_URL` va `.env` dagi boshqa qiymatlarni to'g'rilab, backendni qayta ishga tushiring.
4. Telegram ichida botni oching → `/start` → «Do'konni ochish».

## 5. Xavfsizlik (amalga oshirilgan)
- Mijoz so'rovlari Telegram `initData` HMAC imzosi bilan serverda tekshiriladi (eskirgan/soxta — rad).
- Narx va jami summa faqat serverda DB dan hisoblanadi; mijoz yuborgan summaga ishonilmaydi.
- Buyurtma yaratishda qoldiq tranzaksiyada kamaytiriladi; `Idempotency-Key` takroriy buyurtmani oldini oladi.
- Mijoz faqat o'z buyurtmasi va chekini ko'radi (boshqa ID uchun 404).
- Chek fayllari ochiq static URL orqali berilmaydi — faqat admin token bilan.
- Admin paroli PBKDF2 bilan xeshlanadi, sessiya tokeni 8 soat, login urinishlari cheklangan.
- Yuklangan fayl turi tarkibi (magic bytes) bo'yicha tekshiriladi, nomi tasodifiy, hajmi cheklangan.
- Bekor qilinganda qoldiq qaytariladi (faqat bir marta). Yakunlangan buyurtma holati o'zgarmaydi.

## 6. Cheklovlar (keyingi bosqich)
- Bot xabari yuborilmasa buyurtma saqlanadi, xabar navbatda qoladi va qayta yuboriladi (Admin → Bildirishnomalar).
- Admin sessiyasi server qayta ishga tushganda tugaydi (xotirada saqlanadi).
- Haqiqiy to'lov shlyuzi yo'q. ETA — taxminiy vaqt.
- SQLite lokal uchun. Production uchun PostgreSQL ga o'tkazish kerak.
- Ko'p rasm, mahsulot variantlari, SKU, chegirma va yetkazuvchi tayinlash keyingi iteratsiyada.

## Loyiha tuzilmasi
```
backend/app/   main.py (API) · orders.py (buyurtma qoidalari) · notify.py (Telegram navbati)
               auth.py · db.py · config.py · bot.py
backend/tests/ auth, buyurtma, chek/to'lov, katalog testlari
frontend/src/  shop/ (mijoz) · admin/ (sotuvchi) · api.js · style.css
docs/          talablar va Claude uchun topshiriq
design/        dizayn reference
```

---

## Railway'ga joylashtirish (bepul rejim, 24/7 emas)

Railway bepul rejimi: oyiga 5 dollar kredit, 0.5 GB saqlash joyi (volume), xizmatlar faol bo'lmasa uxlaydi.
Bot Telegram'dan doim so'rab turgani uchun u uxlamaydi va kredit tez tugashi mumkin. Usage sahifasini kuzating.

**Tayyorgarlik:** loyihani GitHub'ga yuklang (`.env` fayli yuklanmaydi, `.gitignore` buni himoya qiladi).

### 1-xizmat: sayt + API
1. Railway → **New Project** → **Deploy from GitHub repo** → loyihani tanlang. Root'dagi `Dockerfile` avtomatik ishlatiladi.
2. **Variables** ga kiriting:
   - `BOT_TOKEN` — BotFather tokeni (yangi token, eskisini BotFather'da yangilang)
   - `ADMIN_PASSWORD` — admin paroli
   - `SELLER_CHAT_ID` — sotuvchi chat ID
   - `DEVELOPMENT_MODE` = `0`
   - `DB_PATH` = `/data/salespilot.db`
   - `UPLOAD_DIR` = `/data/uploads`
3. **Volume** qo'shing: Mount path `/data`. Ma'lumotlar shu yerda saqlanadi.
4. **Settings → Networking → Generate Domain**. Chiqqan manzilni nusxalang, masalan `https://salespilot-xyz.up.railway.app`.
5. Variables ga yana qo'shing: `WEBAPP_URL` = shu manzil. Keyin **Redeploy** qiling.
6. Tekshirish: manzil oxiriga `/api/health` qo'shib oching. `"ok": true` chiqishi kerak.
   Sayt: `https://...up.railway.app/` va admin: `https://...up.railway.app/#admin`.

**Muhim:** Replicas soni **1** bo'lsin (Settings → Scaling).

### 2-xizmat: Telegram bot
1. Shu loyiha ichida **+ New → GitHub Repo** orqali yana bir xizmat qo'shing (xuddi shu repo).
2. **Settings → Deploy → Start Command** ga yozing: `python -m app.bot`
3. **Variables**: `BOT_TOKEN` va `WEBAPP_URL` (1-xizmat bilan bir xil), `DB_PATH` = `/tmp/bot.db`.
4. Domen va volume kerak emas.

Keyin Telegram'da `/start` yozib, **«Do'konni ochish»** ni bosing.

### Cheklovlar
- Bepul kredit tugasa, xizmatlar oy oxirigacha to'xtaydi. Yoki pullik rejimga o'ting.
- Bu rejimda hali PostgreSQL yo'q, SQLite volume'da turadi. Ko'p buyurtma bo'lsa, keyin PostgreSQL ga o'tish kerak.
