"""Ijara narxini hisoblash: chegirmalar, qo'shimcha xizmatlar, depozit."""
from datetime import date, datetime

# Uzoq muddatli ijara chegirmalari: (minimal kun, foiz)
DISCOUNT_TIERS = (
    (30, 25),
    (15, 20),
    (8, 15),
    (4, 10),
)

# Qo'shimcha xizmatlar.
#   kind = "daily"  -> har kun uchun
#   kind = "once"   -> bir marta
EXTRAS = {
    "full_insurance": {"price": 60_000,  "kind": "daily", "icon": "🛡️"},
    "gps":            {"price": 20_000,  "kind": "daily", "icon": "🧭"},
    "child_seat":     {"price": 25_000,  "kind": "daily", "icon": "🧸"},
    "wifi":           {"price": 30_000,  "kind": "daily", "icon": "📶"},
    "driver":         {"price": 250_000, "kind": "daily", "icon": "🧑‍✈️"},
    "extra_driver":   {"price": 50_000,  "kind": "once",  "icon": "👥"},
    "delivery":       {"price": 100_000, "kind": "once",  "icon": "🚚"},
    "border":         {"price": 350_000, "kind": "once",  "icon": "🛂"},
}

LOCATIONS = (
    "tashkent_office",
    "tashkent_airport",
    "tashkent_railway",
    "samarkand",
    "bukhara",
    "custom_address",
)

MIN_AGE = 21
MAX_RENT_DAYS = 90


def parse_date(value):
    """'YYYY-MM-DD' -> date; noto'g'ri bo'lsa None."""
    if not value:
        return None
    try:
        return datetime.strptime(value.strip(), "%Y-%m-%d").date()
    except (ValueError, AttributeError):
        return None


def rental_days(start, end):
    """Ijara kunlari soni (kamida 1)."""
    if not start or not end:
        return 0
    return max((end - start).days, 0)


def discount_percent(days):
    for min_days, percent in DISCOUNT_TIERS:
        if days >= min_days:
            return percent
    return 0


def extras_total(selected, days):
    """Tanlangan xizmatlar summasi va tafsiloti."""
    lines = []
    total = 0
    for key in selected:
        cfg = EXTRAS.get(key)
        if not cfg:
            continue
        amount = cfg["price"] * days if cfg["kind"] == "daily" else cfg["price"]
        total += amount
        lines.append({"key": key, "amount": amount, "kind": cfg["kind"],
                      "unit": cfg["price"], "icon": cfg["icon"]})
    return total, lines


def quote(car, start, end, selected_extras=()):
    """To'liq narx hisobi. car — dict, start/end — date obyektlari."""
    days = rental_days(start, end)
    if days <= 0:
        days = 0
    base = car["price_day"] * days
    percent = discount_percent(days)
    discount = base * percent // 100
    extras_sum, extras_lines = extras_total(selected_extras, days)
    total = base - discount + extras_sum
    return {
        "days": days,
        "price_day": car["price_day"],
        "base": base,
        "discount_percent": percent,
        "discount": discount,
        "extras": extras_sum,
        "extras_lines": extras_lines,
        "total": total,
        "deposit": car["deposit"],
        "grand_total": total + car["deposit"],
    }


def tier_prices(car):
    """Mashina sahifasidagi tarif jadvali."""
    rows = []
    for label, days in (("1_3", 1), ("4_7", 4), ("8_14", 8), ("15_29", 15), ("30_plus", 30)):
        percent = discount_percent(days)
        rows.append({
            "label": label,
            "percent": percent,
            "price": car["price_day"] * (100 - percent) // 100,
        })
    return rows


def validate_booking(car, form):
    """Formani tekshiradi. (xatolar dict, tozalangan ma'lumot dict) qaytaradi."""
    errors = {}
    start = parse_date(form.get("start_date"))
    end = parse_date(form.get("end_date"))
    today = date.today()

    if not start:
        errors["start_date"] = "invalid_date"
    elif start < today:
        errors["start_date"] = "date_in_past"
    if not end:
        errors["end_date"] = "invalid_date"

    days = rental_days(start, end) if start and end else 0
    if start and end and days <= 0:
        errors["end_date"] = "end_before_start"
    elif days and days < car["min_days"]:
        errors["end_date"] = "below_min_days"
    elif days > MAX_RENT_DAYS:
        errors["end_date"] = "above_max_days"

    first_name = (form.get("first_name") or "").strip()
    last_name = (form.get("last_name") or "").strip()
    phone = (form.get("phone") or "").strip()
    email = (form.get("email") or "").strip()
    license_number = (form.get("license_number") or "").strip()

    if len(first_name) < 2:
        errors["first_name"] = "required"
    if len(last_name) < 2:
        errors["last_name"] = "required"

    digits = "".join(ch for ch in phone if ch.isdigit())
    if len(digits) < 9:
        errors["phone"] = "invalid_phone"
    if email and ("@" not in email or "." not in email.split("@")[-1]):
        errors["email"] = "invalid_email"
    if len(license_number) < 5:
        errors["license_number"] = "invalid_license"

    birth_year = form.get("birth_year")
    try:
        birth_year = int(birth_year)
    except (TypeError, ValueError):
        birth_year = None
    if birth_year is None or not (1930 <= birth_year <= today.year):
        errors["birth_year"] = "invalid_year"
    elif today.year - birth_year < MIN_AGE:
        errors["birth_year"] = "too_young"

    pickup = form.get("pickup_location")
    ret = form.get("return_location")
    if pickup not in LOCATIONS:
        errors["pickup_location"] = "required"
    if ret not in LOCATIONS:
        errors["return_location"] = "required"

    if not form.get("agree"):
        errors["agree"] = "must_agree"

    selected = [k for k in form.getlist("extras") if k in EXTRAS] if hasattr(form, "getlist") \
        else [k for k in form.get("extras", []) if k in EXTRAS]

    cleaned = {
        "start": start, "end": end, "days": days,
        "first_name": first_name, "last_name": last_name, "phone": phone,
        "email": email, "license_number": license_number, "birth_year": birth_year,
        "pickup_location": pickup, "return_location": ret,
        "pickup_time": (form.get("pickup_time") or "10:00").strip(),
        "return_time": (form.get("return_time") or "10:00").strip(),
        "comment": (form.get("comment") or "").strip()[:1000],
        "extras": selected,
    }
    return errors, cleaned
