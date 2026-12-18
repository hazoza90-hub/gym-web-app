import enum
from datetime import datetime, date, timezone
from sqlalchemy import (
    Column, Integer, String, Float, Boolean, DateTime, Date,
    ForeignKey, Enum as SAEnum, Text
)
from sqlalchemy.orm import relationship
from database import Base


def utcnow():
    return datetime.now(timezone.utc).replace(tzinfo=None)


# =========================================================
# Strict Lecture 7 Class Diagram Enumerations («enumeration»)
# =========================================================
class UserRole(str, enum.Enum):
    MEMBER = "MEMBER"
    RECEPTIONIST = "RECEPTIONIST"
    TRAINER = "TRAINER"
    ADMIN = "ADMIN"


class SubscriptionStatus(str, enum.Enum):
    ACTIVE = "ACTIVE"
    FROZEN = "FROZEN"
    EXPIRED = "EXPIRED"
    CANCELLED = "CANCELLED"


class BookingStatus(str, enum.Enum):
    HELD = "HELD"
    CONFIRMED = "CONFIRMED"
    WAITLISTED = "WAITLISTED"
    CANCELLED = "CANCELLED"


class AttendanceStatus(str, enum.Enum):
    PRESENT = "PRESENT"
    ABSENT = "ABSENT"
    DENIED = "DENIED"


class PaymentMethodType(str, enum.Enum):
    CARD_EWALLET = "CARD_EWALLET"
    CASH = "CASH"


# =========================================================
# Band 1: User Hierarchy (Generalization: User -> Roles)
# =========================================================
class User(Base):
    __tablename__ = "users"

    user_id = Column(Integer, primary_key=True, index=True)
    full_name = Column(String(120), nullable=False)
    email = Column(String(150), unique=True, index=True, nullable=False)
    phone = Column(String(40), unique=True, index=True, nullable=False)
    password_hash = Column(String(255), nullable=False)
    role = Column(SAEnum(UserRole), nullable=False, default=UserRole.MEMBER)

    # Auth lockout (Figure 5.1: 3 failed attempts -> 15 min lock)
    failed_attempts = Column(Integer, default=0, nullable=False)
    locked_until = Column(DateTime, nullable=True)

    # Member attributes (encrypted PII for National ID per NFR-1.8)
    national_id_enc = Column(Text, nullable=True)
    emergency_contact = Column(String(120), nullable=True)
    freeze_days_used = Column(Integer, default=0, nullable=False)
    pt_session_balance = Column(Integer, default=0, nullable=False)

    # Receptionist attributes
    desk_id = Column(String(40), nullable=True)
    shift_schedule = Column(String(80), nullable=True)

    # FitnessTrainer attributes
    specialty = Column(String(120), nullable=True)
    certification = Column(String(120), nullable=True)

    # GymAdmin attributes
    admin_level = Column(String(40), nullable=True)

    created_at = Column(DateTime, default=utcnow, nullable=False)

    qr_pass = relationship("DigitalQRPass", back_populates="member", uselist=False, cascade="all, delete-orphan")
    subscriptions = relationship("Subscription", back_populates="member", cascade="all, delete-orphan")
    bookings = relationship("Booking", back_populates="member", cascade="all, delete-orphan")
    attendance_logs = relationship("AttendanceLog", back_populates="member", cascade="all, delete-orphan")


# =========================================================
# Band 2: Core Domain Entities
# =========================================================
class DigitalQRPass(Base):
    __tablename__ = "digital_qr_passes"

    pass_id = Column(String(40), primary_key=True)
    member_id = Column(Integer, ForeignKey("users.user_id"), unique=True, nullable=False)
    qr_token = Column(String(80), unique=True, index=True, nullable=False)
    issued_at = Column(DateTime, default=utcnow, nullable=False)

    member = relationship("User", back_populates="qr_pass")


class MembershipPlan(Base):
    __tablename__ = "membership_plans"

    plan_id = Column(Integer, primary_key=True, index=True)
    plan_name = Column(String(80), unique=True, nullable=False)
    duration_days = Column(Integer, nullable=False)
    price = Column(Float, nullable=False)
    max_freeze_days = Column(Integer, default=30, nullable=False)
    included_classes = Column(Integer, default=8, nullable=False)
    perks = Column(String(255), default="", nullable=False)

    subscriptions = relationship("Subscription", back_populates="plan")


class Subscription(Base):
    __tablename__ = "subscriptions"

    subscription_id = Column(Integer, primary_key=True, index=True)
    member_id = Column(Integer, ForeignKey("users.user_id"), nullable=False)
    plan_id = Column(Integer, ForeignKey("membership_plans.plan_id"), nullable=False)
    start_date = Column(Date, nullable=False)
    end_date = Column(Date, nullable=False)
    status = Column(SAEnum(SubscriptionStatus), nullable=False, default=SubscriptionStatus.ACTIVE)

    member = relationship("User", back_populates="subscriptions")
    plan = relationship("MembershipPlan", back_populates="subscriptions")
    payments = relationship("Payment", back_populates="subscription")


class FitnessClass(Base):
    __tablename__ = "fitness_classes"

    class_id = Column(Integer, primary_key=True, index=True)
    title = Column(String(120), nullable=False)
    category = Column(String(60), nullable=False)  # CrossFit, Yoga, Spinning, PT
    trainer_id = Column(Integer, ForeignKey("users.user_id"), nullable=False)
    room_id = Column(Integer, ForeignKey("studio_rooms.room_id"), nullable=False)
    schedule_slot = Column(DateTime, nullable=False)
    max_seats = Column(Integer, nullable=False)
    enrolled_count = Column(Integer, default=0, nullable=False)
    fee = Column(Float, default=0.0, nullable=False)  # 0 = included in plan; >0 = paid add-on
    is_pt_session = Column(Boolean, default=False, nullable=False)

    trainer = relationship("User", foreign_keys=[trainer_id])
    room = relationship("StudioRoom", back_populates="classes")
    bookings = relationship("Booking", back_populates="fitness_class", cascade="all, delete-orphan")


class Booking(Base):
    __tablename__ = "bookings"

    booking_id = Column(Integer, primary_key=True, index=True)
    member_id = Column(Integer, ForeignKey("users.user_id"), nullable=False)
    class_id = Column(Integer, ForeignKey("fitness_classes.class_id"), nullable=False)
    booked_at = Column(DateTime, default=utcnow, nullable=False)
    hold_expires_at = Column(DateTime, nullable=True)
    status = Column(SAEnum(BookingStatus), nullable=False, default=BookingStatus.HELD)
    attendance = Column(SAEnum(AttendanceStatus), nullable=True)
    waitlist_pos = Column(Integer, nullable=True)

    member = relationship("User", back_populates="bookings")
    fitness_class = relationship("FitnessClass", back_populates="bookings")


class AnalyticsReport(Base):
    __tablename__ = "analytics_reports"

    report_id = Column(Integer, primary_key=True, index=True)
    admin_id = Column(Integer, ForeignKey("users.user_id"), nullable=False)
    report_type = Column(String(60), nullable=False)
    generated_at = Column(DateTime, default=utcnow, nullable=False)
    date_range = Column(String(80), nullable=False)
    summary_json = Column(Text, nullable=False)


# =========================================================
# Band 3: Attendance, Payment Polymorphism & Promo Codes
# =========================================================
class AttendanceLog(Base):
    __tablename__ = "attendance_logs"

    log_id = Column(Integer, primary_key=True, index=True)
    member_id = Column(Integer, ForeignKey("users.user_id"), nullable=True)
    gate_id = Column(String(40), ForeignKey("turnstile_gates.gate_id"), nullable=False)
    check_in_time = Column(DateTime, default=utcnow, nullable=False)
    access_method = Column(String(30), nullable=False)  # QR / MANUAL / CHECKOUT
    granted = Column(Boolean, nullable=False)
    reason = Column(String(160), nullable=True)

    member = relationship("User", back_populates="attendance_logs")
    gate = relationship("TurnstileGate", back_populates="attendance_logs")


class PromoCode(Base):
    __tablename__ = "promo_codes"

    code = Column(String(40), primary_key=True)
    discount_pct = Column(Float, nullable=False)
    expiry_date = Column(Date, nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)


class Payment(Base):
    __tablename__ = "payments"

    payment_id = Column(Integer, primary_key=True, index=True)
    member_id = Column(Integer, ForeignKey("users.user_id"), nullable=False)
    subscription_id = Column(Integer, ForeignKey("subscriptions.subscription_id"), nullable=True)
    booking_id = Column(Integer, ForeignKey("bookings.booking_id"), nullable=True)
    payment_type = Column(SAEnum(PaymentMethodType), nullable=False)
    total_amount = Column(Float, nullable=False)
    paid_at = Column(DateTime, default=utcnow, nullable=False)
    receipt_no = Column(String(60), unique=True, nullable=False)

    # Card/E-Wallet fields (encrypted card token per NFR-1.8)
    card_token_enc = Column(Text, nullable=True)
    gateway_ref = Column(String(80), nullable=True)

    # Cash fields
    received_by_desk = Column(String(40), nullable=True)
    cash_tendered = Column(Float, nullable=True)

    promo_code = Column(String(40), ForeignKey("promo_codes.code"), nullable=True)
    status = Column(String(30), default="PAID", nullable=False)

    subscription = relationship("Subscription", back_populates="payments")
    line_items = relationship("PaymentLineItem", back_populates="payment", cascade="all, delete-orphan")


class PaymentLineItem(Base):
    __tablename__ = "payment_line_items"

    item_id = Column(Integer, primary_key=True, index=True)
    payment_id = Column(Integer, ForeignKey("payments.payment_id"), nullable=False)
    description = Column(String(180), nullable=False)
    amount = Column(Float, nullable=False)

    payment = relationship("Payment", back_populates="line_items")


# =========================================================
# Band 4: Facility Structure & External Notifications
# =========================================================
class GymFacility(Base):
    __tablename__ = "gym_facilities"

    facility_id = Column(Integer, primary_key=True, index=True)
    facility_name = Column(String(120), nullable=False)
    max_capacity = Column(Integer, default=50, nullable=False)
    current_occupancy = Column(Integer, default=0, nullable=False)

    rooms = relationship("StudioRoom", back_populates="facility", cascade="all, delete-orphan")
    gates = relationship("TurnstileGate", back_populates="facility", cascade="all, delete-orphan")


class StudioRoom(Base):
    __tablename__ = "studio_rooms"

    room_id = Column(Integer, primary_key=True, index=True)
    facility_id = Column(Integer, ForeignKey("gym_facilities.facility_id"), nullable=False)
    room_name = Column(String(80), nullable=False)
    room_capacity = Column(Integer, nullable=False)

    facility = relationship("GymFacility", back_populates="rooms")
    classes = relationship("FitnessClass", back_populates="room")


class TurnstileGate(Base):
    __tablename__ = "turnstile_gates"

    gate_id = Column(String(40), primary_key=True)
    facility_id = Column(Integer, ForeignKey("gym_facilities.facility_id"), nullable=False)
    is_locked = Column(Boolean, default=True, nullable=False)

    facility = relationship("GymFacility", back_populates="gates")
    attendance_logs = relationship("AttendanceLog", back_populates="gate")


class NotificationLog(Base):
    __tablename__ = "notification_logs"

    notif_id = Column(Integer, primary_key=True, index=True)
    recipient_user_id = Column(Integer, ForeignKey("users.user_id"), nullable=True)
    recipient_contact = Column(String(150), nullable=False)
    channel = Column(String(20), nullable=False)  # SMS / EMAIL / PUSH
    category = Column(String(50), nullable=False)  # RECEIPT / WAITLIST / EXPIRY / SECURITY / SESSION
    message = Column(Text, nullable=False)
    created_at = Column(DateTime, default=utcnow, nullable=False)
