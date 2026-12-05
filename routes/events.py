"""Events and notices: retreats, Kathina, ordinations, dana needs."""
from datetime import datetime

from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from models import EVENT_KINDS, RSVP, Event, Group, db, now, notify
import drafts
from routes import clean

bp = Blueprint("events", __name__, url_prefix="/events")


@bp.route("/")
@login_required
def index():
    upcoming = Event.query.filter(Event.starts_at >= now()).order_by(Event.starts_at).all()
    notices = Event.query.filter(Event.starts_at.is_(None)).order_by(Event.created_at.desc()).all()
    upcoming = [e for e in upcoming if e.visible_to(current_user)]
    # Temples helping temples: dana needs from temples you don't belong to go at
    # the top, so one community can see when another needs a hand.
    mine = current_user.group_ids()
    other_needs = [e for e in upcoming if e.kind == "dana" and e.group
                   and e.group.kind == "monastery" and e.group_id not in mine]
    return render_template(
        "events.html",
        other_needs=other_needs,
        upcoming=[e for e in upcoming if e not in other_needs],
        notices=[e for e in notices if e.visible_to(current_user)],
    )


@bp.route("/new", methods=["GET", "POST"])
@login_required
def new():
    my_groups = [m.group for m in current_user.memberships]
    if request.method == "POST":
        f = request.form
        title = clean(f.get("title"), 160)
        kind = f.get("kind")
        starts_at = None
        if f.get("starts_at"):
            try:
                starts_at = datetime.strptime(f["starts_at"], "%Y-%m-%dT%H:%M")
            except ValueError:
                starts_at = None

        error = None
        if not title or kind not in EVENT_KINDS:
            error = "Please add a title and choose a type."
        elif kind != "notice" and not starts_at:
            error = "Events need a date and time. (Notices don't.)"

        group_id = f.get("group_id", type=int)
        if group_id and group_id not in current_user.group_ids():
            abort(403)

        if error:
            flash(error, "error")
            return render_template("event_new.html", form=f, groups=my_groups), 400

        event = Event(title=title, kind=kind, starts_at=starts_at if kind != "notice" else None,
                      description=clean(f.get("description"), 5000),
                      location=clean(f.get("location"), 200),
                      group_id=group_id or None, created_by=current_user.id)
        db.session.add(event)
        db.session.flush()
        if event.group_id:
            group = db.session.get(Group, event.group_id)
            for m in group.members:
                notify(m.user_id, current_user, f"New in {group.name}: {title}",
                       url_for("events.view", event_id=event.id))
        db.session.commit()
        return redirect(url_for("events.view", event_id=event.id))

    form = {"group_id": request.args.get("group_id", type=int)}
    return render_template("event_new.html", form=form, groups=my_groups)


def get_visible_event(event_id):
    event = db.get_or_404(Event, event_id)
    if not event.visible_to(current_user):
        abort(404)
    return event


@bp.route("/<int:event_id>")
@login_required
def view(event_id):
    event = get_visible_event(event_id)
    thank_url = None
    if drafts.can_thank(current_user, event):
        group = drafts.thank_page_group(current_user, event)
        thank_url = (url_for("groups.view", slug=group.slug, thank=event.id) if group
                     else url_for("main.feed", thank=event.id))
    return render_template("event.html", event=event, thank_url=thank_url)


@bp.route("/<int:event_id>/rsvp", methods=["POST"])
@login_required
def rsvp(event_id):
    event = get_visible_event(event_id)
    status = request.form.get("status")
    existing = RSVP.query.filter_by(event_id=event.id, user_id=current_user.id).first()
    if status not in ("going", "interested") or (existing and existing.status == status):
        if existing:
            db.session.delete(existing)  # pressing your current choice again clears it
    elif existing:
        existing.status = status
    else:
        db.session.add(RSVP(event_id=event.id, user_id=current_user.id, status=status))
        if status == "going":
            notify(event.created_by, current_user, f"{current_user.display_name} is going to {event.title}.",
                   url_for("events.view", event_id=event.id))
    db.session.commit()
    return redirect(url_for("events.view", event_id=event.id))


@bp.route("/<int:event_id>/delete", methods=["POST"])
@login_required
def delete(event_id):
    event = db.get_or_404(Event, event_id)
    if event.created_by != current_user.id and not current_user.is_admin:
        abort(403)
    db.session.delete(event)
    db.session.commit()
    flash("Deleted.", "success")
    return redirect(url_for("events.index"))
