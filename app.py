import os
from datetime import datetime, timedelta
from flask import Flask, jsonify, request
import firebase_admin
from firebase_admin import credentials, firestore

app = Flask(__name__, static_folder="static", static_url_path="")

cred_path = os.environ.get("FIREBASE_CREDENTIALS", "firebase-config.json")
cred = credentials.Certificate(cred_path)
firebase_admin.initialize_app(cred)
db = firestore.client()

@app.after_request
def add_x_robots_tag(response):
    if request.path.startswith("/api/"):
        response.headers["X-Robots-Tag"] = "noindex, nofollow"
    return response

@app.get("/api/airports")
def airports():
    docs = db.collection("airports").stream()
    airports_list = [doc.to_dict() for doc in docs]
    airports_list.sort(key=lambda x: x.get('city', ''))
    return jsonify(airports_list)

@app.get("/api/flights")
def flights():
    src = request.args.get("from")
    dst = request.args.get("to")
    day = request.args.get("date")

    airports_docs = db.collection("airports").stream()
    airports_dict = {doc.to_dict().get('code'): doc.to_dict().get('city') for doc in airports_docs}

    flights_ref = db.collection("flights")
    docs = flights_ref.stream()
    
    result = []
    for doc in docs:
        f = doc.to_dict()
        f['id'] = doc.id
        f['from_city'] = airports_dict.get(f.get('from_code'), 'Неизвестно')
        f['to_city'] = airports_dict.get(f.get('to_code'), 'Неизвестно')
        
        if 'depart_at' in f:
            try:
                dt = datetime.fromisoformat(f['depart_at'])
                f['arrive_at'] = (dt + timedelta(hours=2)).isoformat(timespec='minutes')
            except Exception:
                f['arrive_at'] = f['depart_at']

        if f.get('seats', 0) <= 0:
            continue
        if src and f.get('from_code') != src:
            continue
        if dst and f.get('to_code') != dst:
            continue
        if day and not f.get('depart_at', '').startswith(day):
            continue
            
        result.append(f)
    
    result.sort(key=lambda x: x.get('depart_at', ''))
    return jsonify(result[:50])

@app.post("/api/tickets")
def buy():
    d = request.get_json(silent=True) or {}
    name = (d.get("passenger") or "").strip()
    email = (d.get("email") or "").strip()
    fid = d.get("flight_id")

    if not name or "@" not in email or not fid:
        return jsonify(error="Укажите рейс, ФИО и корректный email"), 400

    flight_ref = db.collection("flights").document(str(fid))
    flight_doc = flight_ref.get()
    
    if not flight_doc.exists:
        return jsonify(error="Рейс не найден"), 404
        
    flight_data = flight_doc.to_dict()
    if flight_data.get('seats', 0) <= 0:
        return jsonify(error="Мест нет"), 409

    @firestore.transactional
    def update_in_transaction(transaction, flight_ref, name, email):
        snapshot = flight_ref.get(transaction=transaction)
        if snapshot.get('seats') <= 0:
            raise Exception("No seats")
        
        new_seats = snapshot.get('seats') - 1
        transaction.update(flight_ref, {'seats': new_seats})
        
        ticket_ref = db.collection("tickets").document()
        ticket_data = {
            "flight_id": fid,
            "passenger": name,
            "email": email,
            "created_at": datetime.now().isoformat()
        }
        transaction.set(ticket_ref, ticket_data)
        return ticket_ref.id

    try:
        tid = update_in_transaction(db.transaction(), flight_ref, name, email)
        return jsonify(id=tid, passenger=name, flight_id=fid), 201
    except Exception:
        return jsonify(error="Рейс не найден или мест нет"), 409

@app.get("/api/tickets/<tid>")
def ticket(tid):
    doc = db.collection("tickets").document(tid).get()
    if not doc.exists:
        return jsonify(error="Билет не найден"), 404
    
    data = doc.to_dict()
    flight_doc = db.collection("flights").document(str(data['flight_id'])).get()
    flight_number = flight_doc.to_dict().get('number') if flight_doc.exists else "Unknown"
    depart_at = flight_doc.to_dict().get('depart_at') if flight_doc.exists else None
    
    return jsonify({
        "id": doc.id,
        "passenger": data.get('passenger'),
        "email": data.get('email'),
        "number": flight_number,
        "depart_at": depart_at
    }), 200

@app.get("/api/my-tickets")
def my_tickets():
    tickets_ref = db.collection("tickets")
    docs = tickets_ref.stream()
    
    result = []
    for doc in docs:
        t = doc.to_dict()
        t['id'] = doc.id
        
        flight_doc = db.collection("flights").document(str(t.get('flight_id'))).get()
        if flight_doc.exists:
            flight = flight_doc.to_dict()
            t['flight_number'] = flight.get('number')
            t['from_code'] = flight.get('from_code')
            t['to_code'] = flight.get('to_code')
            t['depart_at'] = flight.get('depart_at')
        
        result.append(t)
    
    result.sort(key=lambda x: x.get('created_at', ''), reverse=True)
    return jsonify(result)

@app.get("/")
def index():
    return app.send_static_file("index.html")

@app.get("/about")
def about():
    return app.send_static_file("about.html")

@app.get("/contacts")
def contacts():
    return app.send_static_file("contacts.html")

@app.get("/tickets")
def tickets_page():
    return app.send_static_file("tickets.html")

@app.get("/login")
def login():
    return app.send_static_file("login.html")

if __name__ == "__main__":
    app.run(debug=True, port=5000)