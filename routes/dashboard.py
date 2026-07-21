from datetime import datetime, timedelta
from flask import Blueprint, render_template
from flask_login import login_required, current_user
from sqlalchemy import func
from extensions import db
from models import (
    User, Patient, Appointment, Encounter, LabRequest, Prescription,
    Bill, Payment, InventoryItem, Bed, Admission, AuditLog
)
from utils.access import roles_required

bp = Blueprint("dashboard", __name__)


def _today_range():
    start = datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
    end = start + timedelta(days=1)
    return start, end


@bp.route("/")
@login_required
def index():
    from flask import redirect, url_for
    return redirect(url_for(current_user.dashboard_endpoint))


@bp.route("/admin")
@login_required
@roles_required("super_admin", "admin")
def admin_dashboard():
    start, end = _today_range()
    month_start = datetime.utcnow().replace(day=1, hour=0, minute=0, second=0, microsecond=0)

    stats = {
        "patients_today": Patient.query.filter(Patient.registered_at.between(start, end)).count(),
        "patients_waiting": Appointment.query.filter_by(status="checked_in").count(),
        "admitted_patients": Admission.query.filter_by(status="admitted").count(),
        "available_beds": Bed.query.filter_by(is_occupied=False).count(),
        "total_beds": Bed.query.count(),
        "appointments_today": Appointment.query.filter(Appointment.scheduled_at.between(start, end)).count(),
        "doctors_on_duty": User.query.filter_by(role="doctor", on_duty=True).count(),
        "nurses_on_duty": User.query.filter_by(role="nurse", on_duty=True).count(),
        "pending_lab": LabRequest.query.filter_by(status="pending").count(),
        "pending_pharmacy": Prescription.query.filter_by(status="pending").count(),
        "daily_revenue": db.session.query(func.coalesce(func.sum(Payment.amount), 0)).filter(
            Payment.created_at.between(start, end)).scalar(),
        "monthly_revenue": db.session.query(func.coalesce(func.sum(Payment.amount), 0)).filter(
            Payment.created_at >= month_start).scalar(),
        "staff_total": User.query.filter_by(is_active=True).count(),
        "low_stock_count": InventoryItem.query.filter(
            InventoryItem.quantity_in_stock <= InventoryItem.reorder_level).count(),
    }

    recent_activity = AuditLog.query.order_by(AuditLog.timestamp.desc()).limit(10).all()
    low_stock_items = InventoryItem.query.filter(
        InventoryItem.quantity_in_stock <= InventoryItem.reorder_level).limit(5).all()

    return render_template("dashboard/admin.html", stats=stats, recent_activity=recent_activity,
                            low_stock_items=low_stock_items)


@bp.route("/reception")
@login_required
@roles_required("receptionist", "admin", "super_admin")
def reception_dashboard():
    start, end = _today_range()
    todays_appointments = Appointment.query.filter(
        Appointment.scheduled_at.between(start, end)).order_by(Appointment.scheduled_at).all()
    waiting = Appointment.query.filter_by(status="checked_in").count()
    registered_today = Patient.query.filter(Patient.registered_at.between(start, end)).count()

    return render_template("dashboard/reception.html", appointments=todays_appointments,
                            waiting=waiting, registered_today=registered_today)


@bp.route("/doctor")
@login_required
@roles_required("doctor", "admin", "super_admin")
def doctor_dashboard():
    start, end = _today_range()
    doctor_id = current_user.id if current_user.role == "doctor" else None

    q = Appointment.query.filter(Appointment.scheduled_at.between(start, end))
    if doctor_id:
        q = q.filter_by(doctor_id=doctor_id)
    todays_appointments = q.order_by(Appointment.scheduled_at).all()

    waiting = [a for a in todays_appointments if a.status == "checked_in"]
    emergencies = Encounter.query.filter_by(is_emergency=True, status="open")
    if doctor_id:
        emergencies = emergencies.filter_by(doctor_id=doctor_id)
    emergencies = emergencies.all()

    inpatients = Admission.query.filter_by(status="admitted").count()

    recent_q = Encounter.query.order_by(Encounter.created_at.desc())
    if doctor_id:
        recent_q = recent_q.filter_by(doctor_id=doctor_id)
    recent_consultations = recent_q.limit(8).all()

    return render_template("dashboard/doctor.html", appointments=todays_appointments, waiting=waiting,
                            emergencies=emergencies, inpatients=inpatients,
                            recent_consultations=recent_consultations)


@bp.route("/nurse")
@login_required
@roles_required("nurse", "admin", "super_admin")
def nurse_dashboard():
    admitted = Admission.query.filter_by(status="admitted").order_by(Admission.admitted_at.desc()).all()
    recent_vitals = db.session.query(Patient).join(Patient.vitals).order_by(
        db.desc("recorded_at")).limit(8).all() if False else None
    from models import VitalSign
    recent_vitals = VitalSign.query.order_by(VitalSign.recorded_at.desc()).limit(8).all()

    return render_template("dashboard/nurse.html", admitted=admitted, recent_vitals=recent_vitals)


@bp.route("/lab")
@login_required
@roles_required("lab_scientist", "admin", "super_admin")
def lab_dashboard():
    pending = LabRequest.query.filter_by(status="pending").order_by(LabRequest.requested_at).all()
    in_progress = LabRequest.query.filter_by(status="in_progress").all()
    completed_today = LabRequest.query.filter(
        LabRequest.status == "completed",
        LabRequest.completed_at >= _today_range()[0]).count()

    return render_template("dashboard/lab.html", pending=pending, in_progress=in_progress,
                            completed_today=completed_today)


@bp.route("/pharmacy")
@login_required
@roles_required("pharmacist", "admin", "super_admin")
def pharmacy_dashboard():
    pending = Prescription.query.filter_by(status="pending").order_by(Prescription.prescribed_at).all()
    low_stock = InventoryItem.query.filter(
        InventoryItem.category == "medicine",
        InventoryItem.quantity_in_stock <= InventoryItem.reorder_level).all()
    expiring = [i for i in InventoryItem.query.filter(InventoryItem.category == "medicine").all()
                if i.is_expiring_soon]

    return render_template("dashboard/pharmacy.html", pending=pending, low_stock=low_stock, expiring=expiring)


@bp.route("/billing")
@login_required
@roles_required("cashier", "admin", "super_admin")
def billing_dashboard():
    start, end = _today_range()
    unpaid_bills = Bill.query.filter(Bill.status.in_(["unpaid", "partial"])).order_by(
        Bill.created_at.desc()).all()
    daily_revenue = db.session.query(func.coalesce(func.sum(Payment.amount), 0)).filter(
        Payment.created_at.between(start, end)).scalar()
    payments_today = Payment.query.filter(Payment.created_at.between(start, end)).count()

    return render_template("dashboard/billing.html", unpaid_bills=unpaid_bills,
                            daily_revenue=daily_revenue, payments_today=payments_today)


@bp.route("/hr")
@login_required
@roles_required("hr_manager", "admin", "super_admin")
def hr_dashboard():
    from models import LeaveRequest, Employee
    pending_leave = LeaveRequest.query.filter_by(status="pending").order_by(
        LeaveRequest.requested_at.desc()).all()
    total_staff = User.query.filter_by(is_active=True).count()
    on_duty_today = User.query.filter_by(on_duty=True).count()

    return render_template("dashboard/hr.html", pending_leave=pending_leave,
                            total_staff=total_staff, on_duty_today=on_duty_today)


@bp.route("/inventory")
@login_required
@roles_required("inventory_officer", "admin", "super_admin")
def inventory_dashboard():
    items = InventoryItem.query.order_by(InventoryItem.name).all()
    low_stock = [i for i in items if i.is_low_stock]
    expiring = [i for i in items if i.is_expiring_soon]

    return render_template("dashboard/inventory.html", items=items, low_stock=low_stock, expiring=expiring)
