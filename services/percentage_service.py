import math
from typing import Dict, List, Optional

from flask import current_app
from sqlalchemy import func

from extensions import db
from models import (
    AttendanceRecord,
    AttendanceSession,
    ClassRoom,
    Course,
    Student,
    Subject,
    SystemSetting,
)


def get_attendance_thresholds() -> Dict[str, float | bool]:
    """Read attendance configuration from SystemSetting with Config fallbacks."""
    settings = {s.key: s.value for s in SystemSetting.query.all()}
    min_pct = float(settings.get("min_eligibility_percent", current_app.config.get("MIN_ELIGIBILITY_PERCENT", 75.0)))
    crit_pct = float(settings.get("critical_attendance_percent", current_app.config.get("CRITICAL_ATTENDANCE_PERCENT", 60.0)))
    count_leave = settings.get("count_leave_as_present", str(current_app.config.get("COUNT_LEAVE_AS_PRESENT", False))).lower() == "true"
    allow_leave = settings.get("allow_leave_option", "true").lower() == "true"
    return {
        "min_eligibility_percent": min_pct,
        "critical_attendance_percent": crit_pct,
        "count_leave_as_present": count_leave,
        "allow_leave_option": allow_leave,
    }


def calculate_required_consecutive_classes(
    present: int, total: int, target_percent: float = 75.0
) -> int:
    """Calculate how many additional consecutive classes a student must attend to reach target_percent."""
    if total <= 0:
        return 0
    current_pct = (present / total) * 100.0
    if current_pct >= target_percent:
        return 0
    target_ratio = target_percent / 100.0
    if target_ratio >= 1.0:
        return 0
    needed = math.ceil((target_ratio * total - present) / (1.0 - target_ratio))
    return max(0, needed)


def classify_eligibility(
    percentage: float,
    total_classes: int,
    min_pct: float = 75.0,
    crit_pct: float = 60.0,
) -> Dict[str, str]:
    """Return eligibility label and Bootstrap color token."""
    if total_classes == 0:
        return {"status": "No Classes", "badge": "secondary", "level": "none"}
    if percentage >= min_pct:
        return {"status": "Eligible", "badge": "success", "level": "eligible"}
    if percentage >= crit_pct:
        return {"status": "Low Attendance", "badge": "warning", "level": "low"}
    return {"status": "Critical Attendance", "badge": "danger", "level": "critical"}


def get_student_attendance_summary(
    student_id: int,
    subject_id: Optional[int] = None,
    academic_year_id: Optional[int] = None,
    semester_id: Optional[int] = None,
    start_date=None,
    end_date=None,
) -> Dict:
    """Compute overall or subject-wise attendance summary for a single student."""
    thresholds = get_attendance_thresholds()
    min_pct = thresholds["min_eligibility_percent"]
    crit_pct = thresholds["critical_attendance_percent"]
    count_leave = thresholds["count_leave_as_present"]

    query = (
        db.session.query(AttendanceRecord.status, func.count(AttendanceRecord.id))
        .join(AttendanceSession, AttendanceRecord.session_id == AttendanceSession.id)
        .filter(
            AttendanceRecord.student_id == student_id,
            AttendanceSession.is_finalized.is_(True),
            AttendanceSession.is_holiday.is_(False),
        )
    )

    if subject_id:
        query = query.filter(AttendanceSession.subject_id == subject_id)
    if academic_year_id:
        query = query.filter(AttendanceSession.academic_year_id == academic_year_id)
    if semester_id:
        query = query.filter(AttendanceSession.semester_id == semester_id)
    if start_date:
        query = query.filter(AttendanceSession.session_date >= start_date)
    if end_date:
        query = query.filter(AttendanceSession.session_date <= end_date)

    rows = query.group_by(AttendanceRecord.status).all()
    counts = {"Present": 0, "Absent": 0, "Leave": 0}
    for status, cnt in rows:
        counts[status] = cnt

    total_classes = counts["Present"] + counts["Absent"] + counts["Leave"]
    effective_present = counts["Present"] + (counts["Leave"] if count_leave else 0)
    percentage = round((effective_present / total_classes) * 100.0, 2) if total_classes > 0 else 0.0

    elig = classify_eligibility(percentage, total_classes, min_pct, crit_pct)
    classes_needed = calculate_required_consecutive_classes(effective_present, total_classes, min_pct)

    return {
        "total_classes": total_classes,
        "present_classes": counts["Present"],
        "absent_classes": counts["Absent"],
        "leave_classes": counts["Leave"],
        "effective_present": effective_present,
        "percentage": percentage,
        "status": elig["status"],
        "badge": elig["badge"],
        "level": elig["level"],
        "classes_needed": classes_needed,
    }


def get_student_subject_breakdown(student: Student) -> List[Dict]:
    """Return subject-wise attendance breakdown for a student."""
    subjects_q = Subject.query
    if student.course_id:
        subjects_q = subjects_q.filter_by(course_id=student.course_id)
    if student.semester_id:
        subjects_q = subjects_q.filter_by(semester_id=student.semester_id)
    subjects = subjects_q.order_by(Subject.code).all()

    breakdown = []
    for subj in subjects:
        summary = get_student_attendance_summary(student.id, subject_id=subj.id)
        breakdown.append(
            {
                "subject": subj,
                **summary,
            }
        )
    return breakdown


def get_bulk_students_attendance(
    course_id: Optional[int] = None,
    class_id: Optional[int] = None,
    semester_id: Optional[int] = None,
    academic_year_id: Optional[int] = None,
    subject_id: Optional[int] = None,
    search: Optional[str] = None,
    only_below_threshold: bool = False,
    only_critical: bool = False,
    allowed_class_ids: Optional[List[int]] = None,
) -> List[Dict]:
    """Fetch attendance metrics for all matching students in a single aggregated query."""
    thresholds = get_attendance_thresholds()
    min_pct = thresholds["min_eligibility_percent"]
    crit_pct = thresholds["critical_attendance_percent"]
    count_leave = thresholds["count_leave_as_present"]

    student_q = Student.query.filter(Student.is_active.is_(True))
    if allowed_class_ids is not None:
        if not allowed_class_ids:
            return []
        student_q = student_q.filter(Student.class_id.in_(allowed_class_ids))
    if course_id:
        student_q = student_q.filter(Student.course_id == course_id)
    if class_id:
        student_q = student_q.filter(Student.class_id == class_id)
    if semester_id:
        student_q = student_q.filter(Student.semester_id == semester_id)
    if academic_year_id:
        student_q = student_q.filter(Student.academic_year_id == academic_year_id)
    if search:
        like_term = f"%{search.strip()}%"
        student_q = student_q.filter(
            db.or_(
                Student.full_name.ilike(like_term),
                Student.student_id.ilike(like_term),
                Student.roll_number.ilike(like_term),
            )
        )

    students = student_q.order_by(Student.roll_number.asc()).all()
    if not students:
        return []

    student_ids = [s.id for s in students]

    rec_q = (
        db.session.query(
            AttendanceRecord.student_id,
            AttendanceRecord.status,
            func.count(AttendanceRecord.id),
        )
        .join(AttendanceSession, AttendanceRecord.session_id == AttendanceSession.id)
        .filter(
            AttendanceRecord.student_id.in_(student_ids),
            AttendanceSession.is_finalized.is_(True),
            AttendanceSession.is_holiday.is_(False),
        )
    )
    if subject_id:
        rec_q = rec_q.filter(AttendanceSession.subject_id == subject_id)
    if academic_year_id:
        rec_q = rec_q.filter(AttendanceSession.academic_year_id == academic_year_id)
    if semester_id:
        rec_q = rec_q.filter(AttendanceSession.semester_id == semester_id)

    agg_rows = rec_q.group_by(AttendanceRecord.student_id, AttendanceRecord.status).all()
    stats_map: Dict[int, Dict[str, int]] = {
        sid: {"Present": 0, "Absent": 0, "Leave": 0} for sid in student_ids
    }
    for sid, status, cnt in agg_rows:
        if sid in stats_map:
            stats_map[sid][status] = cnt

    results = []
    for stu in students:
        counts = stats_map[stu.id]
        total_classes = counts["Present"] + counts["Absent"] + counts["Leave"]
        effective_present = counts["Present"] + (counts["Leave"] if count_leave else 0)
        percentage = round((effective_present / total_classes) * 100.0, 2) if total_classes > 0 else 0.0
        elig = classify_eligibility(percentage, total_classes, min_pct, crit_pct)
        classes_needed = calculate_required_consecutive_classes(effective_present, total_classes, min_pct)

        if only_critical and not (total_classes > 0 and percentage < crit_pct):
            continue
        if only_below_threshold and not (total_classes > 0 and percentage < min_pct):
            continue

        results.append(
            {
                "student": stu,
                "total_classes": total_classes,
                "present_classes": counts["Present"],
                "absent_classes": counts["Absent"],
                "leave_classes": counts["Leave"],
                "effective_present": effective_present,
                "percentage": percentage,
                "status": elig["status"],
                "badge": elig["badge"],
                "level": elig["level"],
                "classes_needed": classes_needed,
            }
        )

    return results
