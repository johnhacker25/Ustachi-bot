#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
============================================================
MasterHub — Admin Telegram bot (Render.com worker)
============================================================

Vazifasi:
  • Ustalar ro'yxatini Google Sheets'dan o'qish
  • Ustani ko'rish / o'chirish
  • Ustaga to'g'ridan-to'g'ri xabar yuborish
  • Statistika va so'nggi arizalar

Ishga tushirish (lokal):
    export BOT_TOKEN=...
    export ADMIN_ID=...
    export SHEETS_URL=...
    python bot.py

Render.com'da `render.yaml` dagi worker sifatida ishlaydi.
"""

import asyncio
import html
import json
import logging
import os
import sys
from typing import Any, Dict, List, Optional

import aiohttp
from telegram import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    Update,
)
from telegram.constants import ParseMode
from telegram.ext import (
    Application,
    CallbackQueryHandler,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters,
)

# ============================================================
# 1. KONFIGURATSIYA
# ============================================================

logging.basicConfig(
    format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
    level=logging.INFO,
)
# httpx juda ko'p shovqin qiladi — faqat ogohlantirishlar
logging.getLogger("httpx").setLevel(logging.WARNING)
logger = logging.getLogger("masterhub-bot")


def env(name: str, default: str = "") -> str:
    """
    Environment variable'ni xavfsiz o'qiydi.

    Render dashboard'ida qiymat ko'chirib qo'yilganda ko'pincha
    bosh/oxirgi bo'sh joy yoki qo'shtirnoq qo'shilib qoladi —
    aynan shu "Invalid Token" xatosini keltirib chiqaradi.
    Shuning uchun qiymatni tozalab olamiz.
    """
    value = os.environ.get(name, default)
    if value is None:
        return default
    return value.strip().strip('"').strip("'")


BOT_TOKEN = env("BOT_TOKEN", "8718289623:AAEl1fo--4uavU1mOwuGF6ptoyFhUCJr_tU")
ADMIN_ID = int(env("ADMIN_ID", "1325754041") or 0)
SHEETS_URL = env(
    "SHEETS_URL",
    "https://script.google.com/macros/s/"
    "AKfycbzlu6UckQnlwubq_ifCzG0wTenKA2qmjlcrNYXBzhHuhNBckxRub8G4CQ3EPXUu96NV/exec",
)

# Mini App havolasi (ixtiyoriy — GitHub Pages / Netlify manzili)
WEBAPP_URL = env("WEBAPP_URL", "")

# Bir sahifada nechta usta ko'rsatiladi
PAGE_SIZE = 6

# Sheets so'rovi uchun kutish vaqti (soniya)
HTTP_TIMEOUT = 25


def validate_config() -> None:
    """Ishga tushishdan oldin sozlamalarni tekshiradi."""
    problems: List[str] = []

    # Telegram tokeni doim "<raqam>:<harflar>" ko'rinishida bo'ladi
    if not BOT_TOKEN or ":" not in BOT_TOKEN:
        problems.append(
            "BOT_TOKEN noto'g'ri. Kutilgan format: 123456789:AA... "
            f"(olindi: {BOT_TOKEN[:12]!r}...)"
        )
    if not ADMIN_ID:
        problems.append("ADMIN_ID berilmagan yoki 0 ga teng.")
    if not SHEETS_URL.startswith("https://"):
        problems.append("SHEETS_URL https:// bilan boshlanishi kerak.")

    if problems:
        for p in problems:
            logger.error("KONFIGURATSIYA XATOSI: %s", p)
        sys.exit(1)

    logger.info("Konfiguratsiya OK | admin=%s | token=%s...", ADMIN_ID, BOT_TOKEN[:10])


# ============================================================
# 2. GOOGLE SHEETS KLIENTI
# ============================================================


class SheetsClient:
    """Apps Script backend bilan ishlaydigan yengil klient."""

    def __init__(self, url: str) -> None:
        self.url = url
        self._session: Optional[aiohttp.ClientSession] = None

    async def session(self) -> aiohttp.ClientSession:
        """Bitta umumiy sessiya (har so'rovda yangisini ochmaymiz)."""
        if self._session is None or self._session.closed:
            self._session = aiohttp.ClientSession(
                timeout=aiohttp.ClientTimeout(total=HTTP_TIMEOUT)
            )
        return self._session

    async def close(self) -> None:
        if self._session and not self._session.closed:
            await self._session.close()

    async def _call(self, params: Dict[str, Any]) -> Any:
        """GET so'rov yuboradi va JSON qaytaradi."""
        s = await self.session()
        async with s.get(self.url, params=params, allow_redirects=True) as res:
            text = await res.text()
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            logger.error("Sheets JSON emas javob qaytardi: %s", text[:200])
            raise RuntimeError("Backend noto'g'ri javob qaytardi")

    @staticmethod
    def _as_list(payload: Any) -> List[Dict[str, Any]]:
        """Javobdan ro'yxatni ajratib oladi (shakl har xil bo'lishi mumkin)."""
        if isinstance(payload, list):
            return [x for x in payload if isinstance(x, dict)]
        if isinstance(payload, dict):
            for key in ("data", "ustalar", "items", "rows", "result"):
                value = payload.get(key)
                if isinstance(value, list):
                    return [x for x in value if isinstance(x, dict)]
        return []

    async def ustalar(self) -> List[Dict[str, Any]]:
        return self._as_list(await self._call({"action": "ustalar"}))

    async def stats(self) -> Dict[str, Any]:
        payload = await self._call({"action": "stats"})
        if isinstance(payload, dict):
            data = payload.get("data")
            if isinstance(data, dict):
                return data
            return payload
        return {}

    async def delete_usta(self, usta_id: str) -> bool:
        """
        Ustani o'chiradi.

        Apps Script versiyalari action nomini turlicha ataydi
        (`deleteUsta` yoki `delete_usta`) va ba'zilari faqat POST
        qabul qiladi. Shuning uchun ketma-ket bir necha variant
        sinab ko'riladi — birinchi muvaffaqiyatlisi yetarli.
        """
        # 1. GET bilan ikkala nom
        for action in ("deleteUsta", "delete_usta"):
            try:
                payload = await self._call({"action": action, "id": str(usta_id)})
                if isinstance(payload, dict) and payload.get("ok"):
                    return True
            except Exception as exc:  # noqa: BLE001
                logger.warning("delete_usta GET %s: %s", action, exc)

        # 2. POST + form ('data' maydonida JSON) — eski backend uslubi
        for action in ("delete_usta", "deleteUsta"):
            try:
                s = await self.session()
                form = aiohttp.FormData()
                form.add_field("data", json.dumps({"action": action, "id": str(usta_id)}))
                async with s.post(self.url, data=form, allow_redirects=True) as res:
                    text = await res.text()
                payload = json.loads(text)
                if isinstance(payload, dict) and payload.get("ok"):
                    return True
            except Exception as exc:  # noqa: BLE001
                logger.warning("delete_usta POST %s: %s", action, exc)

        return False


sheets = SheetsClient(SHEETS_URL)


# ============================================================
# 3. YORDAMCHI FUNKSIYALAR
# ============================================================


def is_admin(user_id: Optional[int]) -> bool:
    return user_id == ADMIN_ID


def field(row: Dict[str, Any], *names: str, default: str = "") -> str:
    """
    Sheets ustunlari turlicha nomlangan bo'lishi mumkin —
    berilgan nomlardan birinchi topilganini qaytaradi.
    """
    lowered = {str(k).strip().lower(): v for k, v in row.items()}
    for name in names:
        value = lowered.get(name.lower())
        if value not in (None, ""):
            return str(value).strip()
    return default


def usta_id(row: Dict[str, Any], index: int) -> str:
    return field(row, "id", "usta_id", default=str(index + 1))


def esc(text: Any) -> str:
    """HTML parse_mode uchun xavfsiz matn."""
    return html.escape(str(text or ""))


def usta_short(row: Dict[str, Any]) -> str:
    """Ro'yxatdagi tugma matni."""
    ism = field(row, "ism", "name", default="Nomsiz")
    kasb = field(row, "kasb", "kategoriya", "soha")
    return f"{ism}" + (f" — {kasb}" if kasb else "")


def usta_card(row: Dict[str, Any]) -> str:
    """Ustaning to'liq kartochkasi (HTML)."""
    lines = [f"👷 <b>{esc(field(row, 'ism', 'name', default='Nomsiz'))}</b>"]

    pairs = [
        ("🔧 Kasb", field(row, "kasb", "soha")),
        ("📂 Yo'nalish", field(row, "kategoriya", "category")),
        ("📍 Joylashuv", field(row, "joylashuv", "manzil", "viloyat")),
        ("📞 Telefon", field(row, "telefon", "phone")),
        ("💬 Telegram", ("@" + field(row, "telegram")) if field(row, "telegram") else ""),
        ("⏳ Tajriba", field(row, "tajriba")),
        ("💰 Narx", field(row, "narx")),
        ("⭐ Reyting", field(row, "reyting", "rating")),
        ("🗓 Sana", field(row, "sana", "date")[:10]),
        ("🔖 Holat", field(row, "status", "holat", default="faol")),
    ]
    for label, value in pairs:
        if value:
            lines.append(f"{label}: {esc(value)}")

    tavsif = field(row, "tavsif", "haqida", "description")
    if tavsif:
        lines.append(f"\n📝 {esc(tavsif[:400])}")

    portfolio = field(row, "portfolio", "rasmlar")
    if portfolio:
        count = len([p for p in portfolio.replace("\n", ",").split(",") if p.strip()])
        lines.append(f"\n🖼 Portfolio: {count} ta rasm")

    return "\n".join(lines)


async def safe_edit(query, text: str, keyboard: Optional[InlineKeyboardMarkup] = None) -> None:
    """
    Xabarni tahrirlaydi. Telegram bir xil matnni qayta yozishga
    ruxsat bermaydi — bu xatoni indamay o'tkazib yuboramiz.
    """
    try:
        await query.edit_message_text(
            text, reply_markup=keyboard, parse_mode=ParseMode.HTML,
            disable_web_page_preview=True,
        )
    except Exception as exc:  # noqa: BLE001 — Telegram xatolari juda xilma-xil
        if "not modified" not in str(exc).lower():
            logger.warning("edit_message_text: %s", exc)


# ============================================================
# 4. KLAVIATURALAR
# ============================================================


def kb_admin() -> InlineKeyboardMarkup:
    rows = [
        [
            InlineKeyboardButton("👷 Ustalar", callback_data="list:0"),
            InlineKeyboardButton("📊 Statistika", callback_data="stats"),
        ],
        [
            InlineKeyboardButton("🆕 So'nggi arizalar", callback_data="recent"),
            InlineKeyboardButton("♻️ Yangilash", callback_data="refresh"),
        ],
    ]
    if WEBAPP_URL:
        rows.append([InlineKeyboardButton("🌐 Mini App", url=WEBAPP_URL)])
    return InlineKeyboardMarkup(rows)


def kb_back(target: str = "admin") -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        [[InlineKeyboardButton("⬅️ Orqaga", callback_data=target)]]
    )


def kb_list(rows: List[Dict[str, Any]], page: int) -> InlineKeyboardMarkup:
    """Sahifalangan ustalar ro'yxati."""
    start = page * PAGE_SIZE
    chunk = rows[start:start + PAGE_SIZE]

    buttons = [
        [InlineKeyboardButton(usta_short(r)[:60], callback_data=f"usta:{usta_id(r, start + i)}")]
        for i, r in enumerate(chunk)
    ]

    nav = []
    if page > 0:
        nav.append(InlineKeyboardButton("◀️", callback_data=f"list:{page - 1}"))
    total_pages = max(1, (len(rows) + PAGE_SIZE - 1) // PAGE_SIZE)
    nav.append(InlineKeyboardButton(f"{page + 1}/{total_pages}", callback_data="noop"))
    if start + PAGE_SIZE < len(rows):
        nav.append(InlineKeyboardButton("▶️", callback_data=f"list:{page + 1}"))
    if nav:
        buttons.append(nav)

    buttons.append([InlineKeyboardButton("⬅️ Admin panel", callback_data="admin")])
    return InlineKeyboardMarkup(buttons)


def kb_usta(uid: str, row: Dict[str, Any]) -> InlineKeyboardMarkup:
    chat_id = field(row, "chat_id", "telegram_id", "user_id")
    buttons = []

    if chat_id:
        buttons.append([InlineKeyboardButton("✉️ Xabar yuborish", callback_data=f"msg:{uid}")])

    telegram = field(row, "telegram")
    if telegram:
        buttons.append([InlineKeyboardButton("💬 Telegramda ochish", url=f"https://t.me/{telegram}")])

    buttons.append([InlineKeyboardButton("🗑 O'chirish", callback_data=f"del:{uid}")])
    buttons.append([InlineKeyboardButton("⬅️ Ro'yxat", callback_data="list:0")])
    return InlineKeyboardMarkup(buttons)


# ============================================================
# 5. BUYRUQLAR
# ============================================================


async def cmd_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """/start — admin uchun panel, boshqalar uchun xush kelibsiz."""
    user = update.effective_user
    if user is None or update.message is None:
        return

    if is_admin(user.id):
        await update.message.reply_text(
            f"👋 Salom, <b>{esc(user.first_name)}</b>!\n\n"
            "🛠 <b>MasterHub admin panel</b>\n"
            "Kerakli bo'limni tanlang:",
            reply_markup=kb_admin(),
            parse_mode=ParseMode.HTML,
        )
        return

    keyboard = None
    if WEBAPP_URL:
        keyboard = InlineKeyboardMarkup(
            [[InlineKeyboardButton("🚀 Ilovani ochish", url=WEBAPP_URL)]]
        )

    await update.message.reply_text(
        f"👋 Salom, <b>{esc(user.first_name)}</b>!\n\n"
        "🛠 <b>MasterHub</b> — O'zbekistondagi ustalar bozori.\n\n"
        "Bu yerda mebel, zina, parket, dekor va boshqa yo'nalishlardagi "
        "tekshirilgan ustalarni topasiz.\n\n"
        "Ilovani ochib kerakli ustani tanlang 👇",
        reply_markup=keyboard,
        parse_mode=ParseMode.HTML,
    )


async def cmd_admin(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """/admin — admin panelni ochadi."""
    user = update.effective_user
    if user is None or update.message is None:
        return

    if not is_admin(user.id):
        await update.message.reply_text("⛔️ Bu buyruq faqat admin uchun.")
        return

    await update.message.reply_text(
        "🛠 <b>Admin panel</b>\nKerakli bo'limni tanlang:",
        reply_markup=kb_admin(),
        parse_mode=ParseMode.HTML,
    )


async def cmd_id(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """/id — o'z Telegram ID sini ko'rsatadi (sozlashda foydali)."""
    if update.effective_user and update.message:
        await update.message.reply_text(f"Sizning ID: <code>{update.effective_user.id}</code>",
                                        parse_mode=ParseMode.HTML)


# ============================================================
# 6. TUGMALAR (callback)
# ============================================================


async def on_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    if query is None:
        return
    await query.answer()

    if not is_admin(query.from_user.id):
        await query.answer("⛔️ Ruxsat yo'q", show_alert=True)
        return

    data = query.data or ""

    # ---------- Admin panel ----------
    if data in ("admin", "refresh"):
        context.user_data.pop("await_message_to", None)
        await safe_edit(query, "🛠 <b>Admin panel</b>\nKerakli bo'limni tanlang:", kb_admin())
        return

    if data == "noop":
        return

    # ---------- Ustalar ro'yxati ----------
    if data.startswith("list:"):
        page = int(data.split(":", 1)[1])
        try:
            rows = await sheets.ustalar()
        except Exception as exc:  # noqa: BLE001
            await safe_edit(query, f"❌ Sheets bilan bog'lanib bo'lmadi:\n<code>{esc(exc)}</code>",
                            kb_back())
            return

        if not rows:
            await safe_edit(query, "📭 Hozircha ustalar yo'q.", kb_back())
            return

        context.bot_data["ustalar"] = rows  # keyingi ekranlar uchun kesh
        await safe_edit(
            query,
            f"👷 <b>Ustalar ro'yxati</b>\nJami: <b>{len(rows)}</b> ta\n\nBirini tanlang:",
            kb_list(rows, page),
        )
        return

    # ---------- Bitta usta ----------
    if data.startswith("usta:"):
        uid = data.split(":", 1)[1]
        row = await find_usta(context, uid)
        if row is None:
            await safe_edit(query, "❌ Usta topilmadi.", kb_back("list:0"))
            return
        await safe_edit(query, usta_card(row), kb_usta(uid, row))
        return

    # ---------- O'chirishni tasdiqlash ----------
    if data.startswith("del:"):
        uid = data.split(":", 1)[1]
        row = await find_usta(context, uid)
        name = field(row or {}, "ism", default="usta")
        await safe_edit(
            query,
            f"⚠️ <b>{esc(name)}</b> ni o'chirmoqchimisiz?\n\nBu amalni bekor qilib bo'lmaydi.",
            InlineKeyboardMarkup([
                [InlineKeyboardButton("🗑 Ha, o'chir", callback_data=f"delok:{uid}")],
                [InlineKeyboardButton("⬅️ Yo'q", callback_data=f"usta:{uid}")],
            ]),
        )
        return

    if data.startswith("delok:"):
        uid = data.split(":", 1)[1]
        try:
            ok = await sheets.delete_usta(uid)
        except Exception as exc:  # noqa: BLE001
            await safe_edit(query, f"❌ Xato: <code>{esc(exc)}</code>", kb_back("list:0"))
            return

        context.bot_data.pop("ustalar", None)  # keshni tozalaymiz
        await safe_edit(
            query,
            "🗑 Usta o'chirildi." if ok else "❌ O'chirib bo'lmadi (backend rad etdi).",
            kb_back("list:0"),
        )
        return

    # ---------- Ustaga xabar ----------
    if data.startswith("msg:"):
        uid = data.split(":", 1)[1]
        row = await find_usta(context, uid)
        if row is None:
            await safe_edit(query, "❌ Usta topilmadi.", kb_back("list:0"))
            return

        chat_id = field(row, "chat_id", "telegram_id", "user_id")
        if not chat_id:
            await safe_edit(query, "❌ Bu ustada Telegram chat_id yo'q.", kb_back(f"usta:{uid}"))
            return

        context.user_data["await_message_to"] = {
            "chat_id": chat_id,
            "ism": field(row, "ism", default="usta"),
            "uid": uid,
        }
        await safe_edit(
            query,
            f"✍️ <b>{esc(field(row, 'ism'))}</b> ga yuboriladigan xabarni yozing.\n\n"
            "Bekor qilish uchun /admin bosing.",
            kb_back(f"usta:{uid}"),
        )
        return

    # ---------- Statistika ----------
    if data == "stats":
        try:
            stats = await sheets.stats()
            rows = await sheets.ustalar()
        except Exception as exc:  # noqa: BLE001
            await safe_edit(query, f"❌ Statistika olinmadi:\n<code>{esc(exc)}</code>", kb_back())
            return

        # Kategoriyalar kesimi
        by_cat: Dict[str, int] = {}
        for r in rows:
            key = field(r, "kategoriya", "kasb", default="boshqa").lower()
            by_cat[key] = by_cat.get(key, 0) + 1

        lines = [
            "📊 <b>Statistika</b>\n",
            f"👷 Ustalar: <b>{stats.get('ustalar', len(rows))}</b>",
            f"✅ Faol: <b>{stats.get('faol', '—')}</b>",
            f"📂 Yo'nalishlar: <b>{stats.get('kategoriyalar', len(by_cat))}</b>",
            f"⭐ Sharhlar: <b>{stats.get('sharhlar', '—')}</b>",
        ]
        if by_cat:
            lines.append("\n<b>Yo'nalishlar bo'yicha:</b>")
            for key, count in sorted(by_cat.items(), key=lambda kv: -kv[1])[:12]:
                lines.append(f"  • {esc(key)}: {count}")

        await safe_edit(query, "\n".join(lines), kb_back())
        return

    # ---------- So'nggi arizalar ----------
    if data == "recent":
        try:
            rows = await sheets.ustalar()
        except Exception as exc:  # noqa: BLE001
            await safe_edit(query, f"❌ Xato: <code>{esc(exc)}</code>", kb_back())
            return

        if not rows:
            await safe_edit(query, "📭 Arizalar yo'q.", kb_back())
            return

        # Oxirgi qatorlar = eng yangi arizalar
        latest = list(reversed(rows))[:8]
        lines = ["🆕 <b>So'nggi arizalar</b>\n"]
        for r in latest:
            lines.append(
                f"• <b>{esc(field(r, 'ism', default='Nomsiz'))}</b> — "
                f"{esc(field(r, 'kasb', 'kategoriya', default='—'))}"
                + (f"\n   📍 {esc(field(r, 'joylashuv'))}" if field(r, "joylashuv") else "")
                + (f"\n   🗓 {esc(field(r, 'sana')[:10])}" if field(r, "sana") else "")
            )

        await safe_edit(query, "\n".join(lines), kb_back())
        return


async def find_usta(context: ContextTypes.DEFAULT_TYPE, uid: str) -> Optional[Dict[str, Any]]:
    """Keshdan, bo'lmasa Sheets'dan ustani topadi."""
    rows: List[Dict[str, Any]] = context.bot_data.get("ustalar") or []
    if not rows:
        try:
            rows = await sheets.ustalar()
            context.bot_data["ustalar"] = rows
        except Exception as exc:  # noqa: BLE001
            logger.error("find_usta: %s", exc)
            return None

    for i, row in enumerate(rows):
        if usta_id(row, i) == str(uid):
            return row
    return None


# ============================================================
# 7. MATNLI XABARLAR
# ============================================================


async def on_message(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Admin ustaga yuborayotgan xabarni qayta uzatadi."""
    if update.message is None or update.effective_user is None:
        return
    if not is_admin(update.effective_user.id):
        return

    target = context.user_data.get("await_message_to")
    if not target:
        await update.message.reply_text(
            "Buyruqlar:\n/admin — admin panel\n/start — bosh menyu\n/id — Telegram ID"
        )
        return

    text = update.message.text or ""
    if not text.strip():
        await update.message.reply_text("Iltimos, matn yuboring.")
        return

    try:
        await context.bot.send_message(
            chat_id=int(target["chat_id"]),
            text=f"📩 <b>MasterHub admin</b>:\n\n{esc(text)}",
            parse_mode=ParseMode.HTML,
        )
        await update.message.reply_text(
            f"✅ Xabar <b>{esc(target['ism'])}</b> ga yuborildi.",
            reply_markup=kb_admin(),
            parse_mode=ParseMode.HTML,
        )
    except Exception as exc:  # noqa: BLE001
        await update.message.reply_text(f"❌ Yuborilmadi: {exc}")
    finally:
        context.user_data.pop("await_message_to", None)


# ============================================================
# 8. XATOLARNI USHLASH
# ============================================================


async def on_error(update: object, context: ContextTypes.DEFAULT_TYPE) -> None:
    logger.exception("Handler xatosi", exc_info=context.error)

    # Adminni ogohlantiramiz (lekin cheksiz halqaga tushmaslik uchun himoya bilan)
    if isinstance(update, Update) and update.effective_message:
        try:
            await update.effective_message.reply_text("⚠️ Kutilmagan xato yuz berdi. Qayta urinib ko'ring.")
        except Exception:  # noqa: BLE001
            pass


# ============================================================
# 9. ISHGA TUSHIRISH
# ============================================================


async def on_shutdown(app: Application) -> None:
    """Bot to'xtaganda aiohttp sessiyasini yopamiz."""
    await sheets.close()


def main() -> None:
    validate_config()

    app = (
        Application.builder()
        .token(BOT_TOKEN)
        .post_shutdown(on_shutdown)
        .build()
    )

    app.add_handler(CommandHandler("start", cmd_start))
    app.add_handler(CommandHandler("admin", cmd_admin))
    app.add_handler(CommandHandler("id", cmd_id))
    app.add_handler(CallbackQueryHandler(on_callback))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, on_message))
    app.add_error_handler(on_error)

    logger.info("🚀 MasterHub admin bot ishga tushdi")

    # drop_pending_updates: qayta deploydan keyin eski xabarlar oqib kelmasligi uchun
    app.run_polling(allowed_updates=Update.ALL_TYPES, drop_pending_updates=True)


if __name__ == "__main__":
    main()
