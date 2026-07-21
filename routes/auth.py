from datetime import datetime
from flask import Blueprint, render_template, redirect, url_for, request, flash
from flask_login import login_user, logout_user, login_required, current_user
from extensions import db
from models import User, log_action

bp = Blueprint("auth", __name__)


@bp.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for(current_user.dashboard_endpoint))

    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        user = User.query.filter(db.func.lower(User.email) == email).first()

        if user and user.check_password(password):
            if not user.is_active:
                flash("Your account has been disabled. Contact your administrator.", "danger")
                return redirect(url_for("auth.login"))
            login_user(user)
            user.last_login = datetime.utcnow()
            db.session.commit()
            log_action(user, "Logged in", ip_address=request.remote_addr)
            next_page = request.args.get("next")
            return redirect(next_page or url_for(user.dashboard_endpoint))
        else:
            flash("Invalid email or password.", "danger")

    return render_template("auth/login.html")


@bp.route("/logout")
@login_required
def logout():
    log_action(current_user, "Logged out", ip_address=request.remote_addr)
    logout_user()
    flash("You have been logged out.", "info")
    return redirect(url_for("auth.login"))


@bp.route("/forgot-password", methods=["GET", "POST"])
def forgot_password():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        user = User.query.filter(db.func.lower(User.email) == email).first()
        # In production: send a reset email/SMS. MVP: message to contact admin.
        flash("If that email exists in our system, a password reset link has been sent. "
              "For this MVP, please contact your Hospital Administrator to reset your password.", "info")
        return redirect(url_for("auth.login"))
    return render_template("auth/forgot_password.html")


@bp.route("/change-password", methods=["GET", "POST"])
@login_required
def change_password():
    if request.method == "POST":
        current_pw = request.form.get("current_password", "")
        new_pw = request.form.get("new_password", "")
        confirm_pw = request.form.get("confirm_password", "")

        if not current_user.check_password(current_pw):
            flash("Current password is incorrect.", "danger")
        elif len(new_pw) < 6:
            flash("New password must be at least 6 characters.", "danger")
        elif new_pw != confirm_pw:
            flash("New passwords do not match.", "danger")
        else:
            current_user.set_password(new_pw)
            db.session.commit()
            log_action(current_user, "Changed password")
            flash("Password changed successfully.", "success")
            return redirect(url_for(current_user.dashboard_endpoint))

    return render_template("auth/change_password.html")
