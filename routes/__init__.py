"""Each file in this folder is a Flask blueprint: one area of the site."""
from functools import wraps

from flask import abort
from flask_login import current_user


def admin_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not current_user.is_authenticated or not current_user.is_admin:
            abort(403)
        return view(*args, **kwargs)
    return wrapped


def clean(text, limit):
    """Trim whitespace and cap the length of something a member typed."""
    return (text or "").strip()[:limit]
