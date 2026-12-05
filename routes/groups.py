"""Groups: one for each monastery, tradition or shared interest."""
import re

from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from models import (CONTACTS_SLUG, GROUP_KINDS, MONASTIC_ROLES, Event, Group, GroupMember, InviteCode, Post,
                    User, db, find_monastery, hidden_ids, now, notify, temple_contacts_group, with_post_details)
import accounts
import drafts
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
        if not name or kind not in GROUP_KINDS or kind == "contacts":  # there is only one contacts group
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
        events = Event.query.filter((Event.group_id == group.id) | (Event.cohost_group_id == group.id),
                                    (Event.starts_at.is_(None)) | (Event.starts_at >= now())) \
            .order_by(Event.starts_at).limit(5).all()
        events = [e for e in events if e.visible_to(current_user)]
    draft = drafts.draft_for(current_user, request.args, group) if group.is_member(current_user) else ""
    thanks = []
    if group.kind == "monastery":
        # Anumodanā other temples have sent this one, newest first.
        thanks = with_post_details(Post.query.filter(Post.thanks_to_id == group.id)
                                   .filter(Post.author_id.notin_(hidden_ids(current_user.id) or {0}))) \
            .order_by(Post.created_at.desc()).limit(5).all()
    # Each thanker's home temple, so the card reads "Somchai from Wat Example".
    home_ids = {p.author.monastery_id for p in thanks if p.author.monastery_id}
    homes = {g.id: g.name for g in Group.query.filter(Group.id.in_(home_ids))} if home_ids else {}
    return render_template("group.html", group=group, posts=posts, events=events, can_see=can_see,
                           draft=draft, thanks=thanks, homes=homes,
                           can_thank=can_thank_temple(current_user, group))


def can_thank_temple(user, group):
    """Anumodanā goes from outside a temple to it: you can't thank your own."""
    return (group.kind == "monastery" and group.approved and user.status == "active"
            and not group.is_member(user))


@bp.route("/<slug>/thank", methods=["POST"])
@login_required
def thank(slug):
    group = Group.query.filter_by(slug=slug).first_or_404()
    if not can_thank_temple(current_user, group):
        abort(403)
    body = clean(request.form.get("body"), 2000)
    if not body:
        flash("Say what you'd like to thank them for.", "error")
        return redirect(url_for("groups.view", slug=group.slug))
    post = Post(author_id=current_user.id, body=body, visibility="everyone", thanks_to_id=group.id)
    db.session.add(post)
    db.session.flush()
    for m in group.members:
        if m.role == "admin":
            notify(m.user_id, current_user, f"{current_user.display_name} sent Anumodanā to {group.name}.",
                   url_for("main.view_post", post_id=post.id))
    db.session.commit()
    flash(f"Thank you for thanking {group.name}. It's shown on their page.", "success")
    return redirect(url_for("groups.view", slug=group.slug))


@bp.route("/contacts")
@login_required
def contacts():
    """The private space for temple contacts. Made the first time it's opened."""
    if not (current_user.is_admin or current_user.managed_temples()):
        abort(404)
    temple_contacts_group()
    return redirect(url_for("groups.view", slug=CONTACTS_SLUG))


@bp.route("/<slug>/join", methods=["POST"])
@login_required
def join(slug):
    group = Group.query.filter_by(slug=slug).first_or_404()
    if not group.approved:
        abort(404)
    if not group.can_join(current_user):
        flash("This group is for the people who look after a temple." if group.kind == "contacts"
              else "This group is for monks, nuns and novices only.", "error")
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
    # Site admins can appoint a temple's first admin, e.g. the abbot or a helper.
    if not (group.is_group_admin(current_user) or current_user.is_admin):
        abort(403)
    membership = GroupMember.query.filter_by(group_id=group.id, user_id=user_id).first_or_404()
    if membership.user.status != "active":
        abort(400)
    membership.role = "admin"
    notify(user_id, current_user, f"You're now an admin of {group.name}.",
           url_for("groups.manage", slug=group.slug) if group.kind == "monastery"
           else url_for("groups.view", slug=group.slug))
    db.session.commit()
    return redirect(request.form.get("next") if (request.form.get("next") or "").startswith("/groups/")
                    else url_for("groups.view", slug=group.slug))


# ---------- Temple admin: each temple looks after its own people ----------

def managed_temple(slug):
    """The temple for this page, if the current member is allowed to run it."""
    group = Group.query.filter_by(slug=slug, kind="monastery", approved=True).first_or_404()
    if not current_user.can_manage(group):
        abort(403)
    return group


@bp.route("/<slug>/manage")
@login_required
def manage(slug):
    group = managed_temple(slug)
    pending = (User.query.filter_by(status="pending", monastery_id=group.id)
               .order_by(User.created_at).all())
    to_confirm = (User.query.filter(User.status == "active", User.monastery_id == group.id,
                                    User.role.in_(MONASTIC_ROLES),
                                    User.monastic_confirmed.is_(False),
                                    User.id != current_user.id)  # nobody confirms themselves
                  .order_by(User.created_at).all())
    invites = (InviteCode.query.filter(InviteCode.group_id == group.id, InviteCode.uses_left > 0)
               .order_by(InviteCode.created_at.desc()).all())
    return render_template("manage_temple.html", group=group, pending=pending,
                           to_confirm=to_confirm, invites=invites)


@bp.route("/<slug>/manage/neighbours", methods=["POST"])
@login_required
def manage_neighbours(slug):
    group = managed_temple(slug)
    group.neighbours = clean(request.form.get("neighbours"), 1000)
    db.session.commit()
    flash("Saved. It's shown on your temple's page.", "success")
    return redirect(url_for("groups.manage", slug=group.slug))


@bp.route("/<slug>/manage/people/<int:user_id>/<action>", methods=["POST"])
@login_required
def manage_person(slug, user_id, action):
    from routes.admin import approve_member, confirm_monastic
    group = managed_temple(slug)
    person = db.get_or_404(User, user_id)
    # A temple admin can only act on people who chose this temple, and never on
    # themselves (so nobody can confirm their own ordination).
    if person.monastery_id != group.id or person.id == current_user.id or person.is_admin:
        abort(403)
    if action == "approve" and person.status == "pending":
        approve_member(person)
    elif action == "reject" and person.status == "pending":
        db.session.delete(person)
    elif action == "confirm" and person.status == "active" and person.says_monastic:
        confirm_monastic(person)
    else:
        abort(400)
    db.session.commit()
    return redirect(url_for("groups.manage", slug=group.slug))


@bp.route("/<slug>/manage/invites", methods=["POST"])
@login_required
def manage_invite(slug):
    from routes.admin import make_invite_code
    group = managed_temple(slug)
    code = make_invite_code(request.form.get("uses", 10, type=int),
                            clean(request.form.get("note"), 160) or f"For {group.name}", group)
    db.session.commit()
    flash(f"New invite code for {group.name}: {code}", "success")
    return redirect(url_for("groups.manage", slug=group.slug))
