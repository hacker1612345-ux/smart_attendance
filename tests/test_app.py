import os
import sys
from datetime import date
import pytest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app import create_app
from config import Config
from extensions import db
from models import Student
from services.percentage_service import (
    calculate_required_consecutive_classes,
    classify_eligibility,
)


class TestConfig(Config):
    TESTING = True
    WTF_CSRF_ENABLED = False
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"


@pytest.fixture
def client():
    app = create_app(TestConfig)
    with app.test_client() as client:
        with app.app_context():
            yield client


def login(client, username, password):
    return client.post(
        "/login",
        data={"username": username, "password": password},
        follow_redirects=True,
    )


def test_percentage_math_and_eligibility():
    assert calculate_required_consecutive_classes(40, 50, 75.0) == 0
    # 30/50 = 60%, need (0.75*50 - 30)/0.25 = 7.5 / 0.25 = 30 -> (30+30)/(50+30) = 60/80 = 75%
    assert calculate_required_consecutive_classes(30, 50, 75.0) == 30
    assert classify_eligibility(80.0, 50)["status"] == "Eligible"
    assert classify_eligibility(70.0, 50)["status"] == "Low Attendance"
    assert classify_eligibility(55.0, 50)["status"] == "Critical Attendance"


def test_admin_login_and_dashboard(client):
    resp = login(client, "admin", "admin123")
    assert resp.status_code == 200
    assert b"Dashboard Overview" in resp.data
    assert b"Total Students" in resp.data


def test_teacher_rbac(client):
    resp = login(client, "prof.deshmukh", "teacher123")
    assert resp.status_code == 200
    # Teacher cannot access admin-only add student route
    r_add = client.get("/students/add")
    assert r_add.status_code == 403
    # Teacher can access attendance marking, percentage checker, and reports
    assert client.get("/attendance/mark").status_code == 200
    assert client.get("/attendance/percentage-checker").status_code == 200
    assert client.get("/attendance/low-attendance").status_code == 200
    assert client.get("/reports/").status_code == 200


def test_student_crud_and_duplicate_prevention(client):
    login(client, "admin", "admin123")
    resp = client.post(
        "/students/add",
        data={
            "student_id": "STU9999",
            "roll_number": "CS99",
            "full_name": "Test Student",
            "gender": "Female",
            "course_id": 1,
            "class_id": 1,
            "department_id": 1,
            "semester_id": 1,
            "academic_year_id": 1,
        },
        follow_redirects=True,
    )
    assert resp.status_code == 200
    assert b"Test Student" in resp.data

    # Duplicate student_id should be rejected
    dup_resp = client.post(
        "/students/add",
        data={
            "student_id": "STU9999",
            "roll_number": "CS100",
            "full_name": "Dup Student",
            "gender": "Male",
            "course_id": 1,
            "class_id": 1,
        },
        follow_redirects=True,
    )
    assert b"already exists" in dup_resp.data


def test_attendance_mark_and_duplicate_session_prevention(client):
    login(client, "admin", "admin123")
    students = Student.query.filter_by(class_id=1).all()
    payload = {
        "academic_year_id": 1,
        "course_id": 1,
        "class_id": 1,
        "semester_id": 1,
        "subject_id": 2,  # CS102 (no seeded sessions on today's date)
        "session_date": date.today().strftime("%Y-%m-%d"),
        "topic": "Test Topic",
        "is_finalized": "on",
    }
    for s in students:
        payload[f"status_{s.id}"] = "Present"

    r1 = client.post("/attendance/mark", data=payload, follow_redirects=True)
    assert r1.status_code == 200
    assert b"Attendance saved successfully" in r1.data

    # Submitting same class, subject, date again must be prevented
    r2 = client.post("/attendance/mark", data=payload, follow_redirects=True)
    assert b"already exists" in r2.data


def test_report_exports(client):
    login(client, "admin", "admin123")
    for fmt, ctype in [
        ("pdf", "application/pdf"),
        ("excel", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"),
        ("csv", "text/csv"),
    ]:
        r = client.get(f"/reports/export?report_type=overall&format={fmt}")
        assert r.status_code == 200
        assert ctype in r.content_type


def test_student_login_portal_and_rbac(client):
    resp = login(client, "stu.ishaan", "student123")
    assert resp.status_code == 200
    assert b"My Attendance Portal" in resp.data
    assert b"Ishaan Bhat" in resp.data

    # Students must be blocked from staff/admin routes
    for path in ["/students/", "/teachers/", "/attendance/mark", "/reports/", "/settings"]:
        assert client.get(path).status_code == 403

    # SmartAttend AI scopes answers to the logged-in student only
    chat_resp = client.post("/api/chat", json={"message": "What is my attendance percentage?"})
    assert chat_resp.status_code == 200
    assert "Ishaan Bhat" in chat_resp.get_json()["reply"]
