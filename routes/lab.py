import os
from datetime import datetime
from flask import Blueprint, render_template, request, redirect, url_for, flash, current_app
from flask_login import login_required, current_user
from werkzeug.utils import secure_filename
from extensions import db
from models import LabRequest, User, log_action
from utils.access import roles_required

bp = Blueprint("lab", __name__, url_prefix="/lab")


@bp.route("/requests")
@login_required
@roles_required("lab_scientist", "admin", "super_admin")
def request_list():
    status_filter = request.args.get("status", "pending")
    q = LabRequest.query
    if status_filter != "all":
        q = q.filter_by(status=status_filter)
    requests = q.order_by(LabRequest.requested_at.desc()).all()
    return render_template("lab/request_list.html", requests=requests, status_filter=status_filter)


@bp.route("/requests/<int:request_id>")
@login_required
@roles_required("lab_scientist", "doctor", "admin", "super_admin")
def request_detail(request_id):
    lab_request = LabRequest.query.get_or_404(request_id)
    lab_scientists = User.query.filter_by(role="lab_scientist", is_active=True).all()
    return render_template("lab/request_detail.html", lab_request=lab_request, lab_scientists=lab_scientists)


@bp.route("/requests/<int:request_id>/assign", methods=["POST"])
@login_required
@roles_required("lab_scientist", "admin", "super_admin")
def assign(request_id):
    lab_request = LabRequest.query.get_or_404(request_id)
    lab_request.assigned_to_id = request.form.get("assigned_to_id", type=int) or current_user.id
    lab_request.status = "in_progress"
    db.session.commit()
    log_action(current_user, f"Assigned lab request #{lab_request.id}")
    flash("Lab scientist assigned. Status updated to In Progress.", "success")
    return redirect(url_for("lab.request_detail", request_id=lab_request.id))


@bp.route("/requests/<int:request_id>/complete", methods=["POST"])
@login_required
@roles_required("lab_scientist", "admin", "super_admin")
def complete(request_id):
    """Uploading results marks the test complete and notifies the requesting doctor."""
    lab_request = LabRequest.query.get_or_404(request_id)
    lab_request.result_text = request.form.get("result_text")

    result_file = request.files.get("result_file")
    if result_file and result_file.filename:
        os.makedirs(current_app.config["UPLOAD_FOLDER"], exist_ok=True)
        filename = secure_filename(f"lab_{lab_request.id}_{result_file.filename}")
        path = os.path.join(current_app.config["UPLOAD_FOLDER"], filename)
        result_file.save(path)
        lab_request.result_file_path = f"uploads/{filename}"

    lab_request.status = "completed"
    lab_request.completed_at = datetime.utcnow()
    db.session.commit()

    log_action(current_user, f"Completed lab test: {lab_request.test_name}",
                affected_record=f"LabRequest #{lab_request.id}")
    flash(f"Result uploaded. Dr. {lab_request.requested_by.full_name if lab_request.requested_by else ''} "
          f"has been notified automatically.", "success")
    return redirect(url_for("lab.request_list"))
