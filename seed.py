from datetime import date, timedelta
import random

from extensions import db
from models import (
    AcademicYear,
    AttendanceRecord,
    AttendanceSession,
    ClassRoom,
    Course,
    Department,
    Semester,
    Student,
    Subject,
    SystemSetting,
    Teacher,
    TeacherAssignment,
    User,
)


def seed_database() -> None:
    """Populate initial database records if the database is empty."""
    if User.query.first() is not None:
        return

    # 1. System Settings
    default_settings = [
        ("institution_name", "Northbridge Polytechnic", "Institution display name"),
        ("min_eligibility_percent", "75", "Minimum attendance percentage required for exam eligibility"),
        ("critical_attendance_percent", "60", "Threshold below which attendance is marked critical"),
        ("allow_leave_option", "true", "Allow marking Leave status in daily attendance"),
        ("count_leave_as_present", "false", "Whether Leave counts as Present in percentage calculation"),
    ]
    for key, val, desc in default_settings:
        db.session.add(SystemSetting(key=key, value=val, description=desc))

    # 2. Users (Admin, Teachers, Student)
    admin = User(
        username="admin",
        email="registrar@northbridge.edu",
        full_name="Dr. Vikramaditya Rao",
        role="admin",
        is_active=True,
    )
    admin.set_password("admin123")
    db.session.add(admin)

    t1_user = User(
        username="prof.deshmukh",
        email="deshmukh@northbridge.edu",
        full_name="Prof. Snehal Deshmukh",
        role="teacher",
        is_active=True,
    )
    t1_user.set_password("teacher123")
    db.session.add(t1_user)

    t2_user = User(
        username="prof.fernandes",
        email="fernandes@northbridge.edu",
        full_name="Prof. Julian Fernandes",
        role="teacher",
        is_active=True,
    )
    t2_user.set_password("teacher123")
    db.session.add(t2_user)

    stu_user = User(
        username="stu.ishaan",
        email="ishaan.bhat@northbridge.edu",
        full_name="Ishaan Bhat",
        role="student",
        is_active=True,
    )
    stu_user.set_password("student123")
    db.session.add(stu_user)

    db.session.flush()

    # 3. Departments
    dept_it = Department(code="IT", name="Information Technology", description="Software Engineering, Cloud & Data Systems")
    dept_me = Department(code="AIML", name="Artificial Intelligence & Data", description="Machine Learning, Statistics & Analytics")
    db.session.add_all([dept_it, dept_me])
    db.session.flush()

    # 4. Academic Year & Semesters
    ay = AcademicYear(
        name="2025-2026",
        start_date=date(2025, 8, 1),
        end_date=date(2026, 5, 31),
        is_current=True,
    )
    db.session.add(ay)
    db.session.flush()

    sem1 = Semester(name="Semester 1", number=1, academic_year_id=ay.id)
    sem2 = Semester(name="Semester 2", number=2, academic_year_id=ay.id)
    db.session.add_all([sem1, sem2])
    db.session.flush()

    # 5. Courses
    course_it = Course(code="BTECH-IT", name="B.Tech. Information Tech", department_id=dept_it.id, duration_years=4)
    course_ai = Course(code="BSC-AI", name="B.Sc. Applied AI", department_id=dept_me.id, duration_years=3)
    db.session.add_all([course_it, course_ai])
    db.session.flush()

    # 6. Classes
    cls_it_a = ClassRoom(name="SY B.Tech IT", section="A", course_id=course_it.id, semester_id=sem1.id, academic_year_id=ay.id)
    cls_ai_a = ClassRoom(name="FY B.Sc AI", section="B", course_id=course_ai.id, semester_id=sem1.id, academic_year_id=ay.id)
    db.session.add_all([cls_it_a, cls_ai_a])
    db.session.flush()

    # 7. Subjects
    subj_web = Subject(code="IT201", name="Web Application Architecture", course_id=course_it.id, semester_id=sem1.id, credits=4)
    subj_sql = Subject(code="IT202", name="Relational Database Systems", course_id=course_it.id, semester_id=sem1.id, credits=4)
    subj_os = Subject(code="IT203", name="Operating Systems", course_id=course_it.id, semester_id=sem1.id, credits=4)
    subj_ml = Subject(code="AI101", name="Foundations of Machine Learning", course_id=course_ai.id, semester_id=sem1.id, credits=4)
    db.session.add_all([subj_web, subj_sql, subj_os, subj_ml])
    db.session.flush()

    # 8. Teachers
    teacher1 = Teacher(
        user_id=t1_user.id,
        employee_id="FAC-401",
        full_name="Prof. Snehal Deshmukh",
        email="deshmukh@northbridge.edu",
        phone="9822011401",
        department_id=dept_it.id,
        designation="Senior Lecturer",
        qualification="M.Tech IT",
        joining_date=date(2020, 7, 10),
    )
    teacher2 = Teacher(
        user_id=t2_user.id,
        employee_id="FAC-402",
        full_name="Prof. Julian Fernandes",
        email="fernandes@northbridge.edu",
        phone="9822011402",
        department_id=dept_me.id,
        designation="Assistant Professor",
        qualification="M.Sc. Data Science",
        joining_date=date(2022, 1, 15),
    )
    db.session.add_all([teacher1, teacher2])
    db.session.flush()

    # 9. Teacher Assignments
    assignments = [
        TeacherAssignment(teacher_id=teacher1.id, class_id=cls_it_a.id, subject_id=subj_web.id, academic_year_id=ay.id, semester_id=sem1.id, can_edit_attendance=True),
        TeacherAssignment(teacher_id=teacher1.id, class_id=cls_it_a.id, subject_id=subj_sql.id, academic_year_id=ay.id, semester_id=sem1.id, can_edit_attendance=True),
        TeacherAssignment(teacher_id=teacher1.id, class_id=cls_it_a.id, subject_id=subj_os.id, academic_year_id=ay.id, semester_id=sem1.id, can_edit_attendance=True),
        TeacherAssignment(teacher_id=teacher2.id, class_id=cls_ai_a.id, subject_id=subj_ml.id, academic_year_id=ay.id, semester_id=sem1.id, can_edit_attendance=True),
    ]
    db.session.add_all(assignments)
    db.session.flush()

    # 10. Students with distinct registration/roll numbers
    it_students_data = [
        ("NP25-101", "25IT-101", "Ishaan Bhat", "Male", "ishaan.bhat@northbridge.edu", "9158000101"),
        ("NP25-102", "25IT-102", "Myra Sawant", "Female", "myra.sawant@northbridge.edu", "9158000102"),
        ("NP25-103", "25IT-103", "Devansh Gokhale", "Male", "devansh.g@northbridge.edu", "9158000103"),
        ("NP25-104", "25IT-104", "Zoya Merchant", "Female", "zoya.m@northbridge.edu", "9158000104"),
        ("NP25-105", "25IT-105", "Karanveer Gill", "Male", "karanveer.g@northbridge.edu", "9158000105"),
        ("NP25-106", "25IT-106", "Nandini Hegde", "Female", "nandini.h@northbridge.edu", "9158000106"),
        ("NP25-107", "25IT-107", "Siddharth Menon", "Male", "siddharth.m@northbridge.edu", "9158000107"),
        ("NP25-108", "25IT-108", "Rhea Chawla", "Female", "rhea.chawla@northbridge.edu", "9158000108"),
    ]
    ai_students_data = [
        ("NP25-201", "25AI-201", "Atharva Joshi", "Male", "atharva.j@northbridge.edu", "9158000201"),
        ("NP25-202", "25AI-202", "Kiara D'Souza", "Female", "kiara.d@northbridge.edu", "9158000202"),
        ("NP25-203", "25AI-203", "Pranav Shetty", "Male", "pranav.s@northbridge.edu", "9158000203"),
        ("NP25-204", "25AI-204", "Sana Qureshi", "Female", "sana.q@northbridge.edu", "9158000204"),
    ]

    it_students = []
    for idx, (sid, roll, name, gender, email, phone) in enumerate(it_students_data):
        stu = Student(
            user_id=stu_user.id if idx == 0 else None,
            student_id=sid,
            roll_number=roll,
            full_name=name,
            gender=gender,
            date_of_birth=date(2005, 11, 8),
            email=email,
            mobile_number=phone,
            department_id=dept_it.id,
            course_id=course_it.id,
            class_id=cls_it_a.id,
            semester_id=sem1.id,
            academic_year_id=ay.id,
            admission_date=date(2025, 8, 1),
        )
        it_students.append(stu)
        db.session.add(stu)

    ai_students = []
    for sid, roll, name, gender, email, phone in ai_students_data:
        stu = Student(
            student_id=sid,
            roll_number=roll,
            full_name=name,
            gender=gender,
            date_of_birth=date(2006, 4, 19),
            email=email,
            mobile_number=phone,
            department_id=dept_me.id,
            course_id=course_ai.id,
            class_id=cls_ai_a.id,
            semester_id=sem1.id,
            academic_year_id=ay.id,
            admission_date=date(2025, 8, 1),
        )
        ai_students.append(stu)
        db.session.add(stu)

    db.session.flush()

    # 11. Attendance Sessions over the last 14 days
    rng = random.Random(77)
    today = date.today()
    it_probs = {
        "25IT-101": 0.90,
        "25IT-102": 0.85,
        "25IT-103": 0.68,  # Low
        "25IT-104": 0.94,
        "25IT-105": 0.48,  # Critical
        "25IT-106": 0.80,
        "25IT-107": 0.66,  # Low
        "25IT-108": 0.42,  # Critical
    }
    ai_probs = {
        "25AI-201": 0.92,
        "25AI-202": 0.70,  # Low
        "25AI-203": 0.86,
        "25AI-204": 0.52,  # Critical
    }

    for day_offset in range(13, -1, -1):
        sess_date = today - timedelta(days=day_offset)
        s_web = AttendanceSession(
            academic_year_id=ay.id,
            course_id=course_it.id,
            class_id=cls_it_a.id,
            semester_id=sem1.id,
            subject_id=subj_web.id,
            teacher_id=teacher1.id,
            session_date=sess_date,
            topic=f"Web Architecture Module {14 - day_offset}",
            is_finalized=True,
            is_holiday=False,
            created_by=t1_user.id,
        )
        db.session.add(s_web)
        db.session.flush()

        for stu in it_students:
            prob = it_probs[stu.roll_number]
            status = "Present" if rng.random() < prob else "Absent"
            db.session.add(
                AttendanceRecord(
                    session_id=s_web.id,
                    student_id=stu.id,
                    status=status,
                    marked_by=t1_user.id,
                )
            )

        if day_offset % 2 == 0:
            s_ml = AttendanceSession(
                academic_year_id=ay.id,
                course_id=course_ai.id,
                class_id=cls_ai_a.id,
                semester_id=sem1.id,
                subject_id=subj_ml.id,
                teacher_id=teacher2.id,
                session_date=sess_date,
                topic=f"ML Lab Session {14 - day_offset}",
                is_finalized=True,
                is_holiday=False,
                created_by=t2_user.id,
            )
            db.session.add(s_ml)
            db.session.flush()

            for stu in ai_students:
                prob = ai_probs[stu.roll_number]
                status = "Present" if rng.random() < prob else "Absent"
                db.session.add(
                    AttendanceRecord(
                        session_id=s_ml.id,
                        student_id=stu.id,
                        status=status,
                        marked_by=t2_user.id,
                    )
                )

    db.session.commit()
