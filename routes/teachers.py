from datetime import date, datetime
from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from extensions import db
from models import Department, Teacher, User
from routes import admin_required

teachers_bp = Blueprint("teachers", __name__, url_prefix="/teachers")


@teachers_bp.before_request
@login_required
def _restrict_students_role():
    if current_user.is_student:
        abort(403)


@teachers_bp.route("/")
@login_required
def list_teachers():
    search = (request.args.get("search") or "").strip()
    query = Teacher.query
    if search:
        like_term = f"%{search}%"
        query = query.filter(
            db.or_(
                Teacher.full_name.ilike(like_term),
                Teacher.employee_id.ilike(like_term),
                Teacher.email.ilike(like_term),
            )
        )
    teachers = query.order_by(Teacher.full_name.asc()).all()
    return render_template("teachers/list.html", teachers=teachers, search=search)


@teachers_bp.route("/add", methods=["GET", "POST"])
@login_required
@admin_required
def add_teacher():
    if request.method == "POST":
        employee_id = (request.form.get("employee_id") or "").strip().upper()
        full_name = (request.form.get("full_name") or "").strip()
        username = (request.form.get("username") or "").strip().lower()
        email = (request.form.get("email") or "").strip().lower()
        password = request.form.get("password") or ""
        phone = (request.form.get("phone") or "").strip() or None
        dept_id = request.form.get("department_id", type=int)
        designation = (request.form.get("designation") or "Assistant Professor").strip()
        qualification = (request.form.get("qualification") or "").strip() or None
        joining_s = request.form.get("joining_date")

        if not all([employee_id, full_name, username, email, password]):
            flash("Employee ID, Full Name, Username, Email, and Password are required.", "danger")
            return redirect(url_for("teachers.add_teacher"))

        if Teacher.query.filter_by(employee_id=employee_id).first():
            flash(f"Employee ID '{employee_id}' already exists.", "danger")
            return redirect(url_for("teachers.add_teacher"))

        if User.query.filter(db.or_(User.username == username, User.email == email)).first():
            flash("Username or Email already exists.", "danger")
            return redirect(url_for("teachers.add_teacher"))

        user = User(
            username=username,
            email=email,
            full_name=full_name,
            role="teacher",
            is_active=True,
        )
        user.set_password(password)
        db.session.add(user)
        db.session.flush()

        teacher = Teacher(
            user_id=user.id,
            employee_id=employee_id,
            full_name=full_name,
            email=email,
            phone=phone,
            department_id=dept_id,
            designation=designation,
            qualification=qualification,
            joining_date=datetime.strptime(joining_s, "%Y-%m-%d").date() if joining_s else date.today(),
        )
        db.session.add(teacher)
        db.session.commit()
        flash(f"Teacher {full_name} created with login '{username}'.", "success")
        return redirect(url_for("teachers.list_teachers"))

    return render_template(
        "teachers/form.html",
        teacher=None,
        departments=Department.query.order_by(Department.name).all(),
    )


@teachers_bp.route("/edit/<int:id>", methods=["GET", "POST"])
@login_required
@admin_required
def edit_teacher(id):
    teacher = db.session.get(Teacher, id)
    if not teacher:
        flash("Teacher not found.", "danger")
        return redirect(url_for("teachers.list_teachers"))

    if request.method == "POST":
        employee_id = (request.form.get("employee_id") or "").strip().upper()
        full_name = (request.form.get("full_name") or "").strip()
        email = (request.form.get("email") or "").strip().lower()
        new_password = request.form.get("password") or ""

        if not all([employee_id, full_name, email]):
            flash("Employee ID, Full Name, and Email are required.", "danger")
            return redirect(url_for("teachers.edit_teacher", id=id))

        if Teacher.query.filter(Teacher.employee_id == employee_id, Teacher.id != teacher.id).first():
            flash("Employee ID already belongs to another teacher.", "danger")
            return redirect(url_for("teachers.edit_teacher", id=id))

        if User.query.filter(User.email == email, User.id != teacher.user_id).first():
            flash("Email already belongs to another user.", "danger")
            return redirect(url_for("teachers.edit_teacher", id=id))

        teacher.employee_id = employee_id
        teacher.full_name = full_name
        teacher.email = email
        teacher.phone = (request.form.get("phone") or "").strip() or None
        teacher.department_id = request.form.get("department_id", type=int)
        teacher.designation = (request.form.get("designation") or "Assistant Professor").strip()
        teacher.qualification = (request.form.get("qualification") or "").strip() or None
        joining_s = request.form.get("joining_date")
        if joining_s:
            teacher.joining_date = datetime.strptime(joining_s, "%Y-%m-%d").date()

        teacher.user.full_name = full_name
        teacher.user.email = email
        if new_password:
            teacher.user.set_password(new_password)

        db.session.commit()
        flash("Teacher updated successfully.", "success")
        return redirect(url_for("teachers.list_teachers"))

    return render_template(
        "teachers/form.html",
        teacher=teacher,
        departments=Department.query.order_by(Department.name).all(),
    )


@teachers_bp.route("/delete/<int:id>", methods=["POST"])
@login_required
@admin_required
def delete_teacher(id):
    teacher = db.session.get(Teacher, id)
    if not teacher:
        flash("Teacher not found.", "danger")
    else:
        user = teacher.user
        db.session.delete(teacher)
        if user:
            db.session.delete(user)
        db.session.commit()
        flash("Teacher account removed.", "success")
    return redirect(url_for("teachers.list_teachers"))
