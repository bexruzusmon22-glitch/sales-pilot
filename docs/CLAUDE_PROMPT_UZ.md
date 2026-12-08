# Claude uchun to'liq topshiriq — SalesPilot AI

Sen senior full-stack engineer, Telegram Mini App specialist va UI/UX designer sifatida ishlaysan.

Ushbu loyiha papkasini to'liq amalga oshir. `docs/REQUIREMENTS.md` talablarining barchasi majburiy. `design/design-reference.png` vizual yo'nalish uchun berilgan.

## Juda muhim
Bu oddiy Telegram chat bot emas. Bu **Telegram botga ulangan Telegram Mini App (Web App) + alohida Admin Web** loyihasi.
- Mijoz Telegram chatidagi `/start` orqali botni ochadi va “Do'konni ochish” tugmasini bosadi.
- Telegram ichida to'liq e-commerce Mini App ochiladi.
- Sotuvchi alohida browser orqali Admin Web panelga kiradi.
- Telegram bot order, receipt, payment status va delivery status bildirishnomalarini yuboradi.
- Hozircha AI va Instagram integratsiyasi YO'Q.
- Bitta do'kon, o'zbekcha UI, UZS.

## Dizayn
Reference'dagi kabi premium va chiroyli e-commerce UI:
- oq/och fon, binafsha primary rang;
- professional typography, katta mahsulot rasmlari;
- yumaloq kartalar, yumshoq soyalar, toza spacing;
- mobil-first Mini App, desktop-first Admin Web, responsive;
- loading skeleton, empty state, error state, confirmation dialog, toast;
- pastki navigation: Bosh sahifa, Kategoriyalar, Savat, Buyurtmalar, Profil;
- admin sidebar: Dashboard, Mahsulotlar, Kategoriyalar, Ombor, Buyurtmalar, To'lovlar, Yetkazib berish, Mijozlar, Chats, Bildirishnomalar, Sozlamalar.

## Ishni bajarish tartibi
1. Avval mavjud papka va fayllarni tekshir. Bu paketdagi REQUIREMENTS va README ni o'qi.
2. To'liq arxitektura va qisqa task plan yoz.
3. Keyin kodni haqiqatan yarat/tahrirla. Faqat maslahat yoki pseudo-code bilan to'xtama.
4. Backend va frontendni to'liq integratsiya qil.
5. Barcha tugmalar, formalar, filterlar va CRUD amallari ishlasin. Placeholder ekranlar qoldirma.
6. Database models, migrations, seed/demo data, API validation va tests yarat.
7. Telegram Mini App initData signature tekshiruvini serverda amalga oshir. Production'da initData'siz customer API ishlamasin. Local preview bypass faqat DEVELOPMENT_MODE=true bo'lganda.
8. Admin auth'ni xavfsiz qil: password hashing, secure session/JWT, HttpOnly cookie, rate limit.
9. Customer order ownership'ni Telegram user ID bilan tekshir.
10. Receipt fayllarni private saqla; public static URL bilan ochib yuborma.
11. Backend order total va narxni DB'dan qayta hisoblasin; frontend total'ga ishonmasin.
12. Seller bot notification va customer notification'larni real Telegram Bot API orqali yubor; xatolarni log/retry qil.
13. Payment: birinchi versiyada manual receipt verification. Click/Payme/Uzum gateway'ni o'ylab topma; rasmiy merchant credentials bo'lmasa manual flow qolsin.
14. Deployment uchun `.env.example`, Dockerfile/docker-compose yoki hostingga mos deploy config, HTTPS va persistent storage yo'riqnomasi yarat.
15. Testlarni ishga tushir, xatolarni tuzat. Frontend production build va backend tests o'tishi shart.
16. Yakunda o'zgargan fayllar, run commands, kerakli environment variables, deploy bosqichlari va hali merchant credentials talab qiladigan qismlarni aniq yoz.

## Qabul qilish mezonlari
- Bot `/start` ishlaydi va Mini App tugmasi ochiladi.
- Mijoz kategoriya va mahsulotlarni ko'radi, qidiradi, savatga qo'shadi.
- Admin kategoriya/mahsulot qo'shadi, tahrirlaydi, o'chiradi.
- Mahsulot tugagan yoki tez kunda keladi holati va restock date ko'rsatiladi.
- Mijoz checkout qiladi, manzil va Telegram location yuboradi.
- Buyurtma serverda saqlanadi, unikal order number chiqadi.
- Chek upload qilinadi va faqat mijoz/admin ko'ra oladi.
- Seller Telegram'iga order, location va receipt xabari boradi.
- Admin chekni tasdiqlaydi/rad etadi.
- Admin ETA va statusni o'zgartiradi.
- Customer Telegram'iga status va ETA xabari keladi.
- Mijoz faqat o'z buyurtmasini ko'radi.
- Admin chat inbox orqali mijozga javob bera oladi.
- Hech bir tugma ishlamaydigan dekoratsiya bo'lib qolmasin.

Agar biror secret kerak bo'lsa `.env.example`da placeholder qoldir. Mendan token yoki maxfiy ma'lumotni chatga yuborishni so'rama. Men uni serverdagi `.env` fayliga o'zim kiritaman.

Endi loyihani to'liq amalga oshirishni boshlagin.
