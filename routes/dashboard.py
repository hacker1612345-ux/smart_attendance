from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from extensions import db
from models import AttendanceRecord, AttendanceSession, SystemSetting
from routes import staff_required
from services.attendance_service import get_dashboard_data
from services.percentage_service import (
    get_student_attendance_summary,
    get_student_subject_breakdown,
)

dashboard_bp = Blueprint("dashboard", __name__)


@dashboard_bp.route("/")
@login_required
def index():
    if current_user.is_student:
        stu = current_user.student_profile
        if not stu:
            flash("No student profile is linked to your account. Contact an administrator.", "warning")
            return render_template("student_portal.html", student=None, overall=None, subject_breakdown=[], history=[])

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
            .limit(30)
            .all()
        )
        return render_template(
            "student_portal.html",
            student=stu,
            overall=overall,
            subject_breakdown=subject_breakdown,
            history=history,
        )

    data = get_dashboard_data(current_user)
    return render_template("dashboard.html", data=data)


@dashboard_bp.route("/settings", methods=["GET", "POST"])
@login_required
@staff_required
def settings():
    if request.method == "POST":
        if not current_user.is_admin:
            flash("Only administrators can update system settings.", "danger")
            return redirect(url_for("dashboard.settings"))

        institution_name = (request.form.get("institution_name") or "").strip() or "Smart Attendance Institute"
        min_pct = request.form.get("min_eligibility_percent", "75").strip()
        crit_pct = request.form.get("critical_attendance_percent", "60").strip()
        allow_leave = "true" if request.form.get("allow_leave_option") else "false"
        count_leave = "true" if request.form.get("count_leave_as_present") else "false"

        try:
            min_val = float(min_pct)
            crit_val = float(crit_pct)
            if not (0 < crit_val < min_val <= 100):
                raise ValueError("Invalid threshold range")
        except ValueError:
            flash("Thresholds must be valid numbers (0 < Critical < Eligibility <= 100).", "danger")
            return redirect(url_for("dashboard.settings"))

        updates = {
            "institution_name": institution_name,
            "min_eligibility_percent": str(min_val),
            "critical_attendance_percent": str(crit_val),
            "allow_leave_option": allow_leave,
            "count_leave_as_present": count_leave,
        }
        for key, val in updates.items():
            setting = SystemSetting.query.filter_by(key=key).first()
            if setting:
                setting.value = val
            else:
                db.session.add(SystemSetting(key=key, value=val))
        db.session.commit()
        flash("System settings saved successfully.", "success")
        return redirect(url_for("dashboard.settings"))

    settings_map = {s.key: s.value for s in SystemSetting.query.all()}
    return render_template("settings.html", settings=settings_map)
