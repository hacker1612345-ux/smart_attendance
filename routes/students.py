import os
from datetime import date, datetime
import pandas as pd
from flask import (
    Blueprint,
    abort,
    current_app,
    flash,
    redirect,
    render_template,
    request,
    send_file,
    url_for,
)
from flask_login import current_user, login_required
from werkzeug.utils import secure_filename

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
)
from routes import admin_required
from services.attendance_service import get_allowed_class_ids
from services.percentage_service import (
    get_student_attendance_summary,
    get_student_subject_breakdown,
)
from services.report_service import export_rows_to_csv, export_rows_to_excel

students_bp = Blueprint("students", __name__, url_prefix="/students")


@students_bp.before_request
@login_required
def _restrict_students_role():
    if current_user.is_student:
        abort(403)

ALLOWED_PHOTO_EXT = {"png", "jpg", "jpeg", "webp"}


def _save_student_photo(file_storage):
    if not file_storage or not file_storage.filename:
        return None
    ext = file_storage.filename.rsplit(".", 1)[-1].lower() if "." in file_storage.filename else ""
    if ext not in ALLOWED_PHOTO_EXT:
        return None
    os.makedirs(current_app.config["UPLOAD_FOLDER"], exist_ok=True)
    filename = secure_filename(f"{datetime.utcnow().strftime('%Y%m%d%H%M%S')}_{file_storage.filename}")
    file_storage.save(os.path.join(current_app.config["UPLOAD_FOLDER"], filename))
    return filename


@students_bp.route("/")
@login_required
def list_students():
    search = (request.args.get("search") or "").strip()
    course_id = request.args.get("course_id", type=int)
    class_id = request.args.get("class_id", type=int)

    allowed_class_ids = get_allowed_class_ids(current_user)
    query = Student.query.filter(Student.is_active.is_(True))
    if allowed_class_ids is not None:
        query = query.filter(Student.class_id.in_(allowed_class_ids)) if allowed_class_ids else query.filter(False)

    if course_id:
        query = query.filter(Student.course_id == course_id)
    if class_id:
        query = query.filter(Student.class_id == class_id)
    if search:
        like_term = f"%{search}%"
        query = query.filter(
            db.or_(
                Student.full_name.ilike(like_term),
                Student.student_id.ilike(like_term),
                Student.roll_number.ilike(like_term),
                Student.email.ilike(like_term),
            )
        )

    students = query.order_by(Student.roll_number.asc()).all()
    courses = Course.query.order_by(Course.name).all()
    classes_q = ClassRoom.query.order_by(ClassRoom.name)
    if allowed_class_ids is not None:
        classes_q = classes_q.filter(ClassRoom.id.in_(allowed_class_ids)) if allowed_class_ids else classes_q.filter(False)
    classes = classes_q.all()

    return render_template(
        "students/list.html",
        students=students,
        courses=courses,
        classes=classes,
        search=search,
        selected_course=course_id,
        selected_class=class_id,
    )


@students_bp.route("/add", methods=["GET", "POST"])
@login_required
@admin_required
def add_student():
    if request.method == "POST":
        student_id = (request.form.get("student_id") or "").strip().upper()
        roll_number = (request.form.get("roll_number") or "").strip().upper()
        full_name = (request.form.get("full_name") or "").strip()
        gender = request.form.get("gender") or "Male"
        dob_s = request.form.get("date_of_birth")
        email = (request.form.get("email") or "").strip() or None
        mobile = (request.form.get("mobile_number") or "").strip() or None
        dept_id = request.form.get("department_id", type=int)
        course_id = request.form.get("course_id", type=int)
        class_id = request.form.get("class_id", type=int)
        sem_id = request.form.get("semester_id", type=int)
        ay_id = request.form.get("academic_year_id", type=int)
        adm_s = request.form.get("admission_date")

        if not all([student_id, roll_number, full_name, course_id, class_id]):
            flash("Student ID, Roll Number, Full Name, Course, and Class are required.", "danger")
            return redirect(url_for("students.add_student"))

        if Student.query.filter_by(student_id=student_id).first():
            flash(f"Student ID '{student_id}' already exists.", "danger")
            return redirect(url_for("students.add_student"))

        if Student.query.filter_by(roll_number=roll_number, class_id=class_id).first():
            flash(f"Roll Number '{roll_number}' already exists in this class.", "danger")
            return redirect(url_for("students.add_student"))

        photo_filename = _save_student_photo(request.files.get("photo"))

        stu = Student(
            student_id=student_id,
            roll_number=roll_number,
            full_name=full_name,
            gender=gender,
            date_of_birth=datetime.strptime(dob_s, "%Y-%m-%d").date() if dob_s else None,
            email=email,
            mobile_number=mobile,
            department_id=dept_id,
            course_id=course_id,
            class_id=class_id,
            semester_id=sem_id,
            academic_year_id=ay_id,
            admission_date=datetime.strptime(adm_s, "%Y-%m-%d").date() if adm_s else date.today(),
            photo_filename=photo_filename,
        )
        db.session.add(stu)
        db.session.commit()
        flash(f"Student {full_name} added successfully.", "success")
        return redirect(url_for("students.list_students"))

    return render_template(
        "students/form.html",
        student=None,
        departments=Department.query.order_by(Department.name).all(),
        courses=Course.query.order_by(Course.name).all(),
        classes=ClassRoom.query.order_by(ClassRoom.name).all(),
        semesters=Semester.query.order_by(Semester.number).all(),
        academic_years=AcademicYear.query.order_by(AcademicYear.name.desc()).all(),
    )


@students_bp.route("/edit/<int:id>", methods=["GET", "POST"])
@login_required
@admin_required
def edit_student(id):
    stu = db.session.get(Student, id)
    if not stu:
        flash("Student not found.", "danger")
        return redirect(url_for("students.list_students"))

    if request.method == "POST":
        student_id = (request.form.get("student_id") or "").strip().upper()
        roll_number = (request.form.get("roll_number") or "").strip().upper()
        full_name = (request.form.get("full_name") or "").strip()
        class_id = request.form.get("class_id", type=int)

        if not all([student_id, roll_number, full_name, class_id]):
            flash("Student ID, Roll Number, Full Name, and Class are required.", "danger")
            return redirect(url_for("students.edit_student", id=id))

        dup_sid = Student.query.filter(Student.student_id == student_id, Student.id != stu.id).first()
        if dup_sid:
            flash(f"Student ID '{student_id}' belongs to another student.", "danger")
            return redirect(url_for("students.edit_student", id=id))

        dup_roll = Student.query.filter(
            Student.roll_number == roll_number,
            Student.class_id == class_id,
            Student.id != stu.id,
        ).first()
        if dup_roll:
            flash(f"Roll Number '{roll_number}' already exists in the selected class.", "danger")
            return redirect(url_for("students.edit_student", id=id))

        stu.student_id = student_id
        stu.roll_number = roll_number
        stu.full_name = full_name
        stu.gender = request.form.get("gender") or stu.gender
        dob_s = request.form.get("date_of_birth")
        stu.date_of_birth = datetime.strptime(dob_s, "%Y-%m-%d").date() if dob_s else None
        stu.email = (request.form.get("email") or "").strip() or None
        stu.mobile_number = (request.form.get("mobile_number") or "").strip() or None
        stu.department_id = request.form.get("department_id", type=int)
        stu.course_id = request.form.get("course_id", type=int)
        stu.class_id = class_id
        stu.semester_id = request.form.get("semester_id", type=int)
        stu.academic_year_id = request.form.get("academic_year_id", type=int)
        adm_s = request.form.get("admission_date")
        if adm_s:
            stu.admission_date = datetime.strptime(adm_s, "%Y-%m-%d").date()

        new_photo = _save_student_photo(request.files.get("photo"))
        if new_photo:
            stu.photo_filename = new_photo

        db.session.commit()
        flash("Student updated successfully.", "success")
        return redirect(url_for("students.profile", id=stu.id))

    return render_template(
        "students/form.html",
        student=stu,
        departments=Department.query.order_by(Department.name).all(),
        courses=Course.query.order_by(Course.name).all(),
        classes=ClassRoom.query.order_by(ClassRoom.name).all(),
        semesters=Semester.query.order_by(Semester.number).all(),
        academic_years=AcademicYear.query.order_by(AcademicYear.name.desc()).all(),
    )


@students_bp.route("/delete/<int:id>", methods=["POST"])
@login_required
@admin_required
def delete_student(id):
    stu = db.session.get(Student, id)
    if not stu:
        flash("Student not found.", "danger")
    else:
        db.session.delete(stu)
        db.session.commit()
        flash(f"Student {stu.full_name} deleted.", "success")
    return redirect(url_for("students.list_students"))


@students_bp.route("/profile/<int:id>")
@login_required
def profile(id):
    stu = db.session.get(Student, id)
    if not stu:
        flash("Student not found.", "danger")
        return redirect(url_for("students.list_students"))

    allowed_class_ids = get_allowed_class_ids(current_user)
    if allowed_class_ids is not None and stu.class_id not in allowed_class_ids:
        flash("You do not have access to this student's profile.", "danger")
        return redirect(url_for("students.list_students"))

    overall = get_student_attendance_summary(stu.id)
    subject_breakdown = get_student_subject_breakdown(stu)
    history = (
        db.session.query(AttendanceRecord, AttendanceSession)
        .join(AttendanceSession, AttendanceRecord.session_id == AttendanceSession.id)
        .filter(
            AttendanceRecord.student_id == stu.id,
            AttendanceSession.is_finalized.is_(True),
            AttendanceSession.is_holiday.is_(False),
        )
        .order_by(AttendanceSession.session_date.desc())
        .limit(50)
        .all()
    )

    return render_template(
        "students/profile.html",
        student=stu,
        overall=overall,
        subject_breakdown=subject_breakdown,
        history=history,
    )


@students_bp.route("/import", methods=["POST"])
@login_required
@admin_required
def import_students():
    file = request.files.get("file")
    if not file or not file.filename:
        flash("Please select a CSV or Excel file to import.", "danger")
        return redirect(url_for("students.list_students"))

    ext = file.filename.rsplit(".", 1)[-1].lower() if "." in file.filename else ""
    try:
        if ext == "csv":
            df = pd.read_csv(file)
        elif ext in {"xlsx", "xls"}:
            df = pd.read_excel(file)
        else:
            flash("Unsupported file format. Upload .csv or .xlsx.", "danger")
            return redirect(url_for("students.list_students"))
    except Exception as exc:
        flash(f"Failed to read file: {exc}", "danger")
        return redirect(url_for("students.list_students"))

    df.columns = [str(c).strip().lower().replace(" ", "_") for c in df.columns]
    required_cols = {"student_id", "roll_number", "full_name"}
    if not required_cols.issubset(set(df.columns)):
        flash("File must contain columns: student_id, roll_number, full_name.", "danger")
        return redirect(url_for("students.list_students"))

    default_class_id = request.form.get("default_class_id", type=int)
    default_cls = db.session.get(ClassRoom, default_class_id) if default_class_id else ClassRoom.query.first()

    added, skipped = 0, 0
    for _, row in df.iterrows():
        sid = str(row.get("student_id", "")).strip().upper()
        roll = str(row.get("roll_number", "")).strip().upper()
        name = str(row.get("full_name", "")).strip()
        if not sid or not roll or not name or sid == "NAN":
            skipped += 1
            continue
        if Student.query.filter_by(student_id=sid).first():
            skipped += 1
            continue
        cls_id = default_cls.id if default_cls else None
        if cls_id and Student.query.filter_by(roll_number=roll, class_id=cls_id).first():
            skipped += 1
            continue

        stu = Student(
            student_id=sid,
            roll_number=roll,
            full_name=name,
            gender=str(row.get("gender", "Male")).strip() if pd.notna(row.get("gender")) else "Male",
            email=str(row.get("email", "")).strip() if pd.notna(row.get("email")) else None,
            mobile_number=str(row.get("mobile_number", "")).strip() if pd.notna(row.get("mobile_number")) else None,
            department_id=default_cls.course.department_id if default_cls and default_cls.course else None,
            course_id=default_cls.course_id if default_cls else None,
            class_id=cls_id,
            semester_id=default_cls.semester_id if default_cls else None,
            academic_year_id=default_cls.academic_year_id if default_cls else None,
            admission_date=date.today(),
        )
        db.session.add(stu)
        added += 1

    db.session.commit()
    flash(f"Import complete: {added} students added, {skipped} skipped (duplicates or invalid rows).", "success")
    return redirect(url_for("students.list_students"))


@students_bp.route("/export")
@login_required
def export_students():
    fmt = request.args.get("format", "csv").lower()
    allowed_class_ids = get_allowed_class_ids(current_user)
    query = Student.query.filter(Student.is_active.is_(True))
    if allowed_class_ids is not None:
        query = query.filter(Student.class_id.in_(allowed_class_ids)) if allowed_class_ids else query.filter(False)

    students = query.order_by(Student.roll_number.asc()).all()
    headers = [
        "Student ID",
        "Roll Number",
        "Full Name",
        "Gender",
        "Email",
        "Mobile",
        "Course",
        "Class",
        "Semester",
    ]
    rows = [
        [
            s.student_id,
            s.roll_number,
            s.full_name,
            s.gender,
            s.email or "",
            s.mobile_number or "",
            s.course.name if s.course else "",
            f"{s.classroom.name} ({s.classroom.section})" if s.classroom else "",
            s.semester.name if s.semester else "",
        ]
        for s in students
    ]

    if fmt == "excel":
        stream = export_rows_to_excel("Student Directory", headers, rows)
        return send_file(
            stream,
            as_attachment=True,
            download_name="students_list.xlsx",
            mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )

    stream = export_rows_to_csv(headers, rows)
    return send_file(
        stream,
        as_attachment=True,
        download_name="students_list.csv",
        mimetype="text/csv",
    )
