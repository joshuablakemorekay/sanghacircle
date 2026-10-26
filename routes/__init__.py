"""Each file in this folder is a Flask blueprint: one area of the site."""
from functools import wraps

from flask import abort
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from flask_login import current_user

# Counts attempts per visitor address. Memory storage is enough for one server;
# with several servers this would need a shared store such as Redis.
limiter = Limiter(get_remote_address, storage_uri="memory://")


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
