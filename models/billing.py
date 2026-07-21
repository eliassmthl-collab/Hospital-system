from datetime import datetime
from extensions import db


class Bill(db.Model):
    __tablename__ = "bills"

    id = db.Column(db.Integer, primary_key=True)
    invoice_number = db.Column(db.String(30), unique=True, nullable=False)
    patient_id = db.Column(db.Integer, db.ForeignKey("patients.id"), nullable=False)
    generated_by_id = db.Column(db.Integer, db.ForeignKey("users.id"))

    consultation_fee = db.Column(db.Float, default=0)
    lab_fee = db.Column(db.Float, default=0)
    drug_fee = db.Column(db.Float, default=0)
    admission_fee = db.Column(db.Float, default=0)
    procedure_fee = db.Column(db.Float, default=0)
    other_fee = db.Column(db.Float, default=0)

    total_amount = db.Column(db.Float, default=0, nullable=False)
    amount_paid = db.Column(db.Float, default=0, nullable=False)
    status = db.Column(db.String(20), default="unpaid")  # unpaid, partial, paid

    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    generated_by = db.relationship("User")
    payments = db.relationship("Payment", backref="bill", lazy="dynamic")

    @property
    def balance(self):
        return round(self.total_amount - self.amount_paid, 2)

    def recompute_total(self):
        self.total_amount = round(
            (self.consultation_fee or 0) + (self.lab_fee or 0) + (self.drug_fee or 0) +
            (self.admission_fee or 0) + (self.procedure_fee or 0) + (self.other_fee or 0), 2
        )
        paid = self.amount_paid or 0
        if paid >= self.total_amount and self.total_amount > 0:
            self.status = "paid"
        elif paid > 0:
            self.status = "partial"
        else:
            self.status = "unpaid"


class Payment(db.Model):
    __tablename__ = "payments"

    id = db.Column(db.Integer, primary_key=True)
    bill_id = db.Column(db.Integer, db.ForeignKey("bills.id"), nullable=False)
    received_by_id = db.Column(db.Integer, db.ForeignKey("users.id"))
    amount = db.Column(db.Float, nullable=False)
    method = db.Column(db.String(30))  # cash, pos, bank_transfer, other
    reference = db.Column(db.String(80))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    received_by = db.relationship("User")


class Employee(db.Model):
    __tablename__ = "employees"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), unique=True)
    employment_date = db.Column(db.Date)
    employment_type = db.Column(db.String(30))  # full_time, part_time, locum, contract
    salary = db.Column(db.Float)
    address = db.Column(db.String(255))
    emergency_contact = db.Column(db.String(120))
    documents_path = db.Column(db.String(255))

    user = db.relationship("User", backref=db.backref("employee_profile", uselist=False))
    leave_requests = db.relationship("LeaveRequest", backref="employee", lazy="dynamic")
    attendance_records = db.relationship("Attendance", backref="employee", lazy="dynamic")


class LeaveRequest(db.Model):
    __tablename__ = "leave_requests"

    id = db.Column(db.Integer, primary_key=True)
    employee_id = db.Column(db.Integer, db.ForeignKey("employees.id"), nullable=False)
    leave_type = db.Column(db.String(30))  # annual, sick, maternity, paternity, unpaid
    start_date = db.Column(db.Date, nullable=False)
    end_date = db.Column(db.Date, nullable=False)
    reason = db.Column(db.Text)
    status = db.Column(db.String(20), default="pending")  # pending, approved, rejected
    requested_at = db.Column(db.DateTime, default=datetime.utcnow)
    reviewed_by_id = db.Column(db.Integer, db.ForeignKey("users.id"))

    reviewed_by = db.relationship("User")


class Attendance(db.Model):
    __tablename__ = "attendance"

    id = db.Column(db.Integer, primary_key=True)
    employee_id = db.Column(db.Integer, db.ForeignKey("employees.id"), nullable=False)
    date = db.Column(db.Date, nullable=False)
    clock_in = db.Column(db.DateTime)
    clock_out = db.Column(db.DateTime)
    status = db.Column(db.String(20), default="present")  # present, absent, late, on_leave
