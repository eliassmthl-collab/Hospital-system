from datetime import datetime
from flask import Blueprint, render_template, request, redirect, url_for, flash
from flask_login import login_required, current_user
from extensions import db
from models import User, Employee, LeaveRequest, Attendance, ROLES, ROLE_LABELS, log_action
from utils.access import roles_required

bp = Blueprint("hr", __name__, url_prefix="/hr")


@bp.route("/staff")
@login_required
@roles_required("hr_manager", "admin", "super_admin")
def staff_list():
    staff = User.query.order_by(User.full_name).all()
    return render_template("hr/staff_list.html", staff=staff)


@bp.route("/staff/new", methods=["GET", "POST"])
@login_required
@roles_required("hr_manager", "admin", "super_admin")
def create_staff():
    if request.method == "POST":
        role = request.form.get("role")
        staff_id = f"STF-{User.query.count() + 1001}"

        user = User(
            staff_id=staff_id,
            full_name=request.form.get("full_name", "").strip(),
            email=request.form.get("email", "").strip().lower(),
            phone=request.form.get("phone"),
            role=role,
            department=request.form.get("department"),
            specialty=request.form.get("specialty") if role == "doctor" else None,
            is_active=True,
        )
        temp_password = request.form.get("password") or "changeme123"
        user.set_password(temp_password)
        db.session.add(user)
        db.session.commit()

        employee = Employee(
            user_id=user.id,
            employment_date=datetime.utcnow().date(),
            employment_type=request.form.get("employment_type", "full_time"),
            salary=request.form.get("salary", type=float),
        )
        db.session.add(employee)
        db.session.commit()

        log_action(current_user, f"Created staff account for {user.full_name} ({user.role_label})",
                    affected_record=f"User #{user.id}")
        flash(f"Staff account created. Staff ID: {staff_id}. Temporary password: {temp_password}", "success")
        return redirect(url_for("hr.staff_list"))

    return render_template("hr/create_staff.html", roles=ROLES, role_labels=ROLE_LABELS)


@bp.route("/staff/<int:user_id>/toggle-active", methods=["POST"])
@login_required
@roles_required("hr_manager", "admin", "super_admin")
def toggle_active(user_id):
    user = User.query.get_or_404(user_id)
    user.is_active = not user.is_active
    db.session.commit()
    action = "Enabled" if user.is_active else "Disabled"
    log_action(current_user, f"{action} user account: {user.full_name}", affected_record=f"User #{user.id}")
    flash(f"{action} {user.full_name}'s account.", "success")
    return redirect(url_for("hr.staff_list"))


@bp.route("/leave")
@login_required
@roles_required("hr_manager", "admin", "super_admin")
def leave_list():
    requests = LeaveRequest.query.order_by(LeaveRequest.requested_at.desc()).all()
    return render_template("hr/leave_list.html", requests=requests)


@bp.route("/leave/request", methods=["GET", "POST"])
@login_required
def request_leave():
    employee = current_user.employee_profile
    if not employee:
        flash("No employee profile found. Contact HR.", "danger")
        return redirect(url_for(current_user.dashboard_endpoint))

    if request.method == "POST":
        leave = LeaveRequest(
            employee_id=employee.id,
            leave_type=request.form.get("leave_type"),
            start_date=datetime.strptime(request.form.get("start_date"), "%Y-%m-%d").date(),
            end_date=datetime.strptime(request.form.get("end_date"), "%Y-%m-%d").date(),
            reason=request.form.get("reason"),
        )
        db.session.add(leave)
        db.session.commit()
        flash("Leave request submitted.", "success")
        return redirect(url_for(current_user.dashboard_endpoint))

    return render_template("hr/request_leave.html")


@bp.route("/leave/<int:leave_id>/decide", methods=["POST"])
@login_required
@roles_required("hr_manager", "admin", "super_admin")
def decide_leave(leave_id):
    leave = LeaveRequest.query.get_or_404(leave_id)
    decision = request.form.get("decision")
    leave.status = "approved" if decision == "approve" else "rejected"
    leave.reviewed_by_id = current_user.id
    db.session.commit()
    log_action(current_user, f"{leave.status.title()} leave request #{leave.id}")
    flash(f"Leave request {leave.status}.", "success")
    return redirect(url_for("hr.leave_list"))


@bp.route("/attendance")
@login_required
@roles_required("hr_manager", "admin", "super_admin")
def attendance_list():
    today = datetime.utcnow().date()
    records = Attendance.query.filter_by(date=today).all()
    return render_template("hr/attendance.html", records=records, today=today)
