# 🚗 AvtoRent — mashina ijaraga berish sayti

O'zbekiston bozori uchun tayyorlangan to'liq funksional avtomobil ijarasi sayti:
katalog, band qilish oqimi, narx kalkulyatori, bandlik nazorati va admin panel.
Uch tilda ishlaydi: **o'zbek / rus / ingliz**.

Texnologiya: **Python + Flask + SQLite** (tashqi kutubxonalar minimal, JS freymvorklarsiz).

---

## Ishga tushirish

```bash
cd website

# 1. Kutubxonalarni o'rnatish
python3 -m venv venv && source venv/bin/activate     # ixtiyoriy
pip install -r requirements.txt

# 2. Sozlamalar
cp .env.example .env        # SECRET_KEY va admin parolini o'zgartiring

# 3. Demo avtoparkni yuklash (16 ta mashina)
python seed.py              # qayta yuklash uchun: python seed.py --force

# 4. Serverni ishga tushirish
python app.py
```

Sayt: <http://127.0.0.1:5000> · Admin panel: <http://127.0.0.1:5000/admin>
(standart login: `admin` / `admin123` — `.env` faylda o'zgartiriladi).

---

## Sahifalar

| Manzil | Tavsif |
|---|---|
| `/` | Bosh sahifa: hero, tez qidiruv, ommabop mashinalar, afzalliklar, 3 qadam, sharhlar |
| `/avtopark` | Katalog: klass, kuzov, quti, yoqilg'i, o'rindiq va narx bo'yicha filtr + saralash |
| `/avtomobil/<slug>` | Mashina sahifasi: xarakteristika, jihozlar, tarif jadvali, band sanalar |
| `/band-qilish/<slug>` | 3 bosqichli band qilish + jonli narx hisobi |
| `/buyurtma/<kod>` | Buyurtma tasdig'i va raqami |
| `/tekshirish` | Buyurtma holatini raqam bo'yicha tekshirish |
| `/narxlar` | Barcha tariflar, qo'shimcha xizmatlar, chegirmalar |
| `/biz-haqimizda`, `/aloqa`, `/savol-javob`, `/shartlar` | Ma'lumot sahifalari |
| `/admin` | Admin panel (login talab qilinadi) |

### API

| Manzil | Tavsif |
|---|---|
| `GET /api/quote?car_id=&start_date=&end_date=&extras=` | Narx hisobi + bandlik holati (JSON) |
| `GET /api/availability?car_id=&start_date=&end_date=` | Faqat bandlik tekshiruvi |

---

## Asosiy funksiyalar

- **Bandlik nazorati** — bir mashina bir vaqt oralig'ida ikki marta band qilinmaydi
  (`new`, `confirmed`, `active` holatidagi buyurtmalar bo'yicha sana kesishuvi tekshiriladi).
- **Narx kalkulyatori** — kunlar × tarif − chegirma + qo'shimcha xizmatlar + depozit.
  Chegirmalar: 4+ kun −10%, 8+ kun −15%, 15+ kun −20%, 30+ kun −25% (`pricing.py`).
- **Qo'shimcha xizmatlar** — KASKO, GPS, bolalar kreslosi, Wi-Fi, haydovchi, yetkazib berish,
  chegaradan chiqish ruxsati, qo'shimcha haydovchi.
- **Validatsiya** — sana, telefon, email, guvohnoma, yosh (21+), shartlarga rozilik.
  Narx serverda qayta hisoblanadi, ya'ni brauzerdagi qiymatga ishonilmaydi.
- **Uch til** — `?lang=uz|ru|en`, tanlov sessiyada saqlanadi (`i18n.py`).
- **Yorug'/qorong'i mavzu** — tanlov `localStorage` da saqlanadi.
- **Admin panel** — statistika, mashina CRUD (qo'shish/tahrirlash/yashirish/o'chirish),
  buyurtma holatlarini boshqarish, aloqa xabarlari.
- **Rasm fayllari kerak emas** — har bir avtomobil kuzov turi va rangi bo'yicha
  SVG illyustratsiya sifatida chiziladi (`templates/partials/car_svg.html`).

---

## Fayllar tuzilishi

```
website/
├── app.py          # Flask ilovasi: barcha route'lar, admin, xatolik sahifalari
├── db.py           # SQLite sxemasi va so'rovlar
├── pricing.py      # Narx hisobi, chegirmalar, xizmatlar, forma validatsiyasi
├── i18n.py         # UZ/RU/EN tarjimalar
├── seed.py         # Demo avtopark (16 ta mashina)
├── requirements.txt
├── .env.example
├── templates/
│   ├── base.html, index.html, cars.html, car_detail.html, booking.html …
│   ├── partials/   # car_svg.html (SVG illyustratsiya), car_card.html
│   └── admin/      # base, login, dashboard, cars, car_form, bookings, messages
└── static/
    ├── css/style.css
    └── js/main.js
```

## Ma'lumotlar bazasi

`instance/rental.db` fayli birinchi ishga tushirishda avtomatik yaratiladi.
Jadvallar: `cars`, `bookings`, `messages`.

## Ishlab chiqarishga chiqarishdan oldin

1. `.env` da `SECRET_KEY` ni uzun tasodifiy qiymatga, `ADMIN_PASSWORD` ni kuchli parolga almashtiring.
2. `app.py` dagi `debug=True` ni o'chiring va WSGI server ishlating:
   `gunicorn -w 4 -b 0.0.0.0:8000 app:app`
3. HTTPS orqasiga qo'ying (nginx / Caddy).
4. `instance/` katalogini muntazam zaxiralang.
