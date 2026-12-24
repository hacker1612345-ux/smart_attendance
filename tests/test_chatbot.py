import os
import sys
import pytest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app import create_app
from config import Config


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


def test_chatbot_requires_auth(client):
    r = client.get("/api/chat/suggestions")
    assert r.status_code == 302


def test_chatbot_suggestions_and_welcome(client):
    login(client, "admin", "admin123")
    r = client.get("/api/chat/suggestions")
    assert r.status_code == 200
    data = r.get_json()
    assert "SmartAttend AI" in data["welcome_message"]
    assert "Explain My Dashboard" in data["suggestions"]


def test_chatbot_percentage_calculator(client):
    login(client, "admin", "admin123")
    r = client.post("/api/chat", json={"message": "A student attended 40 classes out of 50"})
    assert r.status_code == 200
    reply = r.get_json()["reply"]
    assert "80.0%" in reply or "80%" in reply
    assert "Eligible" in reply


def test_chatbot_live_db_and_guide(client):
    login(client, "admin", "admin123")
    r1 = client.post("/api/chat", json={"message": "How many students are below 75%?"})
    assert r1.status_code == 200
    assert "75%" in r1.get_json()["reply"]

    r2 = client.post("/api/chat", json={"message": "How to add a new student?"})
    assert r2.status_code == 200
    assert "Add Student" in r2.get_json()["reply"]


def test_explain_all_charts_admin_and_teacher_scope(client):
    # Admin sees both classes (B.Sc CS and B.Tech ECE)
    login(client, "admin", "admin123")
    for cid in ["monthly_overview", "present_vs_absent", "class_comparison", "percentage_distribution"]:
        r = client.post("/api/chat/explain-chart", json={"chart_id": cid})
        assert r.status_code == 200
        data = r.get_json()
        assert data["title"]
        assert data["explanation"]
        if cid == "class_comparison":
            assert "2 authorized classes" in data["explanation"]

    # Teacher (prof.deshmukh) is only assigned to SY B.Tech IT (1 class)
    client.get("/logout")
    login(client, "prof.deshmukh", "teacher123")
    r_teacher = client.post("/api/chat/explain-chart", json={"chart_id": "class_comparison"})
    assert r_teacher.status_code == 200
    assert "1 authorized classes" in r_teacher.get_json()["explanation"]


def test_chatbot_website_knowledge_questions(client):
    login(client, "admin", "admin123")
    queries = [
        ("What roles and permissions exist on this website?", "Administrator"),
        ("What database and tech stack does this website use?", "SQLite"),
        ("How do I import students from Excel or CSV?", "student_id"),
        ("What security features protect this site?", "CSRF"),
        ("How are holidays and drafts handled?", "Holiday"),
    ]
    for q, expected in queries:
        r = client.post("/api/chat", json={"message": q})
        assert r.status_code == 200
        assert expected in r.get_json()["reply"]


def test_chatbot_student_lookup_and_teacher_scope(client):
    # Admin can look up any student by name, roll number, or student ID
    login(client, "admin", "admin123")
    r_name = client.post("/api/chat", json={"message": "Show details of Karanveer Gill"})
    assert r_name.status_code == 200
    reply_name = r_name.get_json()["reply"]
    assert "NP25-105" in reply_name
    assert "25IT-105" in reply_name
    assert "Subject-wise Breakdown" in reply_name

    r_roll = client.post("/api/chat", json={"message": "25IT-101"})
    assert r_roll.status_code == 200
    assert "Ishaan Bhat" in r_roll.get_json()["reply"]

    # Teacher (prof.deshmukh) can look up IT students, but not unassigned AI students
    client.get("/logout")
    login(client, "prof.deshmukh", "teacher123")
    r_allowed = client.post("/api/chat", json={"message": "Tell me about Ishaan Bhat"})
    assert r_allowed.status_code == 200
    assert "NP25-101" in r_allowed.get_json()["reply"]

    r_denied = client.post("/api/chat", json={"message": "Tell me about Atharva Joshi"})
    assert r_denied.status_code == 200
    assert "NP25-201" not in r_denied.get_json()["reply"]
