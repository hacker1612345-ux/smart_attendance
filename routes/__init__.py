from functools import wraps
from flask import abort, flash, redirect, url_for
from flask_login import current_user


def admin_required(fn):
    """Restrict route access to administrator users only."""
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not current_user.is_authenticated:
            return redirect(url_for("auth.login"))
        if not current_user.is_admin:
            flash("Administrator access is required for this action.", "danger")
            abort(403)
        return fn(*args, **kwargs)
    return wrapper


def staff_required(fn):
    """Restrict route access to administrators and teachers (blocks students)."""
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not current_user.is_authenticated:
            return redirect(url_for("auth.login"))
        if current_user.is_student:
            flash("This section is restricted to faculty and administrators.", "danger")
            abort(403)
        return fn(*args, **kwargs)
    return wrapper
