"""Trainee routes: dashboard, enrolled programs, trainer details, schedules, attendance, materials, feedback."""

from datetime import date

from flask import Blueprint, abort, current_app, flash, redirect, render_template, request, send_from_directory, url_for

from models import db
from models.models import (
    Enrollment,
    Feedback,
    Trainer,
    TrainingMaterial,
    TrainingProgram,
    TrainingSession,
)
from routes import get_current_user, role_required

trainee_bp = Blueprint("trainee", __name__, url_prefix="/trainee")


def _get_trainee_or_abort():
    user = get_current_user()
    if not user or not user.trainee_profile:
        flash("Trainee profile not found for this account.", "danger")
        return None
    return user.trainee_profile


@trainee_bp.route("/dashboard")
@role_required("trainee")
def dashboard():
    """Render the trainee dashboard with summary stats, upcoming sessions, and progress."""
    trainee = _get_trainee_or_abort()
    if not trainee:
        return redirect(url_for("auth.profile"))

    enrolled_program_ids = [e.program_id for e in trainee.enrollments if e.completion_status != "Dropped"]
    upcoming_sessions = []
    if enrolled_program_ids:
        upcoming_sessions = (
            TrainingSession.query.filter(
                TrainingSession.program_id.in_(enrolled_program_ids),
                TrainingSession.session_date >= date.today(),
                TrainingSession.status == "Scheduled",
            )
            .order_by(TrainingSession.session_date.asc(), TrainingSession.start_time.asc())
            .all()
        )

    avg_progress = 0
    if trainee.enrollments:
        avg_progress = round(
            sum(e.progress_percentage for e in trainee.enrollments) / len(trainee.enrollments), 1
        )

    return render_template(
        "trainee/dashboard.html",
        trainee=trainee,
        upcoming_sessions=upcoming_sessions,
        avg_progress=avg_progress,
    )


@trainee_bp.route("/programs")
@role_required("trainee")
def programs():
    """View enrolled training programs, progress, and assigned trainers."""
    trainee = _get_trainee_or_abort()
    if not trainee:
        return redirect(url_for("auth.profile"))

    return render_template("trainee/programs.html", trainee=trainee)


@trainee_bp.route("/trainer/<int:trainer_id>")
@role_required("trainee")
def trainer_detail(trainer_id: int):
    """View details of a trainer assigned to one of the trainee's enrolled programs."""
    trainee = _get_trainee_or_abort()
    if not trainee:
        return redirect(url_for("auth.profile"))

    trainer = Trainer.query.get_or_404(trainer_id)
    assigned_trainer_ids = {
        e.program.trainer_id for e in trainee.enrollments if e.program and e.program.trainer_id
    }
    if trainer.id not in assigned_trainer_ids:
        abort(403)

    return render_template("trainee/trainer_detail.html", trainer=trainer)


@trainee_bp.route("/schedules")
@role_required("trainee")
def schedules():
    """View upcoming and completed sessions for enrolled programs."""
    trainee = _get_trainee_or_abort()
    if not trainee:
        return redirect(url_for("auth.profile"))

    program_ids = [e.program_id for e in trainee.enrollments if e.completion_status != "Dropped"]
    sessions = []
    if program_ids:
        sessions = (
            TrainingSession.query.filter(TrainingSession.program_id.in_(program_ids))
            .order_by(TrainingSession.session_date.asc(), TrainingSession.start_time.asc())
            .all()
        )

    today = date.today()
    upcoming = [s for s in sessions if s.session_date >= today and s.status == "Scheduled"]
    past = [s for s in sessions if s not in upcoming]
    return render_template(
        "trainee/schedules.html",
        upcoming_sessions=upcoming,
        past_sessions=past,
    )


@trainee_bp.route("/attendance")
@role_required("trainee")
def attendance():
    """View personal attendance percentage and detailed session attendance logs."""
    trainee = _get_trainee_or_abort()
    if not trainee:
        return redirect(url_for("auth.profile"))

    program_breakdown = []
    for enr in trainee.enrollments:
        program_breakdown.append({
            "program": enr.program,
            "percentage": trainee.attendance_percentage_for_program(enr.program_id),
        })

    return render_template(
        "trainee/attendance.html",
        trainee=trainee,
        program_breakdown=program_breakdown,
    )


@trainee_bp.route("/materials")
@role_required("trainee")
def materials():
    """List training materials belonging to the trainee's enrolled programs."""
    trainee = _get_trainee_or_abort()
    if not trainee:
        return redirect(url_for("auth.profile"))

    program_ids = [e.program_id for e in trainee.enrollments if e.completion_status != "Dropped"]
    material_list = []
    if program_ids:
        material_list = (
            TrainingMaterial.query.filter(TrainingMaterial.program_id.in_(program_ids))
            .order_by(TrainingMaterial.uploaded_at.desc())
            .all()
        )
    return render_template("trainee/materials.html", materials=material_list)


@trainee_bp.route("/materials/<int:material_id>/download")
@role_required("trainee")
def download_material(material_id: int):
    """Download a training material if the trainee is enrolled in its program."""
    trainee = _get_trainee_or_abort()
    material = TrainingMaterial.query.get_or_404(material_id)
    enrolled_program_ids = {e.program_id for e in trainee.enrollments} if trainee else set()
    if material.program_id not in enrolled_program_ids:
        abort(403)
    return send_from_directory(
        current_app.config["MATERIAL_UPLOAD_FOLDER"],
        material.file_path,
        as_attachment=True,
    )


@trainee_bp.route("/feedback", methods=["GET", "POST"])
@role_required("trainee")
def feedback():
    """Submit or update feedback and 1-5 rating for enrolled programs' trainers."""
    trainee = _get_trainee_or_abort()
    if not trainee:
        return redirect(url_for("auth.profile"))

    eligible_enrollments = [
        e for e in trainee.enrollments if e.program and e.program.trainer_id
    ]

    if request.method == "POST":
        program_id = request.form.get("program_id", "").strip()
        rating_raw = request.form.get("rating", "").strip()
        comments = request.form.get("comments", "").strip()

        if not program_id.isdigit() or not rating_raw.isdigit():
            flash("Please select a valid program and rating.", "danger")
            return redirect(url_for("trainee.feedback"))

        rating = int(rating_raw)
        if rating < 1 or rating > 5:
            flash("Rating must be between 1 and 5.", "danger")
            return redirect(url_for("trainee.feedback"))

        enrollment = Enrollment.query.filter_by(
            trainee_id=trainee.id, program_id=int(program_id)
        ).first()
        if not enrollment or not enrollment.program.trainer_id:
            flash("You can only submit feedback for enrolled programs with an assigned trainer.", "danger")
            return redirect(url_for("trainee.feedback"))

        existing = Feedback.query.filter_by(
            trainee_id=trainee.id, program_id=enrollment.program_id
        ).first()
        if existing:
            existing.rating = rating
            existing.comments = comments or None
            existing.trainer_id = enrollment.program.trainer_id
            flash("Your feedback has been updated.", "success")
        else:
            db.session.add(
                Feedback(
                    trainee_id=trainee.id,
                    trainer_id=enrollment.program.trainer_id,
                    program_id=enrollment.program_id,
                    rating=rating,
                    comments=comments or None,
                )
            )
            flash("Thank you! Your feedback has been submitted.", "success")

        db.session.commit()
        return redirect(url_for("trainee.feedback"))

    existing_feedbacks = (
        Feedback.query.filter_by(trainee_id=trainee.id)
        .order_by(Feedback.created_at.desc())
        .all()
    )
    return render_template(
        "trainee/feedback.html",
        eligible_enrollments=eligible_enrollments,
        feedbacks=existing_feedbacks,
    )
