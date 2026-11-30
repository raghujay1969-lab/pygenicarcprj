# TrainerHub — Trainer Management Platform

An enterprise-grade **Trainer Management Platform** built strictly with **Python, Flask, SQLite, SQLAlchemy ORM, Jinja2, HTML5, CSS3, Bootstrap 5, and Bootstrap Icons**.

## Features by Role

- **Admin:** Dashboard statistics & responsive progress charts, Trainer & Trainee CRUD + search/filters, Training Program management + capacity-checked trainee enrollment, Training Schedule management (table & calendar-style views + trainer overlap prevention), Attendance monitoring, Trainer Performance scorecards, Feedback reports, Printable multi-category Reports, and User Account management.
- **Trainer:** Trainer dashboard, assigned training programs, personal schedules, trainee progress updates, bulk session attendance marking, secure training material uploads, and feedback/performance overview.
- **Trainee:** Trainee dashboard, enrolled programs & progress bars, assigned trainer profile view, upcoming schedules, personal attendance percentage & history, material downloads, and 1–5 trainer feedback submission.

## Project Structure

```text
trainer_management/
├── app.py
├── config.py
├── requirements.txt
├── README.md
├── models/
│   ├── __init__.py
│   ├── models.py
│   └── seed.py
├── routes/
│   ├── __init__.py
│   ├── auth.py
│   ├── admin.py
│   ├── trainer.py
│   └── trainee.py
├── templates/
│   ├── base.html
│   ├── login.html
│   ├── register.html
│   ├── profile.html
│   ├── errors/
│   ├── admin/
│   ├── trainer/
│   └── trainee/
├── static/
│   ├── css/style.css
│   ├── images/
│   └── uploads/
│       ├── profiles/
│       └── materials/
└── instance/
    └── trainer_management.db
```

## Installation Instructions

1. Open a terminal inside the `trainer_management` directory:
   ```powershell
   cd trainer_management
   ```
2. Create and activate a Python virtual environment:
   ```powershell
   python -m venv .venv
   .venv\Scripts\Activate.ps1
   ```
   *(On macOS/Linux: `source .venv/bin/activate`)*
3. Install dependencies:
   ```powershell
   pip install -r requirements.txt
   ```

## Database Initialization

The SQLite database (`instance/trainer_management.db`) and all 9 tables are initialized **automatically** on first startup via `db.create_all()` and `seed_database()` inside `app.py`.

To reset and re-seed the database cleanly at any time, stop the server, delete `instance/trainer_management.db`, and re-run:
```powershell
python app.py
```

## Demo Login Credentials

| Role | Email | Password |
| :--- | :--- | :--- |
| **Admin** | `admin@trainerhub.com` | `Admin@123` |
| **Trainer** | `sarah.jenkins@trainerhub.com` | `Trainer@123` |
| **Trainer** | `marcus.vance@trainerhub.com` | `Trainer@123` |
| **Trainer** | `priya.nair@trainerhub.com` | `Trainer@123` |
| **Trainee** | `alex.rivera@trainerhub.com` | `Trainee@123` |
| **Trainee** | `elena.rostova@trainerhub.com` | `Trainee@123` |

## Running the Project

### Command Line
```powershell
python app.py
```
Then open `http://127.0.0.1:5000` in your browser.

### Running in VS Code
1. Open the `trainer_management` folder in **VS Code** (`File -> Open Folder...`).
2. Press `Ctrl+Shift+P` -> **Python: Select Interpreter** -> choose `.venv\Scripts\python.exe`.
3. Open `app.py` and click the **Run Python File** button in the top-right corner (or press `F5` and choose **Flask**).
4. Click the `http://127.0.0.1:5000` link in the integrated terminal.
