from datetime import datetime
from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash
from extensions import db

ROLES = [
    "super_admin",
    "admin",
    "receptionist",
    "doctor",
    "nurse",
    "lab_scientist",
    "pharmacist",
    "cashier",
    "hr_manager",
    "inventory_officer",
]

ROLE_LABELS = {
    "super_admin": "Super Admin",
    "admin": "Hospital Administrator",
    "receptionist": "Receptionist",
    "doctor": "Doctor",
    "nurse": "Nurse",
    "lab_scientist": "Laboratory Scientist",
    "pharmacist": "Pharmacist",
    "cashier": "Cashier / Billing Officer",
    "hr_manager": "HR Manager",
    "inventory_officer": "Store / Inventory Officer",
}

ROLE_DASHBOARD = {
    "super_admin": "dashboard.admin_dashboard",
    "admin": "dashboard.admin_dashboard",
    "receptionist": "dashboard.reception_dashboard",
    "doctor": "dashboard.doctor_dashboard",
    "nurse": "dashboard.nurse_dashboard",
    "lab_scientist": "dashboard.lab_dashboard",
    "pharmacist": "dashboard.pharmacy_dashboard",
    "cashier": "dashboard.billing_dashboard",
    "hr_manager": "dashboard.hr_dashboard",
    "inventory_officer": "dashboard.inventory_dashboard",
}


class User(UserMixin, db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    staff_id = db.Column(db.String(20), unique=True, nullable=False)
    full_name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    phone = db.Column(db.String(20))
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(30), nullable=False)
    department = db.Column(db.String(80))
    specialty = db.Column(db.String(80))  # for doctors
    is_active = db.Column(db.Boolean, default=True)
    on_duty = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    last_login = db.Column(db.DateTime)

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

    @property
    def role_label(self):
        return ROLE_LABELS.get(self.role, self.role)

    @property
    def dashboard_endpoint(self):
        return ROLE_DASHBOARD.get(self.role, "dashboard.admin_dashboard")

    def get_id(self):
        return str(self.id)


class AuditLog(db.Model):
    __tablename__ = "audit_logs"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"))
    user_name = db.Column(db.String(120))
    action = db.Column(db.String(255), nullable=False)
    affected_record = db.Column(db.String(255))
    ip_address = db.Column(db.String(64))
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)

    user = db.relationship("User", backref="audit_logs")


def log_action(user, action, affected_record=None, ip_address=None):
    entry = AuditLog(
        user_id=user.id if user else None,
        user_name=user.full_name if user else "System",
        action=action,
        affected_record=affected_record,
        ip_address=ip_address,
    )
    db.session.add(entry)
    db.session.commit()
