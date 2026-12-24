from datetime import datetime, date
from flask_login import UserMixin
from werkzeug.security import check_password_hash, generate_password_hash

from extensions import db, login_manager


class TimestampMixin:
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    updated_at = db.Column(
        db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False
    )


class User(UserMixin, TimestampMixin, db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False, index=True)
    email = db.Column(db.String(120), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(256), nullable=False)
    full_name = db.Column(db.String(120), nullable=False)
    role = db.Column(db.String(20), nullable=False, default="teacher")  # 'admin', 'teacher', or 'student'
    is_active = db.Column(db.Boolean, default=True, nullable=False)

    teacher_profile = db.relationship(
        "Teacher", back_populates="user", uselist=False, cascade="all, delete-orphan"
    )
    student_profile = db.relationship(
        "Student", back_populates="user", uselist=False
    )

    def set_password(self, password: str) -> None:
        self.password_hash = generate_password_hash(password)

    def check_password(self, password: str) -> bool:
        return check_password_hash(self.password_hash, password)

    @property
    def is_admin(self) -> bool:
        return self.role == "admin"

    @property
    def is_teacher(self) -> bool:
        return self.role == "teacher"

    @property
    def is_student(self) -> bool:
        return self.role == "student"

    def __repr__(self) -> str:
        return f"<User {self.username} ({self.role})>"


@login_manager.user_loader
def load_user(user_id: str):
    return db.session.get(User, int(user_id))


class Department(TimestampMixin, db.Model):
    __tablename__ = "departments"

    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(20), unique=True, nullable=False, index=True)
    name = db.Column(db.String(120), unique=True, nullable=False)
    description = db.Column(db.Text, nullable=True)

    courses = db.relationship("Course", back_populates="department", cascade="all, delete-orphan")
    teachers = db.relationship("Teacher", back_populates="department")
    students = db.relationship("Student", back_populates="department")

    def __repr__(self) -> str:
        return f"<Department {self.code} - {self.name}>"


class AcademicYear(TimestampMixin, db.Model):
    __tablename__ = "academic_years"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(30), unique=True, nullable=False)  # e.g., 2025-2026
    start_date = db.Column(db.Date, nullable=False)
    end_date = db.Column(db.Date, nullable=False)
    is_current = db.Column(db.Boolean, default=False, nullable=False)

    semesters = db.relationship("Semester", back_populates="academic_year", cascade="all, delete-orphan")
    classes = db.relationship("ClassRoom", back_populates="academic_year")
    students = db.relationship("Student", back_populates="academic_year")

    def __repr__(self) -> str:
        return f"<AcademicYear {self.name}>"


class Semester(TimestampMixin, db.Model):
    __tablename__ = "semesters"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(50), nullable=False)  # e.g., Semester 1
    number = db.Column(db.Integer, nullable=False)
    academic_year_id = db.Column(
        db.Integer, db.ForeignKey("academic_years.id", ondelete="CASCADE"), nullable=False
    )

    __table_args__ = (
        db.UniqueConstraint("number", "academic_year_id", name="uq_semester_number_year"),
    )

    academic_year = db.relationship("AcademicYear", back_populates="semesters")
    classes = db.relationship("ClassRoom", back_populates="semester")
    subjects = db.relationship("Subject", back_populates="semester")
    students = db.relationship("Student", back_populates="semester")

    def __repr__(self) -> str:
        return f"<Semester {self.name}>"


class Course(TimestampMixin, db.Model):
    __tablename__ = "courses"

    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(20), unique=True, nullable=False, index=True)
    name = db.Column(db.String(120), nullable=False)
    department_id = db.Column(
        db.Integer, db.ForeignKey("departments.id", ondelete="CASCADE"), nullable=False
    )
    duration_years = db.Column(db.Integer, default=3, nullable=False)

    department = db.relationship("Department", back_populates="courses")
    classes = db.relationship("ClassRoom", back_populates="course", cascade="all, delete-orphan")
    subjects = db.relationship("Subject", back_populates="course", cascade="all, delete-orphan")
    students = db.relationship("Student", back_populates="course")

    def __repr__(self) -> str:
        return f"<Course {self.code} - {self.name}>"


class ClassRoom(TimestampMixin, db.Model):
    __tablename__ = "classes"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    section = db.Column(db.String(20), default="A", nullable=False)
    course_id = db.Column(
        db.Integer, db.ForeignKey("courses.id", ondelete="CASCADE"), nullable=False
    )
    semester_id = db.Column(
        db.Integer, db.ForeignKey("semesters.id", ondelete="CASCADE"), nullable=False
    )
    academic_year_id = db.Column(
        db.Integer, db.ForeignKey("academic_years.id", ondelete="CASCADE"), nullable=False
    )

    __table_args__ = (
        db.UniqueConstraint(
            "name", "section", "course_id", "semester_id", "academic_year_id",
            name="uq_class_identity"
        ),
    )

    course = db.relationship("Course", back_populates="classes")
    semester = db.relationship("Semester", back_populates="classes")
    academic_year = db.relationship("AcademicYear", back_populates="classes")
    students = db.relationship("Student", back_populates="classroom")
    teacher_assignments = db.relationship(
        "TeacherAssignment", back_populates="classroom", cascade="all, delete-orphan"
    )
    attendance_sessions = db.relationship(
        "AttendanceSession", back_populates="classroom", cascade="all, delete-orphan"
    )

    def __repr__(self) -> str:
        return f"<ClassRoom {self.name} ({self.section})>"


class Subject(TimestampMixin, db.Model):
    __tablename__ = "subjects"

    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(20), unique=True, nullable=False, index=True)
    name = db.Column(db.String(120), nullable=False)
    course_id = db.Column(
        db.Integer, db.ForeignKey("courses.id", ondelete="CASCADE"), nullable=False
    )
    semester_id = db.Column(
        db.Integer, db.ForeignKey("semesters.id", ondelete="CASCADE"), nullable=False
    )
    credits = db.Column(db.Integer, default=4, nullable=False)

    course = db.relationship("Course", back_populates="subjects")
    semester = db.relationship("Semester", back_populates="subjects")
    teacher_assignments = db.relationship(
        "TeacherAssignment", back_populates="subject", cascade="all, delete-orphan"
    )
    attendance_sessions = db.relationship(
        "AttendanceSession", back_populates="subject", cascade="all, delete-orphan"
    )

    def __repr__(self) -> str:
        return f"<Subject {self.code} - {self.name}>"


class Teacher(TimestampMixin, db.Model):
    __tablename__ = "teachers"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    employee_id = db.Column(db.String(30), unique=True, nullable=False, index=True)
    full_name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    phone = db.Column(db.String(20), nullable=True)
    department_id = db.Column(
        db.Integer, db.ForeignKey("departments.id", ondelete="SET NULL"), nullable=True
    )
    designation = db.Column(db.String(80), default="Assistant Professor", nullable=False)
    qualification = db.Column(db.String(120), nullable=True)
    joining_date = db.Column(db.Date, default=date.today, nullable=False)
    is_active = db.Column(db.Boolean, default=True, nullable=False)

    user = db.relationship("User", back_populates="teacher_profile")
    department = db.relationship("Department", back_populates="teachers")
    assignments = db.relationship(
        "TeacherAssignment", back_populates="teacher", cascade="all, delete-orphan"
    )
    attendance_sessions = db.relationship("AttendanceSession", back_populates="teacher")

    def __repr__(self) -> str:
        return f"<Teacher {self.employee_id} - {self.full_name}>"


class TeacherAssignment(TimestampMixin, db.Model):
    __tablename__ = "teacher_assignments"

    id = db.Column(db.Integer, primary_key=True)
    teacher_id = db.Column(
        db.Integer, db.ForeignKey("teachers.id", ondelete="CASCADE"), nullable=False
    )
    class_id = db.Column(
        db.Integer, db.ForeignKey("classes.id", ondelete="CASCADE"), nullable=False
    )
    subject_id = db.Column(
        db.Integer, db.ForeignKey("subjects.id", ondelete="CASCADE"), nullable=False
    )
    academic_year_id = db.Column(
        db.Integer, db.ForeignKey("academic_years.id", ondelete="CASCADE"), nullable=False
    )
    semester_id = db.Column(
        db.Integer, db.ForeignKey("semesters.id", ondelete="CASCADE"), nullable=False
    )
    can_edit_attendance = db.Column(db.Boolean, default=True, nullable=False)

    __table_args__ = (
        db.UniqueConstraint(
            "teacher_id", "class_id", "subject_id", "academic_year_id", "semester_id",
            name="uq_teacher_assignment"
        ),
    )

    teacher = db.relationship("Teacher", back_populates="assignments")
    classroom = db.relationship("ClassRoom", back_populates="teacher_assignments")
    subject = db.relationship("Subject", back_populates="teacher_assignments")
    academic_year = db.relationship("AcademicYear")
    semester = db.relationship("Semester")


class Student(TimestampMixin, db.Model):
    __tablename__ = "students"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"), unique=True, nullable=True
    )
    student_id = db.Column(db.String(30), unique=True, nullable=False, index=True)
    roll_number = db.Column(db.String(30), nullable=False, index=True)
    full_name = db.Column(db.String(120), nullable=False, index=True)
    gender = db.Column(db.String(20), nullable=False)
    date_of_birth = db.Column(db.Date, nullable=True)
    email = db.Column(db.String(120), nullable=True)
    mobile_number = db.Column(db.String(20), nullable=True)
    department_id = db.Column(
        db.Integer, db.ForeignKey("departments.id", ondelete="SET NULL"), nullable=True
    )
    course_id = db.Column(
        db.Integer, db.ForeignKey("courses.id", ondelete="SET NULL"), nullable=True
    )
    class_id = db.Column(
        db.Integer, db.ForeignKey("classes.id", ondelete="SET NULL"), nullable=True
    )
    semester_id = db.Column(
        db.Integer, db.ForeignKey("semesters.id", ondelete="SET NULL"), nullable=True
    )
    academic_year_id = db.Column(
        db.Integer, db.ForeignKey("academic_years.id", ondelete="SET NULL"), nullable=True
    )
    admission_date = db.Column(db.Date, default=date.today, nullable=False)
    photo_filename = db.Column(db.String(255), nullable=True)
    is_active = db.Column(db.Boolean, default=True, nullable=False)

    __table_args__ = (
        db.UniqueConstraint("roll_number", "class_id", name="uq_roll_number_class"),
    )

    department = db.relationship("Department", back_populates="students")
    course = db.relationship("Course", back_populates="students")
    classroom = db.relationship("ClassRoom", back_populates="students")
    semester = db.relationship("Semester", back_populates="students")
    academic_year = db.relationship("AcademicYear", back_populates="students")
    user = db.relationship("User", back_populates="student_profile")
    attendance_records = db.relationship(
        "AttendanceRecord", back_populates="student", cascade="all, delete-orphan"
    )

    def __repr__(self) -> str:
        return f"<Student {self.student_id} - {self.full_name}>"


class AttendanceSession(TimestampMixin, db.Model):
    __tablename__ = "attendance_sessions"

    id = db.Column(db.Integer, primary_key=True)
    academic_year_id = db.Column(
        db.Integer, db.ForeignKey("academic_years.id", ondelete="CASCADE"), nullable=False
    )
    course_id = db.Column(
        db.Integer, db.ForeignKey("courses.id", ondelete="CASCADE"), nullable=False
    )
    class_id = db.Column(
        db.Integer, db.ForeignKey("classes.id", ondelete="CASCADE"), nullable=False
    )
    semester_id = db.Column(
        db.Integer, db.ForeignKey("semesters.id", ondelete="CASCADE"), nullable=False
    )
    subject_id = db.Column(
        db.Integer, db.ForeignKey("subjects.id", ondelete="CASCADE"), nullable=False
    )
    teacher_id = db.Column(
        db.Integer, db.ForeignKey("teachers.id", ondelete="SET NULL"), nullable=True
    )
    session_date = db.Column(db.Date, nullable=False, index=True)
    topic = db.Column(db.String(200), nullable=True)
    is_finalized = db.Column(db.Boolean, default=True, nullable=False)
    is_holiday = db.Column(db.Boolean, default=False, nullable=False)
    created_by = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"), nullable=True)

    __table_args__ = (
        db.UniqueConstraint("class_id", "subject_id", "session_date", name="uq_session_class_subject_date"),
    )

    academic_year = db.relationship("AcademicYear")
    course = db.relationship("Course")
    classroom = db.relationship("ClassRoom", back_populates="attendance_sessions")
    semester = db.relationship("Semester")
    subject = db.relationship("Subject", back_populates="attendance_sessions")
    teacher = db.relationship("Teacher", back_populates="attendance_sessions")
    records = db.relationship(
        "AttendanceRecord", back_populates="session", cascade="all, delete-orphan"
    )


class AttendanceRecord(TimestampMixin, db.Model):
    __tablename__ = "attendance_records"

    id = db.Column(db.Integer, primary_key=True)
    session_id = db.Column(
        db.Integer, db.ForeignKey("attendance_sessions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    student_id = db.Column(
        db.Integer, db.ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True
    )
    status = db.Column(db.String(20), nullable=False, default="Present")  # Present, Absent, Leave
    remarks = db.Column(db.String(255), nullable=True)
    marked_by = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"), nullable=True)

    __table_args__ = (
        db.UniqueConstraint("session_id", "student_id", name="uq_record_session_student"),
    )

    session = db.relationship("AttendanceSession", back_populates="records")
    student = db.relationship("Student", back_populates="attendance_records")


class SystemSetting(TimestampMixin, db.Model):
    __tablename__ = "system_settings"

    id = db.Column(db.Integer, primary_key=True)
    key = db.Column(db.String(80), unique=True, nullable=False)
    value = db.Column(db.String(255), nullable=False)
    description = db.Column(db.String(255), nullable=True)
