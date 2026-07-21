from datetime import datetime, timedelta
from flask import Blueprint, render_template, request, redirect, url_for, flash
from flask_login import login_required, current_user
from sqlalchemy import func
from extensions import db
from models import Bill, Payment, Patient, log_action
from utils.access import roles_required, generate_invoice_number

bp = Blueprint("billing", __name__, url_prefix="/billing")


@bp.route("/bills")
@login_required
@roles_required("cashier", "admin", "super_admin")
def bill_list():
    status_filter = request.args.get("status", "all")
    q = Bill.query
    if status_filter != "all":
        q = q.filter_by(status=status_filter)
    bills = q.order_by(Bill.created_at.desc()).limit(100).all()
    return render_template("billing/bill_list.html", bills=bills, status_filter=status_filter)


@bp.route("/bills/new", methods=["GET", "POST"])
@login_required
@roles_required("cashier", "admin", "super_admin")
def create_bill():
    patient_id = request.args.get("patient_id", type=int)

    if request.method == "POST":
        bill = Bill(
            invoice_number=generate_invoice_number(),
            patient_id=request.form.get("patient_id", type=int),
            generated_by_id=current_user.id,
            consultation_fee=request.form.get("consultation_fee", type=float) or 0,
            lab_fee=request.form.get("lab_fee", type=float) or 0,
            drug_fee=request.form.get("drug_fee", type=float) or 0,
            admission_fee=request.form.get("admission_fee", type=float) or 0,
            procedure_fee=request.form.get("procedure_fee", type=float) or 0,
            other_fee=request.form.get("other_fee", type=float) or 0,
        )
        bill.recompute_total()
        db.session.add(bill)
        db.session.commit()
        log_action(current_user, f"Generated bill {bill.invoice_number}", affected_record=f"Bill #{bill.id}")
        flash(f"Bill {bill.invoice_number} generated.", "success")
        return redirect(url_for("billing.bill_detail", bill_id=bill.id))

    patient = Patient.query.get(patient_id) if patient_id else None
    patients = Patient.query.order_by(Patient.full_name).all()
    return render_template("billing/create_bill.html", patient=patient, patients=patients)


@bp.route("/bills/<int:bill_id>")
@login_required
@roles_required("cashier", "admin", "super_admin")
def bill_detail(bill_id):
    bill = Bill.query.get_or_404(bill_id)
    return render_template("billing/bill_detail.html", bill=bill)


@bp.route("/bills/<int:bill_id>/pay", methods=["POST"])
@login_required
@roles_required("cashier", "admin", "super_admin")
def receive_payment(bill_id):
    bill = Bill.query.get_or_404(bill_id)
    amount = request.form.get("amount", type=float)

    if amount and amount > 0:
        payment = Payment(
            bill_id=bill.id,
            received_by_id=current_user.id,
            amount=amount,
            method=request.form.get("method", "cash"),
            reference=request.form.get("reference"),
        )
        bill.amount_paid = (bill.amount_paid or 0) + amount
        bill.recompute_total()
        db.session.add(payment)
        db.session.commit()
        log_action(current_user, f"Received payment of NGN {amount:,.2f} for {bill.invoice_number}",
                    affected_record=f"Bill #{bill.id}")
        flash(f"Payment of NGN {amount:,.2f} recorded.", "success")

    return redirect(url_for("billing.bill_detail", bill_id=bill.id))


@bp.route("/bills/<int:bill_id>/receipt")
@login_required
@roles_required("cashier", "admin", "super_admin")
def print_receipt(bill_id):
    bill = Bill.query.get_or_404(bill_id)
    return render_template("billing/receipt.html", bill=bill)


@bp.route("/reports")
@login_required
@roles_required("cashier", "admin", "super_admin")
def reports():
    period = request.args.get("period", "daily")
    now = datetime.utcnow()

    if period == "monthly":
        start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    else:
        start = now.replace(hour=0, minute=0, second=0, microsecond=0)

    payments = Payment.query.filter(Payment.created_at >= start).order_by(Payment.created_at.desc()).all()
    total = sum(p.amount for p in payments)

    by_method = db.session.query(
        Payment.method, func.coalesce(func.sum(Payment.amount), 0)
    ).filter(Payment.created_at >= start).group_by(Payment.method).all()

    return render_template("billing/reports.html", payments=payments, total=total,
                            by_method=by_method, period=period)
