"""The heart of the site: the feed, posts, profiles, your circle and search."""
from flask import Blueprint, Response, abort, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required, login_user, logout_user
from sqlalchemy import and_, or_

import accounts
import drafts
import photos
from models import (REACTIONS, ROLES, Block, Comment, Connection, Group, GroupMember, Notification, Post,
                    Photo, Reaction, Report, User, clear_photo, can_view_post, connected_ids, connection_between, db, hidden_ids,
                    approved_monasteries, find_monastery, notify, set_home_monastery,
                    erase_user, valid_tradition, with_post_details)
from routes import clean, limiter

bp = Blueprint("main", __name__)


def back(default="main.feed"):
    """Send the member back to the page they came from (only within our site)."""
    target = request.form.get("next") or ""
    if target.startswith("/") and not target.startswith("//"):
        return redirect(target)
    return redirect(url_for(default))


@bp.route("/privacy")
def privacy():
    return render_template("privacy.html")


@bp.route("/terms")
def terms():
    return render_template("terms.html")


@bp.route("/")
@login_required
def feed():
    tab = request.args.get("tab", "circle")
    if tab == "everyone":
        query = Post.query.filter(Post.group_id.is_(None), Post.visibility == "everyone")
    else:
        tab = "circle"
        people = connected_ids(current_user.id) | {current_user.id}
        query = Post.query.filter(or_(
            and_(Post.group_id.is_(None), Post.author_id.in_(people)),
            Post.group_id.in_(current_user.group_ids() or {0}),
        ))
    query = query.filter(Post.author_id.notin_(hidden_ids(current_user.id) or {0}))
    posts = with_post_details(query).order_by(Post.created_at.desc()).limit(50).all()
    return render_template("feed.html", posts=posts, tab=tab, suggestions=suggestions(4),
                           draft=drafts.draft_for(current_user, request.args))


@bp.route("/post", methods=["POST"])
@login_required
def create_post():
    body = clean(request.form.get("body"), 5000)
    if not body:
        flash("Write something first.", "error")
        return back()

    group = None
    group_id = request.form.get("group_id", type=int)
    if group_id:
        group = db.get_or_404(Group, group_id)
        if not group.is_member(current_user):
            abort(403)

    visibility = request.form.get("visibility", "everyone")
    if visibility not in ("everyone", "circle"):
        visibility = "everyone"

    db.session.add(Post(author_id=current_user.id, body=body, visibility=visibility,
                        group_id=group.id if group else None))
    db.session.commit()
    return back()


def get_visible_post(post_id):
    post = db.get_or_404(Post, post_id)
    if not can_view_post(current_user, post):
        abort(404)
    return post


@bp.route("/post/<int:post_id>")
@login_required
def view_post(post_id):
    return render_template("post.html", post=get_visible_post(post_id))


@bp.route("/post/<int:post_id>/comment", methods=["POST"])
@login_required
def comment(post_id):
    post = get_visible_post(post_id)
    body = clean(request.form.get("body"), 2000)
    if body:
        db.session.add(Comment(post_id=post.id, author_id=current_user.id, body=body))
        notify(post.author_id, current_user, f"{current_user.display_name} commented on your post.",
               url_for("main.view_post", post_id=post.id))
        db.session.commit()
    return back()


@bp.route("/post/<int:post_id>/react", methods=["POST"])
@login_required
def react(post_id):
    post = get_visible_post(post_id)
    kind = request.form.get("kind")
    if kind not in REACTIONS:
        abort(400)

    existing = Reaction.query.filter_by(post_id=post.id, user_id=current_user.id).first()
    if existing and existing.kind == kind:
        db.session.delete(existing)  # pressing the same reaction again takes it back
    elif existing:
        existing.kind = kind
    else:
        db.session.add(Reaction(post_id=post.id, user_id=current_user.id, kind=kind))
        label = REACTIONS[kind][1]
        notify(post.author_id, current_user, f"{current_user.display_name} said {label} to your post.",
               url_for("main.view_post", post_id=post.id))
    db.session.commit()
    return back()


@bp.route("/post/<int:post_id>/delete", methods=["POST"])
@login_required
def delete_post(post_id):
    post = db.get_or_404(Post, post_id)
    if post.author_id != current_user.id and not current_user.is_admin:
        abort(403)
    db.session.delete(post)
    db.session.commit()
    flash("Post deleted.", "success")
    return back()


@bp.route("/comment/<int:comment_id>/delete", methods=["POST"])
@login_required
def delete_comment(comment_id):
    item = db.get_or_404(Comment, comment_id)
    if current_user.id not in (item.author_id, item.post.author_id) and not current_user.is_admin:
        abort(403)
    db.session.delete(item)
    db.session.commit()
    return back()


# ---------- Profiles ----------

@bp.route("/u/<int:user_id>")
@login_required
def profile(user_id):
    person = db.get_or_404(User, user_id)
    if person.status != "active" and not current_user.is_admin:
        abort(404)
    i_blocked = Block.query.filter_by(blocker_id=current_user.id, blocked_id=person.id).first() is not None
    if i_blocked:
        # Just enough to recognise them and unblock.
        return render_template("profile.html", person=person, posts=[], link=None,
                               circle_size=0, i_blocked=True)
    if person.id in hidden_ids(current_user.id) and not current_user.is_admin:
        abort(404)  # they blocked you: the page looks the same as a missing one
    posts = [p for p in with_post_details(Post.query.filter_by(author_id=person.id))
             .order_by(Post.created_at.desc()).limit(50) if can_view_post(current_user, p)]
    link = connection_between(current_user.id, person.id)
    circle_size = len(connected_ids(person.id))
    return render_template("profile.html", person=person, posts=posts, link=link,
                           circle_size=circle_size, i_blocked=False)


@bp.route("/profile/edit", methods=["GET", "POST"])
@login_required
def edit_profile():
    if request.method == "POST":
        f = request.form
        monastery = find_monastery(f.get("monastery"))
        if f.get("monastery", "").strip() and not monastery:
            flash("We couldn't find that monastery. Pick one from the list, or leave it blank and add yours from the Groups page.", "error")
            return render_template("edit_profile.html", monasteries=approved_monasteries()), 400
        current_user.display_name = clean(f.get("display_name"), 120) or current_user.display_name
        new_role = f.get("role")
        if new_role in ROLES and new_role != current_user.role:
            current_user.role = new_role
            # A confirmation covers the role that was checked, so a new role is checked again.
            current_user.monastic_confirmed = False
            if current_user.awaiting_monastic_check:
                from routes.auth import alert_monastic_check
                alert_monastic_check(current_user)
        current_user.tradition = valid_tradition(f.get("tradition"))
        set_home_monastery(current_user, monastery)
        current_user.location = clean(f.get("location"), 120)
        current_user.bio = clean(f.get("bio"), 2000)
        vassa = f.get("vassa", type=int)
        current_user.vassa = vassa if current_user.says_monastic and vassa is not None and vassa >= 0 else None
        db.session.commit()
        flash("Profile saved.", "success")
        return redirect(url_for("main.profile", user_id=current_user.id))
    blocked = [b.blocked for b in Block.query.filter_by(blocker_id=current_user.id)]
    return render_template("edit_profile.html", monasteries=approved_monasteries(), blocked=blocked)


@bp.route("/profile/photo", methods=["POST"])
@login_required
@limiter.limit("20 per hour")
def upload_photo():
    """Add, change or remove your profile picture or cover photo."""
    kind = request.form.get("kind")
    if kind not in photos.SIZES:
        abort(400)
    label = "profile picture" if kind == "avatar" else "cover photo"
    if request.form.get("remove"):
        clear_photo(current_user, kind)
        db.session.commit()
        flash(f"Your {label} has been removed.", "success")
        return redirect(url_for("main.edit_profile"))
    upload = request.files.get("photo")
    if not upload or not upload.filename:
        flash("Choose a picture first.", "error")
        return redirect(url_for("main.edit_profile"))
    try:
        data = photos.shrink(upload.stream, kind)
    except photos.BadPhoto:
        flash("We couldn't read that picture. Try a JPEG or PNG photo.", "error")
        return redirect(url_for("main.edit_profile"))
    clear_photo(current_user, kind)
    photo = Photo(user_id=current_user.id, kind=kind, data=data)
    db.session.add(photo)
    db.session.flush()  # gives the new photo its id
    setattr(current_user, f"{kind}_id", photo.id)
    db.session.commit()
    flash(f"Your {label} has been updated.", "success")
    return redirect(url_for("main.edit_profile"))


@bp.route("/photo/<int:photo_id>.jpg")
@login_required
def photo(photo_id):
    """Send one profile picture or cover photo. Only members can see them."""
    item = db.get_or_404(Photo, photo_id)
    owner = db.session.get(User, item.user_id)
    if not current_user.is_admin and (owner.status != "active" or owner.id in hidden_ids(current_user.id)):
        abort(404)
    response = Response(item.data, mimetype="image/jpeg")
    # A changed picture gets a new address, so this one never changes. "private"
    # keeps shared caches from storing a members-only picture.
    response.headers["Cache-Control"] = "private, max-age=31536000, immutable"
    return response


@bp.route("/account/password", methods=["POST"])
@login_required
@limiter.limit("10 per 15 minutes")
def change_password():
    """Change your password while logged in. Other devices are signed out."""
    f = request.form
    if not current_user.check_password(f.get("current_password", "")):
        flash("Your current password isn't right, so nothing was changed.", "error")
    elif len(f.get("new_password", "")) < 8:
        flash("Your new password needs at least 8 characters.", "error")
    elif f.get("new_password") != f.get("confirm_password"):
        flash("The two new passwords don't match.", "error")
    else:
        current_user.set_password(f["new_password"])  # also signs out every other device
        db.session.commit()
        login_user(current_user._get_current_object(), remember=True)  # keep this device signed in with the new version
        accounts.send_changed_email(current_user,
                                    accounts.public_base_url() + url_for("auth.forgot_password"))
        flash("Password changed. Any other devices have been signed out.", "success")
    return redirect(url_for("main.edit_profile"))


@bp.route("/account/delete", methods=["POST"])
@login_required
def delete_account():
    """A member deleting their own account: the privacy policy's right to erasure."""
    if not current_user.check_password(request.form.get("password", "")):
        flash("That password isn't right, so your account was not deleted.", "error")
        return redirect(url_for("main.edit_profile"))
    other_admins = User.query.filter(User.is_admin.is_(True), User.status == "active",
                                     User.id != current_user.id).count()
    if current_user.is_admin and not other_admins:
        flash("You're the only admin. Make someone else an admin before deleting your account.", "error")
        return redirect(url_for("main.edit_profile"))

    user = db.session.get(User, current_user.id)
    logout_user()
    erase_user(user)
    db.session.commit()
    flash("Your account and everything you shared have been deleted. Thank you for being part of SanghaCircle.",
          "success")
    return redirect(url_for("auth.login"))


# ---------- Your circle (Facebook's "friends") ----------

def suggestions(limit=8):
    """People you may know: members who share a group or monastery with you."""
    mine = connected_ids(current_user.id) | {current_user.id}
    pending = {c.addressee_id if c.requester_id == current_user.id else c.requester_id
               for c in Connection.query.filter(or_(Connection.requester_id == current_user.id,
                                                    Connection.addressee_id == current_user.id))}
    exclude = mine | pending | hidden_ids(current_user.id)

    shared = set()
    if current_user.group_ids():
        shared = {m.user_id for m in GroupMember.query.filter(
            GroupMember.group_id.in_(current_user.group_ids()))}
    query = User.query.filter(User.status == "active", User.id.notin_(exclude))
    if current_user.monastery_id:
        same_place = or_(User.id.in_(shared or {0}), User.monastery_id == current_user.monastery_id)
    else:
        same_place = User.id.in_(shared or {0})
    people = query.filter(same_place).limit(limit).all()
    if len(people) < limit:  # top up with the newest members
        seen = exclude | {p.id for p in people}
        people += query.filter(User.id.notin_(seen)).order_by(User.created_at.desc()) \
            .limit(limit - len(people)).all()
    return people


@bp.route("/circle")
@login_required
def circle():
    incoming = Connection.query.filter_by(addressee_id=current_user.id, status="pending").all()
    outgoing = Connection.query.filter_by(requester_id=current_user.id, status="pending").all()
    friends = User.query.filter(User.id.in_(connected_ids(current_user.id) or {0})) \
        .order_by(User.display_name).all()
    return render_template("circle.html", incoming=incoming, outgoing=outgoing, friends=friends,
                           suggestions=suggestions())


@bp.route("/connect/<int:user_id>", methods=["POST"])
@login_required
def connect(user_id):
    person = db.get_or_404(User, user_id)
    if person.id == current_user.id or person.status != "active":
        abort(400)
    if person.id in hidden_ids(current_user.id):
        abort(404)
    link = connection_between(current_user.id, person.id)
    if link is None:
        db.session.add(Connection(requester_id=current_user.id, addressee_id=person.id))
        notify(person.id, current_user, f"{current_user.display_name} would like to join your circle.",
               url_for("main.circle"))
        flash(f"Request sent to {person.display_name}.", "success")
    elif link.status == "pending" and link.addressee_id == current_user.id:
        link.status = "accepted"  # they already asked us, so this accepts
        notify(person.id, current_user, f"{current_user.display_name} accepted your request.",
               url_for("main.profile", user_id=current_user.id))
    db.session.commit()
    return back("main.circle")


@bp.route("/connect/<int:user_id>/remove", methods=["POST"])
@login_required
def disconnect(user_id):
    link = connection_between(current_user.id, user_id)
    if link:
        db.session.delete(link)
        db.session.commit()
    return back("main.circle")


@bp.route("/block/<int:user_id>", methods=["POST"])
@login_required
def block(user_id):
    person = db.get_or_404(User, user_id)
    if person.id == current_user.id:
        abort(400)
    if not Block.query.filter_by(blocker_id=current_user.id, blocked_id=person.id).first():
        db.session.add(Block(blocker_id=current_user.id, blocked_id=person.id))
        # Leaving each other's circle also ends messaging, which needs a connection.
        link = connection_between(current_user.id, person.id)
        if link:
            db.session.delete(link)
        db.session.commit()
    flash(f"You've blocked {person.display_name}. They won't be told, and you won't see each other "
          "on SanghaCircle.", "success")
    return redirect(url_for("main.profile", user_id=person.id))


@bp.route("/unblock/<int:user_id>", methods=["POST"])
@login_required
def unblock(user_id):
    Block.query.filter_by(blocker_id=current_user.id, blocked_id=user_id).delete()
    db.session.commit()
    flash("Unblocked. Add them to your circle again if you'd like to message each other.", "success")
    return back("main.edit_profile")


# ---------- Search, notifications, reports ----------

@bp.route("/search")
@login_required
def search():
    q = clean(request.args.get("q"), 80)
    people, groups = [], []
    if q:
        like = f"%{q}%"
        monastery_ids = db.session.query(Group.id).filter(Group.kind == "monastery", Group.name.ilike(like))
        people = User.query.filter(User.status == "active",
                                   User.id.notin_(hidden_ids(current_user.id) or {0}), or_(
            User.display_name.ilike(like), User.monastery_id.in_(monastery_ids),
            User.tradition.ilike(like), User.location.ilike(like))).limit(30).all()
        groups = [g for g in Group.query.filter(or_(Group.name.ilike(like), Group.description.ilike(like)))
                  .limit(30) if g.listed_for(current_user)]
    return render_template("search.html", q=q, people=people, groups=groups)


@bp.route("/notifications")
@login_required
def notifications():
    notes = Notification.query.filter_by(user_id=current_user.id) \
        .order_by(Notification.created_at.desc()).limit(100).all()
    unread = [n for n in notes if not n.is_read]
    page = render_template("notifications.html", notes=notes, unread_ids={n.id for n in unread})
    for n in unread:
        n.is_read = True
    db.session.commit()
    return page


@bp.route("/report", methods=["POST"])
@login_required
# Each report emails the admins, so this stops one person flooding their inbox.
@limiter.limit("10 per hour")
def report():
    target_type = request.form.get("target_type")
    target_id = request.form.get("target_id", type=int)
    reason = clean(request.form.get("reason"), 1000)
    if target_type not in ("post", "comment", "user") or not target_id:
        abort(400)
    db.session.add(Report(reporter_id=current_user.id, target_type=target_type,
                          target_id=target_id, reason=reason or "No reason given"))
    db.session.commit()
    accounts.alert_admins("New report on SanghaCircle", (
        f"{current_user.display_name} reported a {target_type}.\n\n"
        f"Their reason: {reason or 'No reason given'}"))
    flash("Thank you. An admin will take a look.", "success")
    return back()
