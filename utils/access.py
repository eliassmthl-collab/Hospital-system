from functools import wraps
from flask import abort
from flask_login import current_user


def roles_required(*roles):
    """Restrict a route to specific roles. super_admin and admin always pass for management routes
    unless explicitly excluded by not including them."""
    def decorator(f):
        @wraps(f)
        def wrapped(*args, **kwargs):
            if not current_user.is_authenticated:
                abort(401)
            if current_user.role not in roles:
                abort(403)
            return f(*args, **kwargs)
        return wrapped
    return decorator


def generate_hospital_id():
    """Generate a unique Hospital ID like HMS-2026-0001."""
    from datetime import datetime
    from models import Patient
    year = datetime.utcnow().year
    count = Patient.query.filter(Patient.hospital_id.like(f"HMS-{year}-%")).count() + 1
    return f"HMS-{year}-{count:04d}"


def generate_invoice_number():
    from datetime import datetime
    from models import Bill
    year = datetime.utcnow().year
    count = Bill.query.filter(Bill.invoice_number.like(f"INV-{year}-%")).count() + 1
    return f"INV-{year}-{count:05d}"
