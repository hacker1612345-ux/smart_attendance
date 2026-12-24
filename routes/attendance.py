from datetime import date, datetime
from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from extensions import db
from models import (
    AcademicYear,
    AttendanceSession,
    ClassRoom,
    Course,
    Semester,
    Student,
    Subject,
    TeacherAssignment,
)
from services.attendance_service import (
    get_allowed_class_ids,
    get_teacher_assignments_for_user,
    save_attendance_session,
    user_can_access_class_subject,
)
from services.percentage_service import (
    get_attendance_thresholds,
    get_bulk_students_attendance,
)

attendance_bp = Blueprint("attendance", __name__, url_prefix="/attendance")


@attendance_bp.before_request
@login_required
def _restrict_students_role():
    if current_user.is_student:
        abort(403)


def _get_filter_options(user):
    academic_years = AcademicYear.query.order_by(AcademicYear.name.desc()).all()
    semesters = Semester.query.order_by(Semester.number).all()

    if user.is_admin:
        courses = Course.query.order_by(Course.name).all()
        classes = ClassRoom.query.order_by(ClassRoom.name).all()
        subjects = Subject.query.order_by(Subject.code).all()
    else:
        assignments = get_teacher_assignments_for_user(user) or []
        class_ids = list({a.class_id for a in assignments})
        subj_ids = list({a.subject_id for a in assignments})
        classes = ClassRoom.query.filter(ClassRoom.id.in_(class_ids)).order_by(ClassRoom.name).all() if class_ids else []
        course_ids = list({c.course_id for c in classes})
        courses = Course.query.filter(Course.id.in_(course_ids)).order_by(Course.name).all() if course_ids else []
        subjects = Subject.query.filter(Subject.id.in_(subj_ids)).order_by(Subject.code).all() if subj_ids else []

    return academic_years, courses, classes, semesters, subjects


@attendance_bp.route("/mark", methods=["GET", "POST"])
@login_required
def mark_attendance():
    academic_years, courses, classes, semesters, subjects = _get_filter_options(current_user)
    thresholds = get_attendance_thresholds()

    if request.method == "POST":
        ay_id = request.form.get("academic_year_id", type=int)
        course_id = request.form.get("course_id", type=int)
        class_id = request.form.get("class_id", type=int)
        sem_id = request.form.get("semester_id", type=int)
        subject_id = request.form.get("subject_id", type=int)
        date_str = request.form.get("session_date")
        topic = request.form.get("topic") or ""
        is_finalized = bool(request.form.get("is_finalized"))
        is_holiday = bool(request.form.get("is_holiday"))

        if not all([ay_id, course_id, class_id, sem_id, subject_id, date_str]):
            flash("All selection fields and attendance date are required.", "danger")
            return redirect(url_for("attendance.mark_attendance"))

        session_date = datetime.strptime(date_str, "%Y-%m-%d").date()
        students = Student.query.filter_by(class_id=class_id, is_active=True).order_by(Student.roll_number).all()
        if not students:
            flash("No active students found in the selected class.", "warning")
            return redirect(url_for("attendance.mark_attendance"))

        statuses = {}
        remarks = {}
        for stu in students:
            statuses[stu.id] = request.form.get(f"status_{stu.id}", "Present")
            remarks[stu.id] = request.form.get(f"remarks_{stu.id}", "")

        session_obj, error = save_attendance_session(
            academic_year_id=ay_id,
            course_id=course_id,
            class_id=class_id,
            semester_id=sem_id,
            subject_id=subject_id,
            session_date=session_date,
            topic=topic,
            is_finalized=is_finalized,
            is_holiday=is_holiday,
            student_statuses=statuses,
            student_remarks=remarks,
            user=current_user,
        )

        if error:
            flash(error, "danger")
            return redirect(
                url_for(
                    "attendance.mark_attendance",
                    academic_year_id=ay_id,
                    course_id=course_id,
                    class_id=class_id,
                    semester_id=sem_id,
                    subject_id=subject_id,
                    session_date=date_str,
                )
            )

        flash(
            f"Attendance saved successfully for {session_obj.classroom.name} - {session_obj.subject.name} ({session_date}).",
            "success",
        )
        return redirect(url_for("attendance.history"))

    # GET request: load students if class & subject & date are selected
    ay_id = request.args.get("academic_year_id", type=int) or (academic_years[0].id if academic_years else None)
    course_id = request.args.get("course_id", type=int) or (courses[0].id if courses else None)
    class_id = request.args.get("class_id", type=int) or (classes[0].id if classes else None)
    sem_id = request.args.get("semester_id", type=int) or (semesters[0].id if semesters else None)
    subject_id = request.args.get("subject_id", type=int) or (subjects[0].id if subjects else None)
    date_str = request.args.get("session_date") or date.today().strftime("%Y-%m-%d")
    session_date = datetime.strptime(date_str, "%Y-%m-%d").date()

    students = []
    existing_session = None
    can_mark = False

    if class_id and subject_id:
        can_view, _ = user_can_access_class_subject(current_user, class_id, subject_id)
        can_mark = can_view
        if can_view:
            existing_session = AttendanceSession.query.filter_by(
                class_id=class_id, subject_id=subject_id, session_date=session_date
            ).first()
            students = (
                Student.query.filter_by(class_id=class_id, is_active=True)
                .order_by(Student.roll_number.asc())
                .all()
            )

    return render_template(
        "attendance/mark.html",
        academic_years=academic_years,
        courses=courses,
        classes=classes,
        semesters=semesters,
        subjects=subjects,
        selected={
            "academic_year_id": ay_id,
            "course_id": course_id,
            "class_id": class_id,
            "semester_id": sem_id,
            "subject_id": subject_id,
            "session_date": date_str,
        },
        students=students,
        existing_session=existing_session,
        can_mark=can_mark,
        allow_leave=thresholds["allow_leave_option"],
    )


@attendance_bp.route("/edit/<int:session_id>", methods=["GET", "POST"])
@login_required
def edit_attendance(session_id):
    session_obj = db.session.get(AttendanceSession, session_id)
    if not session_obj:
        flash("Attendance session not found.", "danger")
        return redirect(url_for("attendance.history"))

    can_view, can_edit = user_can_access_class_subject(
        current_user, session_obj.class_id, session_obj.subject_id
    )
    if not can_edit:
        flash("You do not have permission to edit this attendance session.", "danger")
        return redirect(url_for("attendance.history"))

    thresholds = get_attendance_thresholds()
    students = (
        Student.query.filter_by(class_id=session_obj.class_id, is_active=True)
        .order_by(Student.roll_number.asc())
        .all()
    )

    if request.method == "POST":
        topic = request.form.get("topic") or ""
        is_finalized = bool(request.form.get("is_finalized"))
        is_holiday = bool(request.form.get("is_holiday"))

        statuses = {}
        remarks = {}
        for stu in students:
            statuses[stu.id] = request.form.get(f"status_{stu.id}", "Present")
            remarks[stu.id] = request.form.get(f"remarks_{stu.id}", "")

        _, error = save_attendance_session(
            academic_year_id=session_obj.academic_year_id,
            course_id=session_obj.course_id,
            class_id=session_obj.class_id,
            semester_id=session_obj.semester_id,
            subject_id=session_obj.subject_id,
            session_date=session_obj.session_date,
            topic=topic,
            is_finalized=is_finalized,
            is_holiday=is_holiday,
            student_statuses=statuses,
            student_remarks=remarks,
            user=current_user,
            session_id=session_obj.id,
        )
        if error:
            flash(error, "danger")
        else:
            flash("Attendance session updated successfully.", "success")
            return redirect(url_for("attendance.history"))

    record_map = {r.student_id: r for r in session_obj.records}
    return render_template(
        "attendance/edit.html",
        session_obj=session_obj,
        students=students,
        record_map=record_map,
        allow_leave=thresholds["allow_leave_option"],
    )


@attendance_bp.route("/history")
@login_required
def history():
    class_id = request.args.get("class_id", type=int)
    subject_id = request.args.get("subject_id", type=int)
    date_from = request.args.get("date_from")
    date_to = request.args.get("date_to")

    allowed_class_ids = get_allowed_class_ids(current_user)
    query = AttendanceSession.query
    if allowed_class_ids is not None:
        query = query.filter(AttendanceSession.class_id.in_(allowed_class_ids)) if allowed_class_ids else query.filter(False)

    if class_id:
        query = query.filter(AttendanceSession.class_id == class_id)
    if subject_id:
        query = query.filter(AttendanceSession.subject_id == subject_id)
    if date_from:
        query = query.filter(AttendanceSession.session_date >= datetime.strptime(date_from, "%Y-%m-%d").date())
    if date_to:
        query = query.filter(AttendanceSession.session_date <= datetime.strptime(date_to, "%Y-%m-%d").date())

    sessions = query.order_by(AttendanceSession.session_date.desc(), AttendanceSession.created_at.desc()).limit(100).all()

    session_rows = []
    for s in sessions:
        _, can_edit = user_can_access_class_subject(current_user, s.class_id, s.subject_id)
        p_cnt = sum(1 for r in s.records if r.status == "Present")
        a_cnt = sum(1 for r in s.records if r.status == "Absent")
        l_cnt = sum(1 for r in s.records if r.status == "Leave")
        session_rows.append(
            {
                "session": s,
                "present": p_cnt,
                "absent": a_cnt,
                "leave": l_cnt,
                "total": len(s.records),
                "can_edit": can_edit,
            }
        )

    _, courses, classes, _, subjects = _get_filter_options(current_user)
    return render_template(
        "attendance/history.html",
        session_rows=session_rows,
        classes=classes,
        subjects=subjects,
        selected_class=class_id,
        selected_subject=subject_id,
        date_from=date_from or "",
        date_to=date_to or "",
    )


@attendance_bp.route("/percentage-checker")
@login_required
def percentage_checker():
    course_id = request.args.get("course_id", type=int)
    class_id = request.args.get("class_id", type=int)
    semester_id = request.args.get("semester_id", type=int)
    subject_id = request.args.get("subject_id", type=int)
    search = (request.args.get("search") or "").strip()

    allowed_class_ids = get_allowed_class_ids(current_user)
    records = get_bulk_students_attendance(
        course_id=course_id,
        class_id=class_id,
        semester_id=semester_id,
        subject_id=subject_id,
        search=search,
        allowed_class_ids=allowed_class_ids,
    )
    thresholds = get_attendance_thresholds()
    _, courses, classes, semesters, subjects = _get_filter_options(current_user)

    return render_template(
        "attendance/percentage_checker.html",
        records=records,
        courses=courses,
        classes=classes,
        semesters=semesters,
        subjects=subjects,
        thresholds=thresholds,
        filters={
            "course_id": course_id,
            "class_id": class_id,
            "semester_id": semester_id,
            "subject_id": subject_id,
            "search": search,
        },
    )


@attendance_bp.route("/low-attendance")
@login_required
def low_attendance():
    class_id = request.args.get("class_id", type=int)
    subject_id = request.args.get("subject_id", type=int)
    level = request.args.get("level", "all")  # 'all' (<75%) or 'critical' (<60%)
    search = (request.args.get("search") or "").strip()

    allowed_class_ids = get_allowed_class_ids(current_user)
    records = get_bulk_students_attendance(
        class_id=class_id,
        subject_id=subject_id,
        search=search,
        only_below_threshold=(level != "critical"),
        only_critical=(level == "critical"),
        allowed_class_ids=allowed_class_ids,
    )
    records.sort(key=lambda r: r["percentage"])

    thresholds = get_attendance_thresholds()
    _, _, classes, _, subjects = _get_filter_options(current_user)

    critical_count = sum(1 for r in records if r["level"] == "critical")
    low_count = sum(1 for r in records if r["level"] == "low")

    return render_template(
        "attendance/low_attendance.html",
        records=records,
        classes=classes,
        subjects=subjects,
        thresholds=thresholds,
        critical_count=critical_count,
        low_count=low_count,
        filters={
            "class_id": class_id,
            "subject_id": subject_id,
            "level": level,
            "search": search,
        },
    )
