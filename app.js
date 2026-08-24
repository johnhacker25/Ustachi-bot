/* ============================================================
   MasterHub — Telegram Mini App
   app.js — barcha mantiq (API, filtrlash, render, profil, forma)

   Bu fayl 3 ta sahifa tomonidan ishlatiladi:
     • index.html       — bosh sahifa (ustalar ro'yxati)
     • usta_bolish.html — ro'yxatdan o'tish formasi
     • profil.html      — shaxsiy profil

   Shuning uchun SHEETS_URL / IMGBB_KEY faqat SHU YERDA turadi —
   boshqa fayllarda takrorlanmaydi (bitta manba = bitta haqiqat).
   ============================================================ */

'use strict';

/* ============================================================
   1. KONFIGURATSIYA
   ============================================================ */

const CONFIG = {
  /* Google Apps Script web-app URL (backend).
     ⚠️ Apps Script'ni qayta deploy qilganda shu qatorni yangilang. */
  SHEETS_URL: 'https://script.google.com/macros/s/AKfycbzlu6UckQnlwubq_ifCzG0wTenKA2qmjlcrNYXBzhHuhNBckxRub8G4CQ3EPXUu96NV/exec',

  /* ImgBB API kaliti — https://api.imgbb.com/ dan bepul olinadi.
     Bo'sh qoldirilsa rasm yuklash o'chadi (forma baribir ishlaydi). */
  IMGBB_KEY: '',

  /* Admin bilan bog'lanish uchun bot username (chat tugmasi zaxirasi) */
  BOT_USERNAME: 'MasterHubUzBot',

  /* Tarmoq so'rovlari uchun kutish vaqti (ms) */
  TIMEOUT: 20000,

  /* Ustalar ro'yxati keshi necha ms yashaydi */
  CACHE_TTL: 60000,
};

/* Kategoriyalar — kalit (Sheets'da saqlanadigan qiymat) + ko'rinadigan nom.
   Yangi kategoriya qo'shish uchun shu ro'yxatga bitta qator qo'shing. */
const CATEGORIES = [
  { key: 'mebel',    name: 'Mebel',      icon: '🪑' },
  { key: 'zina',     name: 'Zina',       icon: '🪜' },
  { key: 'parket',   name: 'Parket',     icon: '🪵' },
  { key: 'dekor',    name: 'Dekor',      icon: '🎨' },
  { key: 'patalok',  name: 'Patalok',    icon: '✨' },
  { key: 'santexnik',name: 'Santexnik',  icon: '🚿' },
  { key: 'elektrik', name: 'Elektrik',   icon: '💡' },
  { key: 'quruvchi', name: 'Quruvchi',   icon: '🧱' },
  { key: 'boshqa',   name: 'Boshqa',     icon: '🔧' },
];

/* ============================================================
   2. TELEGRAM WEBAPP
   ============================================================ */

const TG = window.Telegram && window.Telegram.WebApp ? window.Telegram.WebApp : null;

/** Telegram muhitini tayyorlaydi (tema, kengaytirish). */
function initTelegram() {
  if (!TG) return;
  try {
    TG.ready();
    TG.expand();
    TG.setHeaderColor && TG.setHeaderColor('#0A0A0F');
    TG.setBackgroundColor && TG.setBackgroundColor('#0A0A0F');
  } catch (e) {
    console.warn('Telegram init:', e);
  }
}

/** Joriy foydalanuvchi (Telegram'dan). Brauzerda ochilsa — null. */
function tgUser() {
  return (TG && TG.initDataUnsafe && TG.initDataUnsafe.user) || null;
}

/** Qisqa haptic signal (mavjud bo'lsa). */
function haptic(type) {
  if (!TG || !TG.HapticFeedback) return;
  try {
    if (type === 'select') TG.HapticFeedback.selectionChanged();
    else TG.HapticFeedback.impactOccurred(type || 'light');
  } catch (e) { /* muhim emas */ }
}

/* ============================================================
   3. YORDAMCHI FUNKSIYALAR
   ============================================================ */

const $  = (sel, root) => (root || document).querySelector(sel);
const $$ = (sel, root) => Array.from((root || document).querySelectorAll(sel));

/** XSS'dan himoya: HTML ichiga qo'yiladigan har qanday matn shu yerdan o'tadi. */
function esc(value) {
  if (value === null || value === undefined) return '';
  return String(value)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;');
}

/** Faqat http(s) havolalarga ruxsat (javascript: kabi sxemalarni bloklaydi). */
function safeUrl(value) {
  const url = String(value || '').trim();
  return /^https?:\/\//i.test(url) ? url : '';
}

/** Qidiruv uchun normallashtirish: kichik harf + o'/g' belgilarini soddalashtirish. */
function norm(value) {
  return String(value || '')
    .toLowerCase()
    .replace(/[‘’'`´]/g, "'")
    .replace(/\s+/g, ' ')
    .trim();
}

/** Har harf bosilganda emas, yozish to'xtagach ishga tushirish uchun. */
function debounce(fn, wait) {
  let timer;
  return function debounced(...args) {
    clearTimeout(timer);
    timer = setTimeout(() => fn.apply(this, args), wait);
  };
}

/** Pastdan chiqadigan qisqa xabar. */
let toastTimer;
function toast(message, kind) {
  let el = $('#toast');
  if (!el) {
    el = document.createElement('div');
    el.id = 'toast';
    el.className = 'toast';
    document.body.appendChild(el);
  }
  el.textContent = message;
  el.className = 'toast show ' + (kind || '');
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => { el.className = 'toast ' + (kind || ''); }, 2600);
}

/** "12.03.2025" ko'rinishidagi sana. */
function fmtDate(value) {
  if (!value) return '';
  const d = new Date(value);
  if (isNaN(d.getTime())) return String(value).slice(0, 10);
  return d.toLocaleDateString('uz-UZ', { day: '2-digit', month: '2-digit', year: 'numeric' });
}

/** 4.5 → "★★★★☆" */
function stars(rating) {
  const n = Math.round(Number(rating) || 0);
  return '★★★★★'.slice(0, n) + '☆☆☆☆☆'.slice(0, 5 - n);
}

/**
 * Matndan kategoriyani aniqlaydi.
 * Sheets'da qiymat erkin yozilgan bo'lishi mumkin ("Parket", "parket ustasi",
 * "Mebel yig'uvchi") — shuning uchun avval to'liq, keyin qisman moslik
 * tekshiriladi. Aynan shu joy kategoriya filtri ishlamasligining sababi edi.
 */
function categoryOf(value) {
  const text = norm(value);
  if (!text) return null;

  // 1. To'liq moslik: "parket" / "Parket"
  const exact = CATEGORIES.find(c => norm(c.key) === text || norm(c.name) === text);
  if (exact) return exact;

  // 2. Qisman moslik: "parket ustasi" → parket
  //    "boshqa" tashlab ketiladi — u zaxira kategoriya.
  return CATEGORIES.find(c =>
    c.key !== 'boshqa' &&
    (text.includes(norm(c.key)) || text.includes(norm(c.name)))
  ) || null;
}

/* ============================================================
   4. API QATLAMI (Google Apps Script)

   Apps Script'ga POST qilganda `application/json` CORS preflight
   (OPTIONS) so'rovini keltirib chiqaradi va Apps Script uni
   qo'llab-quvvatlamaydi. Shuning uchun body `text/plain` sifatida
   yuboriladi — Apps Script tomonda JSON.parse(e.postData.contents)
   bilan o'qiladi. Bu portfolio rasmlari saqlanmasligining asosiy
   sababi edi.
   ============================================================ */

const API = {
  /** Ichki kesh: { key: { time, data } } */
  _cache: Object.create(null),

  /** Umumiy fetch — timeout va xato normalizatsiyasi bilan. */
  async _request(url, options) {
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), CONFIG.TIMEOUT);
    try {
      const res = await fetch(url, Object.assign({ signal: controller.signal }, options));
      const text = await res.text();
      if (!res.ok) throw new Error('HTTP ' + res.status);
      try {
        return JSON.parse(text);
      } catch (e) {
        throw new Error('Backend JSON emas javob qaytardi');
      }
    } finally {
      clearTimeout(timer);
    }
  },

  /** GET so'rov: API.get('ustalar', { id: 5 }) */
  async get(action, params) {
    const qs = new URLSearchParams(Object.assign({ action }, params || {}));
    return this._request(CONFIG.SHEETS_URL + '?' + qs.toString(), { method: 'GET' });
  },

  /** POST so'rov (preflight'siz). */
  async post(action, payload) {
    return this._request(CONFIG.SHEETS_URL, {
      method: 'POST',
      // MUHIM: text/plain — CORS preflight'ni oldini oladi.
      headers: { 'Content-Type': 'text/plain;charset=utf-8' },
      body: JSON.stringify(Object.assign({ action }, payload || {})),
    });
  },

  /** Javobdan massivni ajratib oladi (backend shakli har xil bo'lishi mumkin). */
  _toArray(res) {
    if (Array.isArray(res)) return res;
    if (!res || typeof res !== 'object') return [];
    for (const key of ['data', 'ustalar', 'items', 'rows', 'result', 'sharhlar']) {
      if (Array.isArray(res[key])) return res[key];
    }
    return [];
  },

  /** Ustalar ro'yxati — Sheets'dan, keshlangan holda. */
  async ustalar(force) {
    const hit = this._cache.ustalar;
    if (!force && hit && Date.now() - hit.time < CONFIG.CACHE_TTL) return hit.data;

    const res = await this.get('ustalar');
    const list = this._toArray(res).map(normalizeUsta).filter(u => u.ism);
    this._cache.ustalar = { time: Date.now(), data: list };
    return list;
  },

  /** Bitta ustaning sharhlari. */
  async sharhlar(ustaId) {
    try {
      const res = await this.get('sharhlar', { usta_id: ustaId, id: ustaId });
      return this._toArray(res).map(normalizeSharh);
    } catch (e) {
      console.warn('Sharhlarni olishda xato:', e);
      return [];
    }
  },

  /** Statistika. Backend bermasa — ustalar ro'yxatidan hisoblanadi. */
  async stats() {
    try {
      const res = await this.get('stats');
      const d = (res && (res.data || res.stats)) || res;
      if (d && typeof d === 'object' && (d.ustalar !== undefined || d.total !== undefined)) {
        return {
          ustalar: Number(d.ustalar ?? d.total ?? 0),
          kategoriyalar: Number(d.kategoriyalar ?? CATEGORIES.length),
          sharhlar: Number(d.sharhlar ?? d.reviews ?? 0),
        };
      }
    } catch (e) {
      console.warn('Stats olinmadi, mahalliy hisob ishlatiladi:', e);
    }
    const list = await this.ustalar();
    return {
      ustalar: list.length,
      kategoriyalar: new Set(list.map(u => u.kategoriya).filter(Boolean)).size || CATEGORIES.length,
      sharhlar: list.reduce((sum, u) => sum + (u.sharhlarSoni || 0), 0),
    };
  },

  /** Yangi usta arizasini yuborish. */
  addUsta(data) { return this.post('addUsta', data); },

  /** Sharh + baho qo'shish. */
  addSharh(data) { return this.post('addSharh', data); },

  /** Keshni tozalash (yangi yozuvdan keyin). */
  clearCache() { this._cache = Object.create(null); },
};

/* ============================================================
   5. MA'LUMOTNI NORMALLASHTIRISH

   Sheets ustunlari turlicha nomlangan bo'lishi mumkin
   (ism / name / Ism, kasb / kategoriya / category ...).
   Shu funksiya barcha variantlarni bitta ichki shaklga keltiradi —
   aynan shuning uchun kategoriya filtri endi doim ishlaydi.
   ============================================================ */

/** Obyektdan berilgan nomlardan birinchi bo'sh bo'lmaganini oladi. */
function pick(obj, names) {
  for (const name of names) {
    for (const key of Object.keys(obj)) {
      if (norm(key) === norm(name)) {
        const val = obj[key];
        if (val !== '' && val !== null && val !== undefined) return val;
      }
    }
  }
  return '';
}

/** Portfolio maydonini har qanday shakldan URL massiviga aylantiradi. */
function toImageList(value) {
  if (!value) return [];
  let arr;
  if (Array.isArray(value)) {
    arr = value;
  } else {
    const text = String(value).trim();
    // JSON massiv sifatida saqlangan bo'lishi mumkin: ["url1","url2"]
    if (text.startsWith('[')) {
      try { arr = JSON.parse(text); } catch (e) { arr = text.split(/[,\n;|]+/); }
    } else {
      arr = text.split(/[,\n;|]+/);
    }
  }
  return arr.map(x => safeUrl(typeof x === 'string' ? x : (x && (x.url || x.src)))).filter(Boolean);
}

/** Sheets qatorini ichki `usta` obyektiga aylantiradi. */
function normalizeUsta(row, index) {
  const src = row && typeof row === 'object' ? row : {};

  const kasb = String(pick(src, ['kasb', 'soha', 'job', 'profession', 'yonalish'])).trim();
  const rawCat = String(pick(src, ['kategoriya', 'category', 'cat', 'kasb', 'soha'])).trim();
  const cat = categoryOf(rawCat) || categoryOf(kasb);

  const id = String(
    pick(src, ['id', 'usta_id', 'ustaId', 'row', 'nomer']) || (index !== undefined ? index + 1 : '')
  ).trim();

  const statusText = norm(pick(src, ['status', 'holat', 'faol', 'active', 'online']));
  // Bo'sh bo'lsa — faol deb hisoblanadi; "yoq"/"false"/"0"/"offline" — nofaol.
  const faol = !/^(yo'q|yoq|no|false|0|nofaol|offline|blocked)$/.test(statusText);

  return {
    id,
    ism:        String(pick(src, ['ism', 'name', 'fio', 'ismi', 'usta', 'full_name'])).trim(),
    kasb:       kasb || (cat ? cat.name : ''),
    kategoriya: cat ? cat.key : norm(rawCat || kasb),
    kategoriyaNomi: cat ? cat.name : (rawCat || kasb || 'Boshqa'),
    kategoriyaIcon: cat ? cat.icon : '🔧',
    telefon:    String(pick(src, ['telefon', 'phone', 'tel', 'raqam'])).trim(),
    telegram:   String(pick(src, ['telegram', 'username', 'tg', 'telegram_username'])).replace(/^@/, '').trim(),
    chatId:     String(pick(src, ['chat_id', 'chatId', 'telegram_id', 'user_id'])).trim(),
    joylashuv:  String(pick(src, ['joylashuv', 'manzil', 'viloyat', 'shahar', 'address', 'location'])).trim(),
    tajriba:    String(pick(src, ['tajriba', 'experience', 'staj', 'yil'])).trim(),
    narx:       String(pick(src, ['narx', 'price', 'narxi', 'summa'])).trim(),
    tavsif:     String(pick(src, ['tavsif', 'haqida', 'description', 'about', 'izoh'])).trim(),
    avatar:     safeUrl(pick(src, ['avatar', 'rasm', 'photo', 'image', 'foto', 'avatar_url'])),
    portfolio:  toImageList(pick(src, ['portfolio', 'portfolio_urls', 'rasmlar', 'images', 'gallery', 'ishlar'])),
    reyting:    Number(pick(src, ['reyting', 'rating', 'baho', 'ball'])) || 0,
    sharhlarSoni: Number(pick(src, ['sharhlar_soni', 'reviews', 'sharhlar', 'reviews_count'])) || 0,
    sana:       pick(src, ['sana', 'date', 'created', 'timestamp', 'vaqt']),
    faol,
    _raw: src,
  };
}

/** Sharh qatorini normallashtiradi. */
function normalizeSharh(row) {
  const src = row && typeof row === 'object' ? row : {};
  return {
    ism:   String(pick(src, ['ism', 'name', 'mijoz', 'author', 'user'])).trim() || 'Mijoz',
    baho:  Number(pick(src, ['baho', 'rating', 'reyting', 'stars'])) || 5,
    matn:  String(pick(src, ['matn', 'sharh', 'text', 'comment', 'izoh'])).trim(),
    sana:  pick(src, ['sana', 'date', 'timestamp', 'vaqt']),
  };
}

/* ============================================================
   6. IMGBB — RASM YUKLASH
   ============================================================ */

/**
 * Faylni ImgBB'ga yuklaydi va to'g'ridan-to'g'ri URL qaytaradi.
 * @param {File} file
 * @returns {Promise<string>} rasm URL manzili
 */
async function uploadImage(file) {
  if (!CONFIG.IMGBB_KEY) {
    throw new Error('IMGBB_KEY kiritilmagan — app.js dagi CONFIG.IMGBB_KEY ni to\'ldiring');
  }
  if (!file || !/^image\//.test(file.type)) {
    throw new Error('Faqat rasm fayllari qabul qilinadi');
  }
  if (file.size > 8 * 1024 * 1024) {
    throw new Error('Rasm hajmi 8MB dan katta');
  }

  const body = new FormData();
  body.append('image', file);

  const res = await fetch('https://api.imgbb.com/1/upload?key=' + encodeURIComponent(CONFIG.IMGBB_KEY), {
    method: 'POST',
    body,
  });
  const json = await res.json();

  if (!json || !json.success || !json.data) {
    throw new Error((json && json.error && json.error.message) || 'ImgBB yuklashda xato');
  }
  return json.data.display_url || json.data.url;
}

/* ============================================================
   7. HOLAT (state) — bosh sahifa
   ============================================================ */

const state = {
  ustalar: [],      // Sheets'dan olingan to'liq ro'yxat
  filtered: [],     // ekranda ko'rinayotgan ro'yxat
  category: 'all',  // tanlangan kategoriya kaliti
  query: '',        // qidiruv matni
  loading: false,
  rating: 0,        // ochiq profildagi yulduzcha bahosi
  openUsta: null,   // ochiq usta obyekti
};

/* ============================================================
   8. RENDER — SKELETON
   ============================================================ */

/** Yuklanish paytida ko'rinadigan "arvoh" kartalar. */
function renderSkeleton(count) {
  const grid = $('#ustaGrid');
  if (!grid) return;
  const n = count || 6;
  let html = '';
  for (let i = 0; i < n; i++) {
    html +=
      '<div class="sk-card">' +
        '<div class="skeleton sk-circle"></div>' +
        '<div class="skeleton sk-line" style="width:70%"></div>' +
        '<div class="skeleton sk-line" style="width:45%"></div>' +
        '<div class="skeleton sk-line" style="width:60%;height:20px;border-radius:999px"></div>' +
      '</div>';
  }
  grid.innerHTML = html;
}

/* ============================================================
   9. RENDER — KATEGORIYA CHIPLARI
   ============================================================ */

function renderCategories() {
  const wrap = $('#chips');
  if (!wrap) return;

  // Har bir kategoriyada nechta usta borligini hisoblaymiz.
  const counts = Object.create(null);
  state.ustalar.forEach(u => {
    counts[u.kategoriya] = (counts[u.kategoriya] || 0) + 1;
  });

  let html =
    '<button class="chip' + (state.category === 'all' ? ' active' : '') + '" data-cat="all">' +
      '🌐 Barchasi <span class="chip-count">' + state.ustalar.length + '</span>' +
    '</button>';

  CATEGORIES.forEach(c => {
    const count = counts[c.key] || 0;
    // Bo'sh kategoriyani ko'rsatmaymiz (tanlangan bo'lsa — ko'rsatamiz).
    if (!count && state.category !== c.key) return;
    html +=
      '<button class="chip' + (state.category === c.key ? ' active' : '') + '" data-cat="' + esc(c.key) + '">' +
        esc(c.icon) + ' ' + esc(c.name) +
        '<span class="chip-count">' + count + '</span>' +
      '</button>';
  });

  wrap.innerHTML = html;
}

/* ============================================================
   10. FILTRLASH — kategoriya + qidiruv BIRGA ishlaydi
   ============================================================ */

function applyFilters() {
  const q = norm(state.query);

  state.filtered = state.ustalar.filter(u => {
    // 1-shart: kategoriya
    const catOk = state.category === 'all' || u.kategoriya === state.category;
    if (!catOk) return false;

    // 2-shart: qidiruv (bo'sh bo'lsa — hamma o'tadi)
    if (!q) return true;

    const haystack = norm([
      u.ism, u.kasb, u.kategoriyaNomi, u.joylashuv, u.tavsif, u.telegram,
    ].join(' '));

    // Har bir so'z alohida tekshiriladi: "toshkent mebel" ham topadi.
    return q.split(' ').every(word => haystack.includes(word));
  });

  // Reyting bo'yicha saralash: yaxshi ustalar tepada.
  state.filtered.sort((a, b) => (b.reyting - a.reyting) || a.ism.localeCompare(b.ism));

  renderUstalar();
}

/* ============================================================
   11. RENDER — USTALAR GRID
   ============================================================ */

function renderUstalar() {
  const grid = $('#ustaGrid');
  const countEl = $('#resultCount');
  if (!grid) return;

  if (countEl) {
    countEl.textContent = state.filtered.length + ' ta usta';
  }

  if (!state.filtered.length) {
    const isSearch = state.query || state.category !== 'all';
    grid.innerHTML =
      '<div class="empty" style="grid-column:1/-1">' +
        '<div class="empty-icon">' + (isSearch ? '🔍' : '👷') + '</div>' +
        '<div class="empty-title">' + (isSearch ? 'Hech narsa topilmadi' : 'Hozircha ustalar yo\'q') + '</div>' +
        '<div class="empty-text">' +
          (isSearch ? 'Boshqa so\'z yoki kategoriya bilan urinib ko\'ring'
                    : 'Birinchi bo\'lib ro\'yxatdan o\'ting!') +
        '</div>' +
      '</div>';
    return;
  }

  grid.innerHTML = state.filtered.map((u, i) => {
    const letter = esc((u.ism[0] || '?').toUpperCase());
    const avatar = u.avatar
      ? '<img class="usta-avatar" src="' + esc(u.avatar) + '" alt="' + esc(u.ism) + '" loading="lazy" ' +
        'onerror="this.replaceWith(Object.assign(document.createElement(\'div\'),' +
        '{className:\'usta-avatar is-letter\',textContent:\'' + letter + '\'}))">'
      : '<div class="usta-avatar is-letter">' + letter + '</div>';

    return (
      '<article class="usta-card" data-id="' + esc(u.id) + '" style="animation-delay:' + (i * 35) + 'ms">' +
        '<div class="usta-avatar-wrap">' +
          avatar +
          '<span class="online-dot' + (u.faol ? '' : ' offline') + '"></span>' +
        '</div>' +
        '<h3 class="usta-name">' + esc(u.ism) + '</h3>' +
        '<p class="usta-job">' + esc(u.kasb || u.kategoriyaNomi) + '</p>' +
        '<span class="badge badge-cat">' + esc(u.kategoriyaIcon) + ' ' + esc(u.kategoriyaNomi) + '</span>' +
        '<div class="usta-meta">' +
          (u.reyting ? '<span class="usta-rating">★ ' + u.reyting.toFixed(1) + '</span>' : '') +
          (u.joylashuv ? '<span>📍 ' + esc(u.joylashuv.split(',')[0]) + '</span>' : '') +
        '</div>' +
      '</article>'
    );
  }).join('');
}

/* ============================================================
   12. RENDER — STATISTIKA (real Sheets ma'lumoti)
   ============================================================ */

async function renderStats() {
  const box = $('#heroStats');
  if (!box) return;
  try {
    const s = await API.stats();
    const set = (id, val) => { const el = $(id); if (el) el.textContent = val; };
    set('#statUstalar', s.ustalar);
    set('#statKategoriya', s.kategoriyalar);
    set('#statSharhlar', s.sharhlar);
  } catch (e) {
    console.warn('Statistika:', e);
  }
}

/* ============================================================
   13. USTA PROFILI — openUstaById
   ============================================================ */

/**
 * Usta profilini modal oynada ochadi.
 * @param {string|number} id — usta identifikatori
 */
async function openUstaById(id) {
  const usta = state.ustalar.find(u => String(u.id) === String(id));
  if (!usta) {
    toast('Usta topilmadi', 'err');
    return;
  }

  state.openUsta = usta;
  state.rating = 0;
  haptic('light');

  const body = $('#modalBody');
  if (body) body.innerHTML = ustaProfileHTML(usta);
  openModal();

  // Sharhlarni fon rejimida yuklaymiz — modal darhol ochiladi.
  const list = $('#reviewList');
  if (list) {
    const items = await API.sharhlar(usta.id);
    renderReviews(items);
  }
}

/** Usta profilining to'liq HTML'i. */
function ustaProfileHTML(u) {
  const letter = esc((u.ism[0] || '?').toUpperCase());

  // 1. Cover — to'liq kenglikdagi katta rasm
  const cover = u.avatar
    ? '<img class="profile-cover" src="' + esc(u.avatar) + '" alt="' + esc(u.ism) + '">'
    : '<div class="profile-cover cover-letter">' + letter + '</div>';

  // 2. Portfolio — gorizontal scroll (stories uslubi)
  const portfolio = u.portfolio.length
    ? '<div class="section-head" style="padding:0 18px">' +
        '<h4 class="section-title">🖼️ Portfolio</h4>' +
        '<span class="section-link">' + u.portfolio.length + ' ta ish</span>' +
      '</div>' +
      '<div class="stories">' +
        u.portfolio.map(src =>
          '<div class="story" data-img="' + esc(src) + '">' +
            '<img src="' + esc(src) + '" alt="Portfolio" loading="lazy">' +
          '</div>'
        ).join('') +
      '</div>'
    : '';

  // 3. Ma'lumotlar gridi — faqat to'ldirilgan maydonlar
  const cells = [
    u.joylashuv && { icon: '📍', label: 'Joylashuv', value: u.joylashuv },
    u.tajriba   && { icon: '⏳', label: 'Tajriba',   value: u.tajriba },
    u.narx      && { icon: '💰', label: 'Narx',      value: u.narx },
    { icon: '⭐', label: 'Reyting', value: u.reyting ? u.reyting.toFixed(1) + ' / 5' : 'Yangi' },
  ].filter(Boolean);

  const info =
    '<div class="info-grid">' +
      cells.map(c =>
        '<div class="info-cell">' +
          '<div class="info-label">' + c.icon + ' ' + esc(c.label) + '</div>' +
          '<div class="info-value">' + esc(c.value) + '</div>' +
        '</div>'
      ).join('') +
    '</div>';

  // 4. Chat tugmasi — Telegram username yoki bot orqali
  const chatHref = u.telegram
    ? 'https://t.me/' + encodeURIComponent(u.telegram)
    : (u.telefon ? 'tel:' + encodeURIComponent(u.telefon) : '');

  return (
    '<div class="profile-cover-wrap">' +
      cover +
      '<button class="modal-close" data-close aria-label="Yopish">✕</button>' +
    '</div>' +

    '<div class="profile-head">' +
      '<h2 class="profile-name">' + esc(u.ism) + '</h2>' +
      '<p class="profile-job">' + esc(u.kasb || u.kategoriyaNomi) + '</p>' +
      '<div class="profile-badges">' +
        (u.faol ? '<span class="badge badge-green">● Faol</span>' : '<span class="badge">○ Nofaol</span>') +
        '<span class="badge badge-cat">' + esc(u.kategoriyaIcon) + ' ' + esc(u.kategoriyaNomi) + '</span>' +
        (u.reyting ? '<span class="badge badge-gold">★ ' + u.reyting.toFixed(1) + '</span>' : '') +
      '</div>' +
    '</div>' +

    (u.tavsif
      ? '<p class="small muted" style="padding:0 18px;margin:0 0 18px">' + esc(u.tavsif) + '</p>'
      : '') +

    info +
    portfolio +

    // 5. Sharhlar
    '<div class="section-head" style="padding:16px 18px 0">' +
      '<h4 class="section-title">💬 Sharhlar</h4>' +
    '</div>' +
    '<div id="reviewList" style="padding:10px 18px 6px">' +
      '<div class="skeleton sk-line" style="width:100%;height:56px;border-radius:16px"></div>' +
    '</div>' +

    // 6. Baholash formasi
    '<div class="rate-form">' +
      '<div class="field-label center" style="margin-bottom:0">Ustani baholang</div>' +
      '<div class="stars-input" id="starsInput">' +
        [1, 2, 3, 4, 5].map(n => '<span class="star" data-star="' + n + '">★</span>').join('') +
      '</div>' +
      '<div class="field-row">' +
        '<input class="field" id="reviewName" placeholder="Ismingiz" maxlength="40" ' +
          'value="' + esc((tgUser() && tgUser().first_name) || '') + '">' +
      '</div>' +
      '<div class="field-row">' +
        '<textarea class="field" id="reviewText" rows="3" maxlength="500" ' +
          'placeholder="Ish sifati haqida fikringiz..."></textarea>' +
      '</div>' +
      '<button class="btn btn-gold" id="reviewSubmit">Sharh qoldirish</button>' +
    '</div>' +

    // 7. Sticky chat tugmasi
    '<div class="profile-actions">' +
      (chatHref
        ? '<a class="btn btn-primary" href="' + esc(chatHref) + '" target="_blank" rel="noopener">💬 Chat ochish</a>'
        : '<button class="btn btn-ghost" disabled>Kontakt ko\'rsatilmagan</button>') +
    '</div>'
  );
}

/** Sharhlar ro'yxatini chizadi. */
function renderReviews(items) {
  const box = $('#reviewList');
  if (!box) return;

  if (!items.length) {
    box.innerHTML =
      '<div class="empty" style="padding:22px 0">' +
        '<div class="empty-icon" style="font-size:32px">💭</div>' +
        '<div class="empty-text">Hali sharh yo\'q — birinchi bo\'ling!</div>' +
      '</div>';
    return;
  }

  box.innerHTML = items.map(r =>
    '<div class="review">' +
      '<div class="review-avatar">' + esc((r.ism[0] || '?').toUpperCase()) + '</div>' +
      '<div class="grow">' +
        '<div class="row" style="justify-content:space-between">' +
          '<span class="review-name">' + esc(r.ism) + '</span>' +
          '<span class="review-date">' + esc(fmtDate(r.sana)) + '</span>' +
        '</div>' +
        '<div class="review-stars">' + stars(r.baho) + '</div>' +
        (r.matn ? '<div class="review-text">' + esc(r.matn) + '</div>' : '') +
      '</div>' +
    '</div>'
  ).join('');
}

/** Sharhni Sheets'ga yuboradi. */
async function submitReview() {
  const usta = state.openUsta;
  if (!usta) return;

  const name = ($('#reviewName') && $('#reviewName').value.trim()) || '';
  const text = ($('#reviewText') && $('#reviewText').value.trim()) || '';
  const btn  = $('#reviewSubmit');

  if (!state.rating) { toast('Yulduzcha tanlang', 'err'); return; }
  if (!name)         { toast('Ismingizni kiriting', 'err'); return; }

  btn.disabled = true;
  btn.textContent = 'Yuborilmoqda...';

  try {
    const user = tgUser();
    await API.addSharh({
      usta_id: usta.id,
      usta_ism: usta.ism,
      ism: name,
      baho: state.rating,
      matn: text,
      telegram_id: user ? user.id : '',
      sana: new Date().toISOString(),
    });

    API.clearCache();
    toast('Rahmat! Sharhingiz qabul qilindi', 'ok');
    haptic('medium');

    // Ro'yxatni yangilaymiz.
    renderReviews(await API.sharhlar(usta.id));
    $('#reviewText').value = '';
    state.rating = 0;
    paintStars(0);
  } catch (e) {
    console.error(e);
    toast('Xato: ' + e.message, 'err');
  } finally {
    btn.disabled = false;
    btn.textContent = 'Sharh qoldirish';
  }
}

/** Yulduzchalarni bo'yaydi. */
function paintStars(value) {
  $$('#starsInput .star').forEach(el => {
    el.classList.toggle('on', Number(el.dataset.star) <= value);
  });
}

/* ============================================================
   14. MODAL BOSHQARUVI
   ============================================================ */

function openModal() {
  const modal = $('#modal');
  if (!modal) return;
  modal.classList.add('open');
  document.body.style.overflow = 'hidden';
  if (TG && TG.BackButton) {
    TG.BackButton.show();
    TG.BackButton.onClick(closeModal);
  }
}

function closeModal() {
  const modal = $('#modal');
  if (!modal) return;
  modal.classList.remove('open');
  document.body.style.overflow = '';
  state.openUsta = null;
  if (TG && TG.BackButton) {
    TG.BackButton.offClick(closeModal);
    TG.BackButton.hide();
  }
}

/** Drag handle: pastga sudrab yopish. */
function initModalDrag() {
  const sheet = $('#modalSheet');
  const handle = $('#dragHandle');
  if (!sheet || !handle) return;

  let startY = 0;
  let deltaY = 0;
  let dragging = false;

  const onStart = (e) => {
    dragging = true;
    startY = (e.touches ? e.touches[0].clientY : e.clientY);
    deltaY = 0;
    sheet.style.transition = 'none';
  };

  const onMove = (e) => {
    if (!dragging) return;
    const y = (e.touches ? e.touches[0].clientY : e.clientY);
    deltaY = Math.max(0, y - startY);
    sheet.style.transform = 'translateY(' + deltaY + 'px)';
  };

  const onEnd = () => {
    if (!dragging) return;
    dragging = false;
    sheet.style.transition = '';
    sheet.style.transform = '';
    if (deltaY > 110) closeModal();
  };

  handle.addEventListener('touchstart', onStart, { passive: true });
  handle.addEventListener('touchmove', onMove, { passive: true });
  handle.addEventListener('touchend', onEnd);
  handle.addEventListener('mousedown', onStart);
  window.addEventListener('mousemove', onMove);
  window.addEventListener('mouseup', onEnd);
}

/* ============================================================
   15. HODISALAR (event delegation — bitta joyda)
   ============================================================ */

function initEvents() {
  // --- Kategoriya chiplari ---
  const chips = $('#chips');
  if (chips) {
    chips.addEventListener('click', (e) => {
      const btn = e.target.closest('.chip');
      if (!btn) return;
      state.category = btn.dataset.cat;
      haptic('select');
      renderCategories();
      applyFilters();
    });
  }

  // --- Qidiruv: real-time, har harf bosilganda ---
  const input = $('#searchInput');
  if (input) {
    const run = debounce(() => applyFilters(), 180);
    input.addEventListener('input', () => {
      state.query = input.value;
      const clear = $('#searchClear');
      if (clear) clear.classList.toggle('hidden', !input.value);
      run();
    });
  }

  const clearBtn = $('#searchClear');
  if (clearBtn) {
    clearBtn.addEventListener('click', () => {
      const el = $('#searchInput');
      el.value = '';
      state.query = '';
      clearBtn.classList.add('hidden');
      el.focus();
      applyFilters();
    });
  }

  // --- Usta kartasiga bosish ---
  const grid = $('#ustaGrid');
  if (grid) {
    grid.addEventListener('click', (e) => {
      const card = e.target.closest('.usta-card');
      if (card) openUstaById(card.dataset.id);
    });
  }

  // --- Modal ichidagi barcha bosishlar ---
  const modal = $('#modal');
  if (modal) {
    modal.addEventListener('click', (e) => {
      // Yopish: fon yoki ✕
      if (e.target.hasAttribute('data-backdrop') || e.target.closest('[data-close]')) {
        closeModal();
        return;
      }
      // Yulduzcha tanlash
      const star = e.target.closest('.star');
      if (star) {
        state.rating = Number(star.dataset.star);
        paintStars(state.rating);
        haptic('select');
        return;
      }
      // Sharh yuborish
      if (e.target.closest('#reviewSubmit')) {
        submitReview();
        return;
      }
      // Portfolio rasmini to'liq ochish
      const story = e.target.closest('.story');
      if (story && story.dataset.img) {
        window.open(story.dataset.img, '_blank', 'noopener');
      }
    });
  }

  // ESC bilan yopish (brauzerda test qilishda qulay)
  document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape') closeModal();
  });

  // --- Pastki navigatsiya ---
  $$('.nav-item').forEach(item => {
    item.addEventListener('click', (e) => {
      const target = item.dataset.nav;
      if (!target) return;                 // href bo'lsa — oddiy o'tish
      e.preventDefault();
      haptic('select');

      if (target === 'search') {
        const el = $('#searchInput');
        if (el) { el.focus(); window.scrollTo({ top: 0, behavior: 'smooth' }); }
      } else if (target === 'home') {
        window.scrollTo({ top: 0, behavior: 'smooth' });
      }

      $$('.nav-item').forEach(n => n.classList.remove('active'));
      item.classList.add('active');
    });
  });

  // --- Yangilash tugmasi ---
  const refresh = $('#refreshBtn');
  if (refresh) refresh.addEventListener('click', () => loadUstalar(true));
}

/* ============================================================
   16. YUKLASH
   ============================================================ */

/**
 * Ustalarni Sheets'dan yuklaydi va ekranga chizadi.
 * @param {boolean} force — keshni chetlab o'tish
 */
async function loadUstalar(force) {
  if (state.loading) return;
  state.loading = true;
  renderSkeleton(6);

  try {
    state.ustalar = await API.ustalar(force);
    renderCategories();
    applyFilters();
  } catch (e) {
    console.error('Ustalarni yuklashda xato:', e);
    const grid = $('#ustaGrid');
    if (grid) {
      grid.innerHTML =
        '<div class="empty" style="grid-column:1/-1">' +
          '<div class="empty-icon">📡</div>' +
          '<div class="empty-title">Ma\'lumot yuklanmadi</div>' +
          '<div class="empty-text">' + esc(e.message) + '</div>' +
          '<button class="btn btn-ghost btn-sm" style="margin-top:14px" onclick="loadUstalar(true)">Qayta urinish</button>' +
        '</div>';
    }
    toast('Server bilan bog\'lanib bo\'lmadi', 'err');
  } finally {
    state.loading = false;
  }
}

/* ============================================================
   17. BOSH SAHIFANI ISHGA TUSHIRISH
   ============================================================ */

function initHome() {
  // Salomlashish — Telegram foydalanuvchisi ismi bilan
  const user = tgUser();
  const nameEl = $('#userName');
  if (nameEl) nameEl.textContent = user ? (user.first_name || 'Mehmon') : 'Mehmon';

  const avatarEl = $('#userAvatar');
  if (avatarEl && user && user.photo_url) {
    avatarEl.innerHTML = '<img src="' + esc(user.photo_url) + '" alt="">';
  }

  initEvents();
  initModalDrag();
  loadUstalar();
  renderStats();
}

/* Sahifa turiga qarab kerakli initni chaqiramiz.
   index.html da <body data-page="home"> bor. */
document.addEventListener('DOMContentLoaded', () => {
  initTelegram();
  const page = document.body.dataset.page;
  if (page === 'home') initHome();
});

/* Global eksport — inline onclick va boshqa sahifalar uchun. */
window.MasterHub = {
  CONFIG, CATEGORIES, API,
  uploadImage, openUstaById, loadUstalar, toast, esc, safeUrl, norm,
  tgUser, haptic, initTelegram, fmtDate, stars, normalizeUsta,
};
window.openUstaById = openUstaById;
window.loadUstalar = loadUstalar;
