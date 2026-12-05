"""Admin area: approve new members, confirm monastics, hand out invite codes,
handle reports. Temple admins get a smaller version of this for their own
temple (see routes/groups.py, "manage")."""
import secrets

from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required

import accounts
from models import (MONASTIC_ROLES, clear_photo, Comment, Event, Group, InviteCode, Post, Report, User,
                    approved_monasteries, db, erase_user, notify, set_home_monastery)
from routes import admin_required, clean

bp = Blueprint("admin", __name__, url_prefix="/admin")


def approve_member(user):
    """Let a waiting member in. Used by site admins and temple admins alike."""
    if user.status == "pending":
        accounts.send_approved_email(user)
    user.status = "active"
    set_home_monastery(user, user.monastery)  # now they're in, join the monastery they chose
    notify(user.id, current_user, "Welcome! Your account has been approved.",
           url_for("main.edit_profile"))


def confirm_monastic(user):
    user.monastic_confirmed = True
    notify(user.id, current_user,
           f"Your place in the Sangha as a {user.role_label.lower()} has been confirmed. 🙏",
           url_for("main.profile", user_id=user.id))


def make_invite_code(uses, note, group=None):
    code = secrets.token_hex(4).upper()  # e.g. "3F9A1C0B"
    db.session.add(InviteCode(code=code, uses_left=max(1, min(uses or 1, 500)), note=note,
                              created_by=current_user.id, group_id=group.id if group else None))
    return code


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
        pending_groups=Group.query.filter_by(approved=False).order_by(Group.created_at).all(),
        suspended=User.query.filter_by(status="suspended").all(),
        to_confirm=User.query.filter(User.status == "active", User.role.in_(MONASTIC_ROLES),
                                     User.monastic_confirmed.is_(False))
                             .order_by(User.created_at).all(),
        monasteries=approved_monasteries(),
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
        approve_member(user)
    elif action == "confirm" and user.says_monastic:
        confirm_monastic(user)
    elif action == "unconfirm":
        user.monastic_confirmed = False
    elif action == "clear_photos":
        # For a reported picture: removes both, and the member can add new ones.
        clear_photo(user, "avatar")
        clear_photo(user, "cover")
        flash("Their photos have been removed.", "success")
    elif action == "suspend":
        user.status = "suspended"
    elif action == "reject" and user.status == "pending":
        db.session.delete(user)
    elif action == "erase" and request.form.get("sure"):
        erase_user(user)
        db.session.commit()
        flash("Account and all its data deleted.", "success")
        return redirect(url_for("admin.index"))
    db.session.commit()
    target = request.form.get("next") or ""
    if target.startswith("/") and not target.startswith("//"):
        return redirect(target)
    return redirect(url_for("admin.index"))


@bp.route("/groups/<int:group_id>/<action>", methods=["POST"])
@login_required
@admin_required
def group_action(group_id, action):
    group = db.get_or_404(Group, group_id)
    if action == "approve":
        group.approved = True
        notify(group.created_by, current_user, f"{group.name} has been approved and is now listed.",
               url_for("groups.view", slug=group.slug))
    elif action == "reject" and not group.approved:
        User.query.filter_by(monastery_id=group.id).update({"monastery_id": None})
        InviteCode.query.filter_by(group_id=group.id).delete()
        # Remove anything posted in it first, so nothing is left pointing at a deleted group.
        for item in (Post.query.filter((Post.group_id == group.id) | (Post.thanks_to_id == group.id)).all()
                     + Event.query.filter_by(group_id=group.id).all()):
            db.session.delete(item)
        Event.query.filter_by(cohost_group_id=group.id).update({"cohost_group_id": None})
        db.session.delete(group)
    db.session.commit()
    return redirect(url_for("admin.index"))


@bp.route("/invites", methods=["POST"])
@login_required
@admin_required
def create_invite():
    temple = None
    if request.form.get("group_id", type=int):
        temple = Group.query.filter_by(id=request.form.get("group_id", type=int), kind="monastery",
                                       approved=True).first_or_404()
    code = make_invite_code(request.form.get("uses", 1, type=int),
                            clean(request.form.get("note"), 160), temple)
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
