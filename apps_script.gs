/**
 * ============================================================
 * MasterHub — Google Apps Script backend
 * ============================================================
 *
 * O'RNATISH:
 *  1. Google Sheets faylini oching → Kengaytmalar → Apps Script
 *  2. Shu faylning butun mazmunini Code.gs ichiga joylashtiring
 *  3. setup() funksiyasini bir marta ishga tushiring (varaqlar yaratiladi)
 *  4. Deploy → New deployment → Web app
 *       Execute as:      Me
 *       Who has access:  Anyone            ← MUHIM, aks holda CORS xatosi
 *  5. Chiqqan /exec URL ni app.js dagi CONFIG.SHEETS_URL ga
 *     va Render'dagi SHEETS_URL env-ga qo'ying.
 *
 * ESLATMA (portfolio bug):
 *  Frontend POST'ni `text/plain` bilan yuboradi — Apps Script CORS
 *  preflight (OPTIONS) so'rovini qo'llab-quvvatlamagani uchun
 *  `application/json` bilan yuborilgan so'rovlar sukut bilan
 *  yo'qolardi. Shu sabab portfolio havolalari Sheets'ga yozilmagan.
 *  Bu yerda body JSON.parse(e.postData.contents) orqali o'qiladi.
 */

/* ---------- Varaq nomlari va ustunlar ---------- */

var SHEET_USTALAR = 'Ustalar';
var SHEET_SHARHLAR = 'Sharhlar';

var USTALAR_COLS = [
  'id', 'sana', 'ism', 'kasb', 'kategoriya', 'telefon', 'telegram',
  'chat_id', 'joylashuv', 'tajriba', 'narx', 'tavsif',
  'avatar', 'portfolio', 'reyting', 'sharhlar_soni', 'status'
];

var SHARHLAR_COLS = [
  'id', 'sana', 'usta_id', 'usta_ism', 'ism', 'baho', 'matn', 'telegram_id'
];

/* ============================================================
   1. ROUTER
   ============================================================ */

function doGet(e) {
  return handle((e && e.parameter) || {});
}

function doPost(e) {
  var body = {};
  try {
    if (e && e.postData && e.postData.contents) {
      body = JSON.parse(e.postData.contents);
    }
  } catch (err) {
    // Forma sifatida yuborilgan bo'lsa
    body = (e && e.parameter) || {};
  }
  // URL parametrlari ham qo'shiladi (action query'da bo'lishi mumkin)
  if (e && e.parameter) {
    for (var k in e.parameter) {
      if (body[k] === undefined) body[k] = e.parameter[k];
    }
  }
  return handle(body);
}

/**
 * Action nomini normallashtiradi.
 * Turli versiyalar `deleteUsta` yoki `delete_usta` deb yuboradi —
 * ikkalasi ham bir xil ishlashi kerak.
 */
function normAction(value) {
  return String(value || 'ustalar').replace(/[_-]/g, '').toLowerCase();
}

function handle(p) {
  var action = normAction(p.action);
  try {
    switch (action) {
      case 'ustalar':
        // `data` va `ustalar` — ikkala kalit ham beriladi, chunki eski
        // mijozlar (bot, sayt) `ustalar` kalitini kutadi.
        var list = getUstalar();
        return json({ ok: true, data: list, ustalar: list });

      case 'usta':        return json({ ok: true, data: getUsta(p.id) });
      case 'sharhlar':    return json({ ok: true, data: getSharhlar(p.usta_id || p.id) });
      case 'stats':       return json({ ok: true, data: getStats() });
      case 'addusta':     return json(addUsta(p));
      case 'addsharh':    return json(addSharh(p));
      case 'deleteusta':  return json(deleteUsta(p.id));
      case 'updateusta':  return json(updateUsta(p));
      default:            return json({ ok: false, error: 'Noma\'lum action: ' + p.action });
    }
  } catch (err) {
    return json({ ok: false, error: String(err && err.message || err) });
  }
}

/** JSON javob (Apps Script CORS sarlavhalarini o'zi qo'shadi). */
function json(obj) {
  return ContentService
    .createTextOutput(JSON.stringify(obj))
    .setMimeType(ContentService.MimeType.JSON);
}

/* ============================================================
   2. VARAQ YORDAMCHILARI
   ============================================================ */

function ss() {
  return SpreadsheetApp.getActiveSpreadsheet();
}

/** Varaqni oladi, bo'lmasa sarlavhalar bilan yaratadi. */
function sheet(name, cols) {
  var book = ss();
  var sh = book.getSheetByName(name);
  if (!sh) {
    sh = book.insertSheet(name);
    sh.appendRow(cols);
    sh.setFrozenRows(1);
  }
  if (sh.getLastRow() === 0) {
    sh.appendRow(cols);
    sh.setFrozenRows(1);
  }
  return sh;
}

/** Varaqni obyektlar massiviga aylantiradi. */
function readAll(name, cols) {
  var sh = sheet(name, cols);
  var values = sh.getDataRange().getValues();
  if (values.length < 2) return [];

  var head = values[0].map(function (h) { return String(h).trim().toLowerCase(); });

  return values.slice(1)
    .filter(function (row) {
      return row.join('').trim() !== '';   // bo'sh qatorlarni tashlab yuboramiz
    })
    .map(function (row) {
      var obj = {};
      head.forEach(function (key, i) {
        var v = row[i];
        obj[key] = (v instanceof Date) ? v.toISOString() : v;
      });
      return obj;
    });
}

/** Obyektni ustunlar tartibiga mos qatorga aylantiradi. */
function toRow(obj, cols) {
  return cols.map(function (c) {
    var v = obj[c];
    return (v === undefined || v === null) ? '' : v;
  });
}

/** Yangi ketma-ket ID. */
function nextId(sh) {
  var last = sh.getLastRow();
  if (last < 2) return 1;
  var ids = sh.getRange(2, 1, last - 1, 1).getValues()
    .map(function (r) { return Number(r[0]) || 0; });
  return Math.max.apply(null, ids.concat([0])) + 1;
}

/* ============================================================
   3. O'QISH
   ============================================================ */

function getUstalar() {
  return readAll(SHEET_USTALAR, USTALAR_COLS).filter(function (u) {
    // O'chirilgan yozuvlarni yashiramiz
    return String(u.status || '').toLowerCase() !== 'ochirilgan';
  });
}

function getUsta(id) {
  var found = getUstalar().filter(function (u) { return String(u.id) === String(id); });
  return found.length ? found[0] : null;
}

function getSharhlar(ustaId) {
  var all = readAll(SHEET_SHARHLAR, SHARHLAR_COLS);
  if (!ustaId) return all;
  return all.filter(function (s) { return String(s.usta_id) === String(ustaId); })
            .reverse();   // yangilari tepada
}

function getStats() {
  var ustalar = getUstalar();
  var sharhlar = readAll(SHEET_SHARHLAR, SHARHLAR_COLS);

  var kategoriyalar = {};
  ustalar.forEach(function (u) {
    if (u.kategoriya) kategoriyalar[String(u.kategoriya).toLowerCase()] = true;
  });

  return {
    ustalar: ustalar.length,
    kategoriyalar: Object.keys(kategoriyalar).length,
    sharhlar: sharhlar.length,
    faol: ustalar.filter(function (u) {
      return String(u.status || 'faol').toLowerCase() !== 'nofaol';
    }).length
  };
}

/* ============================================================
   4. YOZISH
   ============================================================ */

function addUsta(p) {
  if (!p.ism) return { ok: false, error: 'Ism majburiy' };

  var sh = sheet(SHEET_USTALAR, USTALAR_COLS);
  var id = nextId(sh);

  /* Portfolio: massiv ham, matn ham qabul qilinadi —
     Sheets katakchasiga vergul bilan ajratilgan matn yoziladi. */
  var portfolio = p.portfolio;
  if (Array.isArray(p.portfolio_list) && p.portfolio_list.length) {
    portfolio = p.portfolio_list.join(',');
  } else if (Array.isArray(portfolio)) {
    portfolio = portfolio.join(',');
  }

  var row = {
    id: id,
    sana: p.sana || new Date().toISOString(),
    ism: p.ism,
    kasb: p.kasb || '',
    kategoriya: p.kategoriya || '',
    telefon: p.telefon || '',
    telegram: String(p.telegram || '').replace(/^@/, ''),
    chat_id: p.chat_id || p.telegram_id || '',
    joylashuv: p.joylashuv || '',
    tajriba: p.tajriba || '',
    narx: p.narx || '',
    tavsif: p.tavsif || '',
    avatar: p.avatar || '',
    portfolio: portfolio || '',
    reyting: 0,
    sharhlar_soni: 0,
    status: p.status || 'faol'
  };

  sh.appendRow(toRow(row, USTALAR_COLS));
  return { ok: true, id: id, data: row };
}

function addSharh(p) {
  if (!p.usta_id) return { ok: false, error: 'usta_id majburiy' };

  var sh = sheet(SHEET_SHARHLAR, SHARHLAR_COLS);
  var baho = Math.max(1, Math.min(5, Number(p.baho) || 5));

  sh.appendRow(toRow({
    id: nextId(sh),
    sana: p.sana || new Date().toISOString(),
    usta_id: p.usta_id,
    usta_ism: p.usta_ism || '',
    ism: p.ism || 'Mijoz',
    baho: baho,
    matn: p.matn || '',
    telegram_id: p.telegram_id || ''
  }, SHARHLAR_COLS));

  recalcRating(p.usta_id);
  return { ok: true };
}

/** Ustaning o'rtacha reytingi va sharhlar sonini qayta hisoblaydi. */
function recalcRating(ustaId) {
  var reviews = getSharhlar(ustaId);
  if (!reviews.length) return;

  var sum = reviews.reduce(function (acc, r) { return acc + (Number(r.baho) || 0); }, 0);
  var avg = Math.round((sum / reviews.length) * 10) / 10;

  var sh = sheet(SHEET_USTALAR, USTALAR_COLS);
  var values = sh.getDataRange().getValues();
  var head = values[0].map(function (h) { return String(h).trim().toLowerCase(); });

  var idCol     = head.indexOf('id');
  var ratingCol = head.indexOf('reyting');
  var countCol  = head.indexOf('sharhlar_soni');

  for (var i = 1; i < values.length; i++) {
    if (String(values[i][idCol]) === String(ustaId)) {
      if (ratingCol >= 0) sh.getRange(i + 1, ratingCol + 1).setValue(avg);
      if (countCol  >= 0) sh.getRange(i + 1, countCol + 1).setValue(reviews.length);
      break;
    }
  }
}

function updateUsta(p) {
  if (!p.id) return { ok: false, error: 'id majburiy' };

  var sh = sheet(SHEET_USTALAR, USTALAR_COLS);
  var values = sh.getDataRange().getValues();
  var head = values[0].map(function (h) { return String(h).trim().toLowerCase(); });
  var idCol = head.indexOf('id');

  for (var i = 1; i < values.length; i++) {
    if (String(values[i][idCol]) === String(p.id)) {
      head.forEach(function (col, c) {
        if (col !== 'id' && p[col] !== undefined) {
          sh.getRange(i + 1, c + 1).setValue(p[col]);
        }
      });
      return { ok: true };
    }
  }
  return { ok: false, error: 'Usta topilmadi' };
}

function deleteUsta(id) {
  if (!id) return { ok: false, error: 'id majburiy' };

  var sh = sheet(SHEET_USTALAR, USTALAR_COLS);
  var values = sh.getDataRange().getValues();
  var head = values[0].map(function (h) { return String(h).trim().toLowerCase(); });
  var idCol = head.indexOf('id');

  for (var i = values.length - 1; i >= 1; i--) {
    if (String(values[i][idCol]) === String(id)) {
      sh.deleteRow(i + 1);
      return { ok: true };
    }
  }
  return { ok: false, error: 'Usta topilmadi' };
}

/* ============================================================
   5. BIR MARTALIK SOZLASH
   ============================================================ */

/** Skript muharririda bir marta ishga tushiring. */
function setup() {
  sheet(SHEET_USTALAR, USTALAR_COLS);
  sheet(SHEET_SHARHLAR, SHARHLAR_COLS);
  Logger.log('Varaqlar tayyor: ' + SHEET_USTALAR + ', ' + SHEET_SHARHLAR);
}
