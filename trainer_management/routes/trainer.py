"""Trainer routes: dashboard, assigned programs, schedules, trainees/progress, attendance, materials, performance."""

from datetime import date

from flask import Blueprint, current_app, flash, redirect, render_template, request, send_from_directory, url_for

from models import db
from models.models import (
    Attendance,
    Enrollment,
    TrainingMaterial,
    TrainingProgram,
    TrainingSession,
)
from routes import (
    get_current_user,
    remove_uploaded_file,
    role_required,
    save_uploaded_file,
)

trainer_bp = Blueprint("trainer", __name__, url_prefix="/trainer")


def _get_trainer_or_abort():
    user = get_current_user()
    if not user or not user.trainer_profile:
        flash("Trainer profile not found for this account.", "danger")
        return None
    return user.trainer_profile


@trainer_bp.route("/dashboard")
@role_required("trainer")
def dashboard():
    """Render the trainer workspace dashboard."""
    trainer = _get_trainer_or_abort()
    if not trainer:
        return redirect(url_for("auth.profile"))

    today = date.today()
    upcoming_sessions = (
        TrainingSession.query.filter(
            TrainingSession.trainer_id == trainer.id,
            TrainingSession.session_date >= today,
            TrainingSession.status == "Scheduled",
        )
        .order_by(TrainingSession.session_date.asc(), TrainingSession.start_time.asc())
        .all()
    )

    return render_template(
        "trainer/dashboard.html",
        trainer=trainer,
        upcoming_sessions=upcoming_sessions,
    )


@trainer_bp.route("/programs")
@role_required("trainer")
def programs():
    """List training programs assigned to the current trainer."""
    trainer = _get_trainer_or_abort()
    if not trainer:
        return redirect(url_for("auth.profile"))

    assigned_programs = (
        TrainingProgram.query.filter_by(trainer_id=trainer.id)
        .order_by(TrainingProgram.start_date.desc())
        .all()
    )
    return render_template("trainer/programs.html", trainer=trainer, programs=assigned_programs)


@trainer_bp.route("/schedules")
@role_required("trainer")
def schedules():
    """View training schedules assigned to the current trainer."""
    trainer = _get_trainer_or_abort()
    if not trainer:
        return redirect(url_for("auth.profile"))

    sessions = (
        TrainingSession.query.filter_by(trainer_id=trainer.id)
        .order_by(TrainingSession.session_date.asc(), TrainingSession.start_time.asc())
        .all()
    )
    today = date.today()
    upcoming = [s for s in sessions if s.session_date >= today and s.status == "Scheduled"]
    completed_or_past = [s for s in sessions if s not in upcoming]
    return render_template(
        "trainer/schedules.html",
        upcoming_sessions=upcoming,
        past_sessions=completed_or_past,
    )


@trainer_bp.route("/schedules/<int:session_id>/complete", methods=["POST"])
@role_required("trainer")
def complete_session(session_id: int):
    """Allow the assigned trainer to mark their session as Completed."""
    trainer = _get_trainer_or_abort()
    session_obj = TrainingSession.query.get_or_404(session_id)
    if not trainer or session_obj.trainer_id != trainer.id:
        flash("You can only update your own assigned sessions.", "danger")
        return redirect(url_for("trainer.schedules"))

    session_obj.status = "Completed"
    db.session.commit()
    flash(f"Session '{session_obj.title}' marked as Completed.", "success")
    return redirect(url_for("trainer.schedules"))


@trainer_bp.route("/trainees", methods=["GET", "POST"])
@role_required("trainer")
def trainees():
    """View trainees enrolled in trainer's programs and update their training progress."""
    trainer = _get_trainer_or_abort()
    if not trainer:
        return redirect(url_for("auth.profile"))

    if request.method == "POST":
        enrollment_id = request.form.get("enrollment_id", "").strip()
        progress_raw = request.form.get("progress_percentage", "0").strip()
        completion_status = request.form.get("completion_status", "In Progress").strip()

        if enrollment_id.isdigit():
            enrollment = Enrollment.query.get_or_404(int(enrollment_id))
            if enrollment.program.trainer_id != trainer.id:
                flash("Unauthorized: this trainee is not in your assigned program.", "danger")
                return redirect(url_for("trainer.trainees"))

            progress = int(progress_raw) if progress_raw.isdigit() else enrollment.progress_percentage
            progress = max(0, min(100, progress))
            enrollment.progress_percentage = progress
            if completion_status in ("In Progress", "Completed", "Dropped"):
                enrollment.completion_status = completion_status
            if enrollment.completion_status == "Completed":
                enrollment.progress_percentage = 100

            db.session.commit()
            flash(f"Progress updated for {enrollment.trainee.user.full_name}.", "success")
        return redirect(url_for("trainer.trainees"))

    program_ids = [p.id for p in trainer.programs]
    enrollments = []
    if program_ids:
        enrollments = (
            Enrollment.query.filter(Enrollment.program_id.in_(program_ids))
            .order_by(Enrollment.program_id, Enrollment.enrolled_at.desc())
            .all()
        )
    return render_template("trainer/trainees.html", trainer=trainer, enrollments=enrollments)


@trainer_bp.route("/attendance", methods=["GET", "POST"])
@role_required("trainer")
def attendance():
    """Mark or update trainee attendance for the trainer's assigned sessions."""
    trainer = _get_trainer_or_abort()
    if not trainer:
        return redirect(url_for("auth.profile"))

    sessions = (
        TrainingSession.query.filter_by(trainer_id=trainer.id)
        .order_by(TrainingSession.session_date.desc(), TrainingSession.start_time.desc())
        .all()
    )

    selected_session_id = request.args.get("session_id") or request.form.get("session_id")
    selected_session = None
    if selected_session_id and str(selected_session_id).isdigit():
        candidate = db.session.get(TrainingSession, int(selected_session_id))
        if candidate and candidate.trainer_id == trainer.id:
            selected_session = candidate
    elif sessions:
        selected_session = sessions[0]

    if request.method == "POST" and selected_session:
        enrollments = [
            e for e in selected_session.program.enrollments if e.completion_status != "Dropped"
        ]
        for enr in enrollments:
            status_val = request.form.get(f"status_{enr.trainee_id}", "Present").strip()
            remarks_val = request.form.get(f"remarks_{enr.trainee_id}", "").strip()
            if status_val not in ("Present", "Absent", "Late"):
                status_val = "Present"

            existing = Attendance.query.filter_by(
                session_id=selected_session.id, trainee_id=enr.trainee_id
            ).first()
            if existing:
                existing.status = status_val
                existing.remarks = remarks_val or None
            else:
                db.session.add(
                    Attendance(
                        session_id=selected_session.id,
                        trainee_id=enr.trainee_id,
                        status=status_val,
                        remarks=remarks_val or None,
                    )
                )

        db.session.commit()
        flash(f"Attendance saved for '{selected_session.title}'.", "success")
        return redirect(url_for("trainer.attendance", session_id=selected_session.id))

    enrollments = []
    existing_map = {}
    if selected_session:
        enrollments = [
            e for e in selected_session.program.enrollments if e.completion_status != "Dropped"
        ]
        existing_map = {
            a.trainee_id: a for a in selected_session.attendance_records
        }

    return render_template(
        "trainer/attendance.html",
        sessions=sessions,
        selected_session=selected_session,
        enrollments=enrollments,
        existing_map=existing_map,
    )


@trainer_bp.route("/materials", methods=["GET", "POST"])
@role_required("trainer")
def materials():
    """Upload and manage training materials for assigned programs."""
    trainer = _get_trainer_or_abort()
    if not trainer:
        return redirect(url_for("auth.profile"))

    if request.method == "POST":
        program_id = request.form.get("program_id", "").strip()
        title = request.form.get("title", "").strip()
        description = request.form.get("description", "").strip()
        uploaded_file = request.files.get("material_file")

        if not program_id.isdigit() or not title or not uploaded_file or not uploaded_file.filename:
            flash("Program, title, and a valid file are required.", "danger")
            return redirect(url_for("trainer.materials"))

        program = TrainingProgram.query.get_or_404(int(program_id))
        if program.trainer_id != trainer.id:
            flash("You can only upload materials to your assigned programs.", "danger")
            return redirect(url_for("trainer.materials"))

        saved_name, err = save_uploaded_file(
            uploaded_file,
            current_app.config["MATERIAL_UPLOAD_FOLDER"],
            current_app.config["ALLOWED_MATERIAL_EXTENSIONS"],
        )
        if err:
            flash(err, "danger")
            return redirect(url_for("trainer.materials"))

        material = TrainingMaterial(
            program_id=program.id,
            trainer_id=trainer.id,
            title=title,
            description=description or None,
            file_path=saved_name,
        )
        db.session.add(material)
        db.session.commit()
        flash("Training material uploaded successfully.", "success")
        return redirect(url_for("trainer.materials"))

    my_materials = (
        TrainingMaterial.query.filter_by(trainer_id=trainer.id)
        .order_by(TrainingMaterial.uploaded_at.desc())
        .all()
    )
    return render_template(
        "trainer/materials.html",
        trainer=trainer,
        programs=trainer.programs,
        materials=my_materials,
    )


@trainer_bp.route("/materials/<int:material_id>/download")
@role_required("trainer")
def download_material(material_id: int):
    """Download a training material uploaded by this trainer."""
    trainer = _get_trainer_or_abort()
    material = TrainingMaterial.query.get_or_404(material_id)
    if not trainer or material.trainer_id != trainer.id:
        flash("Unauthorized file access.", "danger")
        return redirect(url_for("trainer.materials"))
    return send_from_directory(
        current_app.config["MATERIAL_UPLOAD_FOLDER"],
        material.file_path,
        as_attachment=True,
    )


@trainer_bp.route("/materials/<int:material_id>/delete", methods=["POST"])
@role_required("trainer")
def delete_material(material_id: int):
    """Delete a material uploaded by the current trainer."""
    trainer = _get_trainer_or_abort()
    material = TrainingMaterial.query.get_or_404(material_id)
    if not trainer or material.trainer_id != trainer.id:
        flash("Unauthorized action.", "danger")
        return redirect(url_for("trainer.materials"))

    remove_uploaded_file(current_app.config["MATERIAL_UPLOAD_FOLDER"], material.file_path)
    db.session.delete(material)
    db.session.commit()
    flash("Training material deleted.", "info")
    return redirect(url_for("trainer.materials"))


@trainer_bp.route("/performance")
@role_required("trainer")
def performance():
    """View personal performance statistics and trainee feedback."""
    trainer = _get_trainer_or_abort()
    if not trainer:
        return redirect(url_for("auth.profile"))

    return render_template("trainer/performance.html", trainer=trainer)
