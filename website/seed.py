# -*- coding: utf-8 -*-
"""Demo avtoparkni bazaga yuklaydi:  python seed.py  [--force]"""
import json
import sys
from datetime import datetime

from app import app
import db as database

CARS = [
    dict(slug="chevrolet-nexia-3", brand="Chevrolet", model="Nexia 3", year=2022,
         car_class="ekonom", body_type="sedan", transmission="mexanika", fuel="gaz",
         seats=5, luggage=2, engine="1.5 L, 105 o.k.", drive="fwd",
         color_name="oq", color_hex="#e8ebef", price_day=200_000, deposit=1_000_000,
         min_days=1, mileage_limit=300, popularity=52,
         features=["ac", "bluetooth", "usb", "abs", "airbag"],
         desc_uz="Shahar sharoiti uchun eng tejamkor variant. Gaz balloni bilan yoqilg'i xarajati "
                 "sezilarli darajada kam.",
         desc_ru="Самый экономичный вариант для города. С газовым оборудованием расходы на "
                 "топливо заметно ниже.",
         desc_en="The most economical option for the city. With an LPG system fuel costs are "
                 "noticeably lower."),
    dict(slug="chevrolet-cobalt", brand="Chevrolet", model="Cobalt", year=2023,
         car_class="ekonom", body_type="sedan", transmission="avtomat", fuel="benzin",
         seats=5, luggage=3, engine="1.5 L, 106 o.k.", drive="fwd",
         color_name="kumush", color_hex="#c7ccd3", price_day=260_000, deposit=1_200_000,
         min_days=1, mileage_limit=300, popularity=88,
         features=["ac", "bluetooth", "usb", "camera", "abs", "airbag", "isofix"],
         desc_uz="O'zbekistonda eng ko'p ijaraga olinadigan mashina: keng bagaj, avtomat quti "
                 "va past yoqilg'i sarfi.",
         desc_ru="Самый арендуемый автомобиль в Узбекистане: вместительный багажник, автомат "
                 "и низкий расход.",
         desc_en="The most rented car in Uzbekistan: a roomy trunk, automatic gearbox and low "
                 "fuel consumption."),
    dict(slug="chevrolet-onix", brand="Chevrolet", model="Onix", year=2024,
         car_class="ekonom", body_type="sedan", transmission="avtomat", fuel="benzin",
         seats=5, luggage=3, engine="1.2 L Turbo, 126 o.k.", drive="fwd",
         color_name="qizil", color_hex="#c0392b", price_day=300_000, deposit=1_500_000,
         min_days=1, mileage_limit=300, popularity=71,
         features=["climate", "bluetooth", "usb", "camera", "parktronic", "carplay", "abs",
                   "airbag", "isofix"],
         desc_uz="Yangi avlod turbo dvigateli, katta ekran va zamonaviy jihozlar bilan.",
         desc_ru="Новое поколение с турбомотором, большим экраном и современным оснащением.",
         desc_en="A new generation with a turbo engine, large screen and modern equipment."),
    dict(slug="chevrolet-spark", brand="Chevrolet", model="Spark", year=2022,
         car_class="ekonom", body_type="hatchback", transmission="avtomat", fuel="benzin",
         seats=4, luggage=1, engine="1.0 L, 68 o.k.", drive="fwd",
         color_name="kok", color_hex="#3a6ea5", price_day=180_000, deposit=800_000,
         min_days=1, mileage_limit=250, popularity=44,
         features=["ac", "bluetooth", "usb", "abs", "airbag"],
         desc_uz="Tor ko'chalar va tig'iz parkovka uchun ideal — shahar ichida eng qulay tanlov.",
         desc_ru="Идеален для узких улиц и тесной парковки — лучший выбор для города.",
         desc_en="Ideal for narrow streets and tight parking — the best choice for city driving."),
    dict(slug="chevrolet-lacetti", brand="Chevrolet", model="Lacetti", year=2021,
         car_class="komfort", body_type="sedan", transmission="mexanika", fuel="gaz",
         seats=5, luggage=3, engine="1.5 L, 109 o.k.", drive="fwd",
         color_name="kulrang", color_hex="#8b9199", price_day=230_000, deposit=1_000_000,
         min_days=1, mileage_limit=300, popularity=38,
         features=["ac", "bluetooth", "usb", "abs", "airbag"],
         desc_uz="Ishonchli va sodda mashina, uzoq yo'l uchun ham qulay.",
         desc_ru="Надёжный и простой автомобиль, удобный и для дальних поездок.",
         desc_en="A reliable, simple car that is comfortable on long trips too."),
    dict(slug="hyundai-sonata", brand="Hyundai", model="Sonata", year=2022,
         car_class="komfort", body_type="sedan", transmission="avtomat", fuel="benzin",
         seats=5, luggage=3, engine="2.0 L, 150 o.k.", drive="fwd",
         color_name="qora", color_hex="#23262b", price_day=620_000, deposit=3_000_000,
         min_days=1, mileage_limit=300, popularity=64,
         features=["climate", "bluetooth", "usb", "camera", "parktronic", "cruise",
                   "heated_seats", "carplay", "abs", "airbag"],
         desc_uz="Keng salon va yumshoq yurish — biznes uchrashuvlari va uzoq safarlarga mos.",
         desc_ru="Просторный салон и мягкий ход — для деловых встреч и дальних поездок.",
         desc_en="A spacious cabin and smooth ride — suited to business meetings and long trips."),
    dict(slug="byd-chazor", brand="BYD", model="Chazor DM-i", year=2024,
         car_class="komfort", body_type="sedan", transmission="avtomat", fuel="gibrid",
         seats=5, luggage=3, engine="1.5 L gibrid, 197 o.k.", drive="fwd",
         color_name="oq", color_hex="#f1f3f6", price_day=520_000, deposit=3_000_000,
         min_days=2, mileage_limit=350, popularity=59,
         features=["climate", "bluetooth", "usb", "camera", "parktronic", "cruise", "carplay",
                   "abs", "airbag", "isofix"],
         desc_uz="Gibrid dvigatel yoqilg'ini 2 barobar tejaydi — uzoq yo'l uchun eng arzon variant.",
         desc_ru="Гибрид экономит топливо вдвое — самый дешёвый вариант для дальних поездок.",
         desc_en="The hybrid drivetrain halves fuel use — the cheapest option for long journeys."),
    dict(slug="chevrolet-malibu-2", brand="Chevrolet", model="Malibu 2", year=2023,
         car_class="biznes", body_type="sedan", transmission="avtomat", fuel="benzin",
         seats=5, luggage=3, engine="2.0 L Turbo, 253 o.k.", drive="fwd",
         color_name="qora", color_hex="#1f2226", price_day=700_000, deposit=4_000_000,
         min_days=1, mileage_limit=300, popularity=76,
         features=["climate", "leather", "bluetooth", "usb", "camera", "parktronic", "cruise",
                   "heated_seats", "carplay", "abs", "airbag", "sunroof"],
         desc_uz="Biznes klass: charm salon, kuchli turbo dvigatel va past shovqin darajasi.",
         desc_ru="Бизнес-класс: кожаный салон, мощный турбомотор и низкий уровень шума.",
         desc_en="Business class: leather interior, a powerful turbo engine and a quiet cabin."),
    dict(slug="kia-k5", brand="Kia", model="K5", year=2023,
         car_class="biznes", body_type="sedan", transmission="avtomat", fuel="benzin",
         seats=5, luggage=3, engine="2.0 L, 152 o.k.", drive="fwd",
         color_name="kumush", color_hex="#b9bfc7", price_day=750_000, deposit=4_000_000,
         min_days=1, mileage_limit=300, popularity=61,
         features=["climate", "leather", "bluetooth", "usb", "camera", "parktronic", "cruise",
                   "heated_seats", "carplay", "abs", "airbag"],
         desc_uz="Zamonaviy dizayn va boy jihoz — to'y va tadbirlar uchun ham tez-tez tanlanadi.",
         desc_ru="Современный дизайн и богатое оснащение — часто берут на свадьбы и мероприятия.",
         desc_en="Modern design and rich equipment — often chosen for weddings and events."),
    dict(slug="toyota-camry-70", brand="Toyota", model="Camry 70", year=2021,
         car_class="biznes", body_type="sedan", transmission="avtomat", fuel="benzin",
         seats=5, luggage=3, engine="2.5 L, 181 o.k.", drive="fwd",
         color_name="qora", color_hex="#15181c", price_day=850_000, deposit=5_000_000,
         min_days=1, mileage_limit=300, popularity=93,
         features=["climate", "leather", "bluetooth", "usb", "camera", "parktronic", "cruise",
                   "heated_seats", "carplay", "abs", "airbag"],
         desc_uz="Ishonchlilikning ramzi. Rasmiy tadbirlar va uzoq safarlar uchun eng ko'p "
                 "so'raladigan avtomobil.",
         desc_ru="Символ надёжности. Самый востребованный автомобиль для официальных мероприятий "
                 "и дальних поездок.",
         desc_en="A byword for reliability. The most requested car for formal events and long trips."),
    dict(slug="chevrolet-tracker-2", brand="Chevrolet", model="Tracker 2", year=2023,
         car_class="suv", body_type="suv", transmission="avtomat", fuel="benzin",
         seats=5, luggage=3, engine="1.2 L Turbo, 126 o.k.", drive="fwd",
         color_name="kok", color_hex="#2f4d6e", price_day=470_000, deposit=2_500_000,
         min_days=1, mileage_limit=300, popularity=80,
         features=["climate", "bluetooth", "usb", "camera", "parktronic", "cruise", "carplay",
                   "abs", "airbag", "isofix"],
         desc_uz="Yuqori klirens va krossover qulayligi — viloyat yo'llari uchun mos.",
         desc_ru="Высокий клиренс и удобство кроссовера — подходит для областных дорог.",
         desc_en="High ground clearance with crossover comfort — good for regional roads."),
    dict(slug="chevrolet-captiva-5", brand="Chevrolet", model="Captiva 5", year=2024,
         car_class="suv", body_type="suv", transmission="avtomat", fuel="benzin",
         seats=7, luggage=4, engine="1.5 L Turbo, 147 o.k.", drive="fwd",
         color_name="oq", color_hex="#eceff3", price_day=560_000, deposit=3_000_000,
         min_days=1, mileage_limit=350, popularity=85,
         features=["climate", "bluetooth", "usb", "camera", "parktronic", "cruise", "carplay",
                   "abs", "airbag", "isofix"],
         desc_uz="7 o'rindiq va katta bagaj — oilaviy sayohatlar uchun eng ommabop tanlov.",
         desc_ru="7 мест и большой багажник — самый популярный выбор для семейных поездок.",
         desc_en="Seven seats and a big trunk — the most popular choice for family trips."),
    dict(slug="toyota-prado-150", brand="Toyota", model="Land Cruiser Prado", year=2022,
         car_class="premium", body_type="suv", transmission="avtomat", fuel="dizel",
         seats=7, luggage=4, engine="2.8 L Diesel, 177 o.k.", drive="awd",
         color_name="qora", color_hex="#1b1e22", price_day=1_800_000, deposit=10_000_000,
         min_days=2, mileage_limit=400, popularity=57,
         features=["climate", "leather", "bluetooth", "usb", "camera", "parktronic", "cruise",
                   "heated_seats", "carplay", "abs", "airbag", "sunroof", "isofix"],
         desc_uz="Tog' yo'llari va uzoq ekspeditsiyalar uchun: to'liq uzatma, dizel dvigatel.",
         desc_ru="Для горных дорог и длительных экспедиций: полный привод, дизельный мотор.",
         desc_en="For mountain roads and long expeditions: all-wheel drive and a diesel engine."),
    dict(slug="mercedes-benz-e200", brand="Mercedes-Benz", model="E 200", year=2021,
         car_class="premium", body_type="sedan", transmission="avtomat", fuel="benzin",
         seats=5, luggage=3, engine="2.0 L Turbo, 197 o.k.", drive="rwd",
         color_name="qora", color_hex="#111316", price_day=2_100_000, deposit=12_000_000,
         min_days=2, mileage_limit=300, popularity=48,
         features=["climate", "leather", "bluetooth", "usb", "camera", "parktronic", "cruise",
                   "heated_seats", "carplay", "abs", "airbag", "sunroof"],
         desc_uz="VIP darajadagi qulaylik: to'y kortejlari va yuqori darajadagi mehmonlar uchun.",
         desc_ru="Комфорт VIP-уровня: для свадебных кортежей и приёма высоких гостей.",
         desc_en="VIP-level comfort: for wedding motorcades and hosting high-profile guests."),
    dict(slug="kia-carnival", brand="Kia", model="Carnival", year=2023,
         car_class="premium", body_type="minivan", transmission="avtomat", fuel="dizel",
         seats=8, luggage=5, engine="2.2 L Diesel, 202 o.k.", drive="fwd",
         color_name="kumush", color_hex="#aeb4bc", price_day=1_300_000, deposit=7_000_000,
         min_days=2, mileage_limit=400, popularity=42,
         features=["climate", "leather", "bluetooth", "usb", "camera", "parktronic", "cruise",
                   "heated_seats", "carplay", "abs", "airbag", "isofix"],
         desc_uz="Katta guruhlar va delegatsiyalar uchun: 8 o'rindiq, alohida iqlim zonalari.",
         desc_ru="Для больших групп и делегаций: 8 мест, раздельные климатические зоны.",
         desc_en="For large groups and delegations: eight seats and separate climate zones."),
    dict(slug="chevrolet-damas", brand="Chevrolet", model="Damas", year=2023,
         car_class="ekonom", body_type="minivan", transmission="mexanika", fuel="gaz",
         seats=7, luggage=3, engine="0.8 L, 38 o.k.", drive="rwd",
         color_name="oq", color_hex="#f4f6f8", price_day=220_000, deposit=900_000,
         min_days=1, mileage_limit=250, popularity=35,
         features=["ac", "usb", "airbag"],
         desc_uz="Yuk tashish va ko'p yo'lovchi uchun eng arzon yechim.",
         desc_ru="Самое дешёвое решение для перевозки груза и пассажиров.",
         desc_en="The cheapest solution for carrying cargo and passengers."),
]


def seed(force=False):
    with app.app_context():
        database.init_db()
        conn = database.get_db()
        existing = conn.execute("SELECT COUNT(*) AS n FROM cars").fetchone()["n"]
        if existing and not force:
            print(f"Bazada allaqachon {existing} ta mashina bor. "
                  f"Qayta yuklash uchun: python seed.py --force")
            return
        if force:
            conn.execute("DELETE FROM cars")
            conn.commit()
            print("Eski mashinalar o'chirildi.")

        now = datetime.utcnow().isoformat(timespec="seconds")
        for car in CARS:
            payload = dict(car)
            payload["features"] = json.dumps(car["features"])
            payload["is_active"] = 1
            fields = list(payload.keys()) + ["created_at"]
            marks = ", ".join("?" * len(fields))
            conn.execute(
                f"INSERT INTO cars ({', '.join(fields)}) VALUES ({marks})",
                list(payload.values()) + [now],
            )
        conn.commit()
        print(f"{len(CARS)} ta demo avtomobil yuklandi.")


if __name__ == "__main__":
    seed(force="--force" in sys.argv)
