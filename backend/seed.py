from datetime import datetime, date, timedelta, timezone
from sqlalchemy.orm import Session
from models import (
    User, UserRole, DigitalQRPass, MembershipPlan, Subscription, SubscriptionStatus,
    GymFacility, StudioRoom, TurnstileGate, AttendanceLog, AttendanceStatus,
    FitnessClass, Booking, BookingStatus, PromoCode, Payment, PaymentLineItem,
    PaymentMethodType, NotificationLog
)
from security import hash_password, encrypt_aes256


def utcnow():
    return datetime.now(timezone.utc).replace(tzinfo=None)


def seed_database(db: Session):
    """Idempotent seed creating complete realistic Gym data in EGP matching SRS requirements."""
    if db.query(User).count() > 0:
        return

    today = date.today()
    now = utcnow()
    demo_pw = hash_password("Gym@123")

    # 1. Facility, Studio Rooms & Turnstile Gates (Band 4)
    facility = GymFacility(
        facility_name="Benha Fit Core Gym",
        max_capacity=50,
        current_occupancy=12,
    )
    db.add(facility)
    db.flush()

    r_crossfit = StudioRoom(facility_id=facility.facility_id, room_name="CrossFit Box A", room_capacity=20)
    r_yoga = StudioRoom(facility_id=facility.facility_id, room_name="Zen Yoga Studio", room_capacity=16)
    r_spin = StudioRoom(facility_id=facility.facility_id, room_name="Spinning Arena", room_capacity=18)
    db.add_all([r_crossfit, r_yoga, r_spin])

    g_main = TurnstileGate(gate_id="GATE-MAIN-01", facility_id=facility.facility_id, is_locked=True)
    g_vip = TurnstileGate(gate_id="GATE-VIP-02", facility_id=facility.facility_id, is_locked=True)
    db.add_all([g_main, g_vip])
    db.flush()

    # 2. 5 Membership Plans (FR-1.2, EGP pricing)
    p_monthly = MembershipPlan(
        plan_name="Monthly", duration_days=30, price=600.0, max_freeze_days=30,
        included_classes=8, perks="Gym Floor + 8 Group Classes"
    )
    p_quarterly = MembershipPlan(
        plan_name="Quarterly", duration_days=90, price=1600.0, max_freeze_days=30,
        included_classes=24, perks="Gym Floor + 24 Group Classes + Locker"
    )
    p_annual = MembershipPlan(
        plan_name="Annual", duration_days=365, price=5500.0, max_freeze_days=30,
        included_classes=999, perks="Unlimited Group Classes + Free Guest Pass/Mo"
    )
    p_vip = MembershipPlan(
        plan_name="VIP", duration_days=365, price=9000.0, max_freeze_days=30,
        included_classes=999, perks="Unlimited Classes + 6 PT Sessions + Sauna & Spa"
    )
    p_student = MembershipPlan(
        plan_name="Student Pass", duration_days=30, price=400.0, max_freeze_days=30,
        included_classes=6, perks="Off-Peak & Standard Access (Valid Student ID)"
    )
    db.add_all([p_monthly, p_quarterly, p_annual, p_vip, p_student])
    db.flush()

    # 3. Promo Codes (FR-4.3)
    promos = [
        PromoCode(code="WELCOME10", discount_pct=10.0, expiry_date=today + timedelta(days=90), is_active=True),
        PromoCode(code="STUDENT20", discount_pct=20.0, expiry_date=today + timedelta(days=60), is_active=True),
        PromoCode(code="SUMMER15", discount_pct=15.0, expiry_date=today + timedelta(days=45), is_active=True),
        PromoCode(code="OLD50", discount_pct=50.0, expiry_date=today - timedelta(days=10), is_active=True),  # Expired test
    ]
    db.add_all(promos)

    # 4. Staff & Admin Users
    admin = User(
        full_name="Eng. Tarek El-Masry", email="admin@gym.com", phone="+201000000001",
        password_hash=demo_pw, role=UserRole.ADMIN, admin_level="OWNER"
    )
    reception = User(
        full_name="Salma Hassan", email="reception@gym.com", phone="+201000000002",
        password_hash=demo_pw, role=UserRole.RECEPTIONIST, desk_id="DESK-01", shift_schedule="06:00 - 15:00"
    )
    t_omar = User(
        full_name="Coach Omar Adel", email="trainer.omar@gym.com", phone="+201000000003",
        password_hash=demo_pw, role=UserRole.TRAINER, specialty="CrossFit & Strength PT", certification="NASM-CPT"
    )
    t_sara = User(
        full_name="Coach Sara Nabil", email="trainer.sara@gym.com", phone="+201000000004",
        password_hash=demo_pw, role=UserRole.TRAINER, specialty="Yoga & Spinning", certification="ACE-Group"
    )
    db.add_all([admin, reception, t_omar, t_sara])
    db.flush()

    # 5. Demo Members Covering EVERY SRS State (Active, 3d Expiring, Frozen, Expired, 7d Expiring)
    m_ahmed = User(
        full_name="Ahmed Mahmoud", email="ahmed@gym.com", phone="+201011110001",
        password_hash=demo_pw, role=UserRole.MEMBER,
        national_id_enc=encrypt_aes256("29901011401234"), emergency_contact="+201099990001",
        freeze_days_used=0, pt_session_balance=6
    )
    m_mona = User(
        full_name="Mona Elsayed", email="mona@gym.com", phone="+201011110002",
        password_hash=demo_pw, role=UserRole.MEMBER,
        national_id_enc=encrypt_aes256("30005121405678"), emergency_contact="+201099990002",
        freeze_days_used=5, pt_session_balance=2
    )
    m_karim = User(
        full_name="Karim Fathy", email="karim@gym.com", phone="+201011110003",
        password_hash=demo_pw, role=UserRole.MEMBER,
        national_id_enc=encrypt_aes256("29808201409911"), emergency_contact="+201099990003",
        freeze_days_used=10, pt_session_balance=1
    )
    m_nour = User(
        full_name="Nourhan Ibrahim", email="nour@gym.com", phone="+201011110004",
        password_hash=demo_pw, role=UserRole.MEMBER,
        national_id_enc=encrypt_aes256("30203151404422"), emergency_contact="+201099990004",
        freeze_days_used=0, pt_session_balance=0
    )
    m_youssef = User(
        full_name="Youssef Samir", email="youssef@gym.com", phone="+201011110005",
        password_hash=demo_pw, role=UserRole.MEMBER,
        national_id_enc=encrypt_aes256("29711101407733"), emergency_contact="+201099990005",
        freeze_days_used=4, pt_session_balance=4
    )
    db.add_all([m_ahmed, m_mona, m_karim, m_nour, m_youssef])
    db.flush()

    # Digital QR Passes
    qr_list = [
        DigitalQRPass(pass_id="PASS-1001", member_id=m_ahmed.user_id, qr_token="QR-MEM-1001"),
        DigitalQRPass(pass_id="PASS-1002", member_id=m_mona.user_id, qr_token="QR-MEM-1002"),
        DigitalQRPass(pass_id="PASS-1003", member_id=m_karim.user_id, qr_token="QR-MEM-1003"),
        DigitalQRPass(pass_id="PASS-1004", member_id=m_nour.user_id, qr_token="QR-MEM-1004"),
        DigitalQRPass(pass_id="PASS-1005", member_id=m_youssef.user_id, qr_token="QR-MEM-1005"),
    ]
    db.add_all(qr_list)

    # Subscriptions
    s_ahmed = Subscription(
        member_id=m_ahmed.user_id, plan_id=p_vip.plan_id,
        start_date=today - timedelta(days=45), end_date=today + timedelta(days=320),
        status=SubscriptionStatus.ACTIVE
    )
    s_mona = Subscription(
        member_id=m_mona.user_id, plan_id=p_monthly.plan_id,
        start_date=today - timedelta(days=27), end_date=today + timedelta(days=3),
        status=SubscriptionStatus.ACTIVE
    )
    s_karim = Subscription(
        member_id=m_karim.user_id, plan_id=p_quarterly.plan_id,
        start_date=today - timedelta(days=30), end_date=today + timedelta(days=60),
        status=SubscriptionStatus.FROZEN
    )
    s_nour = Subscription(
        member_id=m_nour.user_id, plan_id=p_student.plan_id,
        start_date=today - timedelta(days=35), end_date=today - timedelta(days=5),
        status=SubscriptionStatus.EXPIRED
    )
    s_youssef = Subscription(
        member_id=m_youssef.user_id, plan_id=p_annual.plan_id,
        start_date=today - timedelta(days=358), end_date=today + timedelta(days=7),
        status=SubscriptionStatus.ACTIVE
    )
    db.add_all([s_ahmed, s_mona, s_karim, s_nour, s_youssef])
    db.flush()

    # 6. Fitness Classes (including 1 FULL class for immediate Waitlist demo!)
    c_crossfit = FitnessClass(
        title="CrossFit HIIT Burn (Full)", category="CrossFit",
        trainer_id=t_omar.user_id, room_id=r_crossfit.room_id,
        schedule_slot=now + timedelta(days=1, hours=2),
        max_seats=2, enrolled_count=2, fee=0.0, is_pt_session=False
    )
    c_yoga = FitnessClass(
        title="Morning Yoga Flow", category="Yoga",
        trainer_id=t_sara.user_id, room_id=r_yoga.room_id,
        schedule_slot=now + timedelta(days=1, hours=4),
        max_seats=14, enrolled_count=1, fee=0.0, is_pt_session=False
    )
    c_spin = FitnessClass(
        title="Power Spinning Sprint", category="Spinning",
        trainer_id=t_sara.user_id, room_id=r_spin.room_id,
        schedule_slot=now + timedelta(days=2, hours=3),
        max_seats=15, enrolled_count=0, fee=150.0, is_pt_session=False  # Paid add-on workshop
    )
    c_pt = FitnessClass(
        title="1-on-1 PT Strength Clinic", category="PT",
        trainer_id=t_omar.user_id, room_id=r_crossfit.room_id,
        schedule_slot=now + timedelta(days=1, hours=6),
        max_seats=4, enrolled_count=2, fee=250.0, is_pt_session=True
    )
    db.add_all([c_crossfit, c_yoga, c_spin, c_pt])
    db.flush()

    # Bookings (filling c_crossfit 2/2 and populating PT Clinic roster for Trainer demo)
    bookings = [
        Booking(member_id=m_mona.user_id, class_id=c_crossfit.class_id, status=BookingStatus.CONFIRMED),
        Booking(member_id=m_youssef.user_id, class_id=c_crossfit.class_id, status=BookingStatus.CONFIRMED),
        Booking(member_id=m_mona.user_id, class_id=c_yoga.class_id, status=BookingStatus.CONFIRMED),
        Booking(member_id=m_ahmed.user_id, class_id=c_pt.class_id, status=BookingStatus.CONFIRMED),
        Booking(member_id=m_mona.user_id, class_id=c_pt.class_id, status=BookingStatus.CONFIRMED),
    ]
    db.add_all(bookings)

    # 7. Historical Payments & Line Items (for realistic Revenue Report)
    pay_specs = [
        (m_ahmed.user_id, s_ahmed.subscription_id, PaymentMethodType.CARD_EWALLET, 9000.0, "RCP-2026-1001", "VIP Plan (Annual)", "DESK-01", None, "GW-SEED-001"),
        (m_mona.user_id, s_mona.subscription_id, PaymentMethodType.CASH, 600.0, "RCP-2026-1002", "Monthly Plan", "DESK-01", 600.0, None),
        (m_karim.user_id, s_karim.subscription_id, PaymentMethodType.CARD_EWALLET, 1440.0, "RCP-2026-1003", "Quarterly Plan (WELCOME10 -10%)", None, None, "GW-SEED-002"),
        (m_nour.user_id, s_nour.subscription_id, PaymentMethodType.CASH, 400.0, "RCP-2026-1004", "Student Pass (30 Days)", "DESK-01", 400.0, None),
        (m_youssef.user_id, s_youssef.subscription_id, PaymentMethodType.CARD_EWALLET, 5500.0, "RCP-2026-1005", "Annual Plan (365 Days)", None, None, "GW-SEED-003"),
    ]
    for i, (mid, sid, ptype, amt, rcp, desc, desk, cash, gw) in enumerate(pay_specs):
        p = Payment(
            member_id=mid, subscription_id=sid, payment_type=ptype,
            total_amount=amt, paid_at=now - timedelta(days=i * 6 + 2),
            receipt_no=rcp,
            card_token_enc=encrypt_aes256("tok_visa_4242") if ptype == PaymentMethodType.CARD_EWALLET else None,
            gateway_ref=gw, received_by_desk=desk, cash_tendered=cash, status="PAID"
        )
        db.add(p)
        db.flush()
        db.add(PaymentLineItem(payment_id=p.payment_id, description=desc, amount=amt))

    # 8. Historical Attendance Logs (for Heatmap & Churn Risk)
    att_samples = [
        (m_ahmed.user_id, "GATE-VIP-02", now - timedelta(days=1, hours=2), "QR", True, "Access Granted"),
        (m_ahmed.user_id, "GATE-VIP-02", now - timedelta(days=3, hours=4), "QR", True, "Access Granted"),
        (m_ahmed.user_id, "GATE-MAIN-01", now - timedelta(days=5, hours=1), "QR", True, "Access Granted"),
        (m_ahmed.user_id, "GATE-MAIN-01", now - timedelta(days=7, hours=6), "QR", True, "Access Granted"),
        (m_youssef.user_id, "GATE-MAIN-01", now - timedelta(days=2, hours=3), "QR", True, "Access Granted"),
        (m_youssef.user_id, "GATE-MAIN-01", now - timedelta(days=6, hours=5), "MANUAL", True, "Reception Manual Override"),
        (m_mona.user_id, "GATE-MAIN-01", now - timedelta(days=10, hours=2), "QR", True, "Access Granted"),
        (m_karim.user_id, "GATE-MAIN-01", now - timedelta(days=4, hours=1), "QR", False, "Membership FROZEN"),
        (m_nour.user_id, "GATE-MAIN-01", now - timedelta(days=2, hours=1), "QR", False, "Membership EXPIRED"),
    ]
    for mid, gid, ts, method, ok, reason in att_samples:
        db.add(AttendanceLog(
            member_id=mid, gate_id=gid, check_in_time=ts,
            access_method=method, granted=ok, reason=reason
        ))

    # 9. Initial Notification Inbox Entries
    db.add_all([
        NotificationLog(
            recipient_user_id=m_ahmed.user_id, recipient_contact=m_ahmed.email,
            channel="EMAIL", category="RECEIPT",
            message="Digital Receipt RCP-2026-1001: Paid 9000.00 EGP for VIP Plan (Annual)."
        ),
        NotificationLog(
            recipient_user_id=m_karim.user_id, recipient_contact=m_karim.phone,
            channel="SMS", category="LIFECYCLE",
            message="Membership Update: Your Quarterly subscription is FROZEN for 10 days."
        ),
    ])

    db.commit()
