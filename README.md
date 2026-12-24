# Smart Attendance & Percentage Checker

A complete, database-connected **Smart Attendance & Percentage Checker** web application built with **Python**, **Flask**, **SQLite**, **Bootstrap 5**, and **Chart.js**, featuring a frosted-glass UI and **SmartAttend AI**.

## Key Features

- **Role-Based Portals**: Secure login/logout with Werkzeug password hashing, CSRF protection, and role-based access control for **Administrator**, **Faculty (Teacher)**, and **Student**.
- **Frosted-Glass Analytics Dashboard**: Gradient KPI cards, Monthly Attendance Overview, Present vs Absent Statistics, Class-wise Attendance Comparison, Attendance Percentage Distribution, Low Attendance Alerts, and Recent Activity powered by SQLite.
- **Student & Teacher Management**: Full CRUD, search/filtering, duplicate Student ID and per-class Roll Number prevention, CSV/Excel student import & export, and individual student attendance profiles.
- **Academic Structure**: Manage Departments, Academic Years, Semesters, Courses, Classes, Subjects, and Teacher Assignments.
- **Daily Attendance**: Mark Present, Absent, or Leave (configurable), Mark All Present/Absent, edit attendance with permission, prevent duplicate sessions, and exclude holidays/unfinalized sessions from percentage calculations.
- **Percentage Checker & Low Attendance Alerts**: Automatic percentage calculation, 75% eligibility classification (`Eligible`, `Low Attendance <75%`, `Critical <60%`), and calculation of consecutive classes needed to reach 75%.
- **Reports & Exports**: Daily, Weekly, Monthly, Student-wise, Subject-wise, Class-wise, Low Attendance, and Overall reports with **PDF** (ReportLab), **Excel** (OpenPyXL), **CSV**, and **Print** support.
- **SmartAttend AI**: Floating responsive assistant supporting live database Q&A, student lookup by name/roll number/ID, interactive **Explain This Chart** buttons, percentage & 75% consecutive-class calculations, website guides, and optional external AI provider (`AI_PROVIDER`, `AI_API_KEY`, `AI_MODEL`, `AI_BASE_URL`).

## Project Structure

```text
smart_attendance/
├── app.py
├── config.py
├── extensions.py
├── models.py
├── seed.py
├── requirements.txt
├── README.md
├── instance/
│   └── attendance.db
├── routes/
│   ├── __init__.py
│   ├── academics.py
│   ├── attendance.py
│   ├── auth.py
│   ├── chatbot.py
│   ├── dashboard.py
│   ├── reports.py
│   ├── students.py
│   └── teachers.py
├── services/
│   ├── ai_service.py
│   ├── attendance_service.py
│   ├── chart_explanation.py
│   ├── chatbot_service.py
│   ├── percentage_service.py
│   └── report_service.py
├── static/
│   ├── css/style.css
│   └── js/
│       ├── app.js
│       └── chatbot.js
├── templates/
│   ├── base.html
│   ├── dashboard.html
│   ├── error.html
│   ├── login.html
│   ├── profile.html
│   ├── settings.html
│   ├── student_portal.html
│   ├── academics/
│   │   ├── courses_classes.html
│   │   ├── departments.html
│   │   └── subjects.html
│   ├── attendance/
│   │   ├── edit.html
│   │   ├── history.html
│   │   ├── low_attendance.html
│   │   ├── mark.html
│   │   └── percentage_checker.html
│   ├── reports/
│   │   └── index.html
│   ├── students/
│   │   ├── form.html
│   │   ├── list.html
│   │   └── profile.html
│   └── teachers/
│       ├── form.html
│       └── list.html
└── tests/
    ├── test_app.py
    └── test_chatbot.py
```

## Installation & Running Locally

1. Navigate to the project folder:
   ```bash
   cd smart_attendance
   ```

2. Install dependencies (or activate `venv`):
   ```bash
   pip install -r requirements.txt
   ```

3. Run the application:
   ```bash
   python app.py
   ```

4. Open `http://127.0.0.1:5000` in your browser.

## Demo Credentials (Northbridge Polytechnic)

- **Administrator**: `admin` / `admin123`
- **Faculty (Teacher)**: `prof.deshmukh` / `teacher123`
- **Student**: `stu.ishaan` / `student123`

## Running Tests

```bash
pytest tests/ -v
```
