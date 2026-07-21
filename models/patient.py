from datetime import datetime
from extensions import db


class Patient(db.Model):
    __tablename__ = "patients"

    id = db.Column(db.Integer, primary_key=True)
    hospital_id = db.Column(db.String(20), unique=True, nullable=False)  # e.g. HMS-2026-0001
    full_name = db.Column(db.String(120), nullable=False)
    date_of_birth = db.Column(db.Date)
    gender = db.Column(db.String(10))
    phone = db.Column(db.String(20))
    email = db.Column(db.String(120))
    address = db.Column(db.String(255))
    photo_path = db.Column(db.String(255))

    next_of_kin_name = db.Column(db.String(120))
    next_of_kin_relationship = db.Column(db.String(50))
    next_of_kin_phone = db.Column(db.String(20))

    blood_group = db.Column(db.String(10))
    genotype = db.Column(db.String(10))
    allergies = db.Column(db.Text)  # comma-separated or free text
    chronic_illnesses = db.Column(db.Text)

    registered_at = db.Column(db.DateTime, default=datetime.utcnow)
    registered_by_id = db.Column(db.Integer, db.ForeignKey("users.id"))

    encounters = db.relationship("Encounter", backref="patient", lazy="dynamic", order_by="Encounter.created_at.desc()")
    vitals = db.relationship("VitalSign", backref="patient", lazy="dynamic", order_by="VitalSign.recorded_at.desc()")
    admissions = db.relationship("Admission", backref="patient", lazy="dynamic")
    bills = db.relationship("Bill", backref="patient", lazy="dynamic")

    @property
    def age(self):
        if not self.date_of_birth:
            return None
        today = datetime.utcnow().date()
        return today.year - self.date_of_birth.year - (
            (today.month, today.day) < (self.date_of_birth.month, self.date_of_birth.day)
        )


class Appointment(db.Model):
    __tablename__ = "appointments"

    id = db.Column(db.Integer, primary_key=True)
    patient_id = db.Column(db.Integer, db.ForeignKey("patients.id"), nullable=False)
    doctor_id = db.Column(db.Integer, db.ForeignKey("users.id"))
    scheduled_at = db.Column(db.DateTime, nullable=False)
    reason = db.Column(db.String(255))
    status = db.Column(db.String(20), default="scheduled")  # scheduled, checked_in, completed, cancelled, emergency
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    patient = db.relationship("Patient", overlaps="encounters")
    doctor = db.relationship("User", foreign_keys=[doctor_id])


class Encounter(db.Model):
    """A single consultation/visit — the hub connecting doctor notes, lab, pharmacy, billing."""
    __tablename__ = "encounters"

    id = db.Column(db.Integer, primary_key=True)
    patient_id = db.Column(db.Integer, db.ForeignKey("patients.id"), nullable=False)
    doctor_id = db.Column(db.Integer, db.ForeignKey("users.id"))
    appointment_id = db.Column(db.Integer, db.ForeignKey("appointments.id"))

    symptoms = db.Column(db.Text)
    diagnosis = db.Column(db.Text)
    clinical_notes = db.Column(db.Text)
    is_emergency = db.Column(db.Boolean, default=False)
    status = db.Column(db.String(20), default="open")  # open, closed
    referred_to_id = db.Column(db.Integer, db.ForeignKey("users.id"))
    follow_up_date = db.Column(db.Date)

    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    closed_at = db.Column(db.DateTime)

    doctor = db.relationship("User", foreign_keys=[doctor_id])
    referred_to = db.relationship("User", foreign_keys=[referred_to_id])
    lab_requests = db.relationship("LabRequest", backref="encounter", lazy="dynamic")
    prescriptions = db.relationship("Prescription", backref="encounter", lazy="dynamic")
    nurse_notes = db.relationship("NurseNote", backref="encounter", lazy="dynamic")


class VitalSign(db.Model):
    __tablename__ = "vital_signs"

    id = db.Column(db.Integer, primary_key=True)
    patient_id = db.Column(db.Integer, db.ForeignKey("patients.id"), nullable=False)
    recorded_by_id = db.Column(db.Integer, db.ForeignKey("users.id"))

    temperature_c = db.Column(db.Float)
    blood_pressure = db.Column(db.String(20))  # "120/80"
    pulse_rate = db.Column(db.Integer)
    oxygen_saturation = db.Column(db.Integer)
    respiratory_rate = db.Column(db.Integer)
    weight_kg = db.Column(db.Float)
    height_cm = db.Column(db.Float)
    blood_sugar = db.Column(db.Float)

    recorded_at = db.Column(db.DateTime, default=datetime.utcnow)
    recorded_by = db.relationship("User")


class NurseNote(db.Model):
    __tablename__ = "nurse_notes"

    id = db.Column(db.Integer, primary_key=True)
    patient_id = db.Column(db.Integer, db.ForeignKey("patients.id"), nullable=False)
    encounter_id = db.Column(db.Integer, db.ForeignKey("encounters.id"))
    nurse_id = db.Column(db.Integer, db.ForeignKey("users.id"))
    note = db.Column(db.Text, nullable=False)
    patient_condition = db.Column(db.String(50))  # stable, improving, critical, deteriorating
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    nurse = db.relationship("User")
    patient = db.relationship("Patient", overlaps="encounters")


class Admission(db.Model):
    __tablename__ = "admissions"

    id = db.Column(db.Integer, primary_key=True)
    patient_id = db.Column(db.Integer, db.ForeignKey("patients.id"), nullable=False)
    admitted_by_id = db.Column(db.Integer, db.ForeignKey("users.id"))
    ward = db.Column(db.String(50))
    bed_id = db.Column(db.Integer, db.ForeignKey("beds.id"))
    reason = db.Column(db.Text)
    status = db.Column(db.String(20), default="admitted")  # admitted, discharged
    admitted_at = db.Column(db.DateTime, default=datetime.utcnow)
    discharged_at = db.Column(db.DateTime)
    discharge_summary = db.Column(db.Text)

    admitted_by = db.relationship("User")
    bed = db.relationship("Bed", backref="admissions")


class Bed(db.Model):
    __tablename__ = "beds"

    id = db.Column(db.Integer, primary_key=True)
    ward = db.Column(db.String(50), nullable=False)
    bed_number = db.Column(db.String(20), nullable=False)
    is_occupied = db.Column(db.Boolean, default=False)
