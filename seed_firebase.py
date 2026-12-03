import os
from datetime import datetime, timedelta
import firebase_admin
from firebase_admin import credentials, firestore

cred_path = os.environ.get("FIREBASE_CREDENTIALS", "firebase-config.json")
cred = credentials.Certificate(cred_path)
firebase_admin.initialize_app(cred)
db = firestore.client()
AIRPORTS = [
    {"code": "OVB", "city": "Новосибирск"},
    {"code": "SVO", "city": "Москва"},
    {"code": "LED", "city": "Санкт-Петербург"},
    {"code": "IST", "city": "Стамбул"},
    {"code": "DXB", "city": "Дубай"}
]

ROUTES = [
    ("OVB", "SVO", 8, 245, 9800), ("SVO", "OVB", 14, 250, 9500), 
    ("SVO", "LED", 9, 90, 3200),  ("LED", "SVO", 19, 90, 3100), 
    ("SVO", "IST", 11, 195, 15400), ("IST", "SVO", 16, 200, 14900),
    ("SVO", "DXB", 7, 340, 24800), ("DXB", "SVO", 22, 335, 23900)
]

def seed():
    print("Проверяем и добавляем аэропорты...")
    for a in AIRPORTS:
        docs = db.collection("airports").where("code", "==", a["code"]).get()
        if not docs:
            db.collection("airports").add(a)
            print(f"Добавлен аэропорт: {a['city']} ({a['code']})")

    print("Начинаем добавление рейсов... (это займет около минуты)")
    today = datetime.now().replace(minute=0, second=0, microsecond=0)
    count = 0

    for day in range(30):
        for n, (a, b, hour, mins, price) in enumerate(ROUTES):
            dep = (today + timedelta(days=day)).replace(hour=hour)
            depart_at = dep.isoformat(timespec="minutes")
            
            db.collection("flights").add({
                "number": f"AV{100 + n}",
                "from_code": a,
                "to_code": b,
                "depart_at": depart_at,
                "price": price + (day % 5) * 300,
                "seats": 20
            })
            count += 1
            
    print(f"Успешно добавлено {count} рейсов!")

if __name__ == "__main__":
    seed()