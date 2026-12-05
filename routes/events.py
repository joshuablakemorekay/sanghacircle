"""Events and notices: retreats, Kathina, ordinations, dana needs."""
from datetime import datetime

from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from models import EVENT_KINDS, RSVP, UNDATED_KINDS, Event, Group, approved_monasteries, db, now, notify
import drafts
from routes import clean

bp = Blueprint("events", __name__, url_prefix="/events")


@bp.route("/")
@login_required
def index():
    upcoming = Event.query.filter(Event.starts_at >= now()).order_by(Event.starts_at).all()
    notices = Event.query.filter(Event.starts_at.is_(None)).order_by(Event.created_at.desc()).all()
    upcoming = [e for e in upcoming if e.visible_to(current_user)]
    notices = [e for e in notices if e.visible_to(current_user)]
    # Temples helping temples: needs and offers from temples you don't belong to
    # go at the top, so one community can see when another needs a hand, or has
    # one to give.
    mine = current_user.group_ids()

    def from_another_temple(e):
        return (e.kind in ("dana", "offer") and e.group is not None and e.group.kind == "monastery"
                and e.group_id not in mine and e.cohost_group_id not in mine)
    between = [e for e in upcoming + notices if from_another_temple(e)]
    return render_template(
        "events.html",
        between=between,
        upcoming=[e for e in upcoming if e not in between],
        notices=[e for e in notices if e not in between],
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
        elif kind not in UNDATED_KINDS and not starts_at:
            error = "Events need a date and time. (Notices and offers don't.)"

        group_id = f.get("group_id", type=int)
        if group_id and group_id not in current_user.group_ids():
            abort(403)
        group = db.session.get(Group, group_id) if group_id else None

        # Hosting together: two temples share one event. Only for a temple event
        # everyone can see, and the partner must be a different, approved temple.
        cohost = None
        cohost_id = f.get("cohost_group_id", type=int)
        if cohost_id and not error:
            cohost = db.session.get(Group, cohost_id)
            if (cohost is None or cohost.kind != "monastery" or not cohost.approved or group is None
                    or group.kind != "monastery" or group.monastics_only or cohost.id == group.id):
                error = "To host together, share the event in your temple's group and pick a different temple."

        if error:
            flash(error, "error")
            return render_template("event_new.html", form=f, groups=my_groups,
                                   temples=approved_monasteries()), 400

        event = Event(title=title, kind=kind, starts_at=None if kind == "notice" else starts_at,
                      description=clean(f.get("description"), 5000),
                      location=clean(f.get("location"), 200),
                      group_id=group_id or None, cohost_group_id=cohost.id if cohost else None,
                      created_by=current_user.id)
        db.session.add(event)
        db.session.flush()
        link = url_for("events.view", event_id=event.id)
        if group:
            for m in group.members:
                notify(m.user_id, current_user, f"New in {group.name}: {title}", link)
        if cohost:
            for m in cohost.members:
                if m.role == "admin":
                    notify(m.user_id, current_user,
                           f"{group.name} has named {cohost.name} as co-host of {title}.", link)
        db.session.commit()
        return redirect(url_for("events.view", event_id=event.id))

    form = {"group_id": request.args.get("group_id", type=int)}
    return render_template("event_new.html", form=form, groups=my_groups, temples=approved_monasteries())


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


@bp.route("/<int:event_id>/cohost/remove", methods=["POST"])
@login_required
def remove_cohost(event_id):
    """The co-host temple's admins can step back, as can whoever added the event."""
    event = get_visible_event(event_id)
    if event.cohost is None:
        abort(400)
    if not (event.created_by == current_user.id or current_user.can_manage(event.cohost)):
        abort(403)
    event.cohost_group_id = None
    db.session.commit()
    flash("This event is no longer shown as hosted together.", "success")
    return redirect(url_for("events.view", event_id=event.id))
