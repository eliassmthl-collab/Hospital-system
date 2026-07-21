from datetime import datetime
from flask import Blueprint, render_template, request, redirect, url_for, flash
from flask_login import login_required, current_user
from extensions import db
from models import Patient, Encounter, Appointment, LabRequest, Prescription, User, log_action
from utils.access import roles_required

bp = Blueprint("doctor", __name__, url_prefix="/doctor")


@bp.route("/patients/<int:patient_id>/emr")
@login_required
@roles_required("doctor", "nurse", "admin", "super_admin")
def emr(patient_id):
    """Full electronic medical record view - complete history instantly retrievable."""
    patient = Patient.query.get_or_404(patient_id)
    encounters = patient.encounters.all()
    vitals = patient.vitals.limit(20).all()
    admissions = patient.admissions.all()

    lab_history = LabRequest.query.filter_by(patient_id=patient.id).order_by(
        LabRequest.requested_at.desc()).all()
    prescription_history = Prescription.query.filter_by(patient_id=patient.id).order_by(
        Prescription.prescribed_at.desc()).all()

    return render_template("doctor/emr.html", patient=patient, encounters=encounters, vitals=vitals,
                            admissions=admissions, lab_history=lab_history,
                            prescription_history=prescription_history)


@bp.route("/patients/<int:patient_id>/consult", methods=["GET", "POST"])
@login_required
@roles_required("doctor", "admin", "super_admin")
def consult(patient_id):
    """Open a new consultation (encounter) for a patient."""
    patient = Patient.query.get_or_404(patient_id)
    appointment_id = request.args.get("appointment_id", type=int)

    if request.method == "POST":
        encounter = Encounter(
            patient_id=patient.id,
            doctor_id=current_user.id,
            appointment_id=appointment_id,
            symptoms=request.form.get("symptoms"),
            is_emergency=bool(request.form.get("is_emergency")),
            status="open",
        )
        db.session.add(encounter)
        db.session.commit()

        if appointment_id:
            appt = Appointment.query.get(appointment_id)
            if appt:
                appt.status = "completed"
                db.session.commit()

        log_action(current_user, f"Opened consultation for {patient.full_name}",
                    affected_record=f"Encounter #{encounter.id}")
        return redirect(url_for("doctor.encounter_detail", encounter_id=encounter.id))

    return render_template("doctor/new_consult.html", patient=patient, appointment_id=appointment_id)


@bp.route("/encounters/<int:encounter_id>")
@login_required
@roles_required("doctor", "nurse", "admin", "super_admin")
def encounter_detail(encounter_id):
    encounter = Encounter.query.get_or_404(encounter_id)
    doctors = User.query.filter_by(role="doctor", is_active=True).all()
    return render_template("doctor/encounter_detail.html", encounter=encounter, doctors=doctors)


@bp.route("/encounters/<int:encounter_id>/update", methods=["POST"])
@login_required
@roles_required("doctor", "admin", "super_admin")
def update_encounter(encounter_id):
    encounter = Encounter.query.get_or_404(encounter_id)
    encounter.diagnosis = request.form.get("diagnosis", encounter.diagnosis)
    encounter.clinical_notes = request.form.get("clinical_notes", encounter.clinical_notes)
    db.session.commit()
    log_action(current_user, f"Updated clinical notes", affected_record=f"Encounter #{encounter.id}")
    flash("Clinical notes saved.", "success")
    return redirect(url_for("doctor.encounter_detail", encounter_id=encounter.id))


@bp.route("/encounters/<int:encounter_id>/lab-request", methods=["POST"])
@login_required
@roles_required("doctor", "admin", "super_admin")
def request_lab(encounter_id):
    """Requesting a lab test automatically routes it to the Laboratory Dashboard."""
    encounter = Encounter.query.get_or_404(encounter_id)
    test_name = request.form.get("test_name", "").strip()
    priority = request.form.get("priority", "routine")

    if test_name:
        lab_request = LabRequest(
            patient_id=encounter.patient_id,
            encounter_id=encounter.id,
            requested_by_id=current_user.id,
            test_name=test_name,
            priority=priority,
            status="pending",
        )
        db.session.add(lab_request)
        db.session.commit()
        log_action(current_user, f"Requested lab test: {test_name}",
                    affected_record=f"LabRequest #{lab_request.id}")
        flash(f"Lab request for '{test_name}' sent to Laboratory Dashboard.", "success")

    return redirect(url_for("doctor.encounter_detail", encounter_id=encounter.id))


@bp.route("/encounters/<int:encounter_id>/prescribe", methods=["POST"])
@login_required
@roles_required("doctor", "admin", "super_admin")
def prescribe(encounter_id):
    """Writing a prescription automatically routes it to the Pharmacy Dashboard."""
    encounter = Encounter.query.get_or_404(encounter_id)
    drug_name = request.form.get("drug_name", "").strip()

    if drug_name:
        prescription = Prescription(
            patient_id=encounter.patient_id,
            encounter_id=encounter.id,
            prescribed_by_id=current_user.id,
            drug_name=drug_name,
            dosage=request.form.get("dosage"),
            frequency=request.form.get("frequency"),
            duration=request.form.get("duration"),
            quantity=request.form.get("quantity", type=int),
            status="pending",
        )
        db.session.add(prescription)
        db.session.commit()
        log_action(current_user, f"Prescribed {drug_name}", affected_record=f"Prescription #{prescription.id}")
        flash(f"Prescription for '{drug_name}' sent to Pharmacy Dashboard.", "success")

    return redirect(url_for("doctor.encounter_detail", encounter_id=encounter.id))


@bp.route("/encounters/<int:encounter_id>/admit", methods=["POST"])
@login_required
@roles_required("doctor", "admin", "super_admin")
def recommend_admission(encounter_id):
    from models import Admission
    encounter = Encounter.query.get_or_404(encounter_id)
    admission = Admission(
        patient_id=encounter.patient_id,
        admitted_by_id=current_user.id,
        ward=request.form.get("ward"),
        reason=request.form.get("reason"),
        status="admitted",
    )
    db.session.add(admission)
    db.session.commit()
    log_action(current_user, f"Recommended admission for encounter #{encounter.id}",
                affected_record=f"Admission #{admission.id}")
    flash("Patient admitted.", "success")
    return redirect(url_for("doctor.encounter_detail", encounter_id=encounter.id))


@bp.route("/encounters/<int:encounter_id>/refer", methods=["POST"])
@login_required
@roles_required("doctor", "admin", "super_admin")
def refer(encounter_id):
    encounter = Encounter.query.get_or_404(encounter_id)
    encounter.referred_to_id = request.form.get("referred_to_id", type=int)
    db.session.commit()
    log_action(current_user, f"Referred patient to another doctor", affected_record=f"Encounter #{encounter.id}")
    flash("Patient referred.", "success")
    return redirect(url_for("doctor.encounter_detail", encounter_id=encounter.id))


@bp.route("/encounters/<int:encounter_id>/follow-up", methods=["POST"])
@login_required
@roles_required("doctor", "admin", "super_admin")
def schedule_follow_up(encounter_id):
    encounter = Encounter.query.get_or_404(encounter_id)
    date_raw = request.form.get("follow_up_date")
    if date_raw:
        encounter.follow_up_date = datetime.strptime(date_raw, "%Y-%m-%d").date()
        db.session.commit()
        flash("Follow-up appointment date recorded.", "success")
    return redirect(url_for("doctor.encounter_detail", encounter_id=encounter.id))


@bp.route("/encounters/<int:encounter_id>/close", methods=["POST"])
@login_required
@roles_required("doctor", "admin", "super_admin")
def close_encounter(encounter_id):
    encounter = Encounter.query.get_or_404(encounter_id)
    encounter.status = "closed"
    encounter.closed_at = datetime.utcnow()
    db.session.commit()
    log_action(current_user, f"Closed consultation", affected_record=f"Encounter #{encounter.id}")
    flash("Consultation closed.", "success")
    return redirect(url_for("dashboard.doctor_dashboard"))
