import os
from flask import Flask, render_template
from flask_login import current_user

from config import Config
from extensions import csrf, db, login_manager
from models import Student, SystemSetting, User
from sqlalchemy import inspect, text
from routes.academics import academics_bp
from routes.attendance import attendance_bp
from routes.auth import auth_bp
from routes.chatbot import chatbot_bp
from routes.dashboard import dashboard_bp
from routes.reports import reports_bp
from routes.students import students_bp
from routes.teachers import teachers_bp
from seed import seed_database
from services.attendance_service import get_allowed_class_ids
from services.percentage_service import get_bulk_students_attendance


def create_app(config_class=Config):
    app = Flask(__name__)
    app.config.from_object(config_class)

    os.makedirs(os.path.join(app.root_path, "instance"), exist_ok=True)
    os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)
    os.makedirs(app.config["EXPORT_FOLDER"], exist_ok=True)

    db.init_app(app)
    login_manager.init_app(app)
    csrf.init_app(app)

    app.register_blueprint(auth_bp)
    app.register_blueprint(dashboard_bp)
    app.register_blueprint(academics_bp)
    app.register_blueprint(students_bp)
    app.register_blueprint(teachers_bp)
    app.register_blueprint(attendance_bp)
    app.register_blueprint(reports_bp)
    app.register_blueprint(chatbot_bp)

    @app.context_processor
    def inject_globals():
        inst = SystemSetting.query.filter_by(key="institution_name").first()
        inst_name = inst.value if inst else "Smart Attendance"
        low_count = 0
        if current_user.is_authenticated and not current_user.is_student:
            allowed = get_allowed_class_ids(current_user)
            low_rows = get_bulk_students_attendance(
                only_below_threshold=True, allowed_class_ids=allowed
            )
            low_count = len(low_rows)
        return {
            "institution_name": inst_name,
            "nav_low_attendance_count": low_count,
        }

    @app.errorhandler(403)
    def forbidden(e):
        return render_template("error.html", code=403, message="Access Denied: You do not have permission to view this page."), 403

    @app.errorhandler(404)
    def not_found(e):
        return render_template("error.html", code=404, message="Page Not Found: The requested resource does not exist."), 404

    with app.app_context():
        db.create_all()
        # Ensure existing SQLite DBs gain students.user_id without losing data
        insp = inspect(db.engine)
        stu_cols = [c["name"] for c in insp.get_columns("students")]
        if "user_id" not in stu_cols:
            db.session.execute(text("ALTER TABLE students ADD COLUMN user_id INTEGER"))
            db.session.commit()
        seed_database()

    return app


app = create_app()

if __name__ == "__main__":
    app.run(debug=True, host="127.0.0.1", port=5000)
