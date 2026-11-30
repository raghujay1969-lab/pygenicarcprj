"""Authentication, registration, and profile management routes."""

from datetime import date

from flask import Blueprint, current_app, flash, redirect, render_template, request, session, url_for

from models import db
from models.models import Trainee, Trainer, User
from routes import (
    generate_next_code,
    get_current_user,
    login_required,
    redirect_to_role_dashboard,
    remove_uploaded_file,
    save_uploaded_file,
)

auth_bp = Blueprint("auth", __name__)


@auth_bp.route("/")
def index():
    """Root entry point: redirect logged-in users to their dashboard, else login."""
    user = get_current_user()
    if user and user.is_active:
        return redirect_to_role_dashboard(user.role)
    return redirect(url_for("auth.login"))


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    """Authenticate users via email and password."""
    user = get_current_user()
    if user and user.is_active:
        return redirect_to_role_dashboard(user.role)

    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        if not email or not password:
            flash("Email and password are required.", "danger")
            return render_template("login.html")

        account = User.query.filter_by(email=email).first()
        if not account or not account.check_password(password):
            flash("Invalid email address or password.", "danger")
            return render_template("login.html")

        if not account.is_active:
            flash("Your account has been deactivated. Please contact an administrator.", "warning")
            return render_template("login.html")

        session.clear()
        session["user_id"] = account.id
        session["user_role"] = account.role
        session["user_name"] = account.full_name

        flash(f"Welcome back, {account.full_name}!", "success")
        return redirect_to_role_dashboard(account.role)

    return render_template("login.html")


@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    """Self-registration endpoint for new trainees or trainers."""
    user = get_current_user()
    if user and user.is_active:
        return redirect_to_role_dashboard(user.role)

    if request.method == "POST":
        full_name = request.form.get("full_name", "").strip()
        email = request.form.get("email", "").strip().lower()
        phone = request.form.get("phone", "").strip()
        role = request.form.get("role", "trainee").strip().lower()
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")
        department = request.form.get("department", "").strip()
        specialization = request.form.get("specialization", "").strip()
        qualification = request.form.get("qualification", "").strip()

        if role not in ("trainee", "trainer"):
            role = "trainee"

        errors = []
        if not full_name:
            errors.append("Full name is required.")
        if not email or "@" not in email:
            errors.append("A valid email address is required.")
        if len(password) < 6:
            errors.append("Password must be at least 6 characters long.")
        if password != confirm_password:
            errors.append("Passwords do not match.")
        if User.query.filter_by(email=email).first():
            errors.append("An account with this email already exists.")

        if errors:
            for err in errors:
                flash(err, "danger")
            return render_template("register.html")

        new_user = User(
            full_name=full_name,
            email=email,
            phone=phone or None,
            role=role,
            is_active=True,
        )
        new_user.set_password(password)
        db.session.add(new_user)
        db.session.flush()

        if role == "trainer":
            trainer = Trainer(
                trainer_code=generate_next_code(Trainer, "trainer_code", "TRN"),
                user_id=new_user.id,
                specialization=specialization or "General Training",
                qualification=qualification or "Certified Instructor",
                experience_years=0,
                skills=specialization or "Communication, Coaching",
                joining_date=date.today(),
                status="Active",
            )
            db.session.add(trainer)
        else:
            trainee = Trainee(
                trainee_code=generate_next_code(Trainee, "trainee_code", "TRE"),
                user_id=new_user.id,
                department=department or "General",
                enrollment_date=date.today(),
                status="Active",
            )
            db.session.add(trainee)

        db.session.commit()
        flash("Registration successful! You can now log in with your credentials.", "success")
        return redirect(url_for("auth.login"))

    return render_template("register.html")


@auth_bp.route("/logout", methods=["POST"])
@login_required
def logout():
    """Clear the user session and redirect to login."""
    session.clear()
    flash("You have been logged out securely.", "info")
    return redirect(url_for("auth.login"))


@auth_bp.route("/profile", methods=["GET", "POST"])
@login_required
def profile():
    """Allow authenticated users to view and update their profile details."""
    user = get_current_user()

    if request.method == "POST":
        action = request.form.get("action", "update_profile")

        if action == "change_password":
            current_pw = request.form.get("current_password", "")
            new_pw = request.form.get("new_password", "")
            confirm_pw = request.form.get("confirm_password", "")

            if not user.check_password(current_pw):
                flash("Current password is incorrect.", "danger")
                return redirect(url_for("auth.profile"))
            if len(new_pw) < 6:
                flash("New password must be at least 6 characters long.", "danger")
                return redirect(url_for("auth.profile"))
            if new_pw != confirm_pw:
                flash("New password and confirmation do not match.", "danger")
                return redirect(url_for("auth.profile"))

            user.set_password(new_pw)
            db.session.commit()
            flash("Password updated successfully.", "success")
            return redirect(url_for("auth.profile"))

        full_name = request.form.get("full_name", "").strip()
        phone = request.form.get("phone", "").strip()

        if not full_name:
            flash("Full name cannot be empty.", "danger")
            return redirect(url_for("auth.profile"))

        user.full_name = full_name
        user.phone = phone or None
        session["user_name"] = user.full_name

        if user.role == "trainer" and user.trainer_profile:
            tp = user.trainer_profile
            tp.specialization = request.form.get("specialization", tp.specialization).strip() or tp.specialization
            tp.qualification = request.form.get("qualification", tp.qualification).strip() or tp.qualification
            tp.skills = request.form.get("skills", tp.skills).strip() or tp.skills
            exp_raw = request.form.get("experience_years", "").strip()
            if exp_raw.isdigit():
                tp.experience_years = int(exp_raw)

            photo = request.files.get("profile_photo")
            if photo and photo.filename:
                saved_name, err = save_uploaded_file(
                    photo,
                    current_app.config["PROFILE_UPLOAD_FOLDER"],
                    current_app.config["ALLOWED_IMAGE_EXTENSIONS"],
                )
                if err:
                    flash(err, "danger")
                    return redirect(url_for("auth.profile"))
                if tp.profile_photo:
                    remove_uploaded_file(current_app.config["PROFILE_UPLOAD_FOLDER"], tp.profile_photo)
                tp.profile_photo = saved_name

        elif user.role == "trainee" and user.trainee_profile:
            trp = user.trainee_profile
            dept = request.form.get("department", "").strip()
            if dept:
                trp.department = dept

        db.session.commit()
        flash("Profile updated successfully.", "success")
        return redirect(url_for("auth.profile"))

    return render_template("profile.html", user=user)
