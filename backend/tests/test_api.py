import os
import sys
import unittest
from datetime import datetime, timedelta

BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BACKEND_DIR)

from fastapi.testclient import TestClient
from main import app
from database import SessionLocal, Base, engine
from models import User, UserRole
from security import decrypt_aes256
from seed import seed_database


def reset_test_db():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        seed_database(db)


class GymSRSAPITests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        reset_test_db()
        cls.client = TestClient(app)

    def login_token(self, email: str, password: str = "Gym@123") -> dict:
        r = self.client.post("/api/auth/login", json={"email": email, "password": password})
        self.assertEqual(r.status_code, 200, r.text)
        return r.json()

    def test_01_auth_lockout_and_aes256_pii(self):
        # Verify National ID is stored AES-256 encrypted, not plaintext
        with SessionLocal() as db:
            ahmed = db.query(User).filter(User.email == "ahmed@gym.com").first()
            self.assertIsNotNone(ahmed.national_id_enc)
            self.assertNotIn("29901011401234", ahmed.national_id_enc)
            self.assertEqual(decrypt_aes256(ahmed.national_id_enc), "29901011401234")

        # 3 failed login attempts lock Youssef for 15 minutes
        for i in range(2):
            r = self.client.post("/api/auth/login", json={"email": "youssef@gym.com", "password": "WrongPassword"})
            self.assertEqual(r.status_code, 401)
        r3 = self.client.post("/api/auth/login", json={"email": "youssef@gym.com", "password": "WrongPassword"})
        self.assertEqual(r3.status_code, 423)

        # Even with correct password while locked, returns 423
        r_locked = self.client.post("/api/auth/login", json={"email": "youssef@gym.com", "password": "Gym@123"})
        self.assertEqual(r_locked.status_code, 423)

    def test_02_rbac_isolation(self):
        mem_auth = self.login_token("ahmed@gym.com")
        headers = {"Authorization": f"Bearer {mem_auth['access_token']}"}
        # Member cannot access Admin analytics or Reception member registration
        self.assertEqual(self.client.get("/api/reports/analytics", headers=headers).status_code, 403)
        self.assertEqual(self.client.get("/api/members", headers=headers).status_code, 403)

    def test_03_uc3_register_member_and_qr_generation(self):
        rec_auth = self.login_token("reception@gym.com")
        headers = {"Authorization": f"Bearer {rec_auth['access_token']}"}
        plans = self.client.get("/api/plans").json()
        monthly = next(p for p in plans if p["plan_name"] == "Monthly")

        r = self.client.post(
            "/api/members/register",
            headers=headers,
            json={
                "full_name": "Hossam El-Din",
                "email": "hossam@gym.com",
                "phone": "+201055551234",
                "national_id": "29502021401111",
                "emergency_contact": "+201055559999",
                "plan_id": monthly["plan_id"],
                "payment_method": "CASH",
                "promo_code": "WELCOME10",
            },
        )
        self.assertEqual(r.status_code, 200, r.text)
        data = r.json()
        self.assertTrue(data["qr_image"].startswith("data:image/png;base64,"))
        self.assertEqual(data["amount_paid"], 540.0)  # 600 - 10%
        self.assertEqual(data["member"]["subscription"]["status"], "ACTIVE")

    def test_04_uc2_gate_scan_active_frozen_expired_and_checkout(self):
        # Active member scan -> GREEN
        r_ok = self.client.post("/api/gate/scan", json={"qr_token": "QR-MEM-1001", "gate_id": "GATE-VIP-02"})
        self.assertEqual(r_ok.status_code, 200)
        d_ok = r_ok.json()
        self.assertTrue(d_ok["granted"])
        self.assertEqual(d_ok["signal"], "GREEN")
        self.assertLess(d_ok["latency_ms"], 1000.0)

        # Frozen member scan -> RED
        r_frz = self.client.post("/api/gate/scan", json={"qr_token": "QR-MEM-1003"})
        self.assertFalse(r_frz.json()["granted"])
        self.assertEqual(r_frz.json()["subscription_status"], "FROZEN")

        # Expired member scan -> RED + can_instant_renew = True
        r_exp = self.client.post("/api/gate/scan", json={"qr_token": "QR-MEM-1004"})
        self.assertFalse(r_exp.json()["granted"])
        self.assertTrue(r_exp.json()["can_instant_renew"])

        # Checkout decrements occupancy
        occ_before = d_ok["occupancy"]
        r_out = self.client.post("/api/gate/checkout", json={"member_id": d_ok["member"]["user_id"]})
        self.assertEqual(r_out.json()["occupancy"], occ_before - 1)

    def test_05_uc1_uc4_booking_hold_rollback_confirm_and_waitlist(self):
        mem = self.login_token("ahmed@gym.com")
        headers = {"Authorization": f"Bearer {mem['access_token']}"}
        classes = self.client.get("/api/classes").json()

        # 1) Full class -> Waitlist
        full_cls = next(c for c in classes if c["is_full"])
        r_hold_full = self.client.post("/api/bookings/hold", headers=headers, json={"class_id": full_cls["class_id"]})
        self.assertTrue(r_hold_full.json()["is_full"])
        r_wl = self.client.post("/api/bookings/waitlist", headers=headers, json={"class_id": full_cls["class_id"]})
        self.assertEqual(r_wl.status_code, 200)
        self.assertEqual(r_wl.json()["status"], "WAITLISTED")

        # 2) Paid class -> Hold -> Declined Rollback -> Hold again -> Approved
        spin_cls = next(c for c in classes if "Spinning" in c["title"])
        r_hold1 = self.client.post("/api/bookings/hold", headers=headers, json={"class_id": spin_cls["class_id"]})
        self.assertEqual(r_hold1.status_code, 200)
        bid1 = r_hold1.json()["booking_id"]

        r_decl = self.client.post(
            f"/api/bookings/{bid1}/confirm-payment",
            headers=headers,
            json={"payment_method": "CARD_EWALLET", "simulate_decline": True},
        )
        self.assertEqual(r_decl.status_code, 200)
        self.assertTrue(r_decl.json()["rolled_back"])
        self.assertEqual(r_decl.json()["booking_status"], "CANCELLED")

        # Now hold again and approve with promo WELCOME10
        r_hold2 = self.client.post("/api/bookings/hold", headers=headers, json={"class_id": spin_cls["class_id"]})
        bid2 = r_hold2.json()["booking_id"]
        r_ok = self.client.post(
            f"/api/bookings/{bid2}/confirm-payment",
            headers=headers,
            json={"payment_method": "CARD_EWALLET", "promo_code": "WELCOME10", "simulate_decline": False},
        )
        self.assertTrue(r_ok.json()["confirmed"])
        self.assertEqual(r_ok.json()["amount_paid"], 135.0)  # 150 - 10%

    def test_06_uc5_and_trainer_roster_pt_deduction(self):
        trn = self.login_token("trainer.omar@gym.com")
        headers = {"Authorization": f"Bearer {trn['access_token']}"}
        classes = self.client.get("/api/classes").json()
        pt_cls = next(c for c in classes if c["is_pt_session"])

        roster = self.client.get(f"/api/classes/{pt_cls['class_id']}/roster", headers=headers).json()
        self.assertGreater(len(roster["roster"]), 0)
        first_row = next(r for r in roster["roster"] if r["attendance"] is None)
        prev_pt = first_row["pt_session_balance"]

        r_mark = self.client.post(
            f"/api/classes/{pt_cls['class_id']}/attendance",
            headers=headers,
            json={"booking_id": first_row["booking_id"], "status": "PRESENT"},
        )
        self.assertEqual(r_mark.status_code, 200)
        self.assertTrue(r_mark.json()["pt_deducted"])
        self.assertEqual(r_mark.json()["remaining_pt"], prev_pt - 1)

        r_fin = self.client.post(f"/api/classes/{pt_cls['class_id']}/finish", headers=headers)
        self.assertEqual(r_fin.status_code, 200)

        # Schedule new class + test room conflict (409)
        fac = self.client.get("/api/facility").json()
        slot = (datetime.utcnow() + timedelta(days=5)).replace(minute=0, second=0, microsecond=0).isoformat()
        r_sch = self.client.post(
            "/api/classes",
            headers=headers,
            json={
                "title": "Evening Mobility",
                "category": "Yoga",
                "room_id": fac["rooms"][0]["room_id"],
                "schedule_slot": slot,
                "max_seats": 10,
            },
        )
        self.assertEqual(r_sch.status_code, 200)
        r_conf = self.client.post(
            "/api/classes",
            headers=headers,
            json={
                "title": "Conflict Class",
                "category": "CrossFit",
                "room_id": fac["rooms"][0]["room_id"],
                "schedule_slot": slot,
                "max_seats": 10,
            },
        )
        self.assertEqual(r_conf.status_code, 409)

    def test_07_uc6_freeze_30_day_limit(self):
        mem = self.login_token("mona@gym.com")  # freeze_days_used = 5 -> 25 remaining
        headers = {"Authorization": f"Bearer {mem['access_token']}"}
        sub_id = mem["user"]["subscription"]["subscription_id"]

        r_too_many = self.client.post(f"/api/subscriptions/{sub_id}/freeze", headers=headers, json={"days": 28})
        self.assertEqual(r_too_many.status_code, 400)

        r_ok = self.client.post(f"/api/subscriptions/{sub_id}/freeze", headers=headers, json={"days": 5})
        self.assertEqual(r_ok.status_code, 200)
        self.assertEqual(r_ok.json()["member"]["subscription"]["status"], "FROZEN")

    def test_08_uc7_analytics_pdf_csv_expiry_alerts_and_backup(self):
        adm = self.login_token("admin@gym.com")
        headers = {"Authorization": f"Bearer {adm['access_token']}"}

        r_an = self.client.get("/api/reports/analytics", headers=headers)
        self.assertEqual(r_an.status_code, 200)
        self.assertGreater(r_an.json()["total_revenue_egp"], 0)
        self.assertLess(r_an.json()["latency_ms"], 2000.0)

        r_pdf = self.client.get("/api/reports/export/pdf", headers=headers)
        self.assertEqual(r_pdf.status_code, 200)
        self.assertTrue(r_pdf.content.startswith(b"%PDF"))

        r_csv = self.client.get("/api/reports/export/csv", headers=headers)
        self.assertEqual(r_csv.status_code, 200)
        self.assertIn("ChurnPrediction", r_csv.text)

        r_alerts = self.client.post("/api/notifications/trigger-expiry-alerts", headers=headers)
        self.assertEqual(r_alerts.status_code, 200)

        r_bak = self.client.post("/api/admin/backup", headers=headers)
        self.assertEqual(r_bak.status_code, 200)
        self.assertGreater(r_bak.json()["size_bytes"], 0)


if __name__ == "__main__":
    # Reset DB cleanly before & after test run so live demo starts fresh
    try:
        unittest.main(verbosity=2, exit=False)
    finally:
        reset_test_db()
