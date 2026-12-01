"""SanghaCircle: a social network for the Sangha and everyone who supports it.

Run locally with:  .\\.venv\\Scripts\\python.exe app.py
"""
import os
from datetime import datetime, timedelta

from flask import Flask, flash, redirect, render_template, request, session, url_for
from flask_login import LoginManager, current_user, logout_user
from flask_migrate import Migrate, stamp, upgrade
from flask_wtf.csrf import CSRFProtect
from sqlalchemy import inspect, text
from werkzeug.middleware.proxy_fix import ProxyFix

from models import REACTIONS, ROLES, TRADITIONS, Message, Notification, User, db, hidden_ids, now
from routes import limiter

csrf = CSRFProtect()
migrate = Migrate(render_as_batch=True)  # batch mode lets SQLite alter tables too
login_manager = LoginManager()
login_manager.login_view = "auth.login"
login_manager.login_message = "Please log in to continue."


@login_manager.user_loader
def load_user(user_id):
    """Find the member a login cookie belongs to.

    The cookie holds "<user id>:<session version>". If the version no longer
    matches, the password has changed since this device logged in, so it is
    signed out. A bare "<user id>" comes from before versions existed and counts
    as version 0, so shipping this signed nobody out.
    """
    uid, _, version = str(user_id).partition(":")
    try:
        user = db.session.get(User, int(uid))
        version = int(version or 0)
    except ValueError:
        return None
    if user is None or (user.session_version or 0) != version:
        # Sign this device out properly. Without this, Flask-Login keeps the old
        # id and the "remember me" cookie, and the dead login comes back on
        # every page. "clear" tells it to delete that cookie.
        session.pop("_user_id", None)
        session.pop("_fresh", None)
        session["_remember"] = "clear"
        return None
    return user


def database_url():
    url = os.environ.get("DATABASE_URL", "")
    # Render hands out "postgres://...". Tell SQLAlchemy to use the psycopg (v3) driver.
    for prefix in ("postgres://", "postgresql://"):
        if url.startswith(prefix):
            url = "postgresql+psycopg://" + url[len(prefix):]
    # A relative SQLite path lands in the instance/ folder.
    return url or "sqlite:///sanghacircle.db"


def time_ago(value):
    if not value:
        return ""
    seconds = int((now() - value).total_seconds())
    if seconds < 60:
        return "just now"
    for unit, size in (("day", 86400), ("hour", 3600), ("minute", 60)):
        if seconds >= size:
            n = seconds // size
            if unit == "day" and n > 6:
                return value.strftime("%d %b %Y")
            return f"{n} {unit}{'s' if n != 1 else ''} ago"
    return ""


def nice_date(value):
    if not value:
        return ""
    return value.strftime("%a %d %b %Y, %H:%M")


# Changes to the database's structure now live in migrations/versions, one file per
# change, and run in order. The first one ("baseline") describes the schema as it
# stood when migrations were introduced.
BASELINE_REVISION = "3a63075a0618"

# Before migrations, new columns were added by hand at startup. A database from
# that time may be missing some of these, so they're filled in before it is marked
# as matching the baseline.
PRE_MIGRATION_COLUMNS = {
    "user": {"monastery_id": "INTEGER", "consented_at": "TIMESTAMP"},
    "group": {"approved": "BOOLEAN NOT NULL DEFAULT TRUE"},
}


def upgrade_database():
    """Bring the database up to the newest migration."""
    inspector = inspect(db.engine)
    tables = inspector.get_table_names()
    if "user" in tables and "alembic_version" not in tables:
        # Built before migrations existed: its tables are already there, so record
        # it as being at the baseline rather than trying to create them again.
        for table, columns in PRE_MIGRATION_COLUMNS.items():
            existing = {c["name"] for c in inspector.get_columns(table)}
            for name, definition in columns.items():
                if name not in existing:
                    db.session.execute(text(f'ALTER TABLE "{table}" ADD COLUMN {name} {definition}'))
        db.session.commit()
        stamp(revision=BASELINE_REVISION)
    upgrade()


def create_app(test_config=None):
    app = Flask(__name__, instance_relative_config=True)
    app.config.from_mapping(
        SECRET_KEY=os.environ.get("SECRET_KEY", "dev-only-change-me"),
        SQLALCHEMY_DATABASE_URI=database_url(),
        # Neon sleeps when idle and drops open connections. Check each one is
        # still alive before use, and retire them before they go stale.
        SQLALCHEMY_ENGINE_OPTIONS={"pool_pre_ping": True, "pool_recycle": 280},
        MAX_CONTENT_LENGTH=1024 * 1024,
    )
    if os.environ.get("RENDER"):  # Render sets this on the live site
        # The secret key signs login cookies and password-reset links. The
        # fallback above is public in the code, so anyone could forge a login
        # with it. Refuse to start the live site rather than run with it.
        if app.config["SECRET_KEY"] == "dev-only-change-me":
            raise RuntimeError("SECRET_KEY must be set on the live site.")
        # Login cookies only travel over encrypted (https) connections, aren't
        # sent along when another site links here with a form, and "remember me"
        # lasts 30 days rather than Flask-Login's default of a year.
        app.config.update(
            SESSION_COOKIE_SECURE=True,
            SESSION_COOKIE_SAMESITE="Lax",
            REMEMBER_COOKIE_SECURE=True,
            REMEMBER_COOKIE_SAMESITE="Lax",
            REMEMBER_COOKIE_DURATION=timedelta(days=30),
        )
    if test_config:
        app.config.update(test_config)
    os.makedirs(app.instance_path, exist_ok=True)

    # Render's proxy sits in front of the app. Trust the one address it adds, so
    # each visitor is seen as themselves rather than all looking like the proxy.
    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1)

    db.init_app(app)

    @app.before_request
    def allow_bigger_photo_uploads():
        # Forms are capped at 1 MB, but a phone photo can be several. Raise the
        # cap for the photo upload only. This has to run before the CSRF check,
        # which reads the form, so it is registered first.
        if request.endpoint == "main.upload_photo":
            from photos import MAX_UPLOAD_BYTES
            request.max_content_length = MAX_UPLOAD_BYTES

    csrf.init_app(app)
    login_manager.init_app(app)
    limiter.init_app(app)
    migrate.init_app(app, db, directory=os.path.join(app.root_path, "migrations"))

    @app.errorhandler(413)
    def upload_too_big(error):
        if request.endpoint == "main.upload_photo":
            flash("That picture is too big. Please choose one under 10 MB.", "error")
            return redirect(url_for("main.edit_profile"))
        return error

    @app.errorhandler(429)
    def too_many_attempts(error):
        return render_template("too_many.html"), 429

    from routes.admin import bp as admin_bp
    from routes.auth import bp as auth_bp
    from routes.events import bp as events_bp
    from routes.groups import bp as groups_bp
    from routes.main import bp as main_bp
    from routes.messages import bp as messages_bp

    for bp in (auth_bp, main_bp, groups_bp, events_bp, messages_bp, admin_bp):
        app.register_blueprint(bp)

    app.jinja_env.filters["time_ago"] = time_ago
    app.jinja_env.filters["nice_date"] = nice_date

    @app.before_request
    def drop_suspended_users():
        # If an admin suspends someone, their open session ends on the next click.
        if current_user.is_authenticated and not current_user.is_active:
            logout_user()
            flash("Your account is not active right now.", "error")
            return redirect(url_for("auth.login"))

    # A version number on the stylesheet link, taken from when style.css last
    # changed. Browsers then fetch the new file after every colour change
    # instead of showing an old saved copy.
    css_version = int(os.path.getmtime(os.path.join(app.static_folder, "style.css")))

    @app.context_processor
    def static_versions():
        return {"css_version": css_version}

    @app.context_processor
    def badge_counts():
        if not current_user.is_authenticated:
            return {"ROLES": ROLES, "REACTIONS": REACTIONS, "TRADITIONS": TRADITIONS}
        unread_messages = Message.query.filter_by(recipient_id=current_user.id, read_at=None).count()
        unread_notes = Notification.query.filter_by(user_id=current_user.id, is_read=False).count()
        return {
            "ROLES": ROLES,
            "REACTIONS": REACTIONS,
            "TRADITIONS": TRADITIONS,
            # People blocked either way, so post cards can leave out their comments.
            "hidden": hidden_ids(current_user.id),
            "unread_messages": unread_messages,
            "unread_notes": unread_notes,
            "current_year": datetime.now().year,
        }

    with app.app_context():
        upgrade_database()
        if not app.config.get("TESTING"):
            from starter_monasteries import add_starter_monasteries
            add_starter_monasteries()

    return app


if __name__ == "__main__":
    create_app().run(debug=True, port=5070)
