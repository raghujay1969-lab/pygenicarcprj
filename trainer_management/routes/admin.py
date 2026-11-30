"""Admin routes: dashboard, trainer/trainee CRUD, programs, schedules, attendance, performance, feedback, reports, users."""

from collections import defaultdict
from datetime import date

from flask import Blueprint, current_app, flash, redirect, render_template, request, url_for
from sqlalchemy import or_

from models import db
from models.models import (
    Attendance,
    Enrollment,
    Feedback,
    Trainee,
    Trainer,
    TrainingMaterial,
    TrainingProgram,
    TrainingSession,
    User,
)
from routes import (
    compute_overall_attendance_rate,
    generate_next_code,
    get_current_user,
    parse_date,
    parse_time,
    remove_uploaded_file,
    role_required,
    save_uploaded_file,
)

admin_bp = Blueprint("admin", __name__, url_prefix="/admin")


def _has_overlapping_session(trainer_id: int, session_date, start_time, end_time, exclude_session_id=None):
    """Return True if the trainer already has an overlapping non-cancelled session on session_date."""
    query = TrainingSession.query.filter(
        TrainingSession.trainer_id == trainer_id,
        TrainingSession.session_date == session_date,
        TrainingSession.status != "Cancelled",
        TrainingSession.start_time < end_time,
        TrainingSession.end_time > start_time,
    )
    if exclude_session_id is not None:
        query = query.filter(TrainingSession.id != exclude_session_id)
    return query.first()


@admin_bp.route("/dashboard")
@role_required("admin")
def dashboard():
    """Render the Admin executive dashboard with stats, charts, activities, and upcoming sessions."""
    total_trainers = Trainer.query.count()
    total_trainees = Trainee.query.count()
    total_programs = TrainingProgram.query.count()
    total_sessions = TrainingSession.query.count()
    active_programs = TrainingProgram.query.filter_by(status="Active").count()

    all_attendance = Attendance.query.all()
    overall_attendance_pct = compute_overall_attendance_rate(all_attendance)

    # Attendance distribution for simple CSS/Bootstrap chart
    att_counts = {
        "Present": sum(1 for a in all_attendance if a.status == "Present"),
        "Late": sum(1 for a in all_attendance if a.status == "Late"),
        "Absent": sum(1 for a in all_attendance if a.status == "Absent"),
    }
    att_total = max(1, len(all_attendance))

    # Program status breakdown for simple CSS/Bootstrap chart
    all_programs = TrainingProgram.query.all()
    prog_status_counts = {
        "Active": sum(1 for p in all_programs if p.status == "Active"),
        "Upcoming": sum(1 for p in all_programs if p.status == "Upcoming"),
        "Completed": sum(1 for p in all_programs if p.status == "Completed"),
        "Cancelled": sum(1 for p in all_programs if p.status == "Cancelled"),
    }
    prog_total = max(1, len(all_programs))

    upcoming_sessions = (
        TrainingSession.query.filter(
            TrainingSession.session_date >= date.today(),
            TrainingSession.status == "Scheduled",
        )
        .order_by(TrainingSession.session_date.asc(), TrainingSession.start_time.asc())
        .limit(6)
        .all()
    )

    trainers = Trainer.query.all()

    # Build recent activity feed across latest enrollments, feedbacks, and materials
    activities = []
    for enr in Enrollment.query.order_by(Enrollment.enrolled_at.desc()).limit(4).all():
        activities.append({
            "timestamp": enr.enrolled_at,
            "icon": "bi-person-plus text-primary",
            "text": f"{enr.trainee.user.full_name} enrolled in {enr.program.program_name}",
        })
    for fb in Feedback.query.order_by(Feedback.created_at.desc()).limit(4).all():
        activities.append({
            "timestamp": fb.created_at,
            "icon": "bi-star-fill text-warning",
            "text": f"{fb.trainee.user.full_name} rated {fb.trainer.user.full_name} ({fb.rating}/5)",
        })
    for mat in TrainingMaterial.query.order_by(TrainingMaterial.uploaded_at.desc()).limit(4).all():
        activities.append({
            "timestamp": mat.uploaded_at,
            "icon": "bi-file-earmark-arrow-up text-success",
            "text": f"{mat.trainer.user.full_name} uploaded '{mat.title}'",
        })
    activities.sort(key=lambda item: item["timestamp"], reverse=True)
    recent_activities = activities[:8]

    return render_template(
        "admin/dashboard.html",
        total_trainers=total_trainers,
        total_trainees=total_trainees,
        total_programs=total_programs,
        total_sessions=total_sessions,
        active_programs=active_programs,
        overall_attendance_pct=overall_attendance_pct,
        att_counts=att_counts,
        att_total=att_total,
        prog_status_counts=prog_status_counts,
        prog_total=prog_total,
        upcoming_sessions=upcoming_sessions,
        trainers=trainers,
        recent_activities=recent_activities,
    )


# ---------------------------------------------------------------------------
# Trainer Management
# ---------------------------------------------------------------------------

@admin_bp.route("/trainers")
@role_required("admin")
def trainers():
    """List trainers with search and specialization filtering."""
    search = request.args.get("search", "").strip()
    specialization = request.args.get("specialization", "").strip()
    status = request.args.get("status", "").strip()

    query = Trainer.query.join(User)
    if search:
        like_term = f"%{search}%"
        query = query.filter(
            or_(
                User.full_name.ilike(like_term),
                User.email.ilike(like_term),
                Trainer.trainer_code.ilike(like_term),
                Trainer.skills.ilike(like_term),
            )
        )
    if specialization:
        query = query.filter(Trainer.specialization == specialization)
    if status:
        query = query.filter(Trainer.status == status)

    trainer_list = query.order_by(Trainer.id.desc()).all()
    specializations = sorted({t.specialization for t in Trainer.query.all() if t.specialization})

    return render_template(
        "admin/trainers.html",
        trainers=trainer_list,
        specializations=specializations,
        search=search,
        selected_spec=specialization,
        selected_status=status,
    )


@admin_bp.route("/trainers/add", methods=["GET", "POST"])
@role_required("admin")
def trainer_add():
    """Create a new trainer account and profile."""
    if request.method == "POST":
        full_name = request.form.get("full_name", "").strip()
        email = request.form.get("email", "").strip().lower()
        phone = request.form.get("phone", "").strip()
        password = request.form.get("password", "").strip()
        specialization = request.form.get("specialization", "").strip()
        qualification = request.form.get("qualification", "").strip()
        experience_raw = request.form.get("experience_years", "0").strip()
        skills = request.form.get("skills", "").strip()
        joining_date = parse_date(request.form.get("joining_date", "")) or date.today()
        status = request.form.get("status", "Active").strip()

        if not full_name or not email or not password or not specialization or not qualification or not skills:
            flash("Please complete all required trainer fields.", "danger")
            return render_template("admin/trainer_form.html", trainer=None)
        if User.query.filter_by(email=email).first():
            flash("A user with this email already exists.", "danger")
            return render_template("admin/trainer_form.html", trainer=None)

        photo_name = None
        photo = request.files.get("profile_photo")
        if photo and photo.filename:
            photo_name, err = save_uploaded_file(
                photo,
                current_app.config["PROFILE_UPLOAD_FOLDER"],
                current_app.config["ALLOWED_IMAGE_EXTENSIONS"],
            )
            if err:
                flash(err, "danger")
                return render_template("admin/trainer_form.html", trainer=None)

        user = User(full_name=full_name, email=email, phone=phone or None, role="trainer", is_active=True)
        user.set_password(password)
        db.session.add(user)
        db.session.flush()

        trainer = Trainer(
            trainer_code=generate_next_code(Trainer, "trainer_code", "TRN"),
            user_id=user.id,
            specialization=specialization,
            qualification=qualification,
            experience_years=int(experience_raw) if experience_raw.isdigit() else 0,
            skills=skills,
            joining_date=joining_date,
            profile_photo=photo_name,
            status=status if status in ("Active", "Inactive", "On Leave") else "Active",
        )
        db.session.add(trainer)
        db.session.commit()
        flash(f"Trainer {full_name} ({trainer.trainer_code}) added successfully.", "success")
        return redirect(url_for("admin.trainers"))

    return render_template("admin/trainer_form.html", trainer=None)


@admin_bp.route("/trainers/<int:trainer_id>")
@role_required("admin")
def trainer_detail(trainer_id: int):
    """Display full trainer profile, assigned programs, sessions, and feedback."""
    trainer = Trainer.query.get_or_404(trainer_id)
    return render_template("admin/trainer_detail.html", trainer=trainer)


@admin_bp.route("/trainers/<int:trainer_id>/edit", methods=["GET", "POST"])
@role_required("admin")
def trainer_edit(trainer_id: int):
    """Update an existing trainer's profile and account info."""
    trainer = Trainer.query.get_or_404(trainer_id)

    if request.method == "POST":
        full_name = request.form.get("full_name", "").strip()
        email = request.form.get("email", "").strip().lower()
        phone = request.form.get("phone", "").strip()
        specialization = request.form.get("specialization", "").strip()
        qualification = request.form.get("qualification", "").strip()
        experience_raw = request.form.get("experience_years", "0").strip()
        skills = request.form.get("skills", "").strip()
        joining_date = parse_date(request.form.get("joining_date", "")) or trainer.joining_date
        status = request.form.get("status", "Active").strip()

        if not full_name or not email or not specialization or not qualification or not skills:
            flash("Please complete all required trainer fields.", "danger")
            return render_template("admin/trainer_form.html", trainer=trainer)

        existing = User.query.filter(User.email == email, User.id != trainer.user_id).first()
        if existing:
            flash("Another user is already registered with this email.", "danger")
            return render_template("admin/trainer_form.html", trainer=trainer)

        photo = request.files.get("profile_photo")
        if photo and photo.filename:
            saved_name, err = save_uploaded_file(
                photo,
                current_app.config["PROFILE_UPLOAD_FOLDER"],
                current_app.config["ALLOWED_IMAGE_EXTENSIONS"],
            )
            if err:
                flash(err, "danger")
                return render_template("admin/trainer_form.html", trainer=trainer)
            if trainer.profile_photo:
                remove_uploaded_file(current_app.config["PROFILE_UPLOAD_FOLDER"], trainer.profile_photo)
            trainer.profile_photo = saved_name

        trainer.user.full_name = full_name
        trainer.user.email = email
        trainer.user.phone = phone or None
        trainer.specialization = specialization
        trainer.qualification = qualification
        trainer.experience_years = int(experience_raw) if experience_raw.isdigit() else 0
        trainer.skills = skills
        trainer.joining_date = joining_date
        trainer.status = status if status in ("Active", "Inactive", "On Leave") else trainer.status

        new_password = request.form.get("password", "").strip()
        if new_password:
            trainer.user.set_password(new_password)

        db.session.commit()
        flash("Trainer details updated successfully.", "success")
        return redirect(url_for("admin.trainer_detail", trainer_id=trainer.id))

    return render_template("admin/trainer_form.html", trainer=trainer)


@admin_bp.route("/trainers/<int:trainer_id>/delete", methods=["POST"])
@role_required("admin")
def trainer_delete(trainer_id: int):
    """Delete a trainer and their linked user account."""
    trainer = Trainer.query.get_or_404(trainer_id)
    if trainer.profile_photo:
        remove_uploaded_file(current_app.config["PROFILE_UPLOAD_FOLDER"], trainer.profile_photo)
    user = trainer.user
    name = user.full_name
    db.session.delete(user)
    db.session.commit()
    flash(f"Trainer '{name}' deleted.", "info")
    return redirect(url_for("admin.trainers"))


# ---------------------------------------------------------------------------
# Trainee Management
# ---------------------------------------------------------------------------

@admin_bp.route("/trainees")
@role_required("admin")
def trainees():
    """List trainees with search, department, program, and status filters."""
    search = request.args.get("search", "").strip()
    department = request.args.get("department", "").strip()
    program_id = request.args.get("program_id", "").strip()
    status = request.args.get("status", "").strip()

    query = Trainee.query.join(User)
    if search:
        like_term = f"%{search}%"
        query = query.filter(
            or_(
                User.full_name.ilike(like_term),
                User.email.ilike(like_term),
                Trainee.trainee_code.ilike(like_term),
                Trainee.department.ilike(like_term),
            )
        )
    if department:
        query = query.filter(Trainee.department == department)
    if status:
        query = query.filter(Trainee.status == status)
    if program_id and program_id.isdigit():
        query = query.join(Enrollment).filter(Enrollment.program_id == int(program_id))

    trainee_list = query.order_by(Trainee.id.desc()).all()
    departments = sorted({t.department for t in Trainee.query.all() if t.department})
    programs = TrainingProgram.query.order_by(TrainingProgram.program_name).all()

    return render_template(
        "admin/trainees.html",
        trainees=trainee_list,
        departments=departments,
        programs=programs,
        search=search,
        selected_department=department,
        selected_program=program_id,
        selected_status=status,
    )


@admin_bp.route("/trainees/add", methods=["GET", "POST"])
@role_required("admin")
def trainee_add():
    """Create a new trainee account and optionally enroll in a program."""
    programs = TrainingProgram.query.order_by(TrainingProgram.program_name).all()

    if request.method == "POST":
        full_name = request.form.get("full_name", "").strip()
        email = request.form.get("email", "").strip().lower()
        phone = request.form.get("phone", "").strip()
        password = request.form.get("password", "").strip()
        department = request.form.get("department", "").strip()
        enrollment_date = parse_date(request.form.get("enrollment_date", "")) or date.today()
        status = request.form.get("status", "Active").strip()
        program_id = request.form.get("program_id", "").strip()

        if not full_name or not email or not password or not department:
            flash("Please complete all required trainee fields.", "danger")
            return render_template("admin/trainee_form.html", trainee=None, programs=programs)
        if User.query.filter_by(email=email).first():
            flash("A user with this email already exists.", "danger")
            return render_template("admin/trainee_form.html", trainee=None, programs=programs)

        user = User(full_name=full_name, email=email, phone=phone or None, role="trainee", is_active=True)
        user.set_password(password)
        db.session.add(user)
        db.session.flush()

        trainee = Trainee(
            trainee_code=generate_next_code(Trainee, "trainee_code", "TRE"),
            user_id=user.id,
            department=department,
            enrollment_date=enrollment_date,
            status=status if status in ("Active", "Inactive", "Completed") else "Active",
        )
        db.session.add(trainee)
        db.session.flush()

        if program_id and program_id.isdigit():
            program = db.session.get(TrainingProgram, int(program_id))
            if program:
                if program.is_full:
                    flash(f"Trainee created, but '{program.program_name}' is at full capacity.", "warning")
                else:
                    db.session.add(Enrollment(trainee_id=trainee.id, program_id=program.id))

        db.session.commit()
        flash(f"Trainee {full_name} ({trainee.trainee_code}) added successfully.", "success")
        return redirect(url_for("admin.trainees"))

    return render_template("admin/trainee_form.html", trainee=None, programs=programs)


@admin_bp.route("/trainees/<int:trainee_id>")
@role_required("admin")
def trainee_detail(trainee_id: int):
    """Display full trainee profile, enrollments, and attendance records."""
    trainee = Trainee.query.get_or_404(trainee_id)
    enrolled_ids = {e.program_id for e in trainee.enrollments}
    available_programs = [
        p for p in TrainingProgram.query.order_by(TrainingProgram.program_name).all() if p.id not in enrolled_ids
    ]
    return render_template(
        "admin/trainee_detail.html",
        trainee=trainee,
        available_programs=available_programs,
    )


@admin_bp.route("/trainees/<int:trainee_id>/edit", methods=["GET", "POST"])
@role_required("admin")
def trainee_edit(trainee_id: int):
    """Update trainee account and profile fields."""
    trainee = Trainee.query.get_or_404(trainee_id)
    programs = TrainingProgram.query.order_by(TrainingProgram.program_name).all()

    if request.method == "POST":
        full_name = request.form.get("full_name", "").strip()
        email = request.form.get("email", "").strip().lower()
        phone = request.form.get("phone", "").strip()
        department = request.form.get("department", "").strip()
        enrollment_date = parse_date(request.form.get("enrollment_date", "")) or trainee.enrollment_date
        status = request.form.get("status", "Active").strip()

        if not full_name or not email or not department:
            flash("Please complete all required trainee fields.", "danger")
            return render_template("admin/trainee_form.html", trainee=trainee, programs=programs)

        existing = User.query.filter(User.email == email, User.id != trainee.user_id).first()
        if existing:
            flash("Another user is already registered with this email.", "danger")
            return render_template("admin/trainee_form.html", trainee=trainee, programs=programs)

        trainee.user.full_name = full_name
        trainee.user.email = email
        trainee.user.phone = phone or None
        trainee.department = department
        trainee.enrollment_date = enrollment_date
        trainee.status = status if status in ("Active", "Inactive", "Completed") else trainee.status

        new_password = request.form.get("password", "").strip()
        if new_password:
            trainee.user.set_password(new_password)

        db.session.commit()
        flash("Trainee details updated successfully.", "success")
        return redirect(url_for("admin.trainee_detail", trainee_id=trainee.id))

    return render_template("admin/trainee_form.html", trainee=trainee, programs=programs)


@admin_bp.route("/trainees/<int:trainee_id>/delete", methods=["POST"])
@role_required("admin")
def trainee_delete(trainee_id: int):
    """Delete a trainee and linked user account."""
    trainee = Trainee.query.get_or_404(trainee_id)
    user = trainee.user
    name = user.full_name
    db.session.delete(user)
    db.session.commit()
    flash(f"Trainee '{name}' deleted.", "info")
    return redirect(url_for("admin.trainees"))


# ---------------------------------------------------------------------------
# Training Program Management & Enrollments
# ---------------------------------------------------------------------------

@admin_bp.route("/programs")
@role_required("admin")
def programs():
    """List training programs with search and status filtering."""
    search = request.args.get("search", "").strip()
    status = request.args.get("status", "").strip()

    query = TrainingProgram.query
    if search:
        like_term = f"%{search}%"
        query = query.filter(
            or_(
                TrainingProgram.program_name.ilike(like_term),
                TrainingProgram.category.ilike(like_term),
            )
        )
    if status:
        query = query.filter(TrainingProgram.status == status)

    program_list = query.order_by(TrainingProgram.start_date.desc()).all()
    return render_template(
        "admin/programs.html",
        programs=program_list,
        search=search,
        selected_status=status,
    )


@admin_bp.route("/programs/add", methods=["GET", "POST"])
@role_required("admin")
def program_add():
    """Create a new training program and assign a trainer."""
    trainers = Trainer.query.filter_by(status="Active").all()

    if request.method == "POST":
        program_name = request.form.get("program_name", "").strip()
        description = request.form.get("description", "").strip()
        category = request.form.get("category", "").strip()
        duration = request.form.get("duration", "").strip()
        start_date = parse_date(request.form.get("start_date", ""))
        end_date = parse_date(request.form.get("end_date", ""))
        trainer_id_raw = request.form.get("trainer_id", "").strip()
        max_capacity_raw = request.form.get("max_capacity", "25").strip()
        mode = request.form.get("mode", "Online").strip()
        status = request.form.get("status", "Upcoming").strip()

        if not program_name or not description or not category or not duration or not start_date or not end_date:
            flash("Please fill in all required program fields.", "danger")
            return render_template("admin/program_form.html", program=None, trainers=trainers)
        if end_date < start_date:
            flash("End date cannot be earlier than start date.", "danger")
            return render_template("admin/program_form.html", program=None, trainers=trainers)
        if TrainingProgram.query.filter_by(program_name=program_name).first():
            flash("A program with this name already exists.", "danger")
            return render_template("admin/program_form.html", program=None, trainers=trainers)

        max_capacity = int(max_capacity_raw) if max_capacity_raw.isdigit() and int(max_capacity_raw) > 0 else 25
        trainer_id = int(trainer_id_raw) if trainer_id_raw.isdigit() else None

        program = TrainingProgram(
            program_name=program_name,
            description=description,
            category=category,
            duration=duration,
            start_date=start_date,
            end_date=end_date,
            trainer_id=trainer_id,
            max_capacity=max_capacity,
            mode=mode if mode in ("Online", "Offline") else "Online",
            status=status if status in ("Upcoming", "Active", "Completed", "Cancelled") else "Upcoming",
        )
        db.session.add(program)
        db.session.commit()
        flash(f"Training program '{program_name}' created.", "success")
        return redirect(url_for("admin.programs"))

    return render_template("admin/program_form.html", program=None, trainers=trainers)


@admin_bp.route("/programs/<int:program_id>")
@role_required("admin")
def program_detail(program_id: int):
    """Display program details, enrolled trainees, sessions, and materials."""
    program = TrainingProgram.query.get_or_404(program_id)
    enrolled_trainee_ids = {e.trainee_id for e in program.enrollments}
    available_trainees = [
        t for t in Trainee.query.join(User).order_by(User.full_name).all()
        if t.id not in enrolled_trainee_ids
    ]
    return render_template(
        "admin/program_detail.html",
        program=program,
        available_trainees=available_trainees,
    )


@admin_bp.route("/programs/<int:program_id>/edit", methods=["GET", "POST"])
@role_required("admin")
def program_edit(program_id: int):
    """Edit an existing training program."""
    program = TrainingProgram.query.get_or_404(program_id)
    trainers = Trainer.query.all()

    if request.method == "POST":
        program_name = request.form.get("program_name", "").strip()
        description = request.form.get("description", "").strip()
        category = request.form.get("category", "").strip()
        duration = request.form.get("duration", "").strip()
        start_date = parse_date(request.form.get("start_date", ""))
        end_date = parse_date(request.form.get("end_date", ""))
        trainer_id_raw = request.form.get("trainer_id", "").strip()
        max_capacity_raw = request.form.get("max_capacity", "25").strip()
        mode = request.form.get("mode", "Online").strip()
        status = request.form.get("status", "Upcoming").strip()

        if not program_name or not description or not category or not duration or not start_date or not end_date:
            flash("Please fill in all required program fields.", "danger")
            return render_template("admin/program_form.html", program=program, trainers=trainers)
        if end_date < start_date:
            flash("End date cannot be earlier than start date.", "danger")
            return render_template("admin/program_form.html", program=program, trainers=trainers)

        duplicate = TrainingProgram.query.filter(
            TrainingProgram.program_name == program_name,
            TrainingProgram.id != program.id,
        ).first()
        if duplicate:
            flash("Another program already uses that name.", "danger")
            return render_template("admin/program_form.html", program=program, trainers=trainers)

        new_capacity = int(max_capacity_raw) if max_capacity_raw.isdigit() and int(max_capacity_raw) > 0 else program.max_capacity
        if new_capacity < program.active_enrollment_count:
            flash(
                f"Capacity cannot be lower than currently enrolled trainees ({program.active_enrollment_count}).",
                "danger",
            )
            return render_template("admin/program_form.html", program=program, trainers=trainers)

        program.program_name = program_name
        program.description = description
        program.category = category
        program.duration = duration
        program.start_date = start_date
        program.end_date = end_date
        program.trainer_id = int(trainer_id_raw) if trainer_id_raw.isdigit() else None
        program.max_capacity = new_capacity
        program.mode = mode if mode in ("Online", "Offline") else program.mode
        program.status = status if status in ("Upcoming", "Active", "Completed", "Cancelled") else program.status

        db.session.commit()
        flash("Training program updated.", "success")
        return redirect(url_for("admin.program_detail", program_id=program.id))

    return render_template("admin/program_form.html", program=program, trainers=trainers)


@admin_bp.route("/programs/<int:program_id>/delete", methods=["POST"])
@role_required("admin")
def program_delete(program_id: int):
    """Delete a training program."""
    program = TrainingProgram.query.get_or_404(program_id)
    name = program.program_name
    db.session.delete(program)
    db.session.commit()
    flash(f"Training program '{name}' deleted.", "info")
    return redirect(url_for("admin.programs"))


@admin_bp.route("/programs/<int:program_id>/enroll", methods=["POST"])
@role_required("admin")
def program_enroll(program_id: int):
    """Enroll a trainee into a training program while enforcing capacity."""
    program = TrainingProgram.query.get_or_404(program_id)
    trainee_id_raw = request.form.get("trainee_id", "").strip()
    next_url = request.form.get("next") or url_for("admin.program_detail", program_id=program.id)

    if not trainee_id_raw.isdigit():
        flash("Please select a valid trainee.", "danger")
        return redirect(next_url)

    trainee = Trainee.query.get_or_404(int(trainee_id_raw))
    if Enrollment.query.filter_by(trainee_id=trainee.id, program_id=program.id).first():
        flash(f"{trainee.user.full_name} is already enrolled in this program.", "warning")
        return redirect(next_url)

    if program.is_full:
        flash(f"Cannot enroll: '{program.program_name}' has reached maximum capacity ({program.max_capacity}).", "danger")
        return redirect(next_url)

    enrollment = Enrollment(trainee_id=trainee.id, program_id=program.id)
    db.session.add(enrollment)
    db.session.commit()
    flash(f"{trainee.user.full_name} enrolled in '{program.program_name}'.", "success")
    return redirect(next_url)


@admin_bp.route("/enrollments/<int:enrollment_id>/delete", methods=["POST"])
@role_required("admin")
def enrollment_delete(enrollment_id: int):
    """Remove a trainee's enrollment from a program."""
    enrollment = Enrollment.query.get_or_404(enrollment_id)
    program_id = enrollment.program_id
    db.session.delete(enrollment)
    db.session.commit()
    flash("Enrollment removed.", "info")
    return redirect(request.form.get("next") or url_for("admin.program_detail", program_id=program_id))


# ---------------------------------------------------------------------------
# Training Schedule Management
# ---------------------------------------------------------------------------

@admin_bp.route("/schedules")
@role_required("admin")
def schedules():
    """Display training schedules in table or calendar-grouped layout."""
    view_mode = request.args.get("view", "table")
    status_filter = request.args.get("status", "").strip()
    trainer_id = request.args.get("trainer_id", "").strip()

    query = TrainingSession.query
    if status_filter:
        query = query.filter(TrainingSession.status == status_filter)
    if trainer_id and trainer_id.isdigit():
        query = query.filter(TrainingSession.trainer_id == int(trainer_id))

    all_sessions = query.order_by(TrainingSession.session_date.asc(), TrainingSession.start_time.asc()).all()
    today = date.today()
    upcoming = [s for s in all_sessions if s.session_date >= today and s.status == "Scheduled"]
    completed_or_past = [s for s in all_sessions if s not in upcoming]

    grouped_calendar = defaultdict(list)
    for s in all_sessions:
        grouped_calendar[s.session_date].append(s)

    trainers = Trainer.query.join(User).order_by(User.full_name).all()
    return render_template(
        "admin/schedules.html",
        view_mode=view_mode,
        upcoming_sessions=upcoming,
        past_sessions=completed_or_past,
        grouped_calendar=dict(sorted(grouped_calendar.items())),
        trainers=trainers,
        selected_status=status_filter,
        selected_trainer=trainer_id,
    )


@admin_bp.route("/schedules/add", methods=["GET", "POST"])
@role_required("admin")
def schedule_add():
    """Schedule a new training session with trainer overlap validation."""
    programs = TrainingProgram.query.order_by(TrainingProgram.program_name).all()
    trainers = Trainer.query.filter_by(status="Active").all()

    if request.method == "POST":
        program_id = request.form.get("program_id", "").strip()
        trainer_id = request.form.get("trainer_id", "").strip()
        title = request.form.get("title", "").strip()
        session_date = parse_date(request.form.get("session_date", ""))
        start_time = parse_time(request.form.get("start_time", ""))
        end_time = parse_time(request.form.get("end_time", ""))
        location_or_link = request.form.get("location_or_link", "").strip()
        status = request.form.get("status", "Scheduled").strip()
        notes = request.form.get("notes", "").strip()

        if not (program_id.isdigit() and trainer_id.isdigit() and title and session_date and start_time and end_time and location_or_link):
            flash("Please complete all required schedule fields.", "danger")
            return render_template("admin/schedule_form.html", session_obj=None, programs=programs, trainers=trainers)

        if end_time <= start_time:
            flash("End time must be later than start time.", "danger")
            return render_template("admin/schedule_form.html", session_obj=None, programs=programs, trainers=trainers)

        if status != "Cancelled":
            conflict = _has_overlapping_session(int(trainer_id), session_date, start_time, end_time)
            if conflict:
                flash(
                    f"Schedule conflict: Trainer already has '{conflict.title}' on {conflict.session_date} "
                    f"from {conflict.start_time.strftime('%H:%M')} to {conflict.end_time.strftime('%H:%M')}.",
                    "danger",
                )
                return render_template("admin/schedule_form.html", session_obj=None, programs=programs, trainers=trainers)

        new_session = TrainingSession(
            program_id=int(program_id),
            trainer_id=int(trainer_id),
            title=title,
            session_date=session_date,
            start_time=start_time,
            end_time=end_time,
            location_or_link=location_or_link,
            status=status if status in ("Scheduled", "Completed", "Cancelled") else "Scheduled",
            notes=notes or None,
        )
        db.session.add(new_session)
        db.session.commit()
        flash("Training session scheduled successfully.", "success")
        return redirect(url_for("admin.schedules"))

    return render_template("admin/schedule_form.html", session_obj=None, programs=programs, trainers=trainers)


@admin_bp.route("/schedules/<int:session_id>/edit", methods=["GET", "POST"])
@role_required("admin")
def schedule_edit(session_id: int):
    """Edit an existing training session while preventing trainer overlaps."""
    session_obj = TrainingSession.query.get_or_404(session_id)
    programs = TrainingProgram.query.order_by(TrainingProgram.program_name).all()
    trainers = Trainer.query.all()

    if request.method == "POST":
        program_id = request.form.get("program_id", "").strip()
        trainer_id = request.form.get("trainer_id", "").strip()
        title = request.form.get("title", "").strip()
        session_date = parse_date(request.form.get("session_date", ""))
        start_time = parse_time(request.form.get("start_time", ""))
        end_time = parse_time(request.form.get("end_time", ""))
        location_or_link = request.form.get("location_or_link", "").strip()
        status = request.form.get("status", "Scheduled").strip()
        notes = request.form.get("notes", "").strip()

        if not (program_id.isdigit() and trainer_id.isdigit() and title and session_date and start_time and end_time and location_or_link):
            flash("Please complete all required schedule fields.", "danger")
            return render_template("admin/schedule_form.html", session_obj=session_obj, programs=programs, trainers=trainers)

        if end_time <= start_time:
            flash("End time must be later than start time.", "danger")
            return render_template("admin/schedule_form.html", session_obj=session_obj, programs=programs, trainers=trainers)

        if status != "Cancelled":
            conflict = _has_overlapping_session(
                int(trainer_id), session_date, start_time, end_time, exclude_session_id=session_obj.id
            )
            if conflict:
                flash(
                    f"Schedule conflict: Trainer already has '{conflict.title}' on {conflict.session_date} "
                    f"from {conflict.start_time.strftime('%H:%M')} to {conflict.end_time.strftime('%H:%M')}.",
                    "danger",
                )
                return render_template("admin/schedule_form.html", session_obj=session_obj, programs=programs, trainers=trainers)

        session_obj.program_id = int(program_id)
        session_obj.trainer_id = int(trainer_id)
        session_obj.title = title
        session_obj.session_date = session_date
        session_obj.start_time = start_time
        session_obj.end_time = end_time
        session_obj.location_or_link = location_or_link
        session_obj.status = status if status in ("Scheduled", "Completed", "Cancelled") else session_obj.status
        session_obj.notes = notes or None

        db.session.commit()
        flash("Training session updated.", "success")
        return redirect(url_for("admin.schedules"))

    return render_template("admin/schedule_form.html", session_obj=session_obj, programs=programs, trainers=trainers)


@admin_bp.route("/schedules/<int:session_id>/delete", methods=["POST"])
@role_required("admin")
def schedule_delete(session_id: int):
    """Delete a scheduled training session."""
    session_obj = TrainingSession.query.get_or_404(session_id)
    db.session.delete(session_obj)
    db.session.commit()
    flash("Training session deleted.", "info")
    return redirect(url_for("admin.schedules"))


# ---------------------------------------------------------------------------
# Attendance, Performance, Feedback, Reports & User Accounts
# ---------------------------------------------------------------------------

@admin_bp.route("/attendance")
@role_required("admin")
def attendance():
    """Monitor attendance across programs, trainers, and sessions."""
    program_id = request.args.get("program_id", "").strip()
    trainer_id = request.args.get("trainer_id", "").strip()
    status = request.args.get("status", "").strip()

    query = Attendance.query.join(TrainingSession)
    if program_id and program_id.isdigit():
        query = query.filter(TrainingSession.program_id == int(program_id))
    if trainer_id and trainer_id.isdigit():
        query = query.filter(TrainingSession.trainer_id == int(trainer_id))
    if status:
        query = query.filter(Attendance.status == status)

    records = query.order_by(TrainingSession.session_date.desc(), Attendance.marked_at.desc()).all()
    overall_pct = compute_overall_attendance_rate(records)

    programs = TrainingProgram.query.order_by(TrainingProgram.program_name).all()
    trainers = Trainer.query.join(User).order_by(User.full_name).all()
    return render_template(
        "admin/attendance.html",
        records=records,
        overall_pct=overall_pct,
        programs=programs,
        trainers=trainers,
        selected_program=program_id,
        selected_trainer=trainer_id,
        selected_status=status,
    )


@admin_bp.route("/performance")
@role_required("admin")
def performance():
    """Display comprehensive trainer performance metrics and progress bars."""
    trainers = Trainer.query.join(User).order_by(User.full_name).all()
    return render_template("admin/performance.html", trainers=trainers)


@admin_bp.route("/feedback")
@role_required("admin")
def feedback():
    """View all trainee feedback and ratings with filters."""
    trainer_id = request.args.get("trainer_id", "").strip()
    program_id = request.args.get("program_id", "").strip()

    query = Feedback.query
    if trainer_id and trainer_id.isdigit():
        query = query.filter(Feedback.trainer_id == int(trainer_id))
    if program_id and program_id.isdigit():
        query = query.filter(Feedback.program_id == int(program_id))

    feedback_list = query.order_by(Feedback.created_at.desc()).all()
    trainers = Trainer.query.join(User).order_by(User.full_name).all()
    programs = TrainingProgram.query.order_by(TrainingProgram.program_name).all()

    return render_template(
        "admin/feedback.html",
        feedbacks=feedback_list,
        trainers=trainers,
        programs=programs,
        selected_trainer=trainer_id,
        selected_program=program_id,
    )


@admin_bp.route("/reports")
@role_required("admin")
def reports():
    """Generate filterable, print-ready reports across 6 categories."""
    report_type = request.args.get("type", "trainers").strip()
    start_date = parse_date(request.args.get("start_date", ""))
    end_date = parse_date(request.args.get("end_date", ""))
    trainer_id = request.args.get("trainer_id", "").strip()
    program_id = request.args.get("program_id", "").strip()

    trainers_all = Trainer.query.join(User).order_by(User.full_name).all()
    programs_all = TrainingProgram.query.order_by(TrainingProgram.program_name).all()

    data = []
    if report_type == "trainers":
        q = Trainer.query.join(User)
        if trainer_id.isdigit():
            q = q.filter(Trainer.id == int(trainer_id))
        if start_date:
            q = q.filter(Trainer.joining_date >= start_date)
        if end_date:
            q = q.filter(Trainer.joining_date <= end_date)
        data = q.order_by(User.full_name).all()

    elif report_type == "trainees":
        q = Trainee.query.join(User)
        if program_id.isdigit():
            q = q.join(Enrollment).filter(Enrollment.program_id == int(program_id))
        if start_date:
            q = q.filter(Trainee.enrollment_date >= start_date)
        if end_date:
            q = q.filter(Trainee.enrollment_date <= end_date)
        data = q.order_by(User.full_name).all()

    elif report_type == "programs":
        q = TrainingProgram.query
        if trainer_id.isdigit():
            q = q.filter(TrainingProgram.trainer_id == int(trainer_id))
        if program_id.isdigit():
            q = q.filter(TrainingProgram.id == int(program_id))
        if start_date:
            q = q.filter(TrainingProgram.start_date >= start_date)
        if end_date:
            q = q.filter(TrainingProgram.end_date <= end_date)
        data = q.order_by(TrainingProgram.start_date.desc()).all()

    elif report_type == "attendance":
        q = Attendance.query.join(TrainingSession)
        if trainer_id.isdigit():
            q = q.filter(TrainingSession.trainer_id == int(trainer_id))
        if program_id.isdigit():
            q = q.filter(TrainingSession.program_id == int(program_id))
        if start_date:
            q = q.filter(TrainingSession.session_date >= start_date)
        if end_date:
            q = q.filter(TrainingSession.session_date <= end_date)
        data = q.order_by(TrainingSession.session_date.desc()).all()

    elif report_type == "performance":
        q = Trainer.query.join(User)
        if trainer_id.isdigit():
            q = q.filter(Trainer.id == int(trainer_id))
        data = q.order_by(User.full_name).all()

    elif report_type == "completion":
        q = Enrollment.query.join(TrainingProgram)
        if trainer_id.isdigit():
            q = q.filter(TrainingProgram.trainer_id == int(trainer_id))
        if program_id.isdigit():
            q = q.filter(Enrollment.program_id == int(program_id))
        if start_date:
            q = q.filter(TrainingProgram.start_date >= start_date)
        if end_date:
            q = q.filter(TrainingProgram.end_date <= end_date)
        data = q.order_by(Enrollment.enrolled_at.desc()).all()

    return render_template(
        "admin/reports.html",
        report_type=report_type,
        data=data,
        trainers=trainers_all,
        programs=programs_all,
        selected_trainer=trainer_id,
        selected_program=program_id,
        start_date=request.args.get("start_date", ""),
        end_date=request.args.get("end_date", ""),
        today=date.today(),
    )


@admin_bp.route("/users")
@role_required("admin")
def users():
    """Manage all system user accounts."""
    role_filter = request.args.get("role", "").strip()
    search = request.args.get("search", "").strip()

    query = User.query
    if role_filter:
        query = query.filter(User.role == role_filter)
    if search:
        like_term = f"%{search}%"
        query = query.filter(or_(User.full_name.ilike(like_term), User.email.ilike(like_term)))

    user_list = query.order_by(User.created_at.desc()).all()
    return render_template(
        "admin/users.html",
        users=user_list,
        selected_role=role_filter,
        search=search,
    )


@admin_bp.route("/users/<int:user_id>/toggle", methods=["POST"])
@role_required("admin")
def user_toggle(user_id: int):
    """Activate or deactivate a user account."""
    current = get_current_user()
    target = User.query.get_or_404(user_id)
    if target.id == current.id:
        flash("You cannot deactivate your own active admin account.", "warning")
        return redirect(url_for("admin.users"))

    target.is_active = not target.is_active
    db.session.commit()
    state = "activated" if target.is_active else "deactivated"
    flash(f"Account for {target.full_name} {state}.", "success")
    return redirect(url_for("admin.users"))


@admin_bp.route("/users/<int:user_id>/delete", methods=["POST"])
@role_required("admin")
def user_delete(user_id: int):
    """Delete a user account (excluding self)."""
    current = get_current_user()
    target = User.query.get_or_404(user_id)
    if target.id == current.id:
        flash("You cannot delete your own account.", "danger")
        return redirect(url_for("admin.users"))

    name = target.full_name
    db.session.delete(target)
    db.session.commit()
    flash(f"User '{name}' deleted.", "info")
    return redirect(url_for("admin.users"))
