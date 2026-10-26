"""Admin area: approve new members, hand out invite codes, handle reports."""
import secrets

from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from models import Comment, InviteCode, Post, Report, User, db, notify
from routes import admin_required, clean

bp = Blueprint("admin", __name__, url_prefix="/admin")


@bp.route("/")
@login_required
@admin_required
def index():
    reports = Report.query.filter_by(resolved=False).order_by(Report.created_at).all()
    for r in reports:
        model = {"post": Post, "comment": Comment, "user": User}[r.target_type]
        r.target = db.session.get(model, r.target_id)
    return render_template(
        "admin.html",
        pending=User.query.filter_by(status="pending").order_by(User.created_at).all(),
        suspended=User.query.filter_by(status="suspended").all(),
        invites=InviteCode.query.filter(InviteCode.uses_left > 0).order_by(InviteCode.created_at.desc()).all(),
        reports=reports,
    )


@bp.route("/users/<int:user_id>/<action>", methods=["POST"])
@login_required
@admin_required
def user_action(user_id, action):
    user = db.get_or_404(User, user_id)
    if user.id == current_user.id:
        flash("You can't change your own account here.", "error")
    elif action == "approve":
        user.status = "active"
        notify(user.id, current_user, "Welcome! Your account has been approved.",
               url_for("main.edit_profile"))
    elif action == "suspend":
        user.status = "suspended"
    elif action == "reject" and user.status == "pending":
        db.session.delete(user)
    db.session.commit()
    target = request.form.get("next") or ""
    if target.startswith("/") and not target.startswith("//"):
        return redirect(target)
    return redirect(url_for("admin.index"))


@bp.route("/invites", methods=["POST"])
@login_required
@admin_required
def create_invite():
    uses = max(1, min(request.form.get("uses", 1, type=int), 500))
    code = secrets.token_hex(4).upper()  # e.g. "3F9A1C0B"
    db.session.add(InviteCode(code=code, uses_left=uses, created_by=current_user.id,
                              note=clean(request.form.get("note"), 160)))
    db.session.commit()
    flash(f"New invite code: {code}", "success")
    return redirect(url_for("admin.index"))


@bp.route("/reports/<int:report_id>/<action>", methods=["POST"])
@login_required
@admin_required
def report_action(report_id, action):
    report = db.get_or_404(Report, report_id)
    if action == "remove" and report.target_type in ("post", "comment"):
        model = Post if report.target_type == "post" else Comment
        target = db.session.get(model, report.target_id)
        if target:
            db.session.delete(target)
    report.resolved = True
    db.session.commit()
    return redirect(url_for("admin.index"))
