from datetime import date, datetime, timedelta
from typing import Dict, List, Optional, Tuple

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
    Teacher,
    TeacherAssignment,
    User,
)
from services.percentage_service import get_attendance_thresholds, get_bulk_students_attendance


def get_teacher_assignments_for_user(user: User) -> Optional[List[TeacherAssignment]]:
    """Return TeacherAssignment list for a teacher user, or None for admin."""
    if user.is_admin:
        return None
    if user.teacher_profile:
        return TeacherAssignment.query.filter_by(teacher_id=user.teacher_profile.id).all()
    return []


def get_allowed_class_ids(user: User) -> Optional[List[int]]:
    assignments = get_teacher_assignments_for_user(user)
    if assignments is None:
        return None
    return list({a.class_id for a in assignments})


def user_can_access_class_subject(user: User, class_id: int, subject_id: int) -> Tuple[bool, bool]:
    """Return (can_view, can_edit) for a given class and subject."""
    if user.is_admin:
        return True, True
    if not user.teacher_profile:
        return False, False
    assignment = TeacherAssignment.query.filter_by(
        teacher_id=user.teacher_profile.id,
        class_id=class_id,
        subject_id=subject_id,
    ).first()
    if not assignment:
        return False, False
    return True, bool(assignment.can_edit_attendance)


def save_attendance_session(
    *,
    academic_year_id: int,
    course_id: int,
    class_id: int,
    semester_id: int,
    subject_id: int,
    session_date: date,
    topic: str,
    is_finalized: bool,
    is_holiday: bool,
    student_statuses: Dict[int, str],
    student_remarks: Dict[int, str],
    user: User,
    session_id: Optional[int] = None,
) -> Tuple[Optional[AttendanceSession], Optional[str]]:
    """Create or update an AttendanceSession and its AttendanceRecords."""
    teacher_id = user.teacher_profile.id if user.teacher_profile else None

    if session_id:
        session_obj = db.session.get(AttendanceSession, session_id)
        if not session_obj:
            return None, "Attendance session not found."
        can_view, can_edit = user_can_access_class_subject(user, session_obj.class_id, session_obj.subject_id)
        if not can_edit:
            return None, "You do not have permission to edit this attendance session."
        session_obj.topic = topic.strip() if topic else None
        session_obj.is_finalized = is_finalized
        session_obj.is_holiday = is_holiday
    else:
        existing = AttendanceSession.query.filter_by(
            class_id=class_id,
            subject_id=subject_id,
            session_date=session_date,
        ).first()
        if existing:
            return None, (
                f"Attendance for this class and subject on {session_date.strftime('%Y-%m-%d')} "
                "already exists. Use Edit Attendance to modify it."
            )

        can_view, _ = user_can_access_class_subject(user, class_id, subject_id)
        if not can_view:
            return None, "You are not assigned to this class and subject."

        session_obj = AttendanceSession(
            academic_year_id=academic_year_id,
            course_id=course_id,
            class_id=class_id,
            semester_id=semester_id,
            subject_id=subject_id,
            teacher_id=teacher_id,
            session_date=session_date,
            topic=topic.strip() if topic else None,
            is_finalized=is_finalized,
            is_holiday=is_holiday,
            created_by=user.id,
        )
        db.session.add(session_obj)
        db.session.flush()

    existing_records = {r.student_id: r for r in session_obj.records}
    valid_statuses = {"Present", "Absent", "Leave"}

    for stu_id, status in student_statuses.items():
        clean_status = status if status in valid_statuses else "Absent"
        remark = (student_remarks.get(stu_id) or "").strip() or None
        if stu_id in existing_records:
            rec = existing_records[stu_id]
            rec.status = clean_status
            rec.remarks = remark
            rec.marked_by = user.id
        else:
            db.session.add(
                AttendanceRecord(
                    session_id=session_obj.id,
                    student_id=stu_id,
                    status=clean_status,
                    remarks=remark,
                    marked_by=user.id,
                )
            )

    db.session.commit()
    return session_obj, None


def get_dashboard_data(user: User) -> Dict:
    """Compute real-time dashboard metrics, chart datasets, and activity lists from SQLite."""
    allowed_class_ids = get_allowed_class_ids(user)
    thresholds = get_attendance_thresholds()
    min_pct = thresholds["min_eligibility_percent"]

    # Base counts
    student_q = Student.query.filter(Student.is_active.is_(True))
    class_q = ClassRoom.query
    subject_q = Subject.query

    if allowed_class_ids is not None:
        if allowed_class_ids:
            student_q = student_q.filter(Student.class_id.in_(allowed_class_ids))
            class_q = class_q.filter(ClassRoom.id.in_(allowed_class_ids))
            assignments = get_teacher_assignments_for_user(user) or []
            subj_ids = list({a.subject_id for a in assignments})
            subject_q = subject_q.filter(Subject.id.in_(subj_ids)) if subj_ids else subject_q.filter(False)
        else:
            student_q = student_q.filter(False)
            class_q = class_q.filter(False)
            subject_q = subject_q.filter(False)

    total_students = student_q.count()
    total_teachers = Teacher.query.filter(Teacher.is_active.is_(True)).count()
    total_classes = class_q.count()
    total_subjects = subject_q.count()

    # Today's Present & Absent
    today = date.today()
    today_q = (
        db.session.query(AttendanceRecord.status, func.count(func.distinct(AttendanceRecord.student_id)))
        .join(AttendanceSession, AttendanceRecord.session_id == AttendanceSession.id)
        .filter(
            AttendanceSession.session_date == today,
            AttendanceSession.is_finalized.is_(True),
            AttendanceSession.is_holiday.is_(False),
        )
    )
    if allowed_class_ids is not None:
        today_q = today_q.filter(AttendanceSession.class_id.in_(allowed_class_ids)) if allowed_class_ids else today_q.filter(False)

    today_counts = {"Present": 0, "Absent": 0, "Leave": 0}
    for st, cnt in today_q.group_by(AttendanceRecord.status).all():
        today_counts[st] = cnt

    # Bulk student attendance for below 75% and distribution chart
    bulk_attendance = get_bulk_students_attendance(allowed_class_ids=allowed_class_ids)
    below_75_list = [r for r in bulk_attendance if r["total_classes"] > 0 and r["percentage"] < min_pct]
    below_75_list.sort(key=lambda x: x["percentage"])

    # Distribution buckets
    dist_buckets = {"Critical (<60%)": 0, "Low (60-74%)": 0, "Good (75-89%)": 0, "Excellent (90-100%)": 0}
    for row in bulk_attendance:
        if row["total_classes"] == 0:
            continue
        pct = row["percentage"]
        if pct < 60:
            dist_buckets["Critical (<60%)"] += 1
        elif pct < 75:
            dist_buckets["Low (60-74%)"] += 1
        elif pct < 90:
            dist_buckets["Good (75-89%)"] += 1
        else:
            dist_buckets["Excellent (90-100%)"] += 1

    # Overall Present vs Absent vs Leave
    overall_q = (
        db.session.query(AttendanceRecord.status, func.count(AttendanceRecord.id))
        .join(AttendanceSession, AttendanceRecord.session_id == AttendanceSession.id)
        .filter(AttendanceSession.is_finalized.is_(True), AttendanceSession.is_holiday.is_(False))
    )
    if allowed_class_ids is not None:
        overall_q = overall_q.filter(AttendanceSession.class_id.in_(allowed_class_ids)) if allowed_class_ids else overall_q.filter(False)

    overall_counts = {"Present": 0, "Absent": 0, "Leave": 0}
    for st, cnt in overall_q.group_by(AttendanceRecord.status).all():
        overall_counts[st] = cnt

    # Monthly / Daily trend (last 14 days with sessions, or last 6 months grouped by month/date)
    # Using last 10 session dates for clear daily/monthly overview
    trend_q = (
        db.session.query(
            AttendanceSession.session_date,
            AttendanceRecord.status,
            func.count(AttendanceRecord.id),
        )
        .join(AttendanceRecord, AttendanceRecord.session_id == AttendanceSession.id)
        .filter(AttendanceSession.is_finalized.is_(True), AttendanceSession.is_holiday.is_(False))
    )
    if allowed_class_ids is not None:
        trend_q = trend_q.filter(AttendanceSession.class_id.in_(allowed_class_ids)) if allowed_class_ids else trend_q.filter(False)

    trend_rows = (
        trend_q.group_by(AttendanceSession.session_date, AttendanceRecord.status)
        .order_by(AttendanceSession.session_date.asc())
        .all()
    )
    date_map: Dict[str, Dict[str, int]] = {}
    for sdate, status, cnt in trend_rows:
        key = sdate.strftime("%b %d")
        if key not in date_map:
            date_map[key] = {"Present": 0, "Absent": 0}
        if status in ("Present", "Absent"):
            date_map[key][status] += cnt

    recent_dates = list(date_map.keys())[-12:]
    trend_labels = recent_dates
    trend_present = [date_map[d]["Present"] for d in recent_dates]
    trend_absent = [date_map[d]["Absent"] for d in recent_dates]

    # Class-wise attendance comparison
    classes = class_q.order_by(ClassRoom.name).all()
    class_labels = []
    class_percentages = []
    for cls in classes:
        cls_rows = [r for r in bulk_attendance if r["student"].class_id == cls.id and r["total_classes"] > 0]
        avg_pct = round(sum(r["percentage"] for r in cls_rows) / len(cls_rows), 1) if cls_rows else 0.0
        class_labels.append(f"{cls.name} ({cls.section})")
        class_percentages.append(avg_pct)

    # Recent Attendance Activity
    recent_sessions_q = AttendanceSession.query.order_by(
        AttendanceSession.session_date.desc(), AttendanceSession.created_at.desc()
    )
    if allowed_class_ids is not None:
        recent_sessions_q = (
            recent_sessions_q.filter(AttendanceSession.class_id.in_(allowed_class_ids))
            if allowed_class_ids
            else recent_sessions_q.filter(False)
        )
    recent_sessions = []
    for sess in recent_sessions_q.limit(6).all():
        p_cnt = sum(1 for r in sess.records if r.status == "Present")
        a_cnt = sum(1 for r in sess.records if r.status == "Absent")
        l_cnt = sum(1 for r in sess.records if r.status == "Leave")
        recent_sessions.append(
            {
                "session": sess,
                "present": p_cnt,
                "absent": a_cnt,
                "leave": l_cnt,
                "total": len(sess.records),
            }
        )

    # Recently Added Students
    recent_students = student_q.order_by(Student.created_at.desc()).limit(5).all()

    return {
        "cards": {
            "total_students": total_students,
            "total_teachers": total_teachers,
            "total_classes": total_classes,
            "total_subjects": total_subjects,
            "today_present": today_counts["Present"],
            "today_absent": today_counts["Absent"],
            "below_75_count": len(below_75_list),
        },
        "charts": {
            "trend_labels": trend_labels,
            "trend_present": trend_present,
            "trend_absent": trend_absent,
            "overall_present": overall_counts["Present"],
            "overall_absent": overall_counts["Absent"],
            "overall_leave": overall_counts["Leave"],
            "class_labels": class_labels,
            "class_percentages": class_percentages,
            "dist_labels": list(dist_buckets.keys()),
            "dist_values": list(dist_buckets.values()),
        },
        "recent_sessions": recent_sessions,
        "low_attendance_alerts": below_75_list[:8],
        "recent_students": recent_students,
        "min_eligibility_percent": min_pct,
    }
