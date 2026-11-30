"""Shared route helpers, authentication decorators, and file upload utilities."""

import os
import uuid
from datetime import date, datetime, time
from functools import wraps

from flask import abort, current_app, flash, redirect, session, url_for
from werkzeug.utils import secure_filename

from models import db
from models.models import User


def get_current_user():
    """Return the currently logged-in User object or None."""
    user_id = session.get("user_id")
    if not user_id:
        return None
    return db.session.get(User, user_id)


def redirect_to_role_dashboard(role: str):
    """Redirect authenticated users to their role-appropriate dashboard."""
    if role == "admin":
        return redirect(url_for("admin.dashboard"))
    if role == "trainer":
        return redirect(url_for("trainer.dashboard"))
    return redirect(url_for("trainee.dashboard"))


def login_required(view_func):
    """Ensure the visitor has an active authenticated session."""

    @wraps(view_func)
    def wrapped(*args, **kwargs):
        user = get_current_user()
        if not user or not user.is_active:
            session.clear()
            flash("Please sign in to access this page.", "warning")
            return redirect(url_for("auth.login"))
        return view_func(*args, **kwargs)

    return wrapped


def role_required(*allowed_roles):
    """Ensure the authenticated user holds one of the allowed roles."""

    def decorator(view_func):
        @wraps(view_func)
        def wrapped(*args, **kwargs):
            user = get_current_user()
            if not user or not user.is_active:
                session.clear()
                flash("Please sign in to continue.", "warning")
                return redirect(url_for("auth.login"))
            if user.role not in allowed_roles:
                flash("You do not have permission to access that section.", "danger")
                abort(403)
            return view_func(*args, **kwargs)

        return wrapped

    return decorator


def allowed_file(filename: str, allowed_extensions: set) -> bool:
    """Validate that a filename includes an allowed extension."""
    return "." in filename and filename.rsplit(".", 1)[1].lower() in allowed_extensions


def save_uploaded_file(file_storage, target_folder: str, allowed_extensions: set):
    """Safely validate and save an uploaded file with a unique filename prefix."""
    if not file_storage or not file_storage.filename:
        return None, None
    original_name = secure_filename(file_storage.filename)
    if not original_name or not allowed_file(original_name, allowed_extensions):
        allowed_list = ", ".join(sorted(allowed_extensions))
        return None, f"Invalid file format. Allowed formats: {allowed_list}."

    os.makedirs(target_folder, exist_ok=True)
    unique_name = f"{uuid.uuid4().hex[:12]}_{original_name}"
    file_path = os.path.join(target_folder, unique_name)
    file_storage.save(file_path)
    return unique_name, None


def remove_uploaded_file(target_folder: str, filename: str) -> None:
    """Delete an uploaded file if it exists inside target_folder."""
    if not filename:
        return
    safe_name = os.path.basename(filename)
    full_path = os.path.join(target_folder, safe_name)
    if os.path.isfile(full_path):
        os.remove(full_path)


def generate_next_code(model_cls, column_name: str, prefix: str) -> str:
    """Generate sequential human-readable IDs like TRN-001 or TRE-001."""
    rows = db.session.query(getattr(model_cls, column_name)).all()
    max_num = 0
    for (code,) in rows:
        if code and code.startswith(f"{prefix}-"):
            suffix = code.split("-", 1)[1]
            if suffix.isdigit():
                max_num = max(max_num, int(suffix))
    return f"{prefix}-{max_num + 1:03d}"


def parse_date(value: str):
    """Parse YYYY-MM-DD strings safely; return None on invalid input."""
    if not value:
        return None
    try:
        return datetime.strptime(value.strip(), "%Y-%m-%d").date()
    except ValueError:
        return None


def parse_time(value: str):
    """Parse HH:MM strings safely; return None on invalid input."""
    if not value:
        return None
    try:
        return datetime.strptime(value.strip(), "%H:%M").time()
    except ValueError:
        return None


def compute_overall_attendance_rate(records) -> float:
    """Return Present+Late percentage across an iterable of Attendance objects."""
    records_list = list(records)
    if not records_list:
        return 0.0
    attended = sum(1 for r in records_list if r.status in ("Present", "Late"))
    return round((attended / len(records_list)) * 100, 1)
