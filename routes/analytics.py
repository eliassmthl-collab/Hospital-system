from datetime import datetime, timedelta
from flask import Blueprint, render_template
from flask_login import login_required
from sqlalchemy import func
from extensions import db
from models import Patient, Encounter, Admission, LabRequest, User, Payment
from utils.access import roles_required

bp = Blueprint("analytics", __name__, url_prefix="/analytics")


@bp.route("/")
@login_required
@roles_required("admin", "super_admin")
def overview():
    month_start = datetime.utcnow().replace(day=1, hour=0, minute=0, second=0, microsecond=0)

    # Most common diagnoses this month (simple text grouping)
    diagnoses = db.session.query(
        Encounter.diagnosis, func.count(Encounter.id)
    ).filter(
        Encounter.diagnosis.isnot(None), Encounter.diagnosis != "",
        Encounter.created_at >= month_start
    ).group_by(Encounter.diagnosis).order_by(func.count(Encounter.id).desc()).limit(10).all()

    # Doctor workload
    doctor_workload = db.session.query(
        User.full_name, func.count(Encounter.id)
    ).join(Encounter, Encounter.doctor_id == User.id).filter(
        Encounter.created_at >= month_start
    ).group_by(User.full_name).order_by(func.count(Encounter.id).desc()).all()

    # Lab turnaround (completed this month)
    lab_stats = db.session.query(
        func.count(LabRequest.id)
    ).filter(LabRequest.status == "completed", LabRequest.completed_at >= month_start).scalar()

    admissions_month = Admission.query.filter(Admission.admitted_at >= month_start).count()
    discharges_month = Admission.query.filter(
        Admission.discharged_at.isnot(None), Admission.discharged_at >= month_start).count()

    revenue_month = db.session.query(func.coalesce(func.sum(Payment.amount), 0)).filter(
        Payment.created_at >= month_start).scalar()

    patients_month = Patient.query.filter(Patient.registered_at >= month_start).count()

    return render_template("analytics/overview.html", diagnoses=diagnoses, doctor_workload=doctor_workload,
                            lab_stats=lab_stats, admissions_month=admissions_month,
                            discharges_month=discharges_month, revenue_month=revenue_month,
                            patients_month=patients_month)
