from datetime import date, datetime, timedelta
from flask import Blueprint, abort, render_template, request, send_file
from flask_login import current_user, login_required
from sqlalchemy import func

from extensions import db
from models import (
    AcademicYear,
    AttendanceRecord,
    AttendanceSession,
    ClassRoom,
    Course,
    Semester,
    Student,
    Subject,
)
from services.attendance_service import get_allowed_class_ids
from services.percentage_service import (
    get_bulk_students_attendance,
    get_student_attendance_summary,
)
from services.report_service import (
    export_rows_to_csv,
    export_rows_to_excel,
    export_rows_to_pdf,
)

reports_bp = Blueprint("reports", __name__, url_prefix="/reports")


@reports_bp.before_request
@login_required
def _restrict_students_role():
    if current_user.is_student:
        abort(403)


def _build_report_data(report_type, args, user):
    allowed_class_ids = get_allowed_class_ids(user)
    course_id = args.get("course_id", type=int)
    class_id = args.get("class_id", type=int)
    semester_id = args.get("semester_id", type=int)
    academic_year_id = args.get("academic_year_id", type=int)
    subject_id = args.get("subject_id", type=int)
    student_id = args.get("student_id", type=int)
    date_from_s = args.get("date_from") or ""
    date_to_s = args.get("date_to") or ""

    date_from = datetime.strptime(date_from_s, "%Y-%m-%d").date() if date_from_s else None
    date_to = datetime.strptime(date_to_s, "%Y-%m-%d").date() if date_to_s else None

    # Adjust default date range for daily / weekly / monthly if not explicitly provided
    today = date.today()
    if report_type == "daily" and not date_from and not date_to:
        date_from = today
        date_to = today
    elif report_type == "weekly" and not date_from and not date_to:
        date_from = today - timedelta(days=7)
        date_to = today
    elif report_type == "monthly" and not date_from and not date_to:
        date_from = today - timedelta(days=30)
        date_to = today

    if report_type in ("daily", "weekly", "monthly"):
        title_map = {
            "daily": "Daily Attendance Report",
            "weekly": "Weekly Attendance Report",
            "monthly": "Monthly Attendance Report",
        }
        q = AttendanceSession.query.filter(
            AttendanceSession.is_finalized.is_(True),
            AttendanceSession.is_holiday.is_(False),
        )
        if allowed_class_ids is not None:
            q = q.filter(AttendanceSession.class_id.in_(allowed_class_ids)) if allowed_class_ids else q.filter(False)
        if academic_year_id:
            q = q.filter(AttendanceSession.academic_year_id == academic_year_id)
        if course_id:
            q = q.filter(AttendanceSession.course_id == course_id)
        if class_id:
            q = q.filter(AttendanceSession.class_id == class_id)
        if semester_id:
            q = q.filter(AttendanceSession.semester_id == semester_id)
        if subject_id:
            q = q.filter(AttendanceSession.subject_id == subject_id)
        if date_from:
            q = q.filter(AttendanceSession.session_date >= date_from)
        if date_to:
            q = q.filter(AttendanceSession.session_date <= date_to)

        sessions = q.order_by(AttendanceSession.session_date.desc()).all()
        headers = ["Date", "Class", "Subject", "Topic", "Present", "Absent", "Leave", "Total", "Attendance %"]
        rows = []
        for s in sessions:
            p = sum(1 for r in s.records if r.status == "Present")
            a = sum(1 for r in s.records if r.status == "Absent")
            l = sum(1 for r in s.records if r.status == "Leave")
            tot = len(s.records)
            pct = f"{round((p / tot) * 100, 1)}%" if tot > 0 else "0.0%"
            rows.append([
                s.session_date.strftime("%Y-%m-%d"),
                f"{s.classroom.name} ({s.classroom.section})",
                f"{s.subject.code} - {s.subject.name}",
                s.topic or "-",
                p,
                a,
                l,
                tot,
                pct,
            ])
        return title_map[report_type], headers, rows

    elif report_type == "class_wise":
        cls_q = ClassRoom.query.order_by(ClassRoom.name)
        if allowed_class_ids is not None:
            cls_q = cls_q.filter(ClassRoom.id.in_(allowed_class_ids)) if allowed_class_ids else cls_q.filter(False)
        if course_id:
            cls_q = cls_q.filter(ClassRoom.course_id == course_id)
        if class_id:
            cls_q = cls_q.filter(ClassRoom.id == class_id)
        classes = cls_q.all()

        headers = ["Class", "Course", "Semester", "Total Students", "Avg Attendance %", "Below 75% Count"]
        rows = []
        for c in classes:
            bulk = get_bulk_students_attendance(class_id=c.id, subject_id=subject_id, allowed_class_ids=allowed_class_ids)
            active = [r for r in bulk if r["total_classes"] > 0]
            avg_pct = round(sum(r["percentage"] for r in active) / len(active), 2) if active else 0.0
            below = sum(1 for r in active if r["percentage"] < 75.0)
            rows.append([
                f"{c.name} ({c.section})",
                c.course.name if c.course else "-",
                c.semester.name if c.semester else "-",
                len(bulk),
                f"{avg_pct}%",
                below,
            ])
        return "Class-wise Attendance Report", headers, rows

    elif report_type == "subject_wise":
        subj_q = Subject.query.order_by(Subject.code)
        if course_id:
            subj_q = subj_q.filter(Subject.course_id == course_id)
        if semester_id:
            subj_q = subj_q.filter(Subject.semester_id == semester_id)
        if subject_id:
            subj_q = subj_q.filter(Subject.id == subject_id)
        subjects = subj_q.all()

        headers = ["Subject Code", "Subject Name", "Course", "Sessions Held", "Total Present", "Total Absent", "Avg Attendance %"]
        rows = []
        for subj in subjects:
            sess_q = AttendanceSession.query.filter(
                AttendanceSession.subject_id == subj.id,
                AttendanceSession.is_finalized.is_(True),
                AttendanceSession.is_holiday.is_(False),
            )
            if allowed_class_ids is not None:
                sess_q = sess_q.filter(AttendanceSession.class_id.in_(allowed_class_ids)) if allowed_class_ids else sess_q.filter(False)
            if class_id:
                sess_q = sess_q.filter(AttendanceSession.class_id == class_id)
            if date_from:
                sess_q = sess_q.filter(AttendanceSession.session_date >= date_from)
            if date_to:
                sess_q = sess_q.filter(AttendanceSession.session_date <= date_to)

            sessions = sess_q.all()
            p_tot = sum(1 for s in sessions for r in s.records if r.status == "Present")
            a_tot = sum(1 for s in sessions for r in s.records if r.status == "Absent")
            tot_rec = sum(len(s.records) for s in sessions)
            avg_pct = round((p_tot / tot_rec) * 100, 2) if tot_rec > 0 else 0.0
            rows.append([
                subj.code,
                subj.name,
                subj.course.name if subj.course else "-",
                len(sessions),
                p_tot,
                a_tot,
                f"{avg_pct}%",
            ])
        return "Subject-wise Attendance Report", headers, rows

    else:
        # student_wise, low_attendance, overall
        only_below = report_type == "low_attendance"
        records = get_bulk_students_attendance(
            course_id=course_id,
            class_id=class_id,
            semester_id=semester_id,
            academic_year_id=academic_year_id,
            subject_id=subject_id,
            only_below_threshold=only_below,
            allowed_class_ids=allowed_class_ids,
        )
        if student_id:
            records = [r for r in records if r["student"].id == student_id]

        title = {
            "student_wise": "Student-wise Attendance Report",
            "low_attendance": "Low Attendance Report (Below 75%)",
            "overall": "Overall Attendance Report",
        }.get(report_type, "Overall Attendance Report")

        headers = [
            "Student ID",
            "Roll No",
            "Full Name",
            "Class",
            "Total Classes",
            "Present",
            "Absent",
            "Percentage",
            "Status",
            "Classes Needed (75%)",
        ]
        rows = [
            [
                r["student"].student_id,
                r["student"].roll_number,
                r["student"].full_name,
                f"{r['student'].classroom.name} ({r['student'].classroom.section})" if r["student"].classroom else "-",
                r["total_classes"],
                r["present_classes"],
                r["absent_classes"],
                f"{r['percentage']}%",
                r["status"],
                r["classes_needed"],
            ]
            for r in records
        ]
        return title, headers, rows


@reports_bp.route("/")
@login_required
def index():
    report_type = request.args.get("report_type", "overall")
    title, headers, rows = _build_report_data(report_type, request.args, current_user)

    allowed_class_ids = get_allowed_class_ids(current_user)
    classes_q = ClassRoom.query.order_by(ClassRoom.name)
    students_q = Student.query.filter_by(is_active=True).order_by(Student.roll_number)
    if allowed_class_ids is not None:
        classes_q = classes_q.filter(ClassRoom.id.in_(allowed_class_ids)) if allowed_class_ids else classes_q.filter(False)
        students_q = students_q.filter(Student.class_id.in_(allowed_class_ids)) if allowed_class_ids else students_q.filter(False)

    return render_template(
        "reports/index.html",
        report_type=report_type,
        title=title,
        headers=headers,
        rows=rows,
        academic_years=AcademicYear.query.order_by(AcademicYear.name.desc()).all(),
        courses=Course.query.order_by(Course.name).all(),
        classes=classes_q.all(),
        semesters=Semester.query.order_by(Semester.number).all(),
        subjects=Subject.query.order_by(Subject.code).all(),
        students=students_q.all(),
        filters=request.args,
    )


@reports_bp.route("/export")
@login_required
def export():
    report_type = request.args.get("report_type", "overall")
    fmt = request.args.get("format", "pdf").lower()
    title, headers, rows = _build_report_data(report_type, request.args, current_user)
    filename_base = f"{report_type}_report_{date.today().strftime('%Y%m%d')}"

    if fmt == "csv":
        stream = export_rows_to_csv(headers, rows)
        return send_file(
            stream,
            as_attachment=True,
            download_name=f"{filename_base}.csv",
            mimetype="text/csv",
        )
    elif fmt == "excel":
        stream = export_rows_to_excel(title, headers, rows)
        return send_file(
            stream,
            as_attachment=True,
            download_name=f"{filename_base}.xlsx",
            mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
    else:
        stream = export_rows_to_pdf(title, "Smart Attendance & Percentage Checker", headers, rows)
        return send_file(
            stream,
            as_attachment=True,
            download_name=f"{filename_base}.pdf",
            mimetype="application/pdf",
        )
