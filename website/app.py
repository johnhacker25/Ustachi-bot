# -*- coding: utf-8 -*-
"""AvtoRent — mashina ijaraga berish sayti (Flask + SQLite)."""
import json
import os
import random
import string
from datetime import date, timedelta
from functools import wraps

from dotenv import load_dotenv
from flask import (Flask, abort, flash, g, jsonify, redirect, render_template,
                   request, session, url_for)
from werkzeug.security import check_password_hash, generate_password_hash

import db as database
import pricing
from i18n import DEFAULT_LANG, LANGS, normalize_lang, translate

load_dotenv()

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

CAR_CLASSES = ("ekonom", "komfort", "biznes", "suv", "premium")
BODY_TYPES = ("sedan", "hatchback", "suv", "minivan")
TRANSMISSIONS = ("avtomat", "mexanika")
FUELS = ("benzin", "gaz", "dizel", "gibrid", "elektr")
DRIVES = ("fwd", "rwd", "awd")
FEATURE_KEYS = ("ac", "climate", "bluetooth", "camera", "parktronic", "cruise", "leather",
                "heated_seats", "carplay", "abs", "airbag", "usb", "sunroof", "isofix")
BOOKING_STATUSES = ("new", "confirmed", "active", "done", "cancelled")
COMPANY = {
    "phone": "+998 71 200-70-70",
    "phone_href": "+998712007070",
    "phone2": "+998 90 123-45-67",
    "phone2_href": "+998901234567",
    "email": "info@avtorent.uz",
    "telegram": "https://t.me/avtorent_uz",
    "instagram": "https://instagram.com/avtorent_uz",
}


def create_app():
    app = Flask(__name__, instance_relative_config=False)
    app.config.update(
        SECRET_KEY=os.getenv("SECRET_KEY", "dev-secret-change-me"),
        DATABASE=os.path.join(BASE_DIR, os.getenv("DATABASE", "instance/rental.db")),
        ADMIN_USERNAME=os.getenv("ADMIN_USERNAME", "admin"),
        ADMIN_PASSWORD_HASH=generate_password_hash(os.getenv("ADMIN_PASSWORD", "admin123")),
        SESSION_COOKIE_SAMESITE="Lax",
        JSON_AS_ASCII=False,
    )
    database.init_app(app)

    with app.app_context():
        database.init_db()

    register_jinja(app)
    register_routes(app)
    register_admin(app)
    register_errors(app)
    return app


# --------------------------------------------------------------- yordamchi

def fmt_money(value):
    """1250000 -> '1 250 000'"""
    try:
        value = int(value)
    except (TypeError, ValueError):
        return "0"
    return f"{value:,}".replace(",", " ")


def fmt_date(value):
    """'2026-08-25' -> '25.08.2026'"""
    if not value:
        return ""
    parts = str(value)[:10].split("-")
    if len(parts) != 3:
        return str(value)
    return f"{parts[2]}.{parts[1]}.{parts[0]}"


def booking_code():
    alphabet = string.ascii_uppercase + string.digits
    return "AR-" + "".join(random.choices(alphabet, k=6))


def unique_booking_code():
    for _ in range(20):
        code = booking_code()
        if database.get_booking_by_code(code) is None:
            return code
    return booking_code()


def register_jinja(app):
    @app.before_request
    def pick_language():
        lang = request.args.get("lang")
        if lang in LANGS:
            session["lang"] = lang
        g.lang = normalize_lang(session.get("lang", DEFAULT_LANG))

    @app.context_processor
    def inject_globals():
        def t(key):
            return translate(key, g.get("lang", DEFAULT_LANG))

        def switch_lang_url(lang):
            args = request.args.to_dict(flat=False)
            args["lang"] = lang
            params = dict(request.view_args or {})
            params.update(args)
            return url_for(request.endpoint or "index", **params)

        today = date.today()
        return {
            "t": t,
            "lang": g.get("lang", DEFAULT_LANG),
            "langs": LANGS,
            "switch_lang_url": switch_lang_url,
            "money": fmt_money,
            "fdate": fmt_date,
            "company": COMPANY,
            "extras_cfg": pricing.EXTRAS,
            "locations": pricing.LOCATIONS,
            "car_classes": CAR_CLASSES,
            "body_types": BODY_TYPES,
            "transmissions": TRANSMISSIONS,
            "fuels": FUELS,
            "feature_keys": FEATURE_KEYS,
            "today_str": today.isoformat(),
            "tomorrow_str": (today + timedelta(days=1)).isoformat(),
            "current_year": today.year,
            "discount_tiers": pricing.DISCOUNT_TIERS,
        }

    app.jinja_env.filters["money"] = fmt_money
    app.jinja_env.filters["fdate"] = fmt_date


# ---------------------------------------------------------------- sahifalar

def register_routes(app):

    @app.route("/")
    def index():
        cars = database.list_cars(sort="popular")[:6]
        return render_template("index.html", cars=cars)

    @app.route("/avtopark")
    def cars():
        args = request.args
        lo, hi = database.price_bounds()
        raw_max = args.get("price_max")
        try:
            price_max = int(raw_max) if raw_max else None
        except ValueError:
            price_max = None

        filters = {
            "q": args.get("q", "").strip(),
            "car_class": [v for v in args.getlist("car_class") if v in CAR_CLASSES],
            "transmission": [v for v in args.getlist("transmission") if v in TRANSMISSIONS],
            "fuel": [v for v in args.getlist("fuel") if v in FUELS],
            "body_type": [v for v in args.getlist("body_type") if v in BODY_TYPES],
            "seats": args.get("seats") if (args.get("seats") or "").isdigit() else None,
            "price_max": price_max,
        }
        sort = args.get("sort", "popular")
        found = database.list_cars(filters=filters, sort=sort)
        return render_template("cars.html", cars=found, filters=filters, sort=sort,
                               price_lo=lo, price_hi=hi,
                               price_max=price_max if price_max else hi,
                               start_date=args.get("start_date", ""),
                               end_date=args.get("end_date", ""),
                               pickup_location=args.get("pickup_location", ""))

    @app.route("/avtomobil/<slug>")
    def car_detail(slug):
        car = database.get_car_by_slug(slug)
        if car is None or not car["is_active"]:
            abort(404)
        return render_template("car_detail.html", car=car,
                               tiers=pricing.tier_prices(car),
                               busy=database.busy_ranges(car["id"]),
                               similar=database.similar_cars(car))

    @app.route("/band-qilish/<slug>", methods=["GET", "POST"])
    def booking(slug):
        car = database.get_car_by_slug(slug)
        if car is None or not car["is_active"]:
            abort(404)

        errors, form = {}, {}
        if request.method == "POST":
            errors, cleaned = pricing.validate_booking(car, request.form)

            if not errors and not database.is_car_available(
                    car["id"], cleaned["start"].isoformat(), cleaned["end"].isoformat()):
                errors["start_date"] = "not_available"

            if not errors:
                calc = pricing.quote(car, cleaned["start"], cleaned["end"], cleaned["extras"])
                code = unique_booking_code()
                database.create_booking({
                    "code": code,
                    "car_id": car["id"],
                    "first_name": cleaned["first_name"],
                    "last_name": cleaned["last_name"],
                    "phone": cleaned["phone"],
                    "email": cleaned["email"],
                    "license_number": cleaned["license_number"],
                    "birth_year": cleaned["birth_year"],
                    "pickup_location": cleaned["pickup_location"],
                    "return_location": cleaned["return_location"],
                    "start_date": cleaned["start"].isoformat(),
                    "end_date": cleaned["end"].isoformat(),
                    "pickup_time": cleaned["pickup_time"],
                    "return_time": cleaned["return_time"],
                    "days": calc["days"],
                    "extras": json.dumps(cleaned["extras"], ensure_ascii=False),
                    "base_price": calc["base"],
                    "extras_price": calc["extras"],
                    "discount": calc["discount"],
                    "total": calc["total"],
                    "deposit": calc["deposit"],
                    "comment": cleaned["comment"],
                    "status": "new",
                })
                return redirect(url_for("booking_success", code=code))

            form = request.form.to_dict(flat=True)
            form["extras"] = request.form.getlist("extras")
        else:
            form = {
                "start_date": request.args.get("start_date", ""),
                "end_date": request.args.get("end_date", ""),
                "pickup_location": request.args.get("pickup_location", "tashkent_office"),
                "return_location": request.args.get("return_location", "tashkent_office"),
                "pickup_time": "10:00",
                "return_time": "10:00",
                "extras": [],
            }

        return render_template("booking.html", car=car, errors=errors, form=form,
                               busy=database.busy_ranges(car["id"]))

    @app.route("/buyurtma/<code>")
    def booking_success(code):
        bk = database.get_booking_by_code(code)
        if bk is None:
            abort(404)
        return render_template("booking_success.html", bk=bk)

    @app.route("/tekshirish", methods=["GET", "POST"])
    def check_booking():
        bk, not_found = None, False
        code = (request.form.get("code") or request.args.get("code") or "").strip()
        if code:
            bk = database.get_booking_by_code(code)
            not_found = bk is None
        return render_template("check.html", bk=bk, not_found=not_found, code=code)

    @app.route("/narxlar")
    def pricing_page():
        return render_template("pricing.html", cars=database.list_cars(sort="price_asc"))

    @app.route("/biz-haqimizda")
    def about():
        return render_template("about.html")

    @app.route("/aloqa", methods=["GET", "POST"])
    def contact():
        sent, errors = False, {}
        if request.method == "POST":
            name = (request.form.get("name") or "").strip()
            phone = (request.form.get("phone") or "").strip()
            body = (request.form.get("body") or "").strip()
            if len(name) < 2:
                errors["name"] = "required"
            if len("".join(c for c in phone if c.isdigit())) < 9:
                errors["phone"] = "invalid_phone"
            if len(body) < 5:
                errors["body"] = "required"
            if not errors:
                database.create_message(name, phone,
                                        (request.form.get("email") or "").strip(),
                                        (request.form.get("subject") or "").strip(),
                                        body[:2000])
                sent = True
        return render_template("contact.html", sent=sent, errors=errors,
                               form=request.form if request.method == "POST" else {})

    @app.route("/savol-javob")
    def faq():
        return render_template("faq.html")

    @app.route("/shartlar")
    def terms():
        return render_template("terms.html")

    # ------------------------------------------------------------- API

    @app.route("/api/quote")
    def api_quote():
        car = database.get_car(request.args.get("car_id", type=int) or 0)
        if car is None:
            return jsonify({"error": "car_not_found"}), 404
        start = pricing.parse_date(request.args.get("start_date"))
        end = pricing.parse_date(request.args.get("end_date"))
        if not start or not end or pricing.rental_days(start, end) <= 0:
            return jsonify({"error": "invalid_dates"}), 400
        selected = [k for k in request.args.getlist("extras") if k in pricing.EXTRAS]
        calc = pricing.quote(car, start, end, selected)
        calc["available"] = database.is_car_available(car["id"], start.isoformat(),
                                                      end.isoformat())
        return jsonify(calc)

    @app.route("/api/availability")
    def api_availability():
        car_id = request.args.get("car_id", type=int) or 0
        start = pricing.parse_date(request.args.get("start_date"))
        end = pricing.parse_date(request.args.get("end_date"))
        if not start or not end:
            return jsonify({"error": "invalid_dates"}), 400
        return jsonify({"available": database.is_car_available(car_id, start.isoformat(),
                                                               end.isoformat())})


# ------------------------------------------------------------------ admin

def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not session.get("is_admin"):
            return redirect(url_for("admin_login", next=request.path))
        return view(*args, **kwargs)
    return wrapped


def register_admin(app):

    @app.route("/admin/login", methods=["GET", "POST"])
    def admin_login():
        error = None
        if request.method == "POST":
            username = (request.form.get("username") or "").strip()
            password = request.form.get("password") or ""
            if (username == app.config["ADMIN_USERNAME"]
                    and check_password_hash(app.config["ADMIN_PASSWORD_HASH"], password)):
                session["is_admin"] = True
                nxt = request.args.get("next") or url_for("admin_dashboard")
                return redirect(nxt if nxt.startswith("/admin") else url_for("admin_dashboard"))
            error = "admin_bad_creds"
        return render_template("admin/login.html", error=error)

    @app.route("/admin/logout")
    def admin_logout():
        session.pop("is_admin", None)
        return redirect(url_for("index"))

    @app.route("/admin")
    @login_required
    def admin_dashboard():
        return render_template("admin/dashboard.html",
                               stats=database.dashboard_stats(),
                               bookings=database.list_bookings(limit=8))

    @app.route("/admin/cars")
    @login_required
    def admin_cars():
        return render_template("admin/cars.html",
                               cars=database.list_cars(only_active=False))

    @app.route("/admin/cars/new", methods=["GET", "POST"])
    @app.route("/admin/cars/<int:car_id>/edit", methods=["GET", "POST"])
    @login_required
    def admin_car_form(car_id=None):
        car = database.get_car(car_id) if car_id else None
        if car_id and car is None:
            abort(404)
        errors = {}

        if request.method == "POST":
            f = request.form
            slug = (f.get("slug") or "").strip().lower().replace(" ", "-")
            data = {
                "slug": slug,
                "brand": (f.get("brand") or "").strip(),
                "model": (f.get("model") or "").strip(),
                "year": f.get("year", type=int) or 0,
                "car_class": f.get("car_class") if f.get("car_class") in CAR_CLASSES else "ekonom",
                "body_type": f.get("body_type") if f.get("body_type") in BODY_TYPES else "sedan",
                "transmission": f.get("transmission") if f.get("transmission") in TRANSMISSIONS else "avtomat",
                "fuel": f.get("fuel") if f.get("fuel") in FUELS else "benzin",
                "seats": f.get("seats", type=int) or 5,
                "luggage": f.get("luggage", type=int) or 2,
                "engine": (f.get("engine") or "").strip(),
                "drive": f.get("drive") if f.get("drive") in DRIVES else "fwd",
                "color_name": (f.get("color_name") or "oq").strip(),
                "color_hex": (f.get("color_hex") or "#d9dde3").strip(),
                "price_day": f.get("price_day", type=int) or 0,
                "deposit": f.get("deposit", type=int) or 0,
                "min_days": max(f.get("min_days", type=int) or 1, 1),
                "mileage_limit": f.get("mileage_limit", type=int) or 300,
                "features": json.dumps([k for k in f.getlist("features") if k in FEATURE_KEYS]),
                "desc_uz": (f.get("desc_uz") or "").strip(),
                "desc_ru": (f.get("desc_ru") or "").strip(),
                "desc_en": (f.get("desc_en") or "").strip(),
                "is_active": 1 if f.get("is_active") else 0,
                "popularity": f.get("popularity", type=int) or 0,
            }
            if not data["slug"]:
                errors["slug"] = "required"
            if not data["brand"]:
                errors["brand"] = "required"
            if not data["model"]:
                errors["model"] = "required"
            if data["price_day"] <= 0:
                errors["price_day"] = "required"
            if not (1980 <= data["year"] <= date.today().year + 1):
                errors["year"] = "required"

            existing = database.get_car_by_slug(data["slug"])
            if existing and existing["id"] != car_id:
                errors["slug"] = "duplicate"

            if not errors:
                database.save_car(data, car_id)
                flash("admin_saved", "success")
                return redirect(url_for("admin_cars"))
            car = {**(car or {}), **data, "id": car_id,
                   "features": json.loads(data["features"])}

        return render_template("admin/car_form.html", car=car, errors=errors)

    @app.route("/admin/cars/<int:car_id>/delete", methods=["POST"])
    @login_required
    def admin_car_delete(car_id):
        database.delete_car(car_id)
        flash("admin_deleted", "success")
        return redirect(url_for("admin_cars"))

    @app.route("/admin/cars/<int:car_id>/toggle", methods=["POST"])
    @login_required
    def admin_car_toggle(car_id):
        database.toggle_car(car_id)
        return redirect(url_for("admin_cars"))

    @app.route("/admin/bookings")
    @login_required
    def admin_bookings():
        status = request.args.get("status", "all")
        if status not in BOOKING_STATUSES + ("all",):
            status = "all"
        return render_template("admin/bookings.html",
                               bookings=database.list_bookings(status=status),
                               status=status, statuses=BOOKING_STATUSES)

    @app.route("/admin/bookings/<int:booking_id>/status", methods=["POST"])
    @login_required
    def admin_booking_status(booking_id):
        status = request.form.get("status")
        if status in BOOKING_STATUSES:
            database.set_booking_status(booking_id, status)
            flash("admin_status_changed", "success")
        return redirect(request.referrer or url_for("admin_bookings"))

    @app.route("/admin/bookings/<int:booking_id>/delete", methods=["POST"])
    @login_required
    def admin_booking_delete(booking_id):
        database.delete_booking(booking_id)
        flash("admin_deleted", "success")
        return redirect(url_for("admin_bookings"))

    @app.route("/admin/messages")
    @login_required
    def admin_messages():
        return render_template("admin/messages.html", messages=database.list_messages())

    @app.route("/admin/messages/<int:message_id>/read", methods=["POST"])
    @login_required
    def admin_message_read(message_id):
        database.mark_message_read(message_id)
        return redirect(url_for("admin_messages"))

    @app.route("/admin/messages/<int:message_id>/delete", methods=["POST"])
    @login_required
    def admin_message_delete(message_id):
        database.delete_message(message_id)
        return redirect(url_for("admin_messages"))


def register_errors(app):
    @app.errorhandler(404)
    def not_found(e):
        return render_template("error.html", code=404), 404

    @app.errorhandler(500)
    def server_error(e):
        return render_template("error.html", code=500), 500


app = create_app()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", 5000)), debug=True)
