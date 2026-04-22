"""
Seed script — Populates the database with dummy data for testing analytics.
Creates: 1 admin, 4 doctors, 10 patients, medical records, access grants,
activity logs, and corresponding blockchain entries.

Usage:  python seed_data.py
"""

import os
import hashlib
import json
from datetime import datetime, timedelta
from tinydb import TinyDB

from blockchain import Blockchain

# ─── Setup ──────────────────────────────────────────────
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "db.json")

db = TinyDB(DB_PATH)

# Clear all existing tables
db.clear_cache()
for table_name in db.tables():
    db.table(table_name).truncate()
print("🗑  All tables cleared.")

users_table = db.table("users")
records_table = db.table("records")
access_table = db.table("access")
activity_table = db.table("activity")

blockchain = Blockchain(db)


def hash_pw(pw):
    return hashlib.sha256(pw.encode()).hexdigest()


def ts(days_ago=0, hours_ago=0):
    """Return an ISO timestamp shifted back by days/hours."""
    return (datetime.utcnow() - timedelta(days=days_ago, hours=hours_ago)).isoformat()


# ─── 1. Users ───────────────────────────────────────────
# Password for every dummy user: "password123"
PW = hash_pw("password123")

admin = {"username": "admin@healthchain.com", "password": PW, "role": "admin", "created_at": ts(30)}

doctors = [
    {"username": "dr.sharma@healthchain.com",   "password": PW, "role": "doctor", "created_at": ts(28)},
    {"username": "dr.patel@healthchain.com",     "password": PW, "role": "doctor", "created_at": ts(26)},
    {"username": "dr.gupta@healthchain.com",     "password": PW, "role": "doctor", "created_at": ts(24)},
    {"username": "dr.reddy@healthchain.com",     "password": PW, "role": "doctor", "created_at": ts(22)},
]

patients = [
    {"username": "aarav.singh@gmail.com",     "password": PW, "role": "patient", "created_at": ts(27)},
    {"username": "meera.joshi@gmail.com",     "password": PW, "role": "patient", "created_at": ts(25)},
    {"username": "rohan.verma@gmail.com",     "password": PW, "role": "patient", "created_at": ts(23)},
    {"username": "ananya.das@gmail.com",      "password": PW, "role": "patient", "created_at": ts(21)},
    {"username": "karan.mehta@gmail.com",     "password": PW, "role": "patient", "created_at": ts(19)},
    {"username": "priya.nair@gmail.com",      "password": PW, "role": "patient", "created_at": ts(17)},
    {"username": "arjun.iyer@gmail.com",      "password": PW, "role": "patient", "created_at": ts(15)},
    {"username": "neha.sharma@gmail.com",     "password": PW, "role": "patient", "created_at": ts(13)},
    {"username": "vikram.roy@gmail.com",      "password": PW, "role": "patient", "created_at": ts(11)},
    {"username": "sanya.kapoor@gmail.com",    "password": PW, "role": "patient", "created_at": ts(9)},
]

# Insert users — TinyDB auto-assigns doc_ids starting at 1
admin_id = users_table.insert(admin)            # id 1
doctor_ids = [users_table.insert(d) for d in doctors]   # ids 2-5
patient_ids = [users_table.insert(p) for p in patients]  # ids 6-15

print(f"✅ Users seeded — Admin: {admin_id}, Doctors: {doctor_ids}, Patients: {patient_ids}")


# ─── 2. Activity logs for sign-ups ─────────────────────
def log(user_id, username, action, details, days_ago=0, hours_ago=0):
    activity_table.insert({
        "user_id": user_id,
        "username": username,
        "action": action,
        "details": details,
        "timestamp": ts(days_ago, hours_ago)
    })

log(admin_id, admin["username"], "signup", "New admin registered", 30)
for i, d in enumerate(doctors):
    log(doctor_ids[i], d["username"], "signup", "New doctor registered", 28 - i * 2)
for i, p in enumerate(patients):
    log(patient_ids[i], p["username"], "signup", "New patient registered", 27 - i * 2)

# Add some login activity
for i, d in enumerate(doctors):
    log(doctor_ids[i], d["username"], "login", "doctor logged in", 5, i * 3)
for i, p in enumerate(patients[:5]):
    log(patient_ids[i], p["username"], "login", "patient logged in", 3, i * 2)

print("✅ Activity logs seeded")


# ─── 3. Access grants (patient → doctor) ───────────────
# Each doctor gets access to 2-4 patients for variety
access_map = {
    doctor_ids[0]: patient_ids[:4],    # Dr. Sharma  → 4 patients
    doctor_ids[1]: patient_ids[2:6],   # Dr. Patel   → 4 patients
    doctor_ids[2]: patient_ids[5:8],   # Dr. Gupta   → 3 patients
    doctor_ids[3]: patient_ids[7:10],  # Dr. Reddy   → 3 patients
}

for doc_id, pids in access_map.items():
    doctor_user = users_table.get(doc_id=doc_id)
    for pid in pids:
        patient_user = users_table.get(doc_id=pid)
        access_table.insert({
            "patient_id": pid,
            "doctor_id": doc_id,
            "doctor_name": doctor_user["username"],
            "granted_at": ts(20)
        })
        log(pid, patient_user["username"], "grant_access",
            f"Granted access to Dr. {doctor_user['username']}", 20)

print("✅ Access grants seeded")


# ─── 4. Medical records + blockchain blocks ─────────────
record_templates = [
    # (description, file_type)
    ("Blood test results — CBC panel",                "pdf"),
    ("Chest X-Ray — anterior-posterior view",          "image"),
    ("Prescription — antibiotics course",              "text"),
    ("MRI scan — lumbar spine",                        "image"),
    ("Echocardiogram report",                          "pdf"),
    ("Routine physical examination notes",             "text"),
    ("CT scan — abdomen",                              "image"),
    ("Lipid panel and cholesterol report",             "pdf"),
    ("Allergy test results",                           "pdf"),
    ("Vaccination record update",                      "text"),
    ("Dental X-Ray — panoramic view",                  "image"),
    ("Follow-up consultation notes",                   "text"),
    ("Thyroid function test report",                   "pdf"),
    ("Ophthalmology examination report",               "text"),
    ("Hemoglobin A1c test results",                    "pdf"),
    ("Ultrasound — kidney",                            "image"),
    ("Post-surgery recovery notes",                    "text"),
    ("Blood pressure monitoring log",                  "pdf"),
    ("Dermatology consultation report",                "text"),
    ("Bone density scan results",                      "image"),
    ("Pulmonary function test",                        "pdf"),
    ("Urine analysis report",                          "pdf"),
    ("Eye pressure test results",                      "text"),
    ("Cardiac stress test report",                     "pdf"),
    ("Physical therapy progress notes",                "text"),
]

record_count = 0
for doc_id, pids in access_map.items():
    doctor_user = users_table.get(doc_id=doc_id)
    for pid in pids:
        patient_user = users_table.get(doc_id=pid)
        # Each patient-doctor pair gets 1-3 records
        num_records = (record_count % 3) + 1
        for j in range(num_records):
            tmpl = record_templates[record_count % len(record_templates)]
            days_back = 21 - record_count  # spread across recent weeks
            if days_back < 0:
                days_back = 0

            record = {
                "patient_id": pid,
                "doctor_id": doc_id,
                "doctor_name": doctor_user["username"],
                "description": tmpl[0],
                "file_type": tmpl[1],
                "created_at": ts(days_back, j * 4)
            }
            record_id = records_table.insert(record)

            # Add corresponding blockchain block
            block_data = {
                "record_id": record_id,
                "patient_id": pid,
                "doctor_id": doc_id,
                "file_type": tmpl[1],
                "description": tmpl[0],
                "action": "record_upload"
            }
            blockchain.add_block(block_data)

            # Activity
            log(doc_id, doctor_user["username"], "upload_record",
                f"Uploaded {tmpl[1]} record for patient {pid}", days_back, j * 4)
            log(pid, doctor_user["username"], "record_received",
                f"New {tmpl[1]} record from Dr. {doctor_user['username']}", days_back, j * 4)

            record_count += 1

print(f"✅ Records seeded — {record_count} medical records + blockchain blocks")


# ─── 5. Extra activity: access revoke, admin actions ────
# A couple of revoke events for realism
log(patient_ids[0], patients[0]["username"], "revoke_access",
    f"Revoked access from Dr. {doctors[2]['username']}", 4)
log(admin_id, admin["username"], "login", "admin logged in", 1)
log(admin_id, admin["username"], "login", "admin logged in", 0, 2)

print("✅ Extra activity seeded")
print(f"\n🎉 Database seeded successfully!")
print(f"   📊 1 admin, 4 doctors, 10 patients")
print(f"   📄 {record_count} medical records")
print(f"   🔗 {len(blockchain.get_chain())} blockchain blocks")
print(f"   🔑 All passwords: password123")
print(f"\n   Run the server:  python app.py")
