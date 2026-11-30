"""Application configuration for the Trainer Management Platform."""

import os

BASE_DIR = os.path.abspath(os.path.dirname(__file__))


class Config:
    """Base configuration class with secure defaults for local development."""

    # Load secret key from environment; fallback is strictly for local development
    SECRET_KEY = os.environ.get("SECRET_KEY", "dev-trainer-platform-secret-key-change-me")

    # Ensure SQLite database resides in instance/trainer_management.db
    INSTANCE_DIR = os.path.join(BASE_DIR, "instance")
    SQLALCHEMY_DATABASE_URI = os.environ.get(
        "DATABASE_URL",
        f"sqlite:///{os.path.join(INSTANCE_DIR, 'trainer_management.db')}",
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    # File upload settings
    UPLOAD_FOLDER = os.path.join(BASE_DIR, "static", "uploads")
    PROFILE_UPLOAD_FOLDER = os.path.join(UPLOAD_FOLDER, "profiles")
    MATERIAL_UPLOAD_FOLDER = os.path.join(UPLOAD_FOLDER, "materials")
    MAX_CONTENT_LENGTH = 16 * 1024 * 1024  # 16 MB upload limit

    ALLOWED_IMAGE_EXTENSIONS = {"png", "jpg", "jpeg", "gif", "webp"}
    ALLOWED_MATERIAL_EXTENSIONS = {"pdf", "doc", "docx", "ppt", "pptx", "txt", "zip", "csv", "xlsx"}

    # Session security defaults
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    WTF_CSRF_TIME_LIMIT = 3600
