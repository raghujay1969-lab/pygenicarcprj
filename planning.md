# Project Planning: Trainer Management Platform

## 1. Project Overview & Objective
Build a complete, responsive, enterprise-grade **Trainer Management Platform** that enables organizations to manage trainers, trainees, training programs, schedules, attendance, training materials, feedback, trainer performance, and printable reports from a single web application.

The platform serves three distinct user roles (**Admin**, **Trainer**, and **Trainee**) with role-based access control, clean enterprise UI, and full end-to-end functionality without incomplete stubs or placeholder logic.

---

## 2. Technology Stack & Constraints

### Approved Stack
- **Backend:** Python, Flask
- **Database & ORM:** SQLite (`instance/trainer_management.db`), SQLAlchemy ORM (`Flask-SQLAlchemy`)
- **Templating:** Jinja2 (Flask default)
- **Frontend:** HTML5, CSS3, Bootstrap 5, Bootstrap Icons
- **Security & Forms:** Werkzeug (password hashing & secure filenames), Flask sessions, Flask-WTF (`CSRFProtect` with standard HTML forms)

### Strict Restrictions
- **No** React, Angular, Vue, or other JS frontend frameworks.
- **No** Node.js or npm.
- **No** Tailwind CSS or any CSS framework other than Bootstrap 5.
- **No** REST API frameworks (e.g., Flask-RESTful, DRF-style APIs); use standard HTML form submissions (`GET`/`POST`) and Flask routes.
- **Minimal JavaScript:** Use plain vanilla JS only where strictly needed for lightweight UI interactions (e.g., mobile sidebar toggle, passing row data into Bootstrap confirmation modals, `window.print()` trigger).

---

## 3. Target Project Structure

```text
trainer_management/
│
├── app.py                      # Application factory/entry point, extensions init, error handlers, DB seeding trigger
├── config.py                   # Configuration classes (SECRET_KEY, SQLALCHEMY_DATABASE_URI, upload limits/extensions)
├── requirements.txt            # Pinned Python dependencies (Flask, Flask-SQLAlchemy, Flask-WTF, Werkzeug, etc.)
├── README.md                   # Setup, DB initialization, demo credentials, VS Code & CLI run instructions
│
├── models/
│   ├── __init__.py             # SQLAlchemy db instance export
│   └── models.py               # All 9 database models, constraints, and helper properties/methods
│
├── routes/
│   ├── __init__.py             # Blueprint registration and role-based access decorators
│   ├── auth.py                 # Login, register, logout, profile management, root redirect
│   ├── admin.py                # Admin dashboard, trainers, trainees, programs, schedules, attendance, performance, feedback, reports, users
│   ├── trainer.py              # Trainer dashboard, assigned programs, schedules, trainees, attendance marking, progress, materials, feedback/performance
│   └── trainee.py              # Trainee dashboard, enrolled programs, trainer details, schedules, attendance, materials, feedback submission, progress
│
├── templates/
│   ├── base.html               # Master enterprise layout (top navbar, role-aware sidebar, flash alerts, footer, modals)
│   ├── login.html              # Clean enterprise login page
│   ├── register.html           # Registration page
│   ├── profile.html            # Shared authenticated user profile & password update page
│   ├── errors/                 # Custom 403, 404, 500 error pages
│   ├── admin/
│   │   ├── dashboard.html
│   │   ├── trainers.html / trainer_form.html / trainer_detail.html
│   │   ├── trainees.html / trainee_form.html / trainee_detail.html
│   │   ├── programs.html / program_form.html / program_detail.html
│   │   ├── schedules.html / schedule_form.html
│   │   ├── attendance.html
│   │   ├── performance.html
│   │   ├── feedback.html
│   │   ├── reports.html
│   │   └── users.html
│   ├── trainer/
│   │   ├── dashboard.html
│   │   ├── programs.html
│   │   ├── schedules.html
│   │   ├── trainees.html
│   │   ├── attendance.html
│   │   ├── materials.html
│   │   └── performance.html
│   └── trainee/
│       ├── dashboard.html
│       ├── programs.html
│       ├── trainer_detail.html
│       ├── schedules.html
│       ├── attendance.html
│       ├── materials.html
│       └── feedback.html
│
├── static/
│   ├── css/
│   │   └── style.css           # Custom blue-and-white enterprise theme, sidebar layout, responsive rules, @media print styles
│   ├── images/                 # Default avatars / brand assets
│   └── uploads/
│       ├── profiles/           # Uploaded trainer profile photos
│       └── materials/          # Uploaded training materials (PDF, DOCX, PPTX, etc.)
│
└── instance/
    └── trainer_management.db   # SQLite database file
```

---

## 4. Database Design (SQLite + SQLAlchemy ORM)

To avoid duplicate data storage, authentication identity lives on `User`, while role-specific attributes live on `Trainer` and `Trainee` linked via a one-to-one foreign key (`user_id`).

### 4.1 Entity-Relationship Summary
- `User` 1 ── 0..1 `Trainer`
- `User` 1 ── 0..1 `Trainee`
- `Trainer` 1 ── * `TrainingProgram`
- `TrainingProgram` 1 ── * `Enrollment` * ── 1 `Trainee` (unique pair: `program_id`, `trainee_id`)
- `TrainingProgram` 1 ── * `TrainingSession` * ── 1 `Trainer`
- `TrainingSession` 1 ── * `Attendance` * ── 1 `Trainee` (unique pair: `session_id`, `trainee_id`)
- `TrainingProgram` 1 ── * `TrainingMaterial` * ── 1 `Trainer`
- `TrainingProgram` 1 ── * `Feedback` * ── 1 `Trainee` (also references `Trainer`)

### 4.2 Model Specifications

1. **`User`**
   - `id` (Integer, PK)
   - `full_name` (String(120), Not Null)
   - `email` (String(120), Unique, Not Null, Indexed)
   - `password_hash` (String(255), Not Null)
   - `role` (String(20), Not Null — `'admin'`, `'trainer'`, `'trainee'`)
   - `phone` (String(20), Nullable)
   - `is_active` (Boolean, Default `True`, Not Null)
   - `created_at` (DateTime, Default UTC now)
   - Relationships: `trainer_profile` (uselist=False), `trainee_profile` (uselist=False)

2. **`Trainer`**
   - `id` (Integer, PK)
   - `trainer_code` (String(20), Unique, Not Null — e.g., `TRN-001`)
   - `user_id` (Integer, FK -> `users.id`, Unique, Not Null)
   - `specialization` (String(120), Not Null)
   - `qualification` (String(150), Not Null)
   - `experience_years` (Integer, Default `0`, Not Null)
   - `skills` (Text, Not Null — comma-separated or descriptive list)
   - `joining_date` (Date, Not Null)
   - `profile_photo` (String(255), Nullable)
   - `status` (String(20), Default `'Active'`, Not Null — `'Active'`, `'Inactive'`, `'On Leave'`)

3. **`Trainee`**
   - `id` (Integer, PK)
   - `trainee_code` (String(20), Unique, Not Null — e.g., `TRE-001`)
   - `user_id` (Integer, FK -> `users.id`, Unique, Not Null)
   - `department` (String(100), Not Null)
   - `enrollment_date` (Date, Not Null)
   - `status` (String(20), Default `'Active'`, Not Null — `'Active'`, `'Inactive'`, `'Completed'`)

4. **`TrainingProgram`**
   - `id` (Integer, PK)
   - `program_name` (String(150), Unique, Not Null)
   - `description` (Text, Not Null)
   - `category` (String(80), Not Null)
   - `duration` (String(50), Not Null — e.g., `'4 Weeks'`, `'24 Hours'`)
   - `start_date` (Date, Not Null)
   - `end_date` (Date, Not Null)
   - `trainer_id` (Integer, FK -> `trainers.id`, Nullable)
   - `max_capacity` (Integer, Not Null)
   - `mode` (String(20), Not Null — `'Online'`, `'Offline'`)
   - `status` (String(20), Default `'Upcoming'`, Not Null — `'Upcoming'`, `'Active'`, `'Completed'`, `'Cancelled'`)
   - `created_at` (DateTime, Default UTC now)

5. **`Enrollment`**
   - `id` (Integer, PK)
   - `trainee_id` (Integer, FK -> `trainees.id`, Not Null)
   - `program_id` (Integer, FK -> `training_programs.id`, Not Null)
   - `enrolled_at` (DateTime, Default UTC now, Not Null)
   - `progress_percentage` (Integer, Default `0`, Not Null — 0 to 100)
   - `completion_status` (String(20), Default `'In Progress'`, Not Null — `'In Progress'`, `'Completed'`, `'Dropped'`)
   - UniqueConstraint(`trainee_id`, `program_id`)

6. **`TrainingSession`**
   - `id` (Integer, PK)
   - `program_id` (Integer, FK -> `training_programs.id`, Not Null)
   - `trainer_id` (Integer, FK -> `trainers.id`, Not Null)
   - `title` (String(150), Not Null)
   - `session_date` (Date, Not Null)
   - `start_time` (Time, Not Null)
   - `end_time` (Time, Not Null)
   - `location_or_link` (String(255), Not Null)
   - `status` (String(20), Default `'Scheduled'`, Not Null — `'Scheduled'`, `'Completed'`, `'Cancelled'`)
   - `notes` (Text, Nullable)

7. **`Attendance`**
   - `id` (Integer, PK)
   - `session_id` (Integer, FK -> `training_sessions.id`, Not Null)
   - `trainee_id` (Integer, FK -> `trainees.id`, Not Null)
   - `status` (String(20), NotNull — `'Present'`, `'Absent'`, `'Late'`)
   - `remarks` (String(255), Nullable)
   - `marked_at` (DateTime, Default UTC now, Not Null)
   - UniqueConstraint(`session_id`, `trainee_id`)

8. **`Feedback`**
   - `id` (Integer, PK)
   - `trainee_id` (Integer, FK -> `trainees.id`, Not Null)
   - `trainer_id` (Integer, FK -> `trainers.id`, Not Null)
   - `program_id` (Integer, FK -> `training_programs.id`, Not Null)
   - `rating` (Integer, Not Null — validated 1 to 5)
   - `comments` (Text, Nullable)
   - `created_at` (DateTime, Default UTC now, Not Null)
   - UniqueConstraint(`trainee_id`, `program_id`)

9. **`TrainingMaterial`**
   - `id` (Integer, PK)
   - `program_id` (Integer, FK -> `training_programs.id`, Not Null)
   - `trainer_id` (Integer, FK -> `trainers.id`, Not Null)
   - `title` (String(150), Not Null)
   - `description` (Text, Nullable)
   - `file_path` (String(255), Not Null)
   - `uploaded_at` (DateTime, Default UTC now, Not Null)

---

## 5. User Roles & Access Control Matrix

| Feature / Module | Admin | Trainer | Trainee |
| :--- | :---: | :---: | :---: |
| Login / Register / Logout / Profile | Yes | Yes | Yes |
| Admin Dashboard & Global Metrics | Yes | No | No |
| User Account Management (Activate/Deactivate/Role) | Yes | No | No |
| Trainer CRUD, Search & Specialization Filter | Yes | No | View Assigned |
| Trainee CRUD, Search & Filter | Yes | View Assigned | No |
| Training Programs CRUD & Trainer Assignment | Yes | View Assigned | View Enrolled |
| Enroll Trainees & Enforce Capacity | Yes | No | No |
| Training Schedule CRUD & Overlap Prevention | Yes | View Assigned | View Enrolled |
| Mark / Update Attendance | View / Report | Yes (Assigned Sessions) | View Own |
| Update Training Progress | View | Yes (Assigned Programs) | View Own |
| Upload / Download Training Materials | View | Upload & Manage Own | View & Download |
| Feedback & 1–5 Ratings | View Reports | View Own Ratings | Submit & View Own |
| Trainer Performance & Printable Reports | Yes | View Own Performance | No |

---

## 6. Detailed Feature & Business Logic Plan

### 6.1 Authentication, Authorization & Profile
- **Registration:** Validates unique email, password confirmation, and role selection (or defaults new self-registrations to `trainee` while creating the matching `Trainee` profile automatically; admins can create trainers/trainees/users directly).
- **Login:** Verifies email, password hash (`check_password_hash`), and `is_active` flag; stores `user_id`, `user_role`, and `user_name` in Flask `session`; redirects to role-specific dashboard.
- **Route Guards:** `@login_required` and `@role_required('admin')` / `('trainer')` / `('trainee')` decorators returning `403` or redirecting with flash warning on unauthorized access.
- **Profile Page:** Allows any logged-in user to update name, phone, password (verifying current password), and role-specific profile fields (e.g., trainer photo/skills or trainee department).

### 6.2 Admin Dashboard & Management Modules
- **Dashboard Statistics Cards:** Total Trainers, Total Trainees, Total Programs, Total Scheduled Sessions, Active Training Programs, Overall Attendance Percentage.
- **Dashboard Widgets:**
  - Recent Activities feed (derived from latest enrollments, completed sessions, feedback, and material uploads).
  - Upcoming Training Sessions table.
  - Trainer Performance overview with Bootstrap progress bars.
  - Responsive visual summary bars/charts built strictly with HTML/CSS and Bootstrap progress components (no JS chart library required).
- **Trainer Management:** Add/Edit/View/Delete trainers, upload profile photo, search by name/email/ID, filter by specialization and status.
- **Trainee Management:** Add/Edit/View/Delete trainees, assign to program(s) via enrollment, search by name/email/ID, filter by department/program/status.
- **Training Program Management:** Create/Edit/Delete programs, assign trainer, enroll trainees while enforcing `len(enrollments) < max_capacity`, validate `end_date >= start_date`.
- **Schedule Management:**
  - Create/Edit/Delete sessions with program, trainer, date, start/end time, location/meeting link, and status (`Scheduled`, `Completed`, `Cancelled`).
  - **Overlap Prevention Rule:** Before saving a session, query existing non-cancelled sessions for the same `trainer_id` on `session_date` where `existing.start_time < new_end_time` AND `existing.end_time > new_start_time` (excluding current `session.id` on edit). Block and flash a clear validation error if an overlap exists.
  - Display schedules in both an upcoming/completed table view and a clean calendar/weekly grouped view.
- **Attendance & Performance:**
  - Attendance Percentage Formula: `(Present + Late) / Total Marked Records * 100` (or clearly display Present, Late, Absent breakdown alongside percentage).
  - Trainer Performance Metrics: Sessions completed, unique trainees trained, average trainee feedback rating (out of 5), training completion rate (% of enrollments marked `Completed` or average progress), and session attendance rate.
- **Reports Module:**
  - Dedicated tabbed or selectable report views for: Trainer Details, Trainee Details, Training Programs, Attendance, Trainer Performance, and Training Completion.
  - Filterable by Date Range (`start_date`, `end_date`), Trainer, and Training Program.
  - Clean `@media print` stylesheet hiding sidebar, navbar, buttons, and filters so browser print (`window.print()`) produces an executive-ready printable report.

### 6.3 Trainer Portal
- View assigned programs, assigned trainees, and upcoming/completed schedules.
- **Mark/Update Attendance:** Select an assigned session, display all enrolled trainees in that program, and submit `Present` / `Absent` / `Late` + remarks in a single clean form.
- **Update Training Progress:** Update `progress_percentage` (0–100) and `completion_status` for enrolled trainees in assigned programs.
- **Upload Materials:** Upload validated files (`pdf`, `doc`, `docx`, `ppt`, `pptx`, `txt`, `zip`) to `static/uploads/materials/` with title and description; delete own uploaded materials.
- **Performance & Feedback:** View personal rating average, trainee comments, completion rate, and attendance metrics.

### 6.4 Trainee Portal
- View enrolled programs, program progress bars, assigned trainer profile card (name, specialization, qualification, email, phone, photo), and upcoming session schedules with location/meeting link.
- View personal attendance history and calculated attendance percentage per program and overall.
- Browse and download training materials for enrolled programs.
- Submit feedback (1–5 star/radio rating + written comments) for enrolled programs/trainers (prevent duplicate feedback per program or allow updating existing feedback cleanly).

---

## 7. UI & Design Specifications
- **Color Palette:** Enterprise Blue & White theme (`#0d6efd` / `#0a58ca` primary navy/royal blue accents, `#f4f7fb` light neutral canvas, `#ffffff` elevated cards, subtle borders).
- **Layout Architecture:**
  - Fixed/collapsible left **Sidebar** with role-specific navigation links and Bootstrap Icons (`bi-*`).
  - **Top Navbar** showing current page title, active user name/role badge, quick profile link, and logout button.
  - **Flash Message Area** using dismissible Bootstrap alerts (`success`, `danger`, `warning`, `info`).
  - **Consistent Footer** with platform branding and copyright.
- **Enterprise Components:**
  - Stat cards with soft icon badges.
  - Responsive `.table-responsive` data tables with status badges (`bg-success`, `bg-warning`, `bg-danger`, `bg-primary`, `bg-secondary`).
  - Bootstrap confirmation modals before destructive delete actions.
  - Server-side + HTML5 form validation with clear feedback.
  - Dedicated centered card login & registration pages.

---

## 8. Security & Input Validation Checklist
1. **Password Security:** `werkzeug.security.generate_password_hash` and `check_password_hash` only; never store plain-text passwords.
2. **CSRF Protection:** Enable `CSRFProtect(app)` via `Flask-WTF` and include `<input type="hidden" name="csrf_token" value="{{ csrf_token() }}">` in every POST form.
3. **Session & Role Guards:** Protect all dashboard and operational routes; validate resource ownership (e.g., trainers cannot edit other trainers' sessions/materials; trainees cannot view materials or submit feedback for programs they are not enrolled in).
4. **File Upload Safety:** Enforce `MAX_CONTENT_LENGTH`, sanitize filenames with `secure_filename` + UUID prefix, validate file extensions against explicit allowlists (`ALLOWED_IMAGE_EXTENSIONS`, `ALLOWED_MATERIAL_EXTENSIONS`), and store inside `static/uploads/`.
5. **SQL Injection Prevention:** Exclusively use SQLAlchemy ORM queries and bound parameters.
6. **Secret Management:** Load `SECRET_KEY` from `os.environ.get('SECRET_KEY')` with a safe local development fallback in `config.py` (never hardcode production secrets).

---

## 9. Step-by-Step Implementation Roadmap

1. **Phase 1 — Project Scaffold & Configuration**
   - Create directory hierarchy (`trainer_management/`), `requirements.txt`, `config.py`, and initial `app.py`.
2. **Phase 2 — Database Models & Seed Data**
   - Implement all 9 SQLAlchemy models in `models/models.py` with relationships, constraints, and helper methods.
   - Add an automatic or CLI seed function creating demo Admin, Trainers, Trainees, Programs, Enrollments, Sessions, Attendance, Feedback, and sample records.
3. **Phase 3 — Authentication & Base Templates**
   - Build `routes/auth.py` (login, register, logout, profile) and `@role_required` decorators in `routes/__init__.py`.
   - Create `templates/base.html`, `login.html`, `register.html`, `profile.html`, error templates, and `static/css/style.css`.
4. **Phase 4 — Admin Core: Dashboard, Trainers & Trainees**
   - Build Admin dashboard statistics, recent activities, upcoming sessions, and trainer/trainee CRUD + search/filter routes and templates.
5. **Phase 5 — Programs, Enrollments & Schedule Management**
   - Implement program CRUD, trainer assignment, capacity-checked trainee enrollment, and session scheduling with trainer time-overlap validation and calendar/table views.
6. **Phase 6 — Attendance, Progress & Training Materials**
   - Build Trainer routes and templates for assigned programs/schedules/trainees, bulk session attendance marking/updating, trainee progress updates, and secure material uploads.
   - Build Admin attendance monitoring view.
7. **Phase 7 — Trainee Portal & Feedback System**
   - Build Trainee routes and templates for enrolled programs, trainer profiles, schedules, personal attendance stats, material downloads, progress tracking, and 1–5 feedback submission.
8. **Phase 8 — Trainer Performance & Printable Reports**
   - Implement Trainer Performance calculations and progress-bar tables for Admin and Trainer views.
   - Build the 6 filterable, print-ready reports (Trainer, Trainee, Program, Attendance, Performance, Completion).
9. **Phase 9 — Documentation & Verification**
   - Write comprehensive `README.md` (installation, DB initialization, VS Code run steps, demo login credentials).
   - Run `python app.py` and verify every route, form, calculation, access restriction, and edge case.

---

## 10. Verification & Acceptance Criteria
- **Startup Check:** `python app.py` runs cleanly with zero errors and initializes `instance/trainer_management.db`.
- **Auth & RBAC Check:** Demo Admin, Trainer, and Trainee accounts log in cleanly; cross-role URL access is blocked (`403` / redirect).
- **Business Rules Check:**
  - Scheduling an overlapping session for the same trainer is rejected with a validation message.
  - Enrolling beyond `max_capacity` is prevented.
  - Trainer attendance updates immediately reflect in Trainee attendance percentage, Admin dashboard stats, and Reports.
  - Trainee feedback updates Trainer average rating and Performance reports.
  - Material upload rejects disallowed extensions and downloads work for authorized users.
  - Print preview on `/admin/reports` formats cleanly without navigation chrome.
