# SalesPilot AI — Functional Requirements (MVP)

## 0. Chegaralar
- Single-store: faqat bitta do'kon.
- Telegram Mini App — mijoz interfeysi.
- Admin Web — sotuvchi interfeysi.
- AI yo'q; Instagram integratsiyasi yo'q.
- O'zbek tili, UZS.
- Mini App Telegram ichida ishlashi shart; browser preview faqat development uchun.
- Dizayn reference: premium, zamonaviy e-commerce; oq fon, binafsha aksent, yumaloq kartalar, yumshoq soyalar, aniq tipografika.

## 1. Customer Mini App sahifalari
1. Splash/loading va do'kon bosh sahifasi: logo, promo banner, qidiruv, kategoriya carousel, aksiyalar, tavsiya mahsulotlar.
2. Kategoriyalar: barcha kategoriyalar, kategoriya bo'yicha filtr, kategoriya ichidagi mahsulotlar.
3. Katalog: grid/list, qidiruv, narx bo'yicha saralash, mavjudlik filtri.
4. Mahsulot tafsiloti: bir nechta rasm, nom, narx, chegirma, tavsif, SKU, variantlar, qoldiq, qayta kelish sanasi, miqdor tanlash, savatga qo'shish.
5. Savat: mahsulotlar, miqdor +/-, o'chirish, subtotal, delivery fee, jami.
6. Checkout: ism, telefon, manzil, izoh, Telegram location share yoki xaritada pin.
7. Payment: admin sozlagan payment instruction/rekvizit; chekni JPG/PNG/WEBP/PDF qilib yuklash; holat pending/review/approved/rejected.
8. Order success: order ID, to'lov holati, taxminiy yetkazish vaqti.
9. My Orders: foydalanuvchining o'z buyurtmalari va tafsilotlari.
10. Tracking: new → confirmed → preparing → on_the_way → delivered yoki cancelled; timeline; ETA.
11. Profile: Telegram ismi, telefon, saqlangan manzil, support.
12. Support/chat: mijoz-sotuvchi yozishmalari, xabar tarixi, admin inbox.

## 2. Admin Web sahifalari
1. Login: xavfsiz authentication, session timeout, login rate limit.
2. Dashboard: jami buyurtmalar, bugungi buyurtma, daromad, yangi buyurtmalar, mahsulotlar, kam qolgan/tugagan mahsulotlar, savdo grafigi.
3. Categories: create/read/update/delete, tartiblash, active/inactive.
4. Products: CRUD, rasm upload, nom, tavsif, narx, chegirma, kategoriya, SKU, stock quantity, status.
5. Inventory: available / out_of_stock / coming_soon; expected restock date; mijozga ko'rinadigan izoh.
6. Orders: qidiruv, status filter, sana filter, buyurtma tafsiloti, mijoz, telefon, mahsulotlar, summa, address, map link/coordinates.
7. Payments: receipt preview, review, approve, reject, rejection reason, audit history.
8. Delivery: ETA, delivery status, courier optional, location/map, delivery fee.
9. Customers: ro'yxat, Telegram ID, telefon, order history, customer detail.
10. Chats: customer conversation list, unread, send/reply, history.
11. Notifications: new order, receipt uploaded, new chat, low stock.
12. Settings: store name/logo/contact/hours, payment instructions, delivery settings, seller Telegram chat ID, bot config.

## 3. End-to-end order workflow
1. Customer selects products and adds to cart.
2. Customer enters name, phone, address, optional note and shares location.
3. Backend re-reads product prices and stock from DB; never trusts frontend total.
4. Backend creates unique order number and reserves/decrements stock safely in a DB transaction.
5. Customer sees configured payment instructions.
6. Customer uploads receipt.
7. Seller gets Telegram notification with order number, customer, phone, items, amount, address, coordinates/location link and receipt.
8. Seller reviews receipt in Admin and approves/rejects with reason.
9. Seller changes order status and ETA.
10. Every important status/payment change sends Telegram notification to customer.
11. When delivered, customer receives delivered notification.
12. If Telegram notification fails, order remains saved and notification retries/logs failure.

## 4. Product/category rules
- Category create/edit/delete.
- Product create/edit/archive/delete.
- Product states: available, out_of_stock, coming_soon.
- coming_soon supports expected restock date and display note.
- Out-of-stock/coming-soon products cannot be purchased unless admin explicitly enables pre-order.
- Validate stock on server at checkout.
- Product images support upload and multiple images.

## 5. Security requirements
- Verify Telegram Mini App initData signature server-side for every customer API request.
- Reject missing/invalid initData in production. Preview bypass only behind explicit DEVELOPMENT_MODE.
- Admin passwords hashed with Argon2/bcrypt; secure session/JWT, HttpOnly cookies, CSRF protections, rate limiting.
- Secrets only in `.env`; `.env` never committed.
- Receipt files private; only owning customer and authorized admin can access. Validate MIME, file extension and size; randomize filenames.
- Customer can access only own orders, receipts and chats, keyed by verified Telegram user ID.
- Admin routes require role/auth checks.
- Server calculates all prices, discounts, fees and totals.
- Audit log for payment approvals, order status and stock changes.
- PostgreSQL in production; migrations and seed data.
- Input validation, logging, error handling, backups and tests.

## 6. Payment and delivery boundaries
- First version: manual payment receipt verification.
- Do not pretend a screenshot means money was received.
- Automatic Click/Payme/Uzum integration only after official merchant API docs and credentials are provided.
- ETA is approximate, not guaranteed.
- Delivery fee and service area configurable by admin.

## 7. Definition of Done
- All listed pages have complete UI, loading/empty/error/success states.
- No dead buttons or fake functionality.
- All CRUD flows work.
- Order, receipt, payment review, delivery status, notifications and customer tracking are integrated end-to-end.
- Tests cover auth, order price calculation, stock, ownership, receipt access, payment review and status notifications.
- Frontend production build passes.
- Backend tests pass.
- README explains local setup, BotFather setup, environment variables, HTTPS deployment, database and storage.
