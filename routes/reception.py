import os
from datetime import datetime
from flask import Blueprint, render_template, request, redirect, url_for, flash, current_app
from flask_login import login_required, current_user
from werkzeug.utils import secure_filename
from extensions import db
from models import Patient, Appointment, User, log_action
from utils.access import roles_required, generate_hospital_id

bp = Blueprint("reception", __name__, url_prefix="/reception")


@bp.route("/patients")
@login_required
@roles_required("receptionist", "doctor", "nurse", "admin", "super_admin")
def patient_list():
    query = request.args.get("q", "").strip()
    patients_q = Patient.query
    if query:
        like = f"%{query}%"
        patients_q = patients_q.filter(
            db.or_(Patient.full_name.ilike(like), Patient.hospital_id.ilike(like),
                   Patient.phone.ilike(like))
        )
    patients = patients_q.order_by(Patient.registered_at.desc()).limit(100).all()
    return render_template("reception/patient_list.html", patients=patients, query=query)


@bp.route("/patients/new", methods=["GET", "POST"])
@login_required
@roles_required("receptionist", "admin", "super_admin")
def register_patient():
    if request.method == "POST":
        dob_raw = request.form.get("date_of_birth")
        dob = datetime.strptime(dob_raw, "%Y-%m-%d").date() if dob_raw else None

        patient = Patient(
            hospital_id=generate_hospital_id(),
            full_name=request.form.get("full_name", "").strip(),
            date_of_birth=dob,
            gender=request.form.get("gender"),
            phone=request.form.get("phone"),
            email=request.form.get("email"),
            address=request.form.get("address"),
            next_of_kin_name=request.form.get("next_of_kin_name"),
            next_of_kin_relationship=request.form.get("next_of_kin_relationship"),
            next_of_kin_phone=request.form.get("next_of_kin_phone"),
            blood_group=request.form.get("blood_group"),
            genotype=request.form.get("genotype"),
            allergies=request.form.get("allergies"),
            chronic_illnesses=request.form.get("chronic_illnesses"),
            registered_by_id=current_user.id,
        )

        photo = request.files.get("photo")
        if photo and photo.filename:
            os.makedirs(current_app.config["UPLOAD_FOLDER"], exist_ok=True)
            filename = secure_filename(f"{patient.hospital_id}_{photo.filename}")
            path = os.path.join(current_app.config["UPLOAD_FOLDER"], filename)
            photo.save(path)
            patient.photo_path = f"uploads/{filename}"

        db.session.add(patient)
        db.session.commit()
        log_action(current_user, f"Registered new patient {patient.full_name}",
                    affected_record=f"Patient #{patient.hospital_id}")
        flash(f"Patient registered successfully. Hospital ID: {patient.hospital_id}", "success")
        return redirect(url_for("reception.patient_card", patient_id=patient.id))

    return render_template("reception/register_patient.html")


@bp.route("/patients/<int:patient_id>")
@login_required
@roles_required("receptionist", "doctor", "nurse", "admin", "super_admin")
def patient_card(patient_id):
    patient = Patient.query.get_or_404(patient_id)
    return render_template("reception/patient_card.html", patient=patient)


@bp.route("/patients/<int:patient_id>/edit", methods=["GET", "POST"])
@login_required
@roles_required("receptionist", "admin", "super_admin")
def edit_patient(patient_id):
    patient = Patient.query.get_or_404(patient_id)
    if request.method == "POST":
        patient.full_name = request.form.get("full_name", patient.full_name).strip()
        patient.phone = request.form.get("phone")
        patient.email = request.form.get("email")
        patient.address = request.form.get("address")
        patient.next_of_kin_name = request.form.get("next_of_kin_name")
        patient.next_of_kin_relationship = request.form.get("next_of_kin_relationship")
        patient.next_of_kin_phone = request.form.get("next_of_kin_phone")
        patient.allergies = request.form.get("allergies")
        patient.chronic_illnesses = request.form.get("chronic_illnesses")
        db.session.commit()
        log_action(current_user, f"Updated patient info for {patient.full_name}",
                    affected_record=f"Patient #{patient.hospital_id}")
        flash("Patient information updated.", "success")
        return redirect(url_for("reception.patient_card", patient_id=patient.id))

    return render_template("reception/edit_patient.html", patient=patient)


@bp.route("/appointments/new", methods=["GET", "POST"])
@login_required
@roles_required("receptionist", "admin", "super_admin")
def schedule_appointment():
    patient_id = request.args.get("patient_id", type=int)
    doctors = User.query.filter_by(role="doctor", is_active=True).all()

    if request.method == "POST":
        scheduled_at = datetime.strptime(request.form.get("scheduled_at"), "%Y-%m-%dT%H:%M")
        appt = Appointment(
            patient_id=request.form.get("patient_id", type=int),
            doctor_id=request.form.get("doctor_id", type=int) or None,
            scheduled_at=scheduled_at,
            reason=request.form.get("reason"),
            status="scheduled",
        )
        db.session.add(appt)
        db.session.commit()
        log_action(current_user, "Scheduled appointment", affected_record=f"Appointment #{appt.id}")
        flash("Appointment scheduled.", "success")
        return redirect(url_for("reception.queue"))

    patient = Patient.query.get(patient_id) if patient_id else None
    patients = Patient.query.order_by(Patient.full_name).all()
    return render_template("reception/schedule_appointment.html", doctors=doctors,
                            patient=patient, patients=patients)


@bp.route("/queue")
@login_required
@roles_required("receptionist", "doctor", "nurse", "admin", "super_admin")
def queue():
    today_start = datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
    appointments = Appointment.query.filter(
        Appointment.scheduled_at >= today_start
    ).order_by(Appointment.scheduled_at).all()
    return render_template("reception/queue.html", appointments=appointments)


@bp.route("/queue/<int:appt_id>/check-in", methods=["POST"])
@login_required
@roles_required("receptionist", "admin", "super_admin")
def check_in(appt_id):
    appt = Appointment.query.get_or_404(appt_id)
    appt.status = "checked_in"
    db.session.commit()
    log_action(current_user, f"Checked in patient for appointment #{appt.id}")
    flash("Patient checked in.", "success")
    return redirect(url_for("reception.queue"))


@bp.route("/patients/<int:patient_id>/card/print")
@login_required
@roles_required("receptionist", "admin", "super_admin")
def print_card(patient_id):
    patient = Patient.query.get_or_404(patient_id)
    return render_template("reception/print_card.html", patient=patient)
