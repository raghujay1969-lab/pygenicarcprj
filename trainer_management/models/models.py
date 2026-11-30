"""SQLAlchemy ORM models for the Trainer Management Platform."""

from datetime import datetime, timezone
from werkzeug.security import check_password_hash, generate_password_hash

from models import db


def utc_now():
    """Return current UTC timestamp (naive UTC for SQLite compatibility)."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


class User(db.Model):
    """Core user account used for authentication and role-based access control."""

    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    full_name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(20), nullable=False, default="trainee")  # admin, trainer, trainee
    phone = db.Column(db.String(20), nullable=True)
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utc_now)

    trainer_profile = db.relationship(
        "Trainer",
        back_populates="user",
        uselist=False,
        cascade="all, delete-orphan",
    )
    trainee_profile = db.relationship(
        "Trainee",
        back_populates="user",
        uselist=False,
        cascade="all, delete-orphan",
    )

    def set_password(self, password: str) -> None:
        """Hash and store the user's password securely."""
        self.password_hash = generate_password_hash(password)

    def check_password(self, password: str) -> bool:
        """Verify a plaintext password against the stored hash."""
        return check_password_hash(self.password_hash, password)

    def __repr__(self) -> str:
        return f"<User {self.email} ({self.role})>"


class Trainer(db.Model):
    """Trainer profile linked one-to-one with a User account."""

    __tablename__ = "trainers"

    id = db.Column(db.Integer, primary_key=True)
    trainer_code = db.Column(db.String(20), unique=True, nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False)
    specialization = db.Column(db.String(120), nullable=False)
    qualification = db.Column(db.String(150), nullable=False)
    experience_years = db.Column(db.Integer, nullable=False, default=0)
    skills = db.Column(db.Text, nullable=False)
    joining_date = db.Column(db.Date, nullable=False)
    profile_photo = db.Column(db.String(255), nullable=True)
    status = db.Column(db.String(20), nullable=False, default="Active")  # Active, Inactive, On Leave

    user = db.relationship("User", back_populates="trainer_profile")
    programs = db.relationship("TrainingProgram", back_populates="trainer", lazy="selectin")
    sessions = db.relationship(
        "TrainingSession",
        back_populates="trainer",
        cascade="all, delete-orphan",
        lazy="selectin",
    )
    feedbacks = db.relationship(
        "Feedback",
        back_populates="trainer",
        cascade="all, delete-orphan",
        lazy="selectin",
    )
    materials = db.relationship(
        "TrainingMaterial",
        back_populates="trainer",
        cascade="all, delete-orphan",
        lazy="selectin",
    )

    @property
    def average_rating(self) -> float:
        """Calculate average feedback rating (0.0 if no feedback)."""
        if not self.feedbacks:
            return 0.0
        return round(sum(fb.rating for fb in self.feedbacks) / len(self.feedbacks), 2)

    @property
    def completed_sessions_count(self) -> int:
        """Count completed training sessions conducted by this trainer."""
        return sum(1 for s in self.sessions if s.status == "Completed")

    @property
    def trainees_trained_count(self) -> int:
        """Count unique trainees enrolled across all programs assigned to this trainer."""
        trainee_ids = set()
        for program in self.programs:
            for enrollment in program.enrollments:
                if enrollment.completion_status != "Dropped":
                    trainee_ids.add(enrollment.trainee_id)
        return len(trainee_ids)

    @property
    def completion_rate(self) -> float:
        """Calculate percentage of enrollments completed across this trainer's programs."""
        enrollments = [
            e for p in self.programs for e in p.enrollments if e.completion_status != "Dropped"
        ]
        if not enrollments:
            return 0.0
        completed = sum(1 for e in enrollments if e.completion_status == "Completed")
        return round((completed / len(enrollments)) * 100, 1)

    @property
    def attendance_rate(self) -> float:
        """Calculate average attendance rate (Present + Late) across this trainer's sessions."""
        records = [a for s in self.sessions for a in s.attendance_records]
        if not records:
            return 0.0
        attended = sum(1 for a in records if a.status in ("Present", "Late"))
        return round((attended / len(records)) * 100, 1)

    def __repr__(self) -> str:
        return f"<Trainer {self.trainer_code}>"


class Trainee(db.Model):
    """Trainee profile linked one-to-one with a User account."""

    __tablename__ = "trainees"

    id = db.Column(db.Integer, primary_key=True)
    trainee_code = db.Column(db.String(20), unique=True, nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False)
    department = db.Column(db.String(100), nullable=False)
    enrollment_date = db.Column(db.Date, nullable=False)
    status = db.Column(db.String(20), nullable=False, default="Active")  # Active, Inactive, Completed

    user = db.relationship("User", back_populates="trainee_profile")
    enrollments = db.relationship(
        "Enrollment",
        back_populates="trainee",
        cascade="all, delete-orphan",
        lazy="selectin",
    )
    attendance_records = db.relationship(
        "Attendance",
        back_populates="trainee",
        cascade="all, delete-orphan",
        lazy="selectin",
    )
    feedbacks = db.relationship(
        "Feedback",
        back_populates="trainee",
        cascade="all, delete-orphan",
        lazy="selectin",
    )

    @property
    def overall_attendance_percentage(self) -> float:
        """Calculate overall attendance percentage across all marked sessions."""
        if not self.attendance_records:
            return 0.0
        attended = sum(1 for a in self.attendance_records if a.status in ("Present", "Late"))
        return round((attended / len(self.attendance_records)) * 100, 1)

    def attendance_percentage_for_program(self, program_id: int) -> float:
        """Calculate attendance percentage for a specific training program."""
        program_records = [
            a for a in self.attendance_records if a.session and a.session.program_id == program_id
        ]
        if not program_records:
            return 0.0
        attended = sum(1 for a in program_records if a.status in ("Present", "Late"))
        return round((attended / len(program_records)) * 100, 1)

    def __repr__(self) -> str:
        return f"<Trainee {self.trainee_code}>"


class TrainingProgram(db.Model):
    """Training program offered by the organization."""

    __tablename__ = "training_programs"

    id = db.Column(db.Integer, primary_key=True)
    program_name = db.Column(db.String(150), unique=True, nullable=False)
    description = db.Column(db.Text, nullable=False)
    category = db.Column(db.String(80), nullable=False)
    duration = db.Column(db.String(50), nullable=False)
    start_date = db.Column(db.Date, nullable=False)
    end_date = db.Column(db.Date, nullable=False)
    trainer_id = db.Column(db.Integer, db.ForeignKey("trainers.id", ondelete="SET NULL"), nullable=True)
    max_capacity = db.Column(db.Integer, nullable=False, default=30)
    mode = db.Column(db.String(20), nullable=False, default="Online")  # Online, Offline
    status = db.Column(db.String(20), nullable=False, default="Upcoming")  # Upcoming, Active, Completed, Cancelled
    created_at = db.Column(db.DateTime, nullable=False, default=utc_now)

    trainer = db.relationship("Trainer", back_populates="programs")
    enrollments = db.relationship(
        "Enrollment",
        back_populates="program",
        cascade="all, delete-orphan",
        lazy="selectin",
    )
    sessions = db.relationship(
        "TrainingSession",
        back_populates="program",
        cascade="all, delete-orphan",
        lazy="selectin",
    )
    materials = db.relationship(
        "TrainingMaterial",
        back_populates="program",
        cascade="all, delete-orphan",
        lazy="selectin",
    )
    feedbacks = db.relationship(
        "Feedback",
        back_populates="program",
        cascade="all, delete-orphan",
        lazy="selectin",
    )

    @property
    def active_enrollment_count(self) -> int:
        """Count non-dropped enrollments in this program."""
        return sum(1 for e in self.enrollments if e.completion_status != "Dropped")

    @property
    def seats_remaining(self) -> int:
        """Remaining seats before max_capacity is reached."""
        return max(0, self.max_capacity - self.active_enrollment_count)

    @property
    def is_full(self) -> bool:
        """Check whether the program has reached maximum capacity."""
        return self.active_enrollment_count >= self.max_capacity

    def __repr__(self) -> str:
        return f"<TrainingProgram {self.program_name}>"


class Enrollment(db.Model):
    """Maps trainees to training programs and tracks individual progress."""

    __tablename__ = "enrollments"
    __table_args__ = (
        db.UniqueConstraint("trainee_id", "program_id", name="uq_enrollment_trainee_program"),
    )

    id = db.Column(db.Integer, primary_key=True)
    trainee_id = db.Column(db.Integer, db.ForeignKey("trainees.id", ondelete="CASCADE"), nullable=False)
    program_id = db.Column(db.Integer, db.ForeignKey("training_programs.id", ondelete="CASCADE"), nullable=False)
    enrolled_at = db.Column(db.DateTime, nullable=False, default=utc_now)
    progress_percentage = db.Column(db.Integer, nullable=False, default=0)
    completion_status = db.Column(db.String(20), nullable=False, default="In Progress")  # In Progress, Completed, Dropped

    trainee = db.relationship("Trainee", back_populates="enrollments")
    program = db.relationship("TrainingProgram", back_populates="enrollments")

    def __repr__(self) -> str:
        return f"<Enrollment trainee={self.trainee_id} program={self.program_id}>"


class TrainingSession(db.Model):
    """Scheduled training session for a program and trainer."""

    __tablename__ = "training_sessions"

    id = db.Column(db.Integer, primary_key=True)
    program_id = db.Column(db.Integer, db.ForeignKey("training_programs.id", ondelete="CASCADE"), nullable=False)
    trainer_id = db.Column(db.Integer, db.ForeignKey("trainers.id", ondelete="CASCADE"), nullable=False)
    title = db.Column(db.String(150), nullable=False)
    session_date = db.Column(db.Date, nullable=False, index=True)
    start_time = db.Column(db.Time, nullable=False)
    end_time = db.Column(db.Time, nullable=False)
    location_or_link = db.Column(db.String(255), nullable=False)
    status = db.Column(db.String(20), nullable=False, default="Scheduled")  # Scheduled, Completed, Cancelled
    notes = db.Column(db.Text, nullable=True)

    program = db.relationship("TrainingProgram", back_populates="sessions")
    trainer = db.relationship("Trainer", back_populates="sessions")
    attendance_records = db.relationship(
        "Attendance",
        back_populates="session",
        cascade="all, delete-orphan",
        lazy="selectin",
    )

    def __repr__(self) -> str:
        return f"<TrainingSession {self.title} on {self.session_date}>"


class Attendance(db.Model):
    """Attendance record for a trainee in a specific training session."""

    __tablename__ = "attendance"
    __table_args__ = (
        db.UniqueConstraint("session_id", "trainee_id", name="uq_attendance_session_trainee"),
    )

    id = db.Column(db.Integer, primary_key=True)
    session_id = db.Column(db.Integer, db.ForeignKey("training_sessions.id", ondelete="CASCADE"), nullable=False)
    trainee_id = db.Column(db.Integer, db.ForeignKey("trainees.id", ondelete="CASCADE"), nullable=False)
    status = db.Column(db.String(20), nullable=False)  # Present, Absent, Late
    remarks = db.Column(db.String(255), nullable=True)
    marked_at = db.Column(db.DateTime, nullable=False, default=utc_now)

    session = db.relationship("TrainingSession", back_populates="attendance_records")
    trainee = db.relationship("Trainee", back_populates="attendance_records")

    def __repr__(self) -> str:
        return f"<Attendance session={self.session_id} trainee={self.trainee_id} status={self.status}>"


class Feedback(db.Model):
    """Trainee feedback and rating (1-5) for a trainer and training program."""

    __tablename__ = "feedback"
    __table_args__ = (
        db.UniqueConstraint("trainee_id", "program_id", name="uq_feedback_trainee_program"),
    )

    id = db.Column(db.Integer, primary_key=True)
    trainee_id = db.Column(db.Integer, db.ForeignKey("trainees.id", ondelete="CASCADE"), nullable=False)
    trainer_id = db.Column(db.Integer, db.ForeignKey("trainers.id", ondelete="CASCADE"), nullable=False)
    program_id = db.Column(db.Integer, db.ForeignKey("training_programs.id", ondelete="CASCADE"), nullable=False)
    rating = db.Column(db.Integer, nullable=False)
    comments = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utc_now)

    trainee = db.relationship("Trainee", back_populates="feedbacks")
    trainer = db.relationship("Trainer", back_populates="feedbacks")
    program = db.relationship("TrainingProgram", back_populates="feedbacks")

    def __repr__(self) -> str:
        return f"<Feedback program={self.program_id} rating={self.rating}>"


class TrainingMaterial(db.Model):
    """Uploaded learning material associated with a training program and trainer."""

    __tablename__ = "training_materials"

    id = db.Column(db.Integer, primary_key=True)
    program_id = db.Column(db.Integer, db.ForeignKey("training_programs.id", ondelete="CASCADE"), nullable=False)
    trainer_id = db.Column(db.Integer, db.ForeignKey("trainers.id", ondelete="CASCADE"), nullable=False)
    title = db.Column(db.String(150), nullable=False)
    description = db.Column(db.Text, nullable=True)
    file_path = db.Column(db.String(255), nullable=False)
    uploaded_at = db.Column(db.DateTime, nullable=False, default=utc_now)

    program = db.relationship("TrainingProgram", back_populates="materials")
    trainer = db.relationship("Trainer", back_populates="materials")

    def __repr__(self) -> str:
        return f"<TrainingMaterial {self.title}>"
