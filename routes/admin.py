from flask import Blueprint, render_template, request, redirect, url_for, flash
from flask_login import login_required, current_user
from extensions import db
from models import User, AuditLog, ROLES, ROLE_LABELS, Bed, log_action
from utils.access import roles_required

bp = Blueprint("admin", __name__, url_prefix="/admin")


@bp.route("/users")
@login_required
@roles_required("admin", "super_admin")
def user_list():
    users = User.query.order_by(User.role, User.full_name).all()
    return render_template("admin/user_list.html", users=users, role_labels=ROLE_LABELS)


@bp.route("/users/<int:user_id>/role", methods=["POST"])
@login_required
@roles_required("admin", "super_admin")
def change_role(user_id):
    user = User.query.get_or_404(user_id)
    new_role = request.form.get("role")
    if new_role in ROLES:
        old_role = user.role_label
        user.role = new_role
        db.session.commit()
        log_action(current_user, f"Changed {user.full_name}'s role from {old_role} to {user.role_label}",
                    affected_record=f"User #{user.id}")
        flash(f"{user.full_name}'s role updated to {user.role_label}.", "success")
    return redirect(url_for("admin.user_list"))


@bp.route("/audit-log")
@login_required
@roles_required("admin", "super_admin")
def audit_log():
    logs = AuditLog.query.order_by(AuditLog.timestamp.desc()).limit(300).all()
    return render_template("admin/audit_log.html", logs=logs)


@bp.route("/beds", methods=["GET", "POST"])
@login_required
@roles_required("admin", "super_admin")
def bed_management():
    if request.method == "POST":
        ward = request.form.get("ward", "").strip()
        bed_number = request.form.get("bed_number", "").strip()
        if ward and bed_number:
            bed = Bed(ward=ward, bed_number=bed_number)
            db.session.add(bed)
            db.session.commit()
            flash(f"Bed {bed_number} added to {ward}.", "success")
        return redirect(url_for("admin.bed_management"))

    beds = Bed.query.order_by(Bed.ward, Bed.bed_number).all()
    return render_template("admin/bed_management.html", beds=beds)


@bp.route("/departments")
@login_required
@roles_required("admin", "super_admin")
def departments():
    depts = db.session.query(User.department, db.func.count(User.id)).filter(
        User.department.isnot(None)).group_by(User.department).all()
    return render_template("admin/departments.html", departments=depts)
