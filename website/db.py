"""SQLite bilan ishlash: ulanish, sxema va asosiy so'rovlar."""
import json
import os
import sqlite3
from datetime import datetime

from flask import current_app, g

SCHEMA = """
CREATE TABLE IF NOT EXISTS cars (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    slug          TEXT UNIQUE NOT NULL,
    brand         TEXT NOT NULL,
    model         TEXT NOT NULL,
    year          INTEGER NOT NULL,
    car_class     TEXT NOT NULL,          -- ekonom | komfort | biznes | suv | premium
    body_type     TEXT NOT NULL,          -- sedan | hatchback | suv | minivan
    transmission  TEXT NOT NULL,          -- avtomat | mexanika
    fuel          TEXT NOT NULL,          -- benzin | gaz | gibrid | elektr | dizel
    seats         INTEGER NOT NULL,
    luggage       INTEGER NOT NULL DEFAULT 2,
    engine        TEXT NOT NULL DEFAULT '',
    drive         TEXT NOT NULL DEFAULT 'fwd',
    color_name    TEXT NOT NULL DEFAULT 'oq',
    color_hex     TEXT NOT NULL DEFAULT '#d9dde3',
    price_day     INTEGER NOT NULL,
    deposit       INTEGER NOT NULL DEFAULT 0,
    min_days      INTEGER NOT NULL DEFAULT 1,
    mileage_limit INTEGER NOT NULL DEFAULT 300,
    features      TEXT NOT NULL DEFAULT '[]',
    desc_uz       TEXT NOT NULL DEFAULT '',
    desc_ru       TEXT NOT NULL DEFAULT '',
    desc_en       TEXT NOT NULL DEFAULT '',
    is_active     INTEGER NOT NULL DEFAULT 1,
    popularity    INTEGER NOT NULL DEFAULT 0,
    created_at    TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS bookings (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    code             TEXT UNIQUE NOT NULL,
    car_id           INTEGER NOT NULL REFERENCES cars(id) ON DELETE CASCADE,
    first_name       TEXT NOT NULL,
    last_name        TEXT NOT NULL,
    phone            TEXT NOT NULL,
    email            TEXT NOT NULL DEFAULT '',
    license_number   TEXT NOT NULL DEFAULT '',
    birth_year       INTEGER,
    pickup_location  TEXT NOT NULL,
    return_location  TEXT NOT NULL,
    start_date       TEXT NOT NULL,
    end_date         TEXT NOT NULL,
    pickup_time      TEXT NOT NULL DEFAULT '10:00',
    return_time      TEXT NOT NULL DEFAULT '10:00',
    days             INTEGER NOT NULL,
    extras           TEXT NOT NULL DEFAULT '[]',
    base_price       INTEGER NOT NULL,
    extras_price     INTEGER NOT NULL DEFAULT 0,
    discount         INTEGER NOT NULL DEFAULT 0,
    total            INTEGER NOT NULL,
    deposit          INTEGER NOT NULL DEFAULT 0,
    comment          TEXT NOT NULL DEFAULT '',
    status           TEXT NOT NULL DEFAULT 'new',  -- new|confirmed|active|done|cancelled
    created_at       TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS messages (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    name       TEXT NOT NULL,
    phone      TEXT NOT NULL,
    email      TEXT NOT NULL DEFAULT '',
    subject    TEXT NOT NULL DEFAULT '',
    body       TEXT NOT NULL,
    is_read    INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_bookings_car  ON bookings(car_id);
CREATE INDEX IF NOT EXISTS idx_bookings_dates ON bookings(start_date, end_date);
CREATE INDEX IF NOT EXISTS idx_cars_active   ON cars(is_active);
"""

ACTIVE_STATUSES = ("new", "confirmed", "active")


def get_db():
    if "db" not in g:
        path = current_app.config["DATABASE"]
        os.makedirs(os.path.dirname(path), exist_ok=True)
        g.db = sqlite3.connect(path, detect_types=sqlite3.PARSE_DECLTYPES)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


def close_db(exc=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    db = get_db()
    db.executescript(SCHEMA)
    db.commit()


def init_app(app):
    app.teardown_appcontext(close_db)


# ---------------------------------------------------------------- cars

def car_to_dict(row):
    if row is None:
        return None
    car = dict(row)
    try:
        car["features"] = json.loads(car.get("features") or "[]")
    except (TypeError, ValueError):
        car["features"] = []
    car["name"] = f"{car['brand']} {car['model']}"
    return car


def list_cars(only_active=True, filters=None, sort=None):
    """Filtrlangan mashinalar ro'yxati."""
    filters = filters or {}
    sql = "SELECT * FROM cars WHERE 1=1"
    args = []

    if only_active:
        sql += " AND is_active = 1"

    if filters.get("q"):
        sql += " AND (LOWER(brand) LIKE ? OR LOWER(model) LIKE ?)"
        needle = f"%{filters['q'].lower()}%"
        args += [needle, needle]

    for field, column in (("car_class", "car_class"), ("transmission", "transmission"),
                          ("fuel", "fuel"), ("body_type", "body_type")):
        values = filters.get(field)
        if values:
            sql += f" AND {column} IN ({','.join('?' * len(values))})"
            args += list(values)

    if filters.get("seats"):
        sql += " AND seats >= ?"
        args.append(int(filters["seats"]))
    if filters.get("price_min") is not None:
        sql += " AND price_day >= ?"
        args.append(int(filters["price_min"]))
    if filters.get("price_max") is not None:
        sql += " AND price_day <= ?"
        args.append(int(filters["price_max"]))

    order = {
        "price_asc": " ORDER BY price_day ASC",
        "price_desc": " ORDER BY price_day DESC",
        "year_desc": " ORDER BY year DESC, price_day ASC",
        "popular": " ORDER BY popularity DESC, price_day ASC",
    }.get(sort, " ORDER BY popularity DESC, price_day ASC")
    sql += order

    rows = get_db().execute(sql, args).fetchall()
    return [car_to_dict(r) for r in rows]


def get_car(car_id):
    row = get_db().execute("SELECT * FROM cars WHERE id = ?", (car_id,)).fetchone()
    return car_to_dict(row)


def get_car_by_slug(slug):
    row = get_db().execute("SELECT * FROM cars WHERE slug = ?", (slug,)).fetchone()
    return car_to_dict(row)


def similar_cars(car, limit=3):
    rows = get_db().execute(
        "SELECT * FROM cars WHERE is_active = 1 AND id != ? "
        "ORDER BY (car_class = ?) DESC, ABS(price_day - ?) ASC LIMIT ?",
        (car["id"], car["car_class"], car["price_day"], limit),
    ).fetchall()
    return [car_to_dict(r) for r in rows]


def price_bounds():
    row = get_db().execute(
        "SELECT MIN(price_day) AS lo, MAX(price_day) AS hi FROM cars WHERE is_active = 1"
    ).fetchone()
    lo = row["lo"] or 0
    hi = row["hi"] or 3_000_000
    return int(lo), int(hi)


def save_car(data, car_id=None):
    db = get_db()
    fields = ("slug", "brand", "model", "year", "car_class", "body_type", "transmission",
              "fuel", "seats", "luggage", "engine", "drive", "color_name", "color_hex",
              "price_day", "deposit", "min_days", "mileage_limit", "features",
              "desc_uz", "desc_ru", "desc_en", "is_active", "popularity")
    values = [data.get(f) for f in fields]
    if car_id:
        assignments = ", ".join(f"{f} = ?" for f in fields)
        db.execute(f"UPDATE cars SET {assignments} WHERE id = ?", values + [car_id])
        db.commit()
        return car_id
    cols = ", ".join(fields) + ", created_at"
    marks = ", ".join("?" * (len(fields) + 1))
    cur = db.execute(f"INSERT INTO cars ({cols}) VALUES ({marks})",
                     values + [datetime.utcnow().isoformat(timespec="seconds")])
    db.commit()
    return cur.lastrowid


def delete_car(car_id):
    db = get_db()
    db.execute("DELETE FROM cars WHERE id = ?", (car_id,))
    db.commit()


def toggle_car(car_id):
    db = get_db()
    db.execute("UPDATE cars SET is_active = 1 - is_active WHERE id = ?", (car_id,))
    db.commit()


# ------------------------------------------------------------ bookings

def is_car_available(car_id, start_date, end_date, exclude_booking=None):
    """Sana oralig'i kesishmasa True qaytaradi."""
    sql = (
        "SELECT COUNT(*) AS n FROM bookings "
        f"WHERE car_id = ? AND status IN ({','.join('?' * len(ACTIVE_STATUSES))}) "
        "AND NOT (end_date <= ? OR start_date >= ?)"
    )
    args = [car_id, *ACTIVE_STATUSES, start_date, end_date]
    if exclude_booking:
        sql += " AND id != ?"
        args.append(exclude_booking)
    return get_db().execute(sql, args).fetchone()["n"] == 0


def busy_ranges(car_id):
    rows = get_db().execute(
        "SELECT start_date, end_date FROM bookings "
        f"WHERE car_id = ? AND status IN ({','.join('?' * len(ACTIVE_STATUSES))}) "
        "ORDER BY start_date",
        (car_id, *ACTIVE_STATUSES),
    ).fetchall()
    return [{"start": r["start_date"], "end": r["end_date"]} for r in rows]


def create_booking(data):
    db = get_db()
    fields = ("code", "car_id", "first_name", "last_name", "phone", "email",
              "license_number", "birth_year", "pickup_location", "return_location",
              "start_date", "end_date", "pickup_time", "return_time", "days", "extras",
              "base_price", "extras_price", "discount", "total", "deposit", "comment",
              "status")
    cols = ", ".join(fields) + ", created_at"
    marks = ", ".join("?" * (len(fields) + 1))
    values = [data.get(f) for f in fields] + [datetime.utcnow().isoformat(timespec="seconds")]
    cur = db.execute(f"INSERT INTO bookings ({cols}) VALUES ({marks})", values)
    db.execute("UPDATE cars SET popularity = popularity + 1 WHERE id = ?", (data["car_id"],))
    db.commit()
    return cur.lastrowid


def booking_to_dict(row):
    if row is None:
        return None
    b = dict(row)
    try:
        b["extras"] = json.loads(b.get("extras") or "[]")
    except (TypeError, ValueError):
        b["extras"] = []
    return b


def get_booking_by_code(code):
    row = get_db().execute(
        "SELECT b.*, c.brand, c.model, c.year, c.slug, c.color_hex, c.body_type "
        "FROM bookings b JOIN cars c ON c.id = b.car_id WHERE b.code = ?",
        (code.strip().upper(),),
    ).fetchone()
    return booking_to_dict(row)


def list_bookings(status=None, limit=None):
    sql = ("SELECT b.*, c.brand, c.model, c.year, c.slug, c.color_hex, c.body_type "
           "FROM bookings b JOIN cars c ON c.id = b.car_id")
    args = []
    if status and status != "all":
        sql += " WHERE b.status = ?"
        args.append(status)
    sql += " ORDER BY b.created_at DESC"
    if limit:
        sql += " LIMIT ?"
        args.append(limit)
    return [booking_to_dict(r) for r in get_db().execute(sql, args).fetchall()]


def set_booking_status(booking_id, status):
    db = get_db()
    db.execute("UPDATE bookings SET status = ? WHERE id = ?", (status, booking_id))
    db.commit()


def delete_booking(booking_id):
    db = get_db()
    db.execute("DELETE FROM bookings WHERE id = ?", (booking_id,))
    db.commit()


# ------------------------------------------------------------ messages

def create_message(name, phone, email, subject, body):
    db = get_db()
    db.execute(
        "INSERT INTO messages (name, phone, email, subject, body, created_at) "
        "VALUES (?, ?, ?, ?, ?, ?)",
        (name, phone, email, subject, body, datetime.utcnow().isoformat(timespec="seconds")),
    )
    db.commit()


def list_messages():
    return [dict(r) for r in get_db().execute(
        "SELECT * FROM messages ORDER BY created_at DESC").fetchall()]


def mark_message_read(message_id):
    db = get_db()
    db.execute("UPDATE messages SET is_read = 1 WHERE id = ?", (message_id,))
    db.commit()


def delete_message(message_id):
    db = get_db()
    db.execute("DELETE FROM messages WHERE id = ?", (message_id,))
    db.commit()


# ----------------------------------------------------------- statistics

def dashboard_stats():
    db = get_db()
    row = db.execute(
        "SELECT "
        " (SELECT COUNT(*) FROM cars) AS cars_total,"
        " (SELECT COUNT(*) FROM cars WHERE is_active = 1) AS cars_active,"
        " (SELECT COUNT(*) FROM bookings) AS bookings_total,"
        " (SELECT COUNT(*) FROM bookings WHERE status = 'new') AS bookings_new,"
        " (SELECT COUNT(*) FROM bookings WHERE status IN ('confirmed','active')) AS bookings_open,"
        " (SELECT COALESCE(SUM(total), 0) FROM bookings WHERE status IN ('confirmed','active','done')) AS revenue,"
        " (SELECT COUNT(*) FROM messages WHERE is_read = 0) AS messages_new"
    ).fetchone()
    return dict(row)
