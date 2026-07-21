from datetime import datetime
from flask import Blueprint, render_template, request, redirect, url_for, flash
from flask_login import login_required, current_user
from extensions import db
from models import Patient, VitalSign, NurseNote, Prescription, log_action
from utils.access import roles_required

bp = Blueprint("nurse", __name__, url_prefix="/nurse")


@bp.route("/patients/<int:patient_id>/vitals", methods=["GET", "POST"])
@login_required
@roles_required("nurse", "doctor", "admin", "super_admin")
def record_vitals(patient_id):
    patient = Patient.query.get_or_404(patient_id)

    if request.method == "POST":
        vitals = VitalSign(
            patient_id=patient.id,
            recorded_by_id=current_user.id,
            temperature_c=request.form.get("temperature_c", type=float),
            blood_pressure=request.form.get("blood_pressure"),
            pulse_rate=request.form.get("pulse_rate", type=int),
            oxygen_saturation=request.form.get("oxygen_saturation", type=int),
            respiratory_rate=request.form.get("respiratory_rate", type=int),
            weight_kg=request.form.get("weight_kg", type=float),
            height_cm=request.form.get("height_cm", type=float),
            blood_sugar=request.form.get("blood_sugar", type=float),
        )
        db.session.add(vitals)
        db.session.commit()
        log_action(current_user, f"Recorded vitals for {patient.full_name}",
                    affected_record=f"Patient #{patient.hospital_id}")
        flash("Vitals recorded. The attending doctor can now see these immediately.", "success")
        return redirect(url_for("doctor.emr", patient_id=patient.id))

    return render_template("nurse/record_vitals.html", patient=patient)


@bp.route("/patients/<int:patient_id>/notes", methods=["GET", "POST"])
@login_required
@roles_required("nurse", "admin", "super_admin")
def nursing_notes(patient_id):
    patient = Patient.query.get_or_404(patient_id)
    encounter = patient.encounters.filter_by(status="open").first()

    if request.method == "POST":
        note = NurseNote(
            patient_id=patient.id,
            encounter_id=encounter.id if encounter else None,
            nurse_id=current_user.id,
            note=request.form.get("note"),
            patient_condition=request.form.get("patient_condition"),
        )
        db.session.add(note)
        db.session.commit()
        log_action(current_user, f"Added nursing note for {patient.full_name}")
        flash("Nursing note saved.", "success")
        return redirect(url_for("nurse.nursing_notes", patient_id=patient.id))

    notes = NurseNote.query.filter_by(patient_id=patient.id).order_by(NurseNote.created_at.desc()).all()
    return render_template("nurse/nursing_notes.html", patient=patient, notes=notes)


@bp.route("/medications")
@login_required
@roles_required("nurse", "admin", "super_admin")
def medication_schedule():
    """Medications that have been dispensed and are due for administration."""
    dispensed = Prescription.query.filter_by(status="dispensed").order_by(
        Prescription.dispensed_at.desc()).limit(50).all()
    return render_template("nurse/medication_schedule.html", prescriptions=dispensed)


@bp.route("/medications/<int:prescription_id>/administer", methods=["POST"])
@login_required
@roles_required("nurse", "admin", "super_admin")
def administer_medication(prescription_id):
    prescription = Prescription.query.get_or_404(prescription_id)
    note = NurseNote(
        patient_id=prescription.patient_id,
        encounter_id=prescription.encounter_id,
        nurse_id=current_user.id,
        note=f"Administered {prescription.drug_name} ({prescription.dosage or 'as prescribed'}) at "
             f"{datetime.utcnow().strftime('%H:%M')}.",
        patient_condition="stable",
    )
    db.session.add(note)
    db.session.commit()
    log_action(current_user, f"Administered medication: {prescription.drug_name}",
                affected_record=f"Prescription #{prescription.id}")
    flash("Medication administration recorded.", "success")
    return redirect(url_for("nurse.medication_schedule"))
