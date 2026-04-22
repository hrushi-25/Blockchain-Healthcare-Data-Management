"""
Flask backend for Healthcare Blockchain Data Management System.
Handles auth, role-based APIs, blockchain operations, and analytics.
"""

import os
import jwt
import hashlib
import json
from datetime import datetime, timedelta
from functools import wraps

from flask import Flask, request, jsonify, send_from_directory
from flask_cors import CORS
from tinydb import TinyDB, Query

from blockchain import Blockchain

# ─── App Setup ───────────────────────────────────────────────
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
FRONTEND_DIR = os.path.join(BASE_DIR, "..", "frontend")

app = Flask(__name__, static_folder=FRONTEND_DIR, static_url_path="")
CORS(app)

SECRET_KEY = "healthcare-blockchain-secret-key-2026"
app.config["SECRET_KEY"] = SECRET_KEY

db = TinyDB(os.path.join(BASE_DIR, "db.json"))
users_table = db.table("users")
records_table = db.table("records")
access_table = db.table("access")
activity_table = db.table("activity")

blockchain = Blockchain(db)
User = Query()


# ─── Helpers ─────────────────────────────────────────────────
def hash_password(password):
    return hashlib.sha256(password.encode()).hexdigest()


def generate_token(user_data):
    payload = {
        "user_id": user_data.doc_id,
        "username": user_data["username"],
        "role": user_data["role"],
        "exp": datetime.utcnow() + timedelta(hours=24)
    }
    return jwt.encode(payload, SECRET_KEY, algorithm="HS256")


def token_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        token = request.headers.get("Authorization", "").replace("Bearer ", "")
        if not token:
            return jsonify({"error": "Token missing"}), 401
        try:
            data = jwt.decode(token, SECRET_KEY, algorithms=["HS256"])
            request.user = data
        except jwt.ExpiredSignatureError:
            return jsonify({"error": "Token expired"}), 401
        except jwt.InvalidTokenError:
            return jsonify({"error": "Invalid token"}), 401
        return f(*args, **kwargs)
    return decorated


def log_activity(user_id, username, action, details=""):
    activity_table.insert({
        "user_id": user_id,
        "username": username,
        "action": action,
        "details": details,
        "timestamp": datetime.utcnow().isoformat()
    })


# ─── Frontend Serving ───────────────────────────────────────
@app.route("/")
def serve_index():
    return send_from_directory(FRONTEND_DIR, "index.html")


@app.route("/<path:path>")
def serve_static(path):
    return send_from_directory(FRONTEND_DIR, path)


# ─── Auth Endpoints ─────────────────────────────────────────
@app.route("/api/auth/signup", methods=["POST"])
def signup():
    data = request.json
    username = data.get("username", "").strip()
    password = data.get("password", "").strip()
    role = data.get("role", "").strip()

    if not username or not password or not role:
        return jsonify({"error": "All fields required"}), 400

    if role not in ["patient", "doctor", "admin"]:
        return jsonify({"error": "Invalid role"}), 400

    if users_table.search(User.username == username):
        return jsonify({"error": "Username already exists"}), 409

    user_id = users_table.insert({
        "username": username,
        "password": hash_password(password),
        "role": role,
        "created_at": datetime.utcnow().isoformat()
    })

    user = users_table.get(doc_id=user_id)
    token = generate_token(user)

    log_activity(user_id, username, "signup", f"New {role} registered")

    return jsonify({
        "message": "Account created",
        "token": token,
        "user": {"id": user_id, "username": username, "role": role}
    }), 201


@app.route("/api/auth/login", methods=["POST"])
def login():
    data = request.json
    username = data.get("username", "").strip()
    password = data.get("password", "").strip()

    if not username or not password:
        return jsonify({"error": "All fields required"}), 400

    results = users_table.search(User.username == username)
    if not results:
        return jsonify({"error": "Invalid credentials"}), 401

    user = results[0]
    if user["password"] != hash_password(password):
        return jsonify({"error": "Invalid credentials"}), 401

    token = generate_token(user)
    log_activity(user.doc_id, username, "login", f"{user['role']} logged in")

    return jsonify({
        "message": "Login successful",
        "token": token,
        "user": {"id": user.doc_id, "username": username, "role": user["role"]}
    })


# ─── Patient Endpoints ──────────────────────────────────────
@app.route("/api/patient/<int:patient_id>/records", methods=["GET"])
@token_required
def get_patient_records(patient_id):
    records = records_table.search(Query().patient_id == patient_id)
    return jsonify(records)


@app.route("/api/patient/<int:patient_id>/access", methods=["GET"])
@token_required
def get_patient_access(patient_id):
    access_list = access_table.search(Query().patient_id == patient_id)
    return jsonify(access_list)


@app.route("/api/patient/<int:patient_id>/access", methods=["POST"])
@token_required
def update_patient_access(patient_id):
    data = request.json
    doctor_id = data.get("doctor_id")
    action = data.get("action")  # "grant" or "revoke"

    if not doctor_id or action not in ["grant", "revoke"]:
        return jsonify({"error": "doctor_id and action (grant/revoke) required"}), 400

    # Verify doctor exists
    doctor = users_table.get(doc_id=int(doctor_id))
    if not doctor or doctor["role"] != "doctor":
        return jsonify({"error": "Doctor not found"}), 404

    Access = Query()
    existing = access_table.search(
        (Access.patient_id == patient_id) & (Access.doctor_id == int(doctor_id))
    )

    if action == "grant":
        if existing:
            return jsonify({"message": "Access already granted"})
        access_table.insert({
            "patient_id": patient_id,
            "doctor_id": int(doctor_id),
            "doctor_name": doctor["username"],
            "granted_at": datetime.utcnow().isoformat()
        })
        log_activity(patient_id, request.user["username"], "grant_access",
                     f"Granted access to Dr. {doctor['username']} (ID: {doctor_id})")
        return jsonify({"message": f"Access granted to Dr. {doctor['username']}"})
    else:
        if existing:
            access_table.remove(
                (Access.patient_id == patient_id) & (Access.doctor_id == int(doctor_id))
            )
        log_activity(patient_id, request.user["username"], "revoke_access",
                     f"Revoked access from Dr. {doctor['username']} (ID: {doctor_id})")
        return jsonify({"message": f"Access revoked from Dr. {doctor['username']}"})


@app.route("/api/patient/<int:patient_id>/activity", methods=["GET"])
@token_required
def get_patient_activity(patient_id):
    activities = activity_table.search(Query().user_id == patient_id)
    return jsonify(sorted(activities, key=lambda x: x["timestamp"], reverse=True))


# ─── Doctor Endpoints ───────────────────────────────────────
@app.route("/api/doctor/search/<int:patient_id>", methods=["GET"])
@token_required
def doctor_search_patient(patient_id):
    doctor_id = request.user["user_id"]

    # Check if doctor has access
    Access = Query()
    has_access = access_table.search(
        (Access.patient_id == patient_id) & (Access.doctor_id == doctor_id)
    )

    if not has_access:
        return jsonify({"error": "Access denied. Patient has not granted you permission."}), 403

    patient = users_table.get(doc_id=patient_id)
    if not patient or patient["role"] != "patient":
        return jsonify({"error": "Patient not found"}), 404

    records = records_table.search(Query().patient_id == patient_id)

    return jsonify({
        "patient": {"id": patient_id, "username": patient["username"]},
        "records": records
    })


@app.route("/api/doctor/upload", methods=["POST"])
@token_required
def doctor_upload_record():
    data = request.json
    patient_id = data.get("patient_id")
    description = data.get("description", "")
    file_type = data.get("file_type", "text")

    if not patient_id:
        return jsonify({"error": "patient_id required"}), 400

    patient_id = int(patient_id)
    doctor_id = request.user["user_id"]
    doctor_name = request.user["username"]

    # Check access
    Access = Query()
    has_access = access_table.search(
        (Access.patient_id == patient_id) & (Access.doctor_id == doctor_id)
    )
    if not has_access:
        return jsonify({"error": "Access denied. Patient has not granted you permission."}), 403

    # Create record
    record = {
        "patient_id": patient_id,
        "doctor_id": doctor_id,
        "doctor_name": doctor_name,
        "description": description,
        "file_type": file_type,
        "created_at": datetime.utcnow().isoformat()
    }
    record_id = records_table.insert(record)
    record["id"] = record_id

    # Add to blockchain
    block_data = {
        "record_id": record_id,
        "patient_id": patient_id,
        "doctor_id": doctor_id,
        "file_type": file_type,
        "description": description,
        "action": "record_upload"
    }
    block = blockchain.add_block(block_data)

    log_activity(doctor_id, doctor_name, "upload_record",
                 f"Uploaded {file_type} record for patient {patient_id}")
    log_activity(patient_id, doctor_name, "record_received",
                 f"New {file_type} record from Dr. {doctor_name}")

    return jsonify({"message": "Record uploaded and added to blockchain", "record": record, "block": block}), 201


@app.route("/api/doctor/<int:doctor_id>/records", methods=["GET"])
@token_required
def get_doctor_accessible_records(doctor_id):
    # Get all patients this doctor has access to
    access_list = access_table.search(Query().doctor_id == doctor_id)
    patient_ids = [a["patient_id"] for a in access_list]

    records = []
    for pid in patient_ids:
        patient_records = records_table.search(Query().patient_id == pid)
        patient = users_table.get(doc_id=pid)
        patient_name = patient["username"] if patient else "Unknown"
        for r in patient_records:
            r["patient_name"] = patient_name
            records.append(r)

    return jsonify(sorted(records, key=lambda x: x.get("created_at", ""), reverse=True))


# ─── Admin Endpoints ────────────────────────────────────────
@app.route("/api/admin/users", methods=["GET"])
@token_required
def admin_get_users():
    all_users = users_table.all()
    result = []
    for u in all_users:
        result.append({
            "id": u.doc_id,
            "username": u["username"],
            "role": u["role"],
            "created_at": u.get("created_at", "N/A")
        })
    return jsonify(result)


@app.route("/api/admin/users/<int:user_id>", methods=["DELETE"])
@token_required
def admin_delete_user(user_id):
    user = users_table.get(doc_id=user_id)
    if not user:
        return jsonify({"error": "User not found"}), 404

    username = user["username"]
    users_table.remove(doc_ids=[user_id])

    log_activity(request.user["user_id"], request.user["username"], "delete_user",
                 f"Deleted user '{username}' (ID: {user_id})")

    return jsonify({"message": f"User '{username}' deleted"})


@app.route("/api/admin/activity", methods=["GET"])
@token_required
def admin_get_activity():
    activities = activity_table.all()
    return jsonify(sorted(activities, key=lambda x: x.get("timestamp", ""), reverse=True))


@app.route("/api/admin/tamper", methods=["GET"])
@token_required
def admin_tamper_detection():
    tampered = blockchain.verify_chain()
    chain = blockchain.get_chain()
    return jsonify({
        "total_blocks": len(chain),
        "tampered_blocks": tampered,
        "is_valid": len(tampered) == 0
    })


# ─── Blockchain Endpoints ───────────────────────────────────
@app.route("/api/blockchain", methods=["GET"])
@token_required
def get_blockchain():
    chain = blockchain.get_chain()
    return jsonify(chain)


@app.route("/api/blockchain/verify", methods=["GET"])
@token_required
def verify_blockchain():
    tampered = blockchain.verify_chain()
    return jsonify({
        "is_valid": len(tampered) == 0,
        "tampered_blocks": tampered,
        "total_blocks": len(blockchain.get_chain())
    })


# ─── Analytics Endpoints ────────────────────────────────────
@app.route("/api/analytics/records-per-week", methods=["GET"])
@token_required
def analytics_records_per_week():
    records = records_table.all()
    weeks = {}

    for r in records:
        created = r.get("created_at", "")
        if created:
            try:
                dt = datetime.fromisoformat(created)
                week_key = dt.strftime("%Y-W%U")
                week_label = f"Week {dt.strftime('%U')}, {dt.strftime('%Y')}"
                if week_key not in weeks:
                    weeks[week_key] = {"label": week_label, "count": 0}
                weeks[week_key]["count"] += 1
            except (ValueError, TypeError):
                pass

    # Sort by week key and return last 12 weeks
    sorted_weeks = sorted(weeks.items(), key=lambda x: x[0])
    result = [{"week": v["label"], "count": v["count"]} for _, v in sorted_weeks[-12:]]

    # If no data, provide sample structure
    if not result:
        result = [{"week": "No data yet", "count": 0}]

    return jsonify(result)


@app.route("/api/analytics/record-types", methods=["GET"])
@token_required
def analytics_record_types():
    records = records_table.all()
    types = {}

    for r in records:
        ft = r.get("file_type", "text")
        types[ft] = types.get(ft, 0) + 1

    if not types:
        types = {"pdf": 0, "image": 0, "text": 0}

    result = [{"type": t, "count": c} for t, c in types.items()]
    return jsonify(result)


# ─── Run ─────────────────────────────────────────────────────
if __name__ == "__main__":
    print("\n🏥 Healthcare Blockchain System — Backend Running")
    print("   → http://localhost:5000\n")
    app.run(debug=True, port=5000)
