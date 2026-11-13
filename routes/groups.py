"""Groups: one for each monastery, tradition or shared interest."""
import re

from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from models import (GROUP_KINDS, Event, Group, GroupMember, Post, User, db, find_monastery, hidden_ids,
                    now, notify,
                    with_post_details)
import accounts
from routes import clean

bp = Blueprint("groups", __name__, url_prefix="/groups")


def make_slug(name):
    base = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-") or "group"
    slug, n = base, 2
    while Group.query.filter_by(slug=slug).first():
        slug, n = f"{base}-{n}", n + 1
    return slug


@bp.route("/")
@login_required
def index():
    groups = [g for g in Group.query.order_by(Group.name) if g.listed_for(current_user)]
    mine = [g for g in groups if g.id in current_user.group_ids()]
    others = [g for g in groups if g.id not in current_user.group_ids()]
    return render_template("groups.html", mine=mine, others=others)


@bp.route("/new", methods=["GET", "POST"])
@login_required
def new():
    if request.method == "POST":
        name = clean(request.form.get("name"), 120)
        kind = request.form.get("kind")
        monastics_only = bool(request.form.get("monastics_only"))
        if not name or kind not in GROUP_KINDS:
            flash("Please give the group a name and a type.", "error")
            return render_template("group_new.html", form=request.form), 400
        if monastics_only and not current_user.is_monastic:
            flash("Only monks, nuns and novices can start a monastics-only group.", "error")
            return render_template("group_new.html", form=request.form), 400
        if kind == "monastery" and find_monastery(name):
            flash(f"{name} is already on SanghaCircle. Search for it and join it instead.", "error")
            return render_template("group_new.html", form=request.form), 400

        # Anyone can start a group, but a new monastery waits for an admin, so the
        # monastery list on profiles only ever holds real places.
        needs_approval = kind == "monastery" and not current_user.is_admin
        group = Group(name=name, slug=make_slug(name), kind=kind, monastics_only=monastics_only,
                      description=clean(request.form.get("description"), 3000),
                      created_by=current_user.id, approved=not needs_approval)
        db.session.add(group)
        db.session.flush()  # gives the group its id before we add the first member
        db.session.add(GroupMember(group_id=group.id, user_id=current_user.id, role="admin"))
        if needs_approval:
            for admin in User.query.filter_by(is_admin=True, status="active"):
                notify(admin.id, current_user, f"{current_user.display_name} asked to add the monastery {name}.",
                       url_for("admin.index"))
            accounts.alert_admins("A new monastery is waiting for approval", (
                f"{current_user.display_name} asked to add the monastery {name}."))
            flash("Thank you. An admin will check the monastery, then it will appear for everyone.", "success")
        db.session.commit()
        return redirect(url_for("groups.view", slug=group.slug))
    return render_template("group_new.html", form={"kind": request.args.get("kind", "interest")})


@bp.route("/<slug>")
@login_required
def view(slug):
    group = Group.query.filter_by(slug=slug).first_or_404()
    if not group.listed_for(current_user):
        abort(404)
    can_see = group.content_visible_to(current_user)
    posts, events = [], []
    if can_see:
        posts = with_post_details(Post.query.filter_by(group_id=group.id)
                                  .filter(Post.author_id.notin_(hidden_ids(current_user.id) or {0}))) \
            .order_by(Post.created_at.desc()).limit(50).all()
        events = Event.query.filter(Event.group_id == group.id,
                                    (Event.starts_at.is_(None)) | (Event.starts_at >= now())) \
            .order_by(Event.starts_at).limit(5).all()
    return render_template("group.html", group=group, posts=posts, events=events, can_see=can_see)


@bp.route("/<slug>/join", methods=["POST"])
@login_required
def join(slug):
    group = Group.query.filter_by(slug=slug).first_or_404()
    if not group.approved:
        abort(404)
    if not group.can_join(current_user):
        flash("This group is for monks, nuns and novices only.", "error")
    elif not group.is_member(current_user):
        db.session.add(GroupMember(group_id=group.id, user_id=current_user.id))
        for admin in (m for m in group.members if m.role == "admin"):
            notify(admin.user_id, current_user, f"{current_user.display_name} joined {group.name}.",
                   url_for("groups.view", slug=group.slug))
        db.session.commit()
    return redirect(url_for("groups.view", slug=group.slug))


@bp.route("/<slug>/leave", methods=["POST"])
@login_required
def leave(slug):
    group = Group.query.filter_by(slug=slug).first_or_404()
    membership = GroupMember.query.filter_by(group_id=group.id, user_id=current_user.id).first()
    if membership:
        admins = [m for m in group.members if m.role == "admin"]
        if membership.role == "admin" and len(admins) == 1 and len(group.members) > 1:
            flash("You're the only admin. Make someone else an admin before you leave.", "error")
            return redirect(url_for("groups.view", slug=group.slug))
        db.session.delete(membership)
        db.session.commit()
    return redirect(url_for("groups.index"))


@bp.route("/<slug>/members/<int:user_id>/promote", methods=["POST"])
@login_required
def promote(slug, user_id):
    group = Group.query.filter_by(slug=slug).first_or_404()
    if not group.is_group_admin(current_user):
        abort(403)
    membership = GroupMember.query.filter_by(group_id=group.id, user_id=user_id).first_or_404()
    membership.role = "admin"
    db.session.commit()
    return redirect(url_for("groups.view", slug=group.slug))
