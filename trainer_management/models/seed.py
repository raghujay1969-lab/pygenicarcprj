"""Seed initial demo data so the Trainer Management Platform works out-of-the-box."""

from datetime import date, time, timedelta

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


def seed_database() -> None:
    """Populate realistic sample records if the database has no users yet."""
    if User.query.first() is not None:
        return

    today = date.today()

    # 1. Admin User
    admin_user = User(
        full_name="System Administrator",
        email="admin@trainerhub.com",
        role="admin",
        phone="+1-555-0100",
        is_active=True,
    )
    admin_user.set_password("Admin@123")
    db.session.add(admin_user)

    # 2. Trainers
    trainer_data = [
        {
            "full_name": "Dr. Sarah Jenkins",
            "email": "sarah.jenkins@trainerhub.com",
            "phone": "+1-555-0101",
            "trainer_code": "TRN-001",
            "specialization": "Cloud & DevOps",
            "qualification": "Ph.D. in Distributed Systems",
            "experience_years": 9,
            "skills": "AWS, Docker, Kubernetes, CI/CD, Linux",
            "joining_date": today - timedelta(days=420),
            "status": "Active",
        },
        {
            "full_name": "Marcus Vance",
            "email": "marcus.vance@trainerhub.com",
            "phone": "+1-555-0102",
            "trainer_code": "TRN-002",
            "specialization": "Data Science & Python",
            "qualification": "M.Sc. in Machine Learning",
            "experience_years": 7,
            "skills": "Python, SQL, Pandas, Scikit-Learn, Statistics",
            "joining_date": today - timedelta(days=310),
            "status": "Active",
        },
        {
            "full_name": "Priya Nair",
            "email": "priya.nair@trainerhub.com",
            "phone": "+1-555-0103",
            "trainer_code": "TRN-003",
            "specialization": "Enterprise Leadership",
            "qualification": "MBA, PMP Certified",
            "experience_years": 11,
            "skills": "Agile Coaching, Stakeholder Management, Scrum, Executive Communication",
            "joining_date": today - timedelta(days=200),
            "status": "Active",
        },
    ]

    trainers = []
    for item in trainer_data:
        user = User(
            full_name=item["full_name"],
            email=item["email"],
            role="trainer",
            phone=item["phone"],
            is_active=True,
        )
        user.set_password("Trainer@123")
        db.session.add(user)
        db.session.flush()

        trainer = Trainer(
            trainer_code=item["trainer_code"],
            user_id=user.id,
            specialization=item["specialization"],
            qualification=item["qualification"],
            experience_years=item["experience_years"],
            skills=item["skills"],
            joining_date=item["joining_date"],
            status=item["status"],
        )
        db.session.add(trainer)
        trainers.append(trainer)

    # 3. Trainees
    trainee_data = [
        {
            "full_name": "Alex Rivera",
            "email": "alex.rivera@trainerhub.com",
            "phone": "+1-555-0201",
            "trainee_code": "TRE-001",
            "department": "Engineering",
            "enrollment_date": today - timedelta(days=45),
            "status": "Active",
        },
        {
            "full_name": "Elena Rostova",
            "email": "elena.rostova@trainerhub.com",
            "phone": "+1-555-0202",
            "trainee_code": "TRE-002",
            "department": "Data Analytics",
            "enrollment_date": today - timedelta(days=40),
            "status": "Active",
        },
        {
            "full_name": "Daniel Kim",
            "email": "daniel.kim@trainerhub.com",
            "phone": "+1-555-0203",
            "trainee_code": "TRE-003",
            "department": "Product Management",
            "enrollment_date": today - timedelta(days=35),
            "status": "Active",
        },
        {
            "full_name": "Sophia Patel",
            "email": "sophia.patel@trainerhub.com",
            "phone": "+1-555-0204",
            "trainee_code": "TRE-004",
            "department": "Engineering",
            "enrollment_date": today - timedelta(days=30),
            "status": "Active",
        },
    ]

    trainees = []
    for item in trainee_data:
        user = User(
            full_name=item["full_name"],
            email=item["email"],
            role="trainee",
            phone=item["phone"],
            is_active=True,
        )
        user.set_password("Trainee@123")
        db.session.add(user)
        db.session.flush()

        trainee = Trainee(
            trainee_code=item["trainee_code"],
            user_id=user.id,
            department=item["department"],
            enrollment_date=item["enrollment_date"],
            status=item["status"],
        )
        db.session.add(trainee)
        trainees.append(trainee)

    db.session.flush()

    # 4. Training Programs
    prog1 = TrainingProgram(
        program_name="Cloud Native Architecture & Kubernetes",
        description="Hands-on program covering container orchestration, Kubernetes workloads, observability, and zero-downtime deployments.",
        category="Cloud & DevOps",
        duration="6 Weeks",
        start_date=today - timedelta(days=21),
        end_date=today + timedelta(days=21),
        trainer_id=trainers[0].id,
        max_capacity=25,
        mode="Online",
        status="Active",
    )
    prog2 = TrainingProgram(
        program_name="Applied Python & Data Engineering",
        description="Practical training on Python data pipelines, SQL optimization, exploratory analysis, and reporting workflows.",
        category="Data Science",
        duration="4 Weeks",
        start_date=today - timedelta(days=14),
        end_date=today + timedelta(days=14),
        trainer_id=trainers[1].id,
        max_capacity=20,
        mode="Offline",
        status="Active",
    )
    prog3 = TrainingProgram(
        program_name="Agile Delivery & Leadership Bootcamp",
        description="Executive workshop on sprint governance, cross-functional alignment, risk mitigation, and stakeholder communication.",
        category="Leadership",
        duration="2 Weeks",
        start_date=today - timedelta(days=35),
        end_date=today - timedelta(days=20),
        trainer_id=trainers[2].id,
        max_capacity=15,
        mode="Offline",
        status="Completed",
    )
    db.session.add_all([prog1, prog2, prog3])
    db.session.flush()

    # 5. Enrollments
    enrollments = [
        Enrollment(trainee_id=trainees[0].id, program_id=prog1.id, progress_percentage=70, completion_status="In Progress"),
        Enrollment(trainee_id=trainees[3].id, program_id=prog1.id, progress_percentage=65, completion_status="In Progress"),
        Enrollment(trainee_id=trainees[0].id, program_id=prog2.id, progress_percentage=50, completion_status="In Progress"),
        Enrollment(trainee_id=trainees[1].id, program_id=prog2.id, progress_percentage=80, completion_status="In Progress"),
        Enrollment(trainee_id=trainees[2].id, program_id=prog3.id, progress_percentage=100, completion_status="Completed"),
        Enrollment(trainee_id=trainees[1].id, program_id=prog3.id, progress_percentage=100, completion_status="Completed"),
    ]
    db.session.add_all(enrollments)

    # 6. Training Sessions
    s1 = TrainingSession(
        program_id=prog1.id,
        trainer_id=trainers[0].id,
        title="Container Fundamentals & Pod Lifecycle",
        session_date=today - timedelta(days=7),
        start_time=time(10, 0),
        end_time=time(12, 0),
        location_or_link="https://meet.trainerhub.com/k8s-week1",
        status="Completed",
        notes="Covered Dockerfiles, multi-stage builds, and Pod scheduling.",
    )
    s2 = TrainingSession(
        program_id=prog1.id,
        trainer_id=trainers[0].id,
        title="Services, Ingress & Helm Charts",
        session_date=today + timedelta(days=2),
        start_time=time(10, 0),
        end_time=time(12, 0),
        location_or_link="https://meet.trainerhub.com/k8s-week3",
        status="Scheduled",
        notes="Bring local minikube or kind cluster ready.",
    )
    s3 = TrainingSession(
        program_id=prog2.id,
        trainer_id=trainers[1].id,
        title="SQL Joins, Indexing & ETL Patterns",
        session_date=today - timedelta(days=3),
        start_time=time(14, 0),
        end_time=time(16, 30),
        location_or_link="Training Room B - 4th Floor",
        status="Completed",
        notes="Completed lab exercises on query optimization.",
    )
    s4 = TrainingSession(
        program_id=prog2.id,
        trainer_id=trainers[1].id,
        title="Pandas Pipelines & Data Quality Checks",
        session_date=today + timedelta(days=4),
        start_time=time(14, 0),
        end_time=time(16, 0),
        location_or_link="Training Room B - 4th Floor",
        status="Scheduled",
        notes="Focus on schema validation and unit testing.",
    )
    s5 = TrainingSession(
        program_id=prog3.id,
        trainer_id=trainers[2].id,
        title="Capstone: Executive Roadmap Presentation",
        session_date=today - timedelta(days=22),
        start_time=time(9, 30),
        end_time=time(12, 30),
        location_or_link="Executive Boardroom A",
        status="Completed",
        notes="All participants presented quarterly delivery roadmaps.",
    )
    db.session.add_all([s1, s2, s3, s4, s5])
    db.session.flush()

    # 7. Attendance Records
    attendance_records = [
        Attendance(session_id=s1.id, trainee_id=trainees[0].id, status="Present", remarks="Active participation"),
        Attendance(session_id=s1.id, trainee_id=trainees[3].id, status="Late", remarks="Joined 10 mins late"),
        Attendance(session_id=s3.id, trainee_id=trainees[0].id, status="Present", remarks="Completed all labs"),
        Attendance(session_id=s3.id, trainee_id=trainees[1].id, status="Present", remarks="Strong SQL solutions"),
        Attendance(session_id=s5.id, trainee_id=trainees[2].id, status="Present", remarks="Excellent presentation"),
        Attendance(session_id=s5.id, trainee_id=trainees[1].id, status="Present", remarks="Great peer review"),
    ]
    db.session.add_all(attendance_records)

    # 8. Feedback Records
    feedbacks = [
        Feedback(
            trainee_id=trainees[0].id,
            trainer_id=trainers[0].id,
            program_id=prog1.id,
            rating=5,
            comments="Clear architecture diagrams and very practical Kubernetes troubleshooting tips.",
        ),
        Feedback(
            trainee_id=trainees[1].id,
            trainer_id=trainers[1].id,
            program_id=prog2.id,
            rating=5,
            comments="Hands-on SQL and Python labs made complex concepts easy to apply at work.",
        ),
        Feedback(
            trainee_id=trainees[2].id,
            trainer_id=trainers[2].id,
            program_id=prog3.id,
            rating=4,
            comments="Well-structured leadership frameworks and engaging group case studies.",
        ),
    ]
    db.session.add_all(feedbacks)

    # 9. Sample Training Material metadata (placeholder sample file created in static/uploads/materials)
    material = TrainingMaterial(
        program_id=prog1.id,
        trainer_id=trainers[0].id,
        title="Kubernetes Architecture Cheat Sheet",
        description="Reference guide for control plane components, pods, deployments, and services.",
        file_path="sample_k8s_guide.txt",
    )
    db.session.add(material)

    db.session.commit()
