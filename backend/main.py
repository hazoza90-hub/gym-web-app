import json
import time
import uuid
from datetime import datetime, date, timedelta, timezone
from typing import Optional, List

from fastapi import FastAPI, Depends, HTTPException, status, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from database import Base, engine, get_db, create_backup_snapshot
from models import (
    User, UserRole, DigitalQRPass, MembershipPlan, Subscription, SubscriptionStatus,
    GymFacility, StudioRoom, TurnstileGate, AttendanceLog, AttendanceStatus,
    FitnessClass, Booking, BookingStatus, PromoCode, Payment, PaymentLineItem,
    PaymentMethodType, AnalyticsReport, NotificationLog
)
from security import (
    hash_password, verify_password, encrypt_aes256, decrypt_aes256,
    mask_national_id, create_access_token, get_current_user, require_roles
)
from services import (
    generate_qr_base64, PaymentGatewayClient, NotificationService,
    expire_stale_seat_holds, sync_subscription_expiry, get_effective_subscription,
    calc_prorated_upgrade, apply_promo_code, AnalyticsService
)
from seed import seed_database


def utcnow():
    return datetime.now(timezone.utc).replace(tzinfo=None)


# Create tables & seed initial dataset on startup
Base.metadata.create_all(bind=engine)
with Session(engine) as _db:
    seed_database(_db)

app = FastAPI(
    title="Gym & Fitness Membership Manager API",
    description="RESTful API implementing SAD301 SRS (FR-1.1..FR-4.3, NFR-1.1..NFR-3.2, UC-1..UC-7)",
    version="2.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# =========================================================
# Pydantic Request Schemas
# =========================================================
class LoginReq(BaseModel):
    email: str
    password: str


class ChangePasswordReq(BaseModel):
    old_password: str
    new_password: str = Field(min_length=6)


class RegisterMemberReq(BaseModel):
    full_name: str
    email: str
    phone: str
    national_id: str
    emergency_contact: str
    plan_id: int
    password: str = "Gym@123"
    payment_method: PaymentMethodType = PaymentMethodType.CASH
    promo_code: Optional[str] = None
    card_token: Optional[str] = "tok_visa_4242"
    cash_tendered: Optional[float] = None
    simulate_decline: bool = False


class PaySubscriptionReq(BaseModel):
    member_id: Optional[int] = None
    plan_id: int
    payment_method: PaymentMethodType = PaymentMethodType.CARD_EWALLET
    promo_code: Optional[str] = None
    card_token: Optional[str] = "tok_visa_4242"
    cash_tendered: Optional[float] = None
    simulate_decline: bool = False


class FreezeReq(BaseModel):
    days: int = Field(ge=1, le=30)


class CancelReq(BaseModel):
    reason: str = "Member request"


class GateScanReq(BaseModel):
    qr_token: str
    gate_id: str = "GATE-MAIN-01"


class ManualCheckInReq(BaseModel):
    query: str  # Phone number, Member ID, or Email
    gate_id: str = "GATE-MAIN-01"


class GateCheckoutReq(BaseModel):
    member_id: Optional[int] = None
    gate_id: str = "GATE-MAIN-01"


class ScheduleClassReq(BaseModel):
    title: str
    category: str
    trainer_id: Optional[int] = None
    room_id: int
    schedule_slot: datetime
    max_seats: int = Field(ge=1, le=100)
    fee: float = Field(ge=0.0, default=0.0)
    is_pt_session: bool = False
    repeat_weeks: int = Field(ge=1, le=12, default=1)


class HoldBookingReq(BaseModel):
    class_id: int
    promo_code: Optional[str] = None


class ConfirmBookingPaymentReq(BaseModel):
    payment_method: PaymentMethodType = PaymentMethodType.CARD_EWALLET
    promo_code: Optional[str] = None
    card_token: Optional[str] = "tok_visa_4242"
    simulate_decline: bool = False


class WaitlistReq(BaseModel):
    class_id: int


class MarkAttendanceReq(BaseModel):
    booking_id: int
    status: AttendanceStatus


class PlanCreateReq(BaseModel):
    plan_name: str
    duration_days: int = Field(ge=1)
    price: float = Field(ge=0.0)
    max_freeze_days: int = Field(ge=0, le=90, default=30)
    included_classes: int = Field(ge=0, default=8)
    perks: str = ""


class PromoCreateReq(BaseModel):
    code: str
    discount_pct: float = Field(gt=0, le=100)
    expiry_date: date


class FacilityUpdateReq(BaseModel):
    facility_name: Optional[str] = None
    max_capacity: int = Field(ge=1, le=1000)


# =========================================================
# Serializers
# =========================================================
def serialize_user(db: Session, u: User) -> dict:
    sub = get_effective_subscription(db, u.user_id) if u.role == UserRole.MEMBER else None
    nid = decrypt_aes256(u.national_id_enc) if u.national_id_enc else None
    return {
        "user_id": u.user_id,
        "full_name": u.full_name,
        "email": u.email,
        "phone": u.phone,
        "role": u.role.value,
        "national_id_masked": mask_national_id(nid),
        "emergency_contact": u.emergency_contact,
        "freeze_days_used": u.freeze_days_used,
        "freeze_days_remaining": max(0, 30 - u.freeze_days_used),
        "pt_session_balance": u.pt_session_balance,
        "desk_id": u.desk_id,
        "shift_schedule": u.shift_schedule,
        "specialty": u.specialty,
        "certification": u.certification,
        "admin_level": u.admin_level,
        "qr_token": u.qr_pass.qr_token if u.qr_pass else None,
        "subscription": {
            "subscription_id": sub.subscription_id,
            "plan_id": sub.plan_id,
            "plan_name": sub.plan.plan_name if sub.plan else None,
            "plan_price": sub.plan.price if sub.plan else None,
            "start_date": sub.start_date.isoformat(),
            "end_date": sub.end_date.isoformat(),
            "status": sub.status.value,
            "days_remaining": max(0, (sub.end_date - date.today()).days),
        } if sub else None,
    }


# =========================================================
# Health & Demo Info
# =========================================================
@app.get("/api/health")
def health(db: Session = Depends(get_db)):
    fac = db.query(GymFacility).first()
    return {
        "status": "ok",
        "facility": fac.facility_name if fac else "Benha Fit Core Gym",
        "occupancy": fac.current_occupancy if fac else 0,
        "max_capacity": fac.max_capacity if fac else 50,
    }


@app.get("/api/auth/demo-accounts")
def get_demo_accounts(db: Session = Depends(get_db)):
    """Helper endpoint returning demo login emails + roles (no secrets) for presentation."""
    users = db.query(User).order_by(User.user_id).all()
    out = []
    for u in users:
        sub = get_effective_subscription(db, u.user_id) if u.role == UserRole.MEMBER else None
        out.append({
            "user_id": u.user_id,
            "full_name": u.full_name,
            "email": u.email,
            "role": u.role.value,
            "sub_status": sub.status.value if sub else None,
            "qr_token": u.qr_pass.qr_token if u.qr_pass else None,
        })
    return out


# =========================================================
# Authentication & User Shared Operations (User: login, viewProfile, changePassword)
# =========================================================
@app.post("/api/auth/login")
def login(req: LoginReq, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == req.email.strip().lower()).first()
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password.")

    now = utcnow()
    if user.locked_until and user.locked_until > now:
        mins = max(1, int((user.locked_until - now).total_seconds() // 60) + 1)
        raise HTTPException(
            status_code=status.HTTP_423_LOCKED,
            detail=f"Account locked after 3 failed attempts. Try again in {mins} minute(s).",
        )

    if not verify_password(req.password, user.password_hash):
        user.failed_attempts += 1
        if user.failed_attempts >= 3:
            user.locked_until = now + timedelta(minutes=15)
            NotificationService.send_security_alert(
                db, user,
                f"Account locked for 15 minutes after 3 consecutive failed login attempts."
            )
            db.commit()
            raise HTTPException(
                status_code=status.HTTP_423_LOCKED,
                detail="Account locked for 15 minutes after 3 failed login attempts. Security alert sent.",
            )
        db.commit()
        rem = 3 - user.failed_attempts
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Invalid password. {rem} attempt(s) remaining before 15-minute lockout.",
        )

    user.failed_attempts = 0
    user.locked_until = None
    db.commit()

    token = create_access_token(user)
    return {"access_token": token, "token_type": "bearer", "user": serialize_user(db, user)}


@app.get("/api/auth/me")
def view_profile(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return serialize_user(db, current_user)


@app.post("/api/auth/change-password")
def change_password(
    req: ChangePasswordReq,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if not verify_password(req.old_password, current_user.password_hash):
        raise HTTPException(status_code=400, detail="Current password is incorrect.")
    current_user.password_hash = hash_password(req.new_password)
    db.commit()
    return {"message": "Password updated successfully."}


# =========================================================
# Plans, Facility, Rooms, Promo Codes
# =========================================================
@app.get("/api/plans")
def list_plans(db: Session = Depends(get_db)):
    plans = db.query(MembershipPlan).order_by(MembershipPlan.price).all()
    return [
        {
            "plan_id": p.plan_id,
            "plan_name": p.plan_name,
            "duration_days": p.duration_days,
            "price": p.price,
            "max_freeze_days": p.max_freeze_days,
            "included_classes": p.included_classes,
            "perks": p.perks,
        }
        for p in plans
    ]


@app.post("/api/plans")
def create_plan(
    req: PlanCreateReq,
    _: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
):
    if db.query(MembershipPlan).filter(MembershipPlan.plan_name == req.plan_name.strip()).first():
        raise HTTPException(status_code=400, detail="Plan name already exists.")
    p = MembershipPlan(
        plan_name=req.plan_name.strip(),
        duration_days=req.duration_days,
        price=req.price,
        max_freeze_days=req.max_freeze_days,
        included_classes=req.included_classes,
        perks=req.perks,
    )
    db.add(p)
    db.commit()
    db.refresh(p)
    return p


@app.put("/api/plans/{plan_id}")
def update_plan(
    plan_id: int,
    req: PlanCreateReq,
    _: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
):
    p = db.query(MembershipPlan).filter(MembershipPlan.plan_id == plan_id).first()
    if not p:
        raise HTTPException(status_code=404, detail="Plan not found.")
    p.plan_name = req.plan_name.strip()
    p.duration_days = req.duration_days
    p.price = req.price
    p.max_freeze_days = req.max_freeze_days
    p.included_classes = req.included_classes
    p.perks = req.perks
    db.commit()
    return {"message": "Plan updated", "plan_id": p.plan_id}


@app.get("/api/facility")
def get_facility(db: Session = Depends(get_db)):
    fac = db.query(GymFacility).first()
    if not fac:
        raise HTTPException(status_code=404, detail="Facility not initialized")
    return {
        "facility_id": fac.facility_id,
        "facility_name": fac.facility_name,
        "max_capacity": fac.max_capacity,
        "current_occupancy": fac.current_occupancy,
        "rooms": [
            {"room_id": r.room_id, "room_name": r.room_name, "room_capacity": r.room_capacity}
            for r in fac.rooms
        ],
        "gates": [
            {"gate_id": g.gate_id, "is_locked": g.is_locked}
            for g in fac.gates
        ],
    }


@app.put("/api/facility")
def update_facility(
    req: FacilityUpdateReq,
    _: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
):
    fac = db.query(GymFacility).first()
    if not fac:
        raise HTTPException(status_code=404, detail="Facility not found")
    if req.facility_name:
        fac.facility_name = req.facility_name.strip()
    fac.max_capacity = req.max_capacity
    db.commit()
    return {"facility_name": fac.facility_name, "max_capacity": fac.max_capacity, "current_occupancy": fac.current_occupancy}


@app.get("/api/promos")
def list_promos(db: Session = Depends(get_db)):
    promos = db.query(PromoCode).all()
    today = date.today()
    return [
        {
            "code": p.code,
            "discount_pct": p.discount_pct,
            "expiry_date": p.expiry_date.isoformat(),
            "is_active": p.is_active,
            "is_valid_today": p.is_active and p.expiry_date >= today,
        }
        for p in promos
    ]


@app.post("/api/promos")
def create_promo(
    req: PromoCreateReq,
    _: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
):
    code = req.code.strip().upper()
    if db.query(PromoCode).filter(PromoCode.code == code).first():
        raise HTTPException(status_code=400, detail="Promo code already exists.")
    p = PromoCode(code=code, discount_pct=req.discount_pct, expiry_date=req.expiry_date, is_active=True)
    db.add(p)
    db.commit()
    return {"code": p.code, "discount_pct": p.discount_pct, "expiry_date": p.expiry_date.isoformat()}


@app.get("/api/trainers")
def list_trainers(db: Session = Depends(get_db)):
    trainers = db.query(User).filter(User.role == UserRole.TRAINER).all()
    return [
        {"user_id": t.user_id, "full_name": t.full_name, "specialty": t.specialty, "certification": t.certification}
        for t in trainers
    ]


# =========================================================
# UC-3: Member Registration & Digital QR Pass + Member Directory
# =========================================================
@app.get("/api/members")
def list_members(
    search: Optional[str] = None,
    _: User = Depends(require_roles(UserRole.RECEPTIONIST, UserRole.ADMIN, UserRole.TRAINER)),
    db: Session = Depends(get_db),
):
    q = db.query(User).filter(User.role == UserRole.MEMBER)
    members = q.order_by(User.user_id.desc()).all()
    res = [serialize_user(db, m) for m in members]
    if search and search.strip():
        s = search.strip().lower()
        res = [
            m for m in res
            if s in m["full_name"].lower()
            or s in m["phone"].lower()
            or s in m["email"].lower()
            or s == str(m["user_id"])
            or (m["qr_token"] and s in m["qr_token"].lower())
        ]
    return res


@app.post("/api/members/register")
def register_new_member(
    req: RegisterMemberReq,
    staff: User = Depends(require_roles(UserRole.RECEPTIONIST, UserRole.ADMIN)),
    db: Session = Depends(get_db),
):
    """UC-3: Register New Member + «include» Generate Digital QR ID + Initial Payment."""
    email_clean = req.email.strip().lower()
    if db.query(User).filter((User.email == email_clean) | (User.phone == req.phone.strip())).first():
        raise HTTPException(status_code=400, detail="A member with this email or phone number already exists.")

    plan = db.query(MembershipPlan).filter(MembershipPlan.plan_id == req.plan_id).first()
    if not plan:
        raise HTTPException(status_code=404, detail="Selected membership plan not found.")

    final_amt, discount_amt, promo_obj, promo_err = apply_promo_code(db, plan.price, req.promo_code)
    if promo_err:
        raise HTTPException(status_code=400, detail=promo_err)

    gateway_ref = None
    if req.payment_method == PaymentMethodType.CARD_EWALLET:
        ok, gateway_ref, reason = PaymentGatewayClient.authorize_card(
            req.card_token or "tok_visa", final_amt, req.simulate_decline
        )
        if not ok:
            raise HTTPException(status_code=402, detail=reason)

    # Create Member with AES-256 encrypted National ID
    new_member = User(
        full_name=req.full_name.strip(),
        email=email_clean,
        phone=req.phone.strip(),
        password_hash=hash_password(req.password),
        role=UserRole.MEMBER,
        national_id_enc=encrypt_aes256(req.national_id.strip()),
        emergency_contact=req.emergency_contact.strip(),
        freeze_days_used=0,
        pt_session_balance=6 if plan.plan_name.upper() == "VIP" else 0,
    )
    db.add(new_member)
    db.flush()

    # Generate DigitalQRPass («include» Generate digital QR ID)
    qr_token = f"QR-MEM-{1000 + new_member.user_id}-{uuid.uuid4().hex[:4].upper()}"
    qr_pass = DigitalQRPass(
        pass_id=f"PASS-{1000 + new_member.user_id}",
        member_id=new_member.user_id,
        qr_token=qr_token,
    )
    db.add(qr_pass)

    # Activate Subscription
    today = date.today()
    sub = Subscription(
        member_id=new_member.user_id,
        plan_id=plan.plan_id,
        start_date=today,
        end_date=today + timedelta(days=plan.duration_days),
        status=SubscriptionStatus.ACTIVE,
    )
    db.add(sub)
    db.flush()

    # Record Payment & LineItems
    rcp = f"RCP-{today.year}-{uuid.uuid4().hex[:6].upper()}"
    pay = Payment(
        member_id=new_member.user_id,
        subscription_id=sub.subscription_id,
        payment_type=req.payment_method,
        total_amount=final_amt,
        receipt_no=rcp,
        card_token_enc=encrypt_aes256(req.card_token) if req.payment_method == PaymentMethodType.CARD_EWALLET else None,
        gateway_ref=gateway_ref,
        received_by_desk=staff.desk_id or "DESK-01" if req.payment_method == PaymentMethodType.CASH else None,
        cash_tendered=req.cash_tendered or final_amt if req.payment_method == PaymentMethodType.CASH else None,
        promo_code=promo_obj.code if promo_obj else None,
        status="PAID",
    )
    db.add(pay)
    db.flush()
    db.add(PaymentLineItem(payment_id=pay.payment_id, description=f"{plan.plan_name} Subscription", amount=plan.price))
    if discount_amt > 0:
        db.add(PaymentLineItem(payment_id=pay.payment_id, description=f"Promo Discount ({promo_obj.code})", amount=-discount_amt))

    NotificationService.send_digital_receipt(db, new_member, rcp, final_amt, f"{plan.plan_name} Onboarding & QR Pass ({qr_token})")
    db.commit()
    db.refresh(new_member)

    return {
        "member": serialize_user(db, new_member),
        "qr_image": generate_qr_base64(qr_token),
        "receipt_no": rcp,
        "amount_paid": final_amt,
    }


@app.get("/api/members/{member_id}/qr")
def get_member_qr(
    member_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if current_user.role == UserRole.MEMBER and current_user.user_id != member_id:
        raise HTTPException(status_code=403, detail="RBAC Denied: Cannot view another member's QR pass.")
    member = db.query(User).filter(User.user_id == member_id, User.role == UserRole.MEMBER).first()
    if not member or not member.qr_pass:
        raise HTTPException(status_code=404, detail="Digital QR Pass not found.")
    return {
        "pass_id": member.qr_pass.pass_id,
        "qr_token": member.qr_pass.qr_token,
        "issued_at": member.qr_pass.issued_at.isoformat(),
        "qr_image": generate_qr_base64(member.qr_pass.qr_token),
    }


# =========================================================
# UC-4 & UC-6: Subscription Payment / Upgrade / Freeze / Cancel
# =========================================================
@app.post("/api/subscriptions/pay")
def pay_subscription(
    req: PaySubscriptionReq,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """UC-4: Pay Subscription (Card/E-Wallet or Cash, Pro-Rated Upgrade, Promo Code, Digital Receipt)."""
    if current_user.role == UserRole.MEMBER:
        target_member = current_user
        if req.payment_method == PaymentMethodType.CASH:
            raise HTTPException(status_code=403, detail="Cash payments must be collected by Receptionist staff.")
    elif current_user.role in (UserRole.RECEPTIONIST, UserRole.ADMIN):
        if not req.member_id:
            raise HTTPException(status_code=400, detail="member_id is required when staff collects payment.")
        target_member = db.query(User).filter(User.user_id == req.member_id, User.role == UserRole.MEMBER).first()
        if not target_member:
            raise HTTPException(status_code=404, detail="Member not found.")
    else:
        raise HTTPException(status_code=403, detail="Not authorized to pay subscriptions.")

    new_plan = db.query(MembershipPlan).filter(MembershipPlan.plan_id == req.plan_id).first()
    if not new_plan:
        raise HTTPException(status_code=404, detail="Membership plan not found.")

    current_sub = get_effective_subscription(db, target_member.user_id)
    net_after_prorate, credit, days_rem = calc_prorated_upgrade(current_sub, new_plan)
    final_amt, promo_discount, promo_obj, promo_err = apply_promo_code(db, net_after_prorate, req.promo_code)
    if promo_err:
        raise HTTPException(status_code=400, detail=promo_err)

    gateway_ref = None
    if req.payment_method == PaymentMethodType.CARD_EWALLET:
        ok, gateway_ref, reason = PaymentGatewayClient.authorize_card(
            req.card_token or "tok_visa", final_amt, req.simulate_decline
        )
        if not ok:
            raise HTTPException(status_code=402, detail=reason)

    today = date.today()
    # Create or reactivate/upgrade subscription
    if current_sub and current_sub.status in (SubscriptionStatus.EXPIRED, SubscriptionStatus.CANCELLED, SubscriptionStatus.FROZEN):
        current_sub.plan_id = new_plan.plan_id
        current_sub.start_date = today
        current_sub.end_date = today + timedelta(days=new_plan.duration_days)
        current_sub.status = SubscriptionStatus.ACTIVE
        sub = current_sub
    elif current_sub and current_sub.status == SubscriptionStatus.ACTIVE and current_sub.plan_id == new_plan.plan_id:
        # Renewal extension
        current_sub.end_date = current_sub.end_date + timedelta(days=new_plan.duration_days)
        sub = current_sub
    else:
        # Upgrade or brand new subscription
        if current_sub and current_sub.status == SubscriptionStatus.ACTIVE:
            current_sub.status = SubscriptionStatus.CANCELLED
        sub = Subscription(
            member_id=target_member.user_id,
            plan_id=new_plan.plan_id,
            start_date=today,
            end_date=today + timedelta(days=new_plan.duration_days),
            status=SubscriptionStatus.ACTIVE,
        )
        db.add(sub)
        db.flush()

    if new_plan.plan_name.upper() == "VIP":
        target_member.pt_session_balance += 6

    rcp = f"RCP-{today.year}-{uuid.uuid4().hex[:6].upper()}"
    pay = Payment(
        member_id=target_member.user_id,
        subscription_id=sub.subscription_id,
        payment_type=req.payment_method,
        total_amount=final_amt,
        receipt_no=rcp,
        card_token_enc=encrypt_aes256(req.card_token) if req.payment_method == PaymentMethodType.CARD_EWALLET else None,
        gateway_ref=gateway_ref,
        received_by_desk=current_user.desk_id or "DESK-01" if req.payment_method == PaymentMethodType.CASH else None,
        cash_tendered=req.cash_tendered or final_amt if req.payment_method == PaymentMethodType.CASH else None,
        promo_code=promo_obj.code if promo_obj else None,
        status="PAID",
    )
    db.add(pay)
    db.flush()
    db.add(PaymentLineItem(payment_id=pay.payment_id, description=f"{new_plan.plan_name} Plan", amount=new_plan.price))
    if credit > 0:
        db.add(PaymentLineItem(
            payment_id=pay.payment_id,
            description=f"Pro-Rated Upgrade Credit ({days_rem} days left)",
            amount=-credit
        ))
    if promo_discount > 0:
        db.add(PaymentLineItem(
            payment_id=pay.payment_id,
            description=f"Promo Discount ({promo_obj.code})",
            amount=-promo_discount
        ))

    NotificationService.send_digital_receipt(db, target_member, rcp, final_amt, f"{new_plan.plan_name} Subscription")
    db.commit()

    return {
        "message": "Subscription payment completed.",
        "receipt_no": rcp,
        "base_price": new_plan.price,
        "prorated_credit": credit,
        "promo_discount": promo_discount,
        "total_paid": final_amt,
        "member": serialize_user(db, target_member),
    }


@app.post("/api/subscriptions/{sub_id}/freeze")
def freeze_subscription(
    sub_id: int,
    req: FreezeReq,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """UC-6 & FR-1.4: Freeze active subscription up to 30 days/year and extend end_date."""
    sub = db.query(Subscription).filter(Subscription.subscription_id == sub_id).first()
    if not sub:
        raise HTTPException(status_code=404, detail="Subscription not found.")
    if current_user.role == UserRole.MEMBER and sub.member_id != current_user.user_id:
        raise HTTPException(status_code=403, detail="RBAC Denied.")
    if current_user.role == UserRole.TRAINER:
        raise HTTPException(status_code=403, detail="Trainers cannot modify membership lifecycle.")

    sync_subscription_expiry(db)
    if sub.status != SubscriptionStatus.ACTIVE:
        raise HTTPException(status_code=400, detail=f"Only ACTIVE memberships can be frozen (current: {sub.status.value}).")

    member = sub.member
    remaining = max(0, 30 - member.freeze_days_used)
    if req.days > remaining:
        raise HTTPException(
            status_code=400,
            detail=f"Exceeds 30-day annual freeze allowance. You have {remaining} day(s) remaining.",
        )

    member.freeze_days_used += req.days
    sub.status = SubscriptionStatus.FROZEN
    sub.end_date = sub.end_date + timedelta(days=req.days)

    NotificationService.send_lifecycle_notice(
        db, member,
        f"Membership frozen for {req.days} day(s). New expiration date: {sub.end_date.isoformat()}."
    )
    db.commit()
    return {"message": f"Membership frozen for {req.days} days.", "member": serialize_user(db, member)}


@app.post("/api/subscriptions/{sub_id}/unfreeze")
def unfreeze_subscription(
    sub_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    sub = db.query(Subscription).filter(Subscription.subscription_id == sub_id).first()
    if not sub:
        raise HTTPException(status_code=404, detail="Subscription not found.")
    if current_user.role == UserRole.MEMBER and sub.member_id != current_user.user_id:
        raise HTTPException(status_code=403, detail="RBAC Denied.")
    if sub.status != SubscriptionStatus.FROZEN:
        raise HTTPException(status_code=400, detail="Subscription is not FROZEN.")
    sub.status = SubscriptionStatus.ACTIVE
    NotificationService.send_lifecycle_notice(db, sub.member, "Membership reactivated from FROZEN to ACTIVE.")
    db.commit()
    return {"message": "Membership reactivated.", "member": serialize_user(db, sub.member)}


@app.post("/api/subscriptions/{sub_id}/cancel")
def cancel_subscription(
    sub_id: int,
    req: CancelReq,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """UC-6 & FR-1.4: Formal membership cancellation."""
    sub = db.query(Subscription).filter(Subscription.subscription_id == sub_id).first()
    if not sub:
        raise HTTPException(status_code=404, detail="Subscription not found.")
    if current_user.role == UserRole.MEMBER and sub.member_id != current_user.user_id:
        raise HTTPException(status_code=403, detail="RBAC Denied.")
    if current_user.role == UserRole.TRAINER:
        raise HTTPException(status_code=403, detail="Trainers cannot cancel memberships.")
    if sub.status == SubscriptionStatus.CANCELLED:
        raise HTTPException(status_code=400, detail="Subscription is already CANCELLED.")

    sub.status = SubscriptionStatus.CANCELLED
    NotificationService.send_lifecycle_notice(db, sub.member, f"Membership cancelled ({req.reason}).")
    db.commit()
    return {"message": "Membership cancelled.", "member": serialize_user(db, sub.member)}


@app.get("/api/payments/my")
def my_payments(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    q = db.query(Payment)
    if current_user.role == UserRole.MEMBER:
        q = q.filter(Payment.member_id == current_user.user_id)
    payments = q.order_by(Payment.paid_at.desc()).limit(50).all()
    return [
        {
            "payment_id": p.payment_id,
            "member_id": p.member_id,
            "payment_type": p.payment_type.value,
            "total_amount": p.total_amount,
            "paid_at": p.paid_at.isoformat(),
            "receipt_no": p.receipt_no,
            "gateway_ref": p.gateway_ref,
            "promo_code": p.promo_code,
            "status": p.status,
            "line_items": [{"description": li.description, "amount": li.amount} for li in p.line_items],
        }
        for p in payments
    ]


# =========================================================
# UC-2 & FR-2.1..2.3: Gate Access Control & Attendance Logs
# =========================================================
def _process_gate_entry(db: Session, member: User | None, gate_id: str, method: str, t0: float) -> dict:
    gate = db.query(TurnstileGate).filter(TurnstileGate.gate_id == gate_id).first()
    if not gate:
        gate = db.query(TurnstileGate).first()
    fac = db.query(GymFacility).filter(GymFacility.facility_id == gate.facility_id).first()

    if not member:
        gate.is_locked = True
        log = AttendanceLog(member_id=None, gate_id=gate.gate_id, access_method=method, granted=False, reason="Unrecognized QR / Member ID")
        db.add(log)
        db.commit()
        ms = round((time.perf_counter() - t0) * 1000, 2)
        return {
            "granted": False, "signal": "RED", "gate_locked": True,
            "reason": "Invalid or unrecognized QR token / Member ID",
            "can_instant_renew": False, "latency_ms": ms,
            "occupancy": fac.current_occupancy, "max_capacity": fac.max_capacity,
        }

    sub = get_effective_subscription(db, member.user_id)
    sub_status = sub.status if sub else SubscriptionStatus.EXPIRED

    if sub_status != SubscriptionStatus.ACTIVE:
        gate.is_locked = True
        reason = f"Membership is {sub_status.value}"
        log = AttendanceLog(member_id=member.user_id, gate_id=gate.gate_id, access_method=method, granted=False, reason=reason)
        db.add(log)
        db.commit()
        ms = round((time.perf_counter() - t0) * 1000, 2)
        return {
            "granted": False, "signal": "RED", "gate_locked": True,
            "reason": reason,
            "subscription_status": sub_status.value,
            "can_instant_renew": sub_status in (SubscriptionStatus.EXPIRED, SubscriptionStatus.CANCELLED),
            "member": serialize_user(db, member),
            "latency_ms": ms,
            "occupancy": fac.current_occupancy, "max_capacity": fac.max_capacity,
        }

    if fac.current_occupancy >= fac.max_capacity:
        gate.is_locked = True
        reason = f"Facility at Maximum Safety Capacity ({fac.current_occupancy}/{fac.max_capacity})"
        log = AttendanceLog(member_id=member.user_id, gate_id=gate.gate_id, access_method=method, granted=False, reason=reason)
        db.add(log)
        db.commit()
        ms = round((time.perf_counter() - t0) * 1000, 2)
        return {
            "granted": False, "signal": "RED", "gate_locked": True,
            "reason": reason,
            "subscription_status": sub_status.value,
            "can_instant_renew": False,
            "member": serialize_user(db, member),
            "latency_ms": ms,
            "occupancy": fac.current_occupancy, "max_capacity": fac.max_capacity,
        }

    # Granted! Unlock gate, increment occupancy, log attendance, check scheduled PT auto-deduction (FR-3.3)
    gate.is_locked = False
    fac.current_occupancy += 1
    pt_deducted = False

    # Check if member has a confirmed PT class booked and unmarked -> auto deduct 1 PT session (Figure 5.1 / FR-3.3)
    pt_booking = (
        db.query(Booking)
        .join(FitnessClass, Booking.class_id == FitnessClass.class_id)
        .filter(
            Booking.member_id == member.user_id,
            Booking.status == BookingStatus.CONFIRMED,
            Booking.attendance == None,
            FitnessClass.is_pt_session == True,
        )
        .first()
    )
    if pt_booking and member.pt_session_balance > 0:
        member.pt_session_balance -= 1
        pt_booking.attendance = AttendanceStatus.PRESENT
        pt_deducted = True

    log = AttendanceLog(
        member_id=member.user_id, gate_id=gate.gate_id, access_method=method,
        granted=True, reason="Access Granted" + (" + 1 PT Session Auto-Deducted" if pt_deducted else "")
    )
    db.add(log)
    db.commit()
    ms = round((time.perf_counter() - t0) * 1000, 2)
    return {
        "granted": True, "signal": "GREEN", "gate_locked": False,
        "reason": log.reason,
        "pt_deducted": pt_deducted,
        "subscription_status": sub_status.value,
        "member": serialize_user(db, member),
        "latency_ms": ms,
        "occupancy": fac.current_occupancy, "max_capacity": fac.max_capacity,
    }


@app.post("/api/gate/scan")
def gate_scan(req: GateScanReq, db: Session = Depends(get_db)):
    """UC-2 & FR-2.1: Turnstile QR scan validation (< 1.0s)."""
    t0 = time.perf_counter()
    qr = db.query(DigitalQRPass).filter(DigitalQRPass.qr_token == req.qr_token.strip()).first()
    member = qr.member if qr else None
    return _process_gate_entry(db, member, req.gate_id, "QR", t0)


@app.post("/api/gate/manual-checkin")
def manual_checkin(
    req: ManualCheckInReq,
    _: User = Depends(require_roles(UserRole.RECEPTIONIST, UserRole.ADMIN)),
    db: Session = Depends(get_db),
):
    """FR-2.2 & NFR-1.1: Receptionist manual override check-in by Phone, ID, Email, or QR token."""
    t0 = time.perf_counter()
    q = req.query.strip()
    member = None
    if q.isdigit():
        member = db.query(User).filter(User.user_id == int(q), User.role == UserRole.MEMBER).first()
    if not member:
        member = db.query(User).filter(
            User.role == UserRole.MEMBER,
            (User.phone == q) | (User.email == q.lower())
        ).first()
    if not member:
        qr = db.query(DigitalQRPass).filter(DigitalQRPass.qr_token == q).first()
        member = qr.member if qr else None
    return _process_gate_entry(db, member, req.gate_id, "MANUAL", t0)


@app.post("/api/gate/checkout")
def gate_checkout(req: GateCheckoutReq, db: Session = Depends(get_db)):
    fac = db.query(GymFacility).first()
    if fac and fac.current_occupancy > 0:
        fac.current_occupancy -= 1
    if req.member_id:
        db.add(AttendanceLog(
            member_id=req.member_id, gate_id=req.gate_id,
            access_method="CHECKOUT", granted=True, reason="Member exited facility"
        ))
    db.commit()
    return {"occupancy": fac.current_occupancy if fac else 0, "max_capacity": fac.max_capacity if fac else 50}


@app.get("/api/gate/logs")
def get_gate_logs(
    limit: int = 30,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(AttendanceLog)
    if current_user.role == UserRole.MEMBER:
        q = q.filter(AttendanceLog.member_id == current_user.user_id)
    logs = q.order_by(AttendanceLog.check_in_time.desc()).limit(limit).all()
    return [
        {
            "log_id": l.log_id,
            "member_id": l.member_id,
            "member_name": l.member.full_name if l.member else "Unknown",
            "gate_id": l.gate_id,
            "check_in_time": l.check_in_time.isoformat(),
            "access_method": l.access_method,
            "granted": l.granted,
            "reason": l.reason,
        }
        for l in logs
    ]


# =========================================================
# UC-1 & UC-5: Fitness Class Scheduling, Booking, Payment Rollback, Waitlist & Roster Loop
# =========================================================
@app.get("/api/classes")
def list_classes(db: Session = Depends(get_db)):
    expire_stale_seat_holds(db)
    classes = db.query(FitnessClass).order_by(FitnessClass.schedule_slot).all()
    out = []
    for c in classes:
        active_holds = (
            db.query(Booking)
            .filter(Booking.class_id == c.class_id, Booking.status == BookingStatus.HELD)
            .count()
        )
        waitlist_count = (
            db.query(Booking)
            .filter(Booking.class_id == c.class_id, Booking.status == BookingStatus.WAITLISTED)
            .count()
        )
        seats_taken = c.enrolled_count + active_holds
        out.append({
            "class_id": c.class_id,
            "title": c.title,
            "category": c.category,
            "trainer_id": c.trainer_id,
            "trainer_name": c.trainer.full_name if c.trainer else "Coach",
            "room_id": c.room_id,
            "room_name": c.room.room_name if c.room else "Studio",
            "schedule_slot": c.schedule_slot.isoformat(),
            "max_seats": c.max_seats,
            "enrolled_count": c.enrolled_count,
            "active_holds": active_holds,
            "seats_remaining": max(0, c.max_seats - seats_taken),
            "is_full": seats_taken >= c.max_seats,
            "waitlist_count": waitlist_count,
            "fee": c.fee,
            "is_pt_session": c.is_pt_session,
        })
    return out


@app.post("/api/classes")
def schedule_class(
    req: ScheduleClassReq,
    actor: User = Depends(require_roles(UserRole.TRAINER, UserRole.ADMIN)),
    db: Session = Depends(get_db),
):
    """UC-5 & FR-3.1: Schedule Fitness Class with past-date, room-capacity, and conflict validation."""
    trainer_id = req.trainer_id if (actor.role == UserRole.ADMIN and req.trainer_id) else actor.user_id
    trainer = db.query(User).filter(User.user_id == trainer_id, User.role == UserRole.TRAINER).first()
    if not trainer:
        raise HTTPException(status_code=404, detail="Assigned Fitness Trainer not found.")

    room = db.query(StudioRoom).filter(StudioRoom.room_id == req.room_id).first()
    if not room:
        raise HTTPException(status_code=404, detail="Studio Room not found.")

    slot_naive = req.schedule_slot.replace(tzinfo=None)
    if slot_naive < utcnow() - timedelta(minutes=5):
        raise HTTPException(status_code=400, detail="Schedule date/time cannot be in the past.")
    if req.max_seats > room.room_capacity:
        raise HTTPException(
            status_code=400,
            detail=f"Requested seats ({req.max_seats}) exceed {room.room_name} safety limit ({room.room_capacity}).",
        )

    created = []
    for w in range(req.repeat_weeks):
        slot_w = slot_naive + timedelta(weeks=w)
        win_start = slot_w - timedelta(minutes=59)
        win_end = slot_w + timedelta(minutes=59)
        conflict_room = (
            db.query(FitnessClass)
            .filter(
                FitnessClass.room_id == room.room_id,
                FitnessClass.schedule_slot >= win_start,
                FitnessClass.schedule_slot <= win_end,
            )
            .first()
        )
        if conflict_room:
            raise HTTPException(
                status_code=409,
                detail=f"Room conflict: {room.room_name} is already booked for '{conflict_room.title}' at {conflict_room.schedule_slot.isoformat()}.",
            )
        conflict_trainer = (
            db.query(FitnessClass)
            .filter(
                FitnessClass.trainer_id == trainer.user_id,
                FitnessClass.schedule_slot >= win_start,
                FitnessClass.schedule_slot <= win_end,
            )
            .first()
        )
        if conflict_trainer:
            raise HTTPException(
                status_code=409,
                detail=f"Trainer conflict: {trainer.full_name} is already teaching '{conflict_trainer.title}' at {conflict_trainer.schedule_slot.isoformat()}.",
            )
        fc = FitnessClass(
            title=req.title.strip(),
            category=req.category.strip(),
            trainer_id=trainer.user_id,
            room_id=room.room_id,
            schedule_slot=slot_w,
            max_seats=req.max_seats,
            enrolled_count=0,
            fee=req.fee,
            is_pt_session=req.is_pt_session,
        )
        db.add(fc)
        created.append(fc)

    db.commit()
    return {"message": f"Scheduled {len(created)} fitness class session(s).", "count": len(created)}


@app.post("/api/bookings/hold")
def hold_class_seat(
    req: HoldBookingReq,
    member: User = Depends(require_roles(UserRole.MEMBER)),
    db: Session = Depends(get_db),
):
    """UC-1 & Figure 7.3: Check active plan + seat availability -> place 5-minute HELD booking."""
    expire_stale_seat_holds(db)
    sub = get_effective_subscription(db, member.user_id)
    if not sub or sub.status != SubscriptionStatus.ACTIVE:
        st = sub.status.value if sub else "EXPIRED"
        raise HTTPException(status_code=400, detail=f"An ACTIVE subscription is required to book classes (current: {st}).")

    fc = db.query(FitnessClass).filter(FitnessClass.class_id == req.class_id).first()
    if not fc:
        raise HTTPException(status_code=404, detail="Fitness class not found.")

    existing = (
        db.query(Booking)
        .filter(
            Booking.member_id == member.user_id,
            Booking.class_id == fc.class_id,
            Booking.status.in_([BookingStatus.CONFIRMED, BookingStatus.HELD, BookingStatus.WAITLISTED]),
        )
        .first()
    )
    if existing:
        raise HTTPException(status_code=400, detail=f"You already have a {existing.status.value} booking for this class.")

    active_holds = db.query(Booking).filter(Booking.class_id == fc.class_id, Booking.status == BookingStatus.HELD).count()
    if (fc.enrolled_count + active_holds) >= fc.max_seats:
        return {"is_full": True, "message": "Class is currently full. You may join the priority waitlist."}

    final_amt, discount_amt, promo_obj, promo_err = apply_promo_code(db, fc.fee, req.promo_code)
    if promo_err:
        raise HTTPException(status_code=400, detail=promo_err)

    b = Booking(
        member_id=member.user_id,
        class_id=fc.class_id,
        status=BookingStatus.HELD,
        hold_expires_at=utcnow() + timedelta(minutes=5),
    )
    db.add(b)
    db.commit()
    db.refresh(b)

    return {
        "is_full": False,
        "booking_id": b.booking_id,
        "status": b.status.value,
        "hold_expires_at": b.hold_expires_at.isoformat(),
        "class_title": fc.title,
        "base_fee": fc.fee,
        "promo_discount": discount_amt,
        "amount_due": final_amt,
    }


@app.post("/api/bookings/{booking_id}/confirm-payment")
def confirm_booking_payment(
    booking_id: int,
    req: ConfirmBookingPaymentReq,
    member: User = Depends(require_roles(UserRole.MEMBER)),
    db: Session = Depends(get_db),
):
    """UC-1, UC-4 & Figure 7.3: Confirm HELD booking -> Payment Gateway -> CONFIRMED or Rollback CANCELLED."""
    expire_stale_seat_holds(db)
    b = db.query(Booking).filter(Booking.booking_id == booking_id, Booking.member_id == member.user_id).first()
    if not b:
        raise HTTPException(status_code=404, detail="Booking not found.")
    if b.status != BookingStatus.HELD:
        raise HTTPException(status_code=400, detail=f"Booking hold is no longer active (status: {b.status.value}).")

    fc = b.fitness_class
    final_amt, discount_amt, promo_obj, promo_err = apply_promo_code(db, fc.fee, req.promo_code)
    if promo_err:
        raise HTTPException(status_code=400, detail=promo_err)

    if final_amt > 0:
        ok, gw_ref, reason = PaymentGatewayClient.authorize_card(
            req.card_token or "tok_visa", final_amt, req.simulate_decline
        )
        if not ok:
            # Transactional Rollback (Figure 5.2 & Figure 7.3): release 5-min hold!
            b.status = BookingStatus.CANCELLED
            b.hold_expires_at = None
            db.commit()
            return {
                "confirmed": False,
                "rolled_back": True,
                "booking_status": b.status.value,
                "reason": reason,
            }

        rcp = f"RCP-{date.today().year}-{uuid.uuid4().hex[:6].upper()}"
        pay = Payment(
            member_id=member.user_id,
            booking_id=b.booking_id,
            payment_type=req.payment_method,
            total_amount=final_amt,
            receipt_no=rcp,
            card_token_enc=encrypt_aes256(req.card_token),
            gateway_ref=gw_ref,
            promo_code=promo_obj.code if promo_obj else None,
            status="PAID",
        )
        db.add(pay)
        db.flush()
        db.add(PaymentLineItem(payment_id=pay.payment_id, description=f"Class Add-On: {fc.title}", amount=fc.fee))
        if discount_amt > 0:
            db.add(PaymentLineItem(payment_id=pay.payment_id, description=f"Promo ({promo_obj.code})", amount=-discount_amt))
        NotificationService.send_digital_receipt(db, member, rcp, final_amt, f"Class Booking: {fc.title}")
    else:
        rcp = f"INCLUDED-{b.booking_id}"
        NotificationService.send_digital_receipt(db, member, rcp, 0.0, f"Class Booking (Included in Plan): {fc.title}")

    b.status = BookingStatus.CONFIRMED
    b.hold_expires_at = None
    fc.enrolled_count += 1
    db.commit()

    return {
        "confirmed": True,
        "rolled_back": False,
        "booking_id": b.booking_id,
        "booking_status": b.status.value,
        "receipt_no": rcp,
        "amount_paid": final_amt,
    }


@app.post("/api/bookings/waitlist")
def join_waitlist(
    req: WaitlistReq,
    member: User = Depends(require_roles(UserRole.MEMBER)),
    db: Session = Depends(get_db),
):
    fc = db.query(FitnessClass).filter(FitnessClass.class_id == req.class_id).first()
    if not fc:
        raise HTTPException(status_code=404, detail="Class not found.")
    existing = (
        db.query(Booking)
        .filter(
            Booking.member_id == member.user_id,
            Booking.class_id == fc.class_id,
            Booking.status.in_([BookingStatus.CONFIRMED, BookingStatus.WAITLISTED]),
        )
        .first()
    )
    if existing:
        raise HTTPException(status_code=400, detail=f"Already {existing.status.value} for this class.")

    current_wait = db.query(Booking).filter(Booking.class_id == fc.class_id, Booking.status == BookingStatus.WAITLISTED).count()
    pos = current_wait + 1
    b = Booking(
        member_id=member.user_id,
        class_id=fc.class_id,
        status=BookingStatus.WAITLISTED,
        waitlist_pos=pos,
    )
    db.add(b)
    NotificationService.send_waitlist_alert(db, member, fc.title, pos)
    db.commit()
    return {"booking_id": b.booking_id, "status": b.status.value, "waitlist_pos": pos}


@app.post("/api/bookings/{booking_id}/cancel")
def cancel_booking(
    booking_id: int,
    member: User = Depends(require_roles(UserRole.MEMBER)),
    db: Session = Depends(get_db),
):
    b = db.query(Booking).filter(Booking.booking_id == booking_id, Booking.member_id == member.user_id).first()
    if not b:
        raise HTTPException(status_code=404, detail="Booking not found.")
    if b.status == BookingStatus.CONFIRMED and b.fitness_class.enrolled_count > 0:
        b.fitness_class.enrolled_count -= 1
    b.status = BookingStatus.CANCELLED
    b.hold_expires_at = None
    db.commit()
    return {"message": "Booking cancelled."}


@app.get("/api/bookings/my")
def my_bookings(member: User = Depends(require_roles(UserRole.MEMBER)), db: Session = Depends(get_db)):
    expire_stale_seat_holds(db)
    rows = db.query(Booking).filter(Booking.member_id == member.user_id).order_by(Booking.booked_at.desc()).all()
    return [
        {
            "booking_id": b.booking_id,
            "class_id": b.class_id,
            "class_title": b.fitness_class.title,
            "category": b.fitness_class.category,
            "schedule_slot": b.fitness_class.schedule_slot.isoformat(),
            "trainer_name": b.fitness_class.trainer.full_name if b.fitness_class.trainer else "Coach",
            "room_name": b.fitness_class.room.room_name if b.fitness_class.room else "Studio",
            "status": b.status.value,
            "attendance": b.attendance.value if b.attendance else None,
            "waitlist_pos": b.waitlist_pos,
        }
        for b in rows
    ]


# =========================================================
# Trainer Roster & PT Deduction Loop (Figure 7.4 & FR-3.3)
# =========================================================
@app.get("/api/classes/{class_id}/roster")
def get_class_roster(
    class_id: int,
    _: User = Depends(require_roles(UserRole.TRAINER, UserRole.ADMIN)),
    db: Session = Depends(get_db),
):
    fc = db.query(FitnessClass).filter(FitnessClass.class_id == class_id).first()
    if not fc:
        raise HTTPException(status_code=404, detail="Class not found.")
    bookings = (
        db.query(Booking)
        .filter(Booking.class_id == class_id, Booking.status == BookingStatus.CONFIRMED)
        .all()
    )
    return {
        "class_id": fc.class_id,
        "title": fc.title,
        "is_pt_session": fc.is_pt_session,
        "roster": [
            {
                "booking_id": b.booking_id,
                "member_id": b.member.user_id,
                "member_name": b.member.full_name,
                "phone": b.member.phone,
                "pt_session_balance": b.member.pt_session_balance,
                "attendance": b.attendance.value if b.attendance else None,
            }
            for b in bookings
        ],
    }


@app.post("/api/classes/{class_id}/attendance")
def mark_roster_attendance(
    class_id: int,
    req: MarkAttendanceReq,
    _: User = Depends(require_roles(UserRole.TRAINER, UserRole.ADMIN)),
    db: Session = Depends(get_db),
):
    """Figure 7.4 & FR-3.3: Mark member PRESENT/ABSENT and auto-deduct 1 PT session if applicable."""
    fc = db.query(FitnessClass).filter(FitnessClass.class_id == class_id).first()
    if not fc:
        raise HTTPException(status_code=404, detail="Class not found.")
    b = db.query(Booking).filter(Booking.booking_id == req.booking_id, Booking.class_id == class_id).first()
    if not b:
        raise HTTPException(status_code=404, detail="Booking not found in this class roster.")

    prev_att = b.attendance
    b.attendance = req.status
    pt_deducted = False
    warning = None

    if req.status == AttendanceStatus.PRESENT and fc.is_pt_session and prev_att != AttendanceStatus.PRESENT:
        if b.member.pt_session_balance > 0:
            b.member.pt_session_balance -= 1
            pt_deducted = True
        else:
            warning = "Member PT balance is 0 (marked PRESENT without PT deduction)."

    db.commit()
    return {
        "booking_id": b.booking_id,
        "attendance": b.attendance.value,
        "pt_deducted": pt_deducted,
        "remaining_pt": b.member.pt_session_balance,
        "warning": warning,
    }


@app.post("/api/classes/{class_id}/finish")
def finish_class_session(
    class_id: int,
    actor: User = Depends(require_roles(UserRole.TRAINER, UserRole.ADMIN)),
    db: Session = Depends(get_db),
):
    fc = db.query(FitnessClass).filter(FitnessClass.class_id == class_id).first()
    if not fc:
        raise HTTPException(status_code=404, detail="Class not found.")
    confirmed = db.query(Booking).filter(Booking.class_id == class_id, Booking.status == BookingStatus.CONFIRMED).all()
    present_cnt = sum(1 for b in confirmed if b.attendance == AttendanceStatus.PRESENT)
    absent_cnt = sum(1 for b in confirmed if b.attendance != AttendanceStatus.PRESENT)
    NotificationService.send_session_summary(db, actor, fc, present_cnt, absent_cnt)
    db.commit()
    return {"message": f"Session finalized. Summary sent ({present_cnt} Present, {absent_cnt} Absent/Unmarked)."}


# =========================================================
# UC-7, FR-4.2, NFR-1.7, NFR-1.10: Analytics, Alerts & Backups
# =========================================================
@app.get("/api/reports/analytics")
def get_analytics(
    report_type: str = Query("ALL"),
    date_range: str = Query("Last 30 Days"),
    admin: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
):
    t0 = time.perf_counter()
    metrics = AnalyticsService.compile_metrics(db, report_type=report_type, date_range=date_range)
    rep = AnalyticsReport(
        admin_id=admin.user_id,
        report_type=report_type,
        date_range=date_range,
        summary_json=json.dumps({"total_revenue_egp": metrics["total_revenue_egp"], "checkins": metrics["total_checkins_granted"]}),
    )
    db.add(rep)
    db.commit()
    metrics["latency_ms"] = round((time.perf_counter() - t0) * 1000, 2)
    return metrics


@app.get("/api/reports/export/pdf")
def export_analytics_pdf(
    _: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
):
    metrics = AnalyticsService.compile_metrics(db)
    pdf_bytes = AnalyticsService.export_pdf(metrics)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": "attachment; filename=Gym_Analytics_Report.pdf"},
    )


@app.get("/api/reports/export/csv")
def export_analytics_csv(
    _: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
):
    metrics = AnalyticsService.compile_metrics(db)
    csv_text = AnalyticsService.export_csv(metrics)
    return Response(
        content=csv_text,
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=Gym_Analytics_Report.csv"},
    )


@app.post("/api/notifications/trigger-expiry-alerts")
def trigger_expiry_alerts(
    _: User = Depends(require_roles(UserRole.ADMIN, UserRole.RECEPTIONIST)),
    db: Session = Depends(get_db),
):
    """FR-4.2: Automated 7-day and 3-day expiration alerts."""
    sent = NotificationService.trigger_expiration_alerts(db)
    return {"alerts_triggered": len(sent), "details": sent}


@app.get("/api/notifications")
def list_notifications(
    channel: Optional[str] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(NotificationLog)
    if current_user.role == UserRole.MEMBER:
        q = q.filter(NotificationLog.recipient_user_id == current_user.user_id)
    if channel and channel != "ALL":
        q = q.filter(NotificationLog.channel == channel.upper())
    rows = q.order_by(NotificationLog.created_at.desc()).limit(60).all()
    return [
        {
            "notif_id": n.notif_id,
            "recipient_contact": n.recipient_contact,
            "channel": n.channel,
            "category": n.category,
            "message": n.message,
            "created_at": n.created_at.isoformat(),
        }
        for n in rows
    ]


@app.post("/api/admin/backup")
def run_cloud_backup(
    _: User = Depends(require_roles(UserRole.ADMIN)),
):
    """NFR-1.7: Trigger database backup snapshot."""
    snap = create_backup_snapshot()
    return {
        "message": "Database backup snapshot completed with zero disruption.",
        "filename": snap["filename"],
        "size_bytes": snap["size_bytes"],
        "created_at": snap["created_at"],
    }
