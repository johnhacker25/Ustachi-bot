# MasterHub 🛠️

O'zbekistondagi ustalar va mijozlarni bog'lovchi **Telegram Mini App** marketplace.

| Qism | Texnologiya |
|------|-------------|
| Mini App | HTML / CSS / Vanilla JS |
| Backend | Google Sheets + Apps Script |
| Rasmlar | ImgBB |
| Admin bot | Python (`python-telegram-bot`), Render.com worker |

---

## 📁 Fayllar

| Fayl | Vazifasi |
|------|----------|
| `index.html` | Bosh sahifa — hero, qidiruv, kategoriyalar, ustalar gridi, profil modali |
| `style.css` | Barcha stillar (CSS variables asosida) |
| `app.js` | Barcha mantiq: API, filtrlash, render, profil, ImgBB |
| `usta_bolish.html` | Usta ro'yxatdan o'tish anketasi |
| `profil.html` | Foydalanuvchining shaxsiy profili |
| `apps_script.gs` | Google Apps Script backend (Sheets'ga qo'yiladi) |
| `bot.py` | Admin Telegram bot |
| `requirements.txt` | Python bog'liqliklari |
| `render.yaml` | Render.com deploy konfiguratsiyasi |

> `ustalar.js` va `data.json` o'chirildi — barcha ma'lumot faqat Google Sheets'dan olinadi.
> Eski Cloudinary kodi ham olib tashlandi, rasm yuklash to'liq ImgBB orqali ishlaydi.

---

## 🚀 O'rnatish

### 1. Google Sheets backend

1. Yangi Google Sheets fayl yarating.
2. **Kengaytmalar → Apps Script** ni oching.
3. `apps_script.gs` mazmunini `Code.gs` ga joylashtiring.
4. `setup()` funksiyasini bir marta ishga tushiring — `Ustalar` va `Sharhlar` varaqlari yaratiladi.
5. **Deploy → New deployment → Web app**:
   - *Execute as*: **Me**
   - *Who has access*: **Anyone** ← muhim, aks holda Mini App CORS xatosi beradi
6. Chiqqan `/exec` URL ni nusxalang.

### 2. Mini App

`app.js` ning boshidagi `CONFIG` ni to'ldiring:

```js
const CONFIG = {
  SHEETS_URL: 'https://script.google.com/macros/s/.../exec',  // 1-bosqichdagi URL
  IMGBB_KEY:  'sizning_imgbb_kalitingiz',                     // https://api.imgbb.com/
  BOT_USERNAME: 'MasterHubUzBot',
};
```

Fayllarni istalgan statik hostingga joylang (GitHub Pages, Netlify, Vercel),
so'ng **@BotFather → /newapp** orqali Mini App URL sifatida ko'rsating.

> `SHEETS_URL` faqat `app.js` da bir marta yozilgan. `index.html`,
> `usta_bolish.html` va `profil.html` uni `window.MasterHub.CONFIG` orqali oladi —
> shuning uchun URL hech qachon fayllar orasida farq qilmaydi.

### 3. Admin bot (Render.com)

1. Bu repozitoriyni Render'ga ulang → **New → Blueprint** (`render.yaml` avtomatik o'qiladi).
2. **Environment** bo'limida quyidagilarni kiriting:

   | Kalit | Qiymat |
   |-------|--------|
   | `BOT_TOKEN` | @BotFather bergan token |
   | `ADMIN_ID` | Sizning Telegram ID (botda `/id` buyrug'i ko'rsatadi) |
   | `SHEETS_URL` | Apps Script `/exec` URL |
   | `WEBAPP_URL` | Mini App manzili (ixtiyoriy) |

3. Deploy'ni ishga tushiring.

**Muhim:** Render dashboard'ida qiymat ko'chirilganda ko'pincha bosh/oxirgi
bo'sh joy yoki qo'shtirnoq qo'shilib qoladi — bu aynan `Invalid Token`
xatosini keltirib chiqaradi. `bot.py` endi qiymatlarni avtomatik tozalaydi
va ishga tushishdan oldin formatni tekshiradi.

Bot **worker** sifatida ishlaydi (web service emas), chunki polling rejimida
HTTP port ochilmaydi.

---

## 🤖 Bot buyruqlari

| Buyruq | Kim uchun | Vazifasi |
|--------|-----------|----------|
| `/start` | Hamma | Admin uchun panel, boshqalar uchun xush kelibsiz |
| `/admin` | Admin | Admin panel |
| `/id` | Hamma | Telegram ID ni ko'rsatadi |

Admin paneldagi imkoniyatlar: ustalar ro'yxati (sahifalangan), ustani ko'rish,
o'chirish, ustaga xabar yuborish, statistika, so'nggi arizalar.

---

## 🔌 API

Barcha so'rovlar Apps Script `/exec` manziliga boradi.

| Action | Metod | Tavsif |
|--------|-------|--------|
| `ustalar` | GET | Barcha ustalar |
| `usta` | GET | Bitta usta (`id`) |
| `sharhlar` | GET | Usta sharhlari (`usta_id`) |
| `stats` | GET | Statistika |
| `addUsta` | POST | Yangi ariza |
| `addSharh` | POST | Sharh + baho |
| `updateUsta` | POST | Tahrirlash |
| `deleteUsta` | GET/POST | O'chirish |

POST so'rovlari `Content-Type: text/plain` bilan yuboriladi — Apps Script
CORS preflight (`OPTIONS`) ni qo'llab-quvvatlamaydi, `application/json`
ishlatilganda so'rov sukut bilan yo'qoladi. **Portfolio rasmlari Sheets'ga
yozilmasligining sababi aynan shu edi.**

### `Ustalar` varaq ustunlari

```
id | sana | ism | kasb | kategoriya | telefon | telegram | chat_id |
joylashuv | tajriba | narx | tavsif | avatar | portfolio | reyting |
sharhlar_soni | status
```

`portfolio` — vergul bilan ajratilgan ImgBB havolalari.

`app.js` ustun nomlarining turli variantlarini (`ism`/`name`/`Ism`,
`kategoriya`/`category`, `joylashuv`/`manzil`/`viloyat` …) avtomatik
tanib oladi, shuning uchun mavjud jadvalni qayta nomlash shart emas.
