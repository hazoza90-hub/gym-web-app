import io
import csv
import json
import uuid
import base64
from datetime import datetime, date, timedelta, timezone
import qrcode
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from sqlalchemy.orm import Session

from models import (
    User, UserRole, Subscription, SubscriptionStatus, MembershipPlan,
    Booking, BookingStatus, AttendanceLog, AttendanceStatus,
    Payment, PaymentLineItem, PaymentMethodType, PromoCode,
    NotificationLog, FitnessClass, GymFacility
)


def utcnow():
    return datetime.now(timezone.utc).replace(tzinfo=None)


def generate_qr_base64(qr_token: str) -> str:
    """FR-1.3: Generate scannable QR Code PNG encoded as data URI."""
    qr = qrcode.QRCode(version=2, box_size=8, border=2)
    qr.add_data(qr_token)
    qr.make(fit=True)
    img = qr.make_image(fill_color="#0F2A6B", back_color="#FFFFFF")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    b64 = base64.b64encode(buf.getvalue()).decode("ascii")
    return f"data:image/png;base64,{b64}"


class PaymentGatewayClient:
    """External Payment Gateway Adapter (Context Model & Class Diagram «service»)."""
    endpoint_url = "https://sandbox-gateway.benhafit.local/v1/authorize"

    @staticmethod
    def authorize_card(card_token: str, amount: float, simulate_decline: bool = False) -> tuple[bool, str | None, str]:
        if simulate_decline or (card_token and "DECLINE" in card_token.upper()):
            return False, None, "Card issuer declined authorization (Insufficient funds / Sandbox Decline)"
        if amount < 0:
            return False, None, "Invalid negative payment amount"
        ref = f"GW-{uuid.uuid4().hex[:10].upper()}"
        return True, ref, "Approved"


class NotificationService:
    """External SMS & Email Notification Gateway (Context Model & Class Diagram «service»)."""

    @staticmethod
    def _log(db: Session, user_id: int | None, contact: str, channel: str, category: str, message: str):
        n = NotificationLog(
            recipient_user_id=user_id,
            recipient_contact=contact,
            channel=channel,
            category=category,
            message=message,
        )
        db.add(n)
        return n

    @staticmethod
    def send_digital_receipt(db: Session, user: User, receipt_no: str, amount: float, item_desc: str):
        msg = (
            f"Digital Receipt {receipt_no}: Paid {amount:.2f} EGP for {item_desc}. "
            f"Thank you for training with Benha Fit Gym!"
        )
        NotificationService._log(db, user.user_id, user.email, "EMAIL", "RECEIPT", msg)
        NotificationService._log(db, user.user_id, user.phone, "SMS", "RECEIPT", msg)

    @staticmethod
    def send_waitlist_alert(db: Session, user: User, class_title: str, pos: int):
        msg = f"Waitlist Confirmed: '{class_title}' is currently full. You are #{pos} on the priority waitlist."
        NotificationService._log(db, user.user_id, user.phone, "PUSH", "WAITLIST", msg)

    @staticmethod
    def send_session_summary(db: Session, trainer: User, fitness_class: FitnessClass, present_count: int, absent_count: int):
        msg = (
            f"Session Summary for '{fitness_class.title}': "
            f"{present_count} Present, {absent_count} Absent. Roster finalized."
        )
        NotificationService._log(db, trainer.user_id, trainer.email, "EMAIL", "SESSION", msg)

    @staticmethod
    def send_security_alert(db: Session, user: User, reason: str):
        msg = f"Security Alert: {reason}"
        NotificationService._log(db, user.user_id, user.email, "EMAIL", "SECURITY", msg)

    @staticmethod
    def send_lifecycle_notice(db: Session, user: User, action_desc: str):
        msg = f"Membership Update: {action_desc}"
        NotificationService._log(db, user.user_id, user.email, "EMAIL", "LIFECYCLE", msg)
        NotificationService._log(db, user.user_id, user.phone, "SMS", "LIFECYCLE", msg)

    @staticmethod
    def trigger_expiration_alerts(db: Session) -> list[dict]:
        """FR-4.2: Trigger automated renewal alerts via SMS/Email 7 days and 3 days before expiration."""
        today = date.today()
        active_subs = db.query(Subscription).filter(Subscription.status == SubscriptionStatus.ACTIVE).all()
        sent = []
        for sub in active_subs:
            days_left = (sub.end_date - today).days
            if days_left in (7, 3) or (0 <= days_left <= 7):
                user = db.query(User).filter(User.user_id == sub.member_id).first()
                plan = db.query(MembershipPlan).filter(MembershipPlan.plan_id == sub.plan_id).first()
                if not user or not plan:
                    continue
                tag = "3-DAY URGENT" if days_left <= 3 else "7-DAY REMINDER"
                msg = (
                    f"[{tag}] Hi {user.full_name}, your {plan.plan_name} membership expires in "
                    f"{days_left} day(s) on {sub.end_date.isoformat()}. Renew early to avoid gate interruption."
                )
                NotificationService._log(db, user.user_id, user.phone, "SMS", "EXPIRY", msg)
                NotificationService._log(db, user.user_id, user.email, "EMAIL", "EXPIRY", msg)
                sent.append({
                    "member_id": user.user_id,
                    "member_name": user.full_name,
                    "plan_name": plan.plan_name,
                    "days_left": days_left,
                    "tag": tag,
                })
        db.commit()
        return sent


def expire_stale_seat_holds(db: Session):
    """Releases expired 5-minute HELD class bookings automatically."""
    now = utcnow()
    stale = (
        db.query(Booking)
        .filter(
            Booking.status == BookingStatus.HELD,
            Booking.hold_expires_at != None,
            Booking.hold_expires_at < now,
        )
        .all()
    )
    if stale:
        for b in stale:
            b.status = BookingStatus.CANCELLED
        db.commit()


def sync_subscription_expiry(db: Session):
    """Ensures active subscriptions past end_date reflect EXPIRED status."""
    today = date.today()
    expired_subs = (
        db.query(Subscription)
        .filter(Subscription.status == SubscriptionStatus.ACTIVE, Subscription.end_date < today)
        .all()
    )
    if expired_subs:
        for s in expired_subs:
            s.status = SubscriptionStatus.EXPIRED
        db.commit()


def get_effective_subscription(db: Session, member_id: int) -> Subscription | None:
    sync_subscription_expiry(db)
    return (
        db.query(Subscription)
        .filter(Subscription.member_id == member_id)
        .order_by(Subscription.subscription_id.desc())
        .first()
    )


def calc_prorated_upgrade(current_sub: Subscription | None, new_plan: MembershipPlan) -> tuple[float, float, int]:
    """FR-4.3: Calculate pro-rated credit from remaining days on current active subscription."""
    if not current_sub or current_sub.status != SubscriptionStatus.ACTIVE:
        return new_plan.price, 0.0, 0
    old_plan = current_sub.plan
    if not old_plan or new_plan.plan_id == old_plan.plan_id:
        return new_plan.price, 0.0, 0
    today = date.today()
    days_remaining = max(0, (current_sub.end_date - today).days)
    if days_remaining <= 0 or old_plan.duration_days <= 0:
        return new_plan.price, 0.0, 0
    daily_rate = old_plan.price / old_plan.duration_days
    credit = round(min(new_plan.price * 0.9, days_remaining * daily_rate), 2)
    net_due = round(max(0.0, new_plan.price - credit), 2)
    return net_due, credit, days_remaining


def apply_promo_code(db: Session, base_amount: float, code_str: str | None) -> tuple[float, float, PromoCode | None, str | None]:
    """FR-4.3: Validate promo code and return (final_amount, discount_amount, promo_obj, error_msg)."""
    if not code_str or not code_str.strip():
        return round(base_amount, 2), 0.0, None, None
    clean = code_str.strip().upper()
    promo = db.query(PromoCode).filter(PromoCode.code == clean).first()
    if not promo or not promo.is_active:
        return round(base_amount, 2), 0.0, None, f"Promo code '{clean}' is invalid or inactive."
    if promo.expiry_date < date.today():
        return round(base_amount, 2), 0.0, None, f"Promo code '{clean}' expired on {promo.expiry_date.isoformat()}."
    discount = round(base_amount * (promo.discount_pct / 100.0), 2)
    final_amt = round(max(0.0, base_amount - discount), 2)
    return final_amt, discount, promo, None


class AnalyticsService:
    """UC-7 & NFR-1.10: Revenue, Attendance Heatmap & Member Churn Prediction."""

    @staticmethod
    def compile_metrics(db: Session, report_type: str = "ALL", date_range: str = "Last 30 Days") -> dict:
        sync_subscription_expiry(db)
        payments = db.query(Payment).filter(Payment.status == "PAID").all()
        total_revenue = round(sum(p.total_amount for p in payments), 2)

        rev_by_method = {"CARD_EWALLET": 0.0, "CASH": 0.0}
        for p in payments:
            key = p.payment_type.value
            rev_by_method[key] = round(rev_by_method.get(key, 0.0) + p.total_amount, 2)

        # Revenue by plan
        rev_by_plan = {}
        for p in payments:
            if p.subscription_id and p.subscription and p.subscription.plan:
                pname = p.subscription.plan.plan_name
            else:
                pname = "Class / PT Add-On"
            rev_by_plan[pname] = round(rev_by_plan.get(pname, 0.0) + p.total_amount, 2)

        # Attendance Heatmap (Day x Hour buckets)
        days = ["Sat", "Sun", "Mon", "Tue", "Wed", "Thu", "Fri"]
        slots = ["06-09", "09-12", "12-15", "15-18", "18-21", "21-24"]
        heatmap = {d: {s: 0 for s in slots} for d in days}
        logs = db.query(AttendanceLog).filter(AttendanceLog.granted == True).all()
        for lg in logs:
            if lg.access_method == "CHECKOUT":
                continue
            wd = lg.check_in_time.strftime("%a")
            if wd not in heatmap:
                wd = "Sat"
            hr = lg.check_in_time.hour
            if hr < 9:
                slot = "06-09"
            elif hr < 12:
                slot = "09-12"
            elif hr < 15:
                slot = "12-15"
            elif hr < 18:
                slot = "15-18"
            elif hr < 21:
                slot = "18-21"
            else:
                slot = "21-24"
            heatmap[wd][slot] += 1

        # Member Churn Prediction
        members = db.query(User).filter(User.role == UserRole.MEMBER).all()
        today = date.today()
        cutoff_14d = utcnow() - timedelta(days=14)
        churn_list = []
        sub_counts = {"ACTIVE": 0, "FROZEN": 0, "EXPIRED": 0, "CANCELLED": 0}

        for m in members:
            sub = get_effective_subscription(db, m.user_id)
            st = sub.status.value if sub else "EXPIRED"
            sub_counts[st] = sub_counts.get(st, 0) + 1
            days_left = (sub.end_date - today).days if sub else -1
            recent_visits = (
                db.query(AttendanceLog)
                .filter(
                    AttendanceLog.member_id == m.user_id,
                    AttendanceLog.granted == True,
                    AttendanceLog.access_method != "CHECKOUT",
                    AttendanceLog.check_in_time >= cutoff_14d,
                )
                .count()
            )
            score = 15
            reasons = []
            if st in ("EXPIRED", "CANCELLED"):
                score = 92
                reasons.append(f"Subscription is {st}")
            elif st == "FROZEN":
                score = 65
                reasons.append("Membership currently FROZEN")
            else:
                if days_left <= 3:
                    score += 55
                    reasons.append(f"Expires in {days_left}d")
                elif days_left <= 7:
                    score += 35
                    reasons.append(f"Expires in {days_left}d")
                if recent_visits == 0:
                    score += 25
                    reasons.append("0 visits in 14d")
                elif recent_visits <= 2:
                    score += 12
                    reasons.append("Low visit frequency")

            risk = "HIGH" if score >= 65 else ("MEDIUM" if score >= 35 else "LOW")
            churn_list.append({
                "member_id": m.user_id,
                "full_name": m.full_name,
                "email": m.email,
                "status": st,
                "days_left": days_left,
                "recent_visits_14d": recent_visits,
                "churn_score": min(100, score),
                "risk_level": risk,
                "reasons": ", ".join(reasons) if reasons else "Engaged regular attendee",
            })

        churn_list.sort(key=lambda x: x["churn_score"], reverse=True)
        facility = db.query(GymFacility).first()

        return {
            "report_type": report_type,
            "date_range": date_range,
            "generated_at": utcnow().isoformat(),
            "total_revenue_egp": total_revenue,
            "transaction_count": len(payments),
            "revenue_by_method": rev_by_method,
            "revenue_by_plan": rev_by_plan,
            "total_checkins_granted": sum(1 for l in logs if l.access_method != "CHECKOUT"),
            "heatmap_days": days,
            "heatmap_slots": slots,
            "attendance_heatmap": heatmap,
            "subscription_counts": sub_counts,
            "facility_occupancy": facility.current_occupancy if facility else 0,
            "facility_max_capacity": facility.max_capacity if facility else 50,
            "churn_predictions": churn_list,
        }

    @staticmethod
    def export_pdf(metrics: dict) -> bytes:
        buf = io.BytesIO()
        doc = SimpleDocTemplate(buf, pagesize=A4, title="Gym Analytics Report")
        styles = getSampleStyleSheet()
        story = []

        story.append(Paragraph("Gym & Fitness Membership Manager — Analytics Report", styles["Title"]))
        story.append(Paragraph(
            f"Generated: {metrics['generated_at'][:19]} UTC  |  Range: {metrics['date_range']}",
            styles["Normal"]
        ))
        story.append(Spacer(1, 14))

        # KPI Summary Table
        kpi_data = [
            ["Metric", "Value"],
            ["Total Revenue (EGP)", f"{metrics['total_revenue_egp']:,.2f} EGP"],
            ["Paid Transactions", str(metrics["transaction_count"])],
            ["Card / E-Wallet Revenue", f"{metrics['revenue_by_method'].get('CARD_EWALLET', 0):,.2f} EGP"],
            ["Cash Revenue", f"{metrics['revenue_by_method'].get('CASH', 0):,.2f} EGP"],
            ["Granted Check-Ins", str(metrics["total_checkins_granted"])],
            ["Live Occupancy / Capacity", f"{metrics['facility_occupancy']} / {metrics['facility_max_capacity']}"],
        ]
        t_kpi = Table(kpi_data, colWidths=[230, 220])
        t_kpi.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1F4E78")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.HexColor("#F8FAFC"), colors.white]),
            ("PADDING", (0, 0), (-1, -1), 6),
        ]))
        story.append(t_kpi)
        story.append(Spacer(1, 16))

        story.append(Paragraph("Member Churn Prediction Summary", styles["Heading2"]))
        churn_rows = [["Member", "Status", "Days Left", "14d Visits", "Score", "Risk"]]
        for c in metrics["churn_predictions"]:
            churn_rows.append([
                c["full_name"], c["status"], str(c["days_left"]),
                str(c["recent_visits_14d"]), f"{c['churn_score']}%", c["risk_level"]
            ])
        t_churn = Table(churn_rows, colWidths=[130, 75, 65, 65, 55, 65])
        t_churn.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1F4E78")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 8.5),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.HexColor("#F8FAFC"), colors.white]),
            ("PADDING", (0, 0), (-1, -1), 5),
        ]))
        story.append(t_churn)

        doc.build(story)
        return buf.getvalue()

    @staticmethod
    def export_csv(metrics: dict) -> str:
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow(["Section", "Key / Member", "Metric / Status", "Value / Score", "Risk / Notes"])
        writer.writerow(["KPI", "Total Revenue (EGP)", "PAID", metrics["total_revenue_egp"], metrics["date_range"]])
        writer.writerow(["KPI", "Card/E-Wallet Revenue", "CARD_EWALLET", metrics["revenue_by_method"].get("CARD_EWALLET", 0), ""])
        writer.writerow(["KPI", "Cash Revenue", "CASH", metrics["revenue_by_method"].get("CASH", 0), ""])
        writer.writerow(["KPI", "Granted Check-Ins", "COUNT", metrics["total_checkins_granted"], ""])
        for plan, amt in metrics["revenue_by_plan"].items():
            writer.writerow(["RevenueByPlan", plan, "EGP", amt, ""])
        for c in metrics["churn_predictions"]:
            writer.writerow(["ChurnPrediction", c["full_name"], c["status"], c["churn_score"], f"{c['risk_level']} ({c['reasons']})"])
        return buf.getvalue()
