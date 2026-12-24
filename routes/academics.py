from datetime import datetime
from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from extensions import db
from models import (
    AcademicYear,
    ClassRoom,
    Course,
    Department,
    Semester,
    Subject,
    Teacher,
    TeacherAssignment,
)
from routes import admin_required

academics_bp = Blueprint("academics", __name__, url_prefix="/academics")


@academics_bp.before_request
@login_required
def _restrict_students_role():
    if current_user.is_student:
        abort(403)


# -------------------- DEPARTMENTS --------------------
@academics_bp.route("/departments", methods=["GET", "POST"])
@login_required
def departments():
    if request.method == "POST":
        if not current_user.is_admin:
            flash("Only administrators can manage departments.", "danger")
            return redirect(url_for("academics.departments"))

        dept_id = request.form.get("dept_id")
        code = (request.form.get("code") or "").strip().upper()
        name = (request.form.get("name") or "").strip()
        description = (request.form.get("description") or "").strip() or None

        if not code or not name:
            flash("Department code and name are required.", "danger")
            return redirect(url_for("academics.departments"))

        if dept_id:
            dept = db.session.get(Department, int(dept_id))
            if not dept:
                flash("Department not found.", "danger")
                return redirect(url_for("academics.departments"))
            dup = Department.query.filter(
                db.or_(Department.code == code, Department.name == name),
                Department.id != dept.id,
            ).first()
            if dup:
                flash("Another department with this code or name already exists.", "danger")
                return redirect(url_for("academics.departments"))
            dept.code = code
            dept.name = name
            dept.description = description
            db.session.commit()
            flash("Department updated successfully.", "success")
        else:
            dup = Department.query.filter(
                db.or_(Department.code == code, Department.name == name)
            ).first()
            if dup:
                flash("Department with this code or name already exists.", "danger")
                return redirect(url_for("academics.departments"))
            db.session.add(Department(code=code, name=name, description=description))
            db.session.commit()
            flash("Department created successfully.", "success")

        return redirect(url_for("academics.departments"))

    items = Department.query.order_by(Department.code).all()
    return render_template("academics/departments.html", departments=items)


@academics_bp.route("/departments/delete/<int:dept_id>", methods=["POST"])
@login_required
@admin_required
def delete_department(dept_id):
    dept = db.session.get(Department, dept_id)
    if not dept:
        flash("Department not found.", "danger")
    else:
        db.session.delete(dept)
        db.session.commit()
        flash("Department deleted successfully.", "success")
    return redirect(url_for("academics.departments"))


# -------------------- COURSES, CLASSES, ACADEMIC YEARS, SEMESTERS --------------------
@academics_bp.route("/courses-classes", methods=["GET", "POST"])
@login_required
def courses_classes():
    if request.method == "POST":
        if not current_user.is_admin:
            flash("Only administrators can modify academic structures.", "danger")
            return redirect(url_for("academics.courses_classes"))

        entity = request.form.get("entity")

        if entity == "academic_year":
            name = (request.form.get("name") or "").strip()
            start_s = request.form.get("start_date")
            end_s = request.form.get("end_date")
            is_current = bool(request.form.get("is_current"))
            if not name or not start_s or not end_s:
                flash("All academic year fields are required.", "danger")
                return redirect(url_for("academics.courses_classes"))
            if AcademicYear.query.filter_by(name=name).first():
                flash("Academic year already exists.", "danger")
                return redirect(url_for("academics.courses_classes"))
            if is_current:
                AcademicYear.query.update({AcademicYear.is_current: False})
            ay = AcademicYear(
                name=name,
                start_date=datetime.strptime(start_s, "%Y-%m-%d").date(),
                end_date=datetime.strptime(end_s, "%Y-%m-%d").date(),
                is_current=is_current,
            )
            db.session.add(ay)
            db.session.commit()
            flash("Academic year added successfully.", "success")

        elif entity == "semester":
            name = (request.form.get("name") or "").strip()
            number = request.form.get("number")
            ay_id = request.form.get("academic_year_id")
            if not name or not number or not ay_id:
                flash("All semester fields are required.", "danger")
                return redirect(url_for("academics.courses_classes"))
            if Semester.query.filter_by(number=int(number), academic_year_id=int(ay_id)).first():
                flash("Semester number already exists for this academic year.", "danger")
                return redirect(url_for("academics.courses_classes"))
            db.session.add(Semester(name=name, number=int(number), academic_year_id=int(ay_id)))
            db.session.commit()
            flash("Semester added successfully.", "success")

        elif entity == "course":
            code = (request.form.get("code") or "").strip().upper()
            name = (request.form.get("name") or "").strip()
            dept_id = request.form.get("department_id")
            duration = request.form.get("duration_years", 3)
            if not code or not name or not dept_id:
                flash("Course code, name, and department are required.", "danger")
                return redirect(url_for("academics.courses_classes"))
            if Course.query.filter_by(code=code).first():
                flash("Course code already exists.", "danger")
                return redirect(url_for("academics.courses_classes"))
            db.session.add(
                Course(
                    code=code,
                    name=name,
                    department_id=int(dept_id),
                    duration_years=int(duration),
                )
            )
            db.session.commit()
            flash("Course created successfully.", "success")

        elif entity == "classroom":
            name = (request.form.get("name") or "").strip()
            section = (request.form.get("section") or "A").strip().upper()
            course_id = request.form.get("course_id")
            sem_id = request.form.get("semester_id")
            ay_id = request.form.get("academic_year_id")
            if not name or not course_id or not sem_id or not ay_id:
                flash("All class fields are required.", "danger")
                return redirect(url_for("academics.courses_classes"))
            dup = ClassRoom.query.filter_by(
                name=name,
                section=section,
                course_id=int(course_id),
                semester_id=int(sem_id),
                academic_year_id=int(ay_id),
            ).first()
            if dup:
                flash("This class already exists.", "danger")
                return redirect(url_for("academics.courses_classes"))
            db.session.add(
                ClassRoom(
                    name=name,
                    section=section,
                    course_id=int(course_id),
                    semester_id=int(sem_id),
                    academic_year_id=int(ay_id),
                )
            )
            db.session.commit()
            flash("Class created successfully.", "success")

        return redirect(url_for("academics.courses_classes"))

    return render_template(
        "academics/courses_classes.html",
        departments=Department.query.order_by(Department.name).all(),
        academic_years=AcademicYear.query.order_by(AcademicYear.name.desc()).all(),
        semesters=Semester.query.order_by(Semester.number).all(),
        courses=Course.query.order_by(Course.code).all(),
        classes=ClassRoom.query.order_by(ClassRoom.name).all(),
    )


@academics_bp.route("/courses/delete/<int:course_id>", methods=["POST"])
@login_required
@admin_required
def delete_course(course_id):
    course = db.session.get(Course, course_id)
    if course:
        db.session.delete(course)
        db.session.commit()
        flash("Course deleted.", "success")
    return redirect(url_for("academics.courses_classes"))


@academics_bp.route("/classes/delete/<int:class_id>", methods=["POST"])
@login_required
@admin_required
def delete_class(class_id):
    cls = db.session.get(ClassRoom, class_id)
    if cls:
        db.session.delete(cls)
        db.session.commit()
        flash("Class deleted.", "success")
    return redirect(url_for("academics.courses_classes"))


# -------------------- SUBJECTS & TEACHER ASSIGNMENTS --------------------
@academics_bp.route("/subjects", methods=["GET", "POST"])
@login_required
def subjects():
    if request.method == "POST":
        if not current_user.is_admin:
            flash("Only administrators can manage subjects and assignments.", "danger")
            return redirect(url_for("academics.subjects"))

        entity = request.form.get("entity", "subject")
        if entity == "subject":
            code = (request.form.get("code") or "").strip().upper()
            name = (request.form.get("name") or "").strip()
            course_id = request.form.get("course_id")
            sem_id = request.form.get("semester_id")
            credits = request.form.get("credits", 4)
            if not code or not name or not course_id or not sem_id:
                flash("All subject fields are required.", "danger")
                return redirect(url_for("academics.subjects"))
            if Subject.query.filter_by(code=code).first():
                flash("Subject code already exists.", "danger")
                return redirect(url_for("academics.subjects"))
            db.session.add(
                Subject(
                    code=code,
                    name=name,
                    course_id=int(course_id),
                    semester_id=int(sem_id),
                    credits=int(credits),
                )
            )
            db.session.commit()
            flash("Subject added successfully.", "success")

        elif entity == "assignment":
            teacher_id = request.form.get("teacher_id")
            class_id = request.form.get("class_id")
            subject_id = request.form.get("subject_id")
            ay_id = request.form.get("academic_year_id")
            sem_id = request.form.get("semester_id")
            can_edit = bool(request.form.get("can_edit_attendance"))

            if not all([teacher_id, class_id, subject_id, ay_id, sem_id]):
                flash("All assignment fields are required.", "danger")
                return redirect(url_for("academics.subjects"))

            dup = TeacherAssignment.query.filter_by(
                teacher_id=int(teacher_id),
                class_id=int(class_id),
                subject_id=int(subject_id),
                academic_year_id=int(ay_id),
                semester_id=int(sem_id),
            ).first()
            if dup:
                flash("This teacher assignment already exists.", "warning")
                return redirect(url_for("academics.subjects"))

            db.session.add(
                TeacherAssignment(
                    teacher_id=int(teacher_id),
                    class_id=int(class_id),
                    subject_id=int(subject_id),
                    academic_year_id=int(ay_id),
                    semester_id=int(sem_id),
                    can_edit_attendance=can_edit,
                )
            )
            db.session.commit()
            flash("Teacher assigned to class and subject successfully.", "success")

        return redirect(url_for("academics.subjects"))

    if current_user.is_admin:
        subjects_list = Subject.query.order_by(Subject.code).all()
        assignments_list = TeacherAssignment.query.all()
    else:
        t = current_user.teacher_profile
        assignments_list = TeacherAssignment.query.filter_by(teacher_id=t.id).all() if t else []
        subj_ids = list({a.subject_id for a in assignments_list})
        subjects_list = Subject.query.filter(Subject.id.in_(subj_ids)).all() if subj_ids else []

    return render_template(
        "academics/subjects.html",
        subjects=subjects_list,
        assignments=assignments_list,
        courses=Course.query.order_by(Course.name).all(),
        semesters=Semester.query.order_by(Semester.number).all(),
        classes=ClassRoom.query.order_by(ClassRoom.name).all(),
        academic_years=AcademicYear.query.order_by(AcademicYear.name.desc()).all(),
        teachers=Teacher.query.filter_by(is_active=True).order_by(Teacher.full_name).all(),
    )


@academics_bp.route("/subjects/delete/<int:subject_id>", methods=["POST"])
@login_required
@admin_required
def delete_subject(subject_id):
    subj = db.session.get(Subject, subject_id)
    if subj:
        db.session.delete(subj)
        db.session.commit()
        flash("Subject deleted.", "success")
    return redirect(url_for("academics.subjects"))


@academics_bp.route("/assignments/delete/<int:assignment_id>", methods=["POST"])
@login_required
@admin_required
def delete_assignment(assignment_id):
    asgn = db.session.get(TeacherAssignment, assignment_id)
    if asgn:
        db.session.delete(asgn)
        db.session.commit()
        flash("Teacher assignment removed.", "success")
    return redirect(url_for("academics.subjects"))
