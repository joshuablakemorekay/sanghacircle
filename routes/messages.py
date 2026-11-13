"""Private one-to-one messages.

To keep the space safe, you can only message people in your circle, so nobody
can be cold-messaged by a stranger.
"""
from flask import Blueprint, abort, jsonify, redirect, render_template, request, url_for
from flask_login import current_user, login_required
from sqlalchemy import or_

from models import Message, User, connected_ids, db, hidden_ids, now
from routes import clean

bp = Blueprint("messages", __name__, url_prefix="/messages")


@bp.route("/")
@login_required
def inbox():
    recent = Message.query.filter(or_(Message.sender_id == current_user.id,
                                      Message.recipient_id == current_user.id)) \
        .order_by(Message.created_at.desc()).limit(500).all()
    # Keep only the newest message with each person.
    threads = {}
    hidden = hidden_ids(current_user.id)
    for m in recent:
        partner = m.recipient if m.sender_id == current_user.id else m.sender
        if partner.id in hidden:
            continue
        if partner.id not in threads:
            threads[partner.id] = {"partner": partner, "last": m, "unread": 0}
        if m.recipient_id == current_user.id and m.read_at is None:
            threads[partner.id]["unread"] += 1
    circle = User.query.filter(User.id.in_(connected_ids(current_user.id) or {0})) \
        .order_by(User.display_name).all()
    return render_template("inbox.html", threads=list(threads.values()), circle=circle)


def thread_query(partner_id):
    return Message.query.filter(or_(
        (Message.sender_id == current_user.id) & (Message.recipient_id == partner_id),
        (Message.sender_id == partner_id) & (Message.recipient_id == current_user.id),
    )).order_by(Message.id)


def mark_read(partner_id):
    Message.query.filter_by(sender_id=partner_id, recipient_id=current_user.id, read_at=None) \
        .update({"read_at": now()})
    db.session.commit()


@bp.route("/<int:user_id>", methods=["GET", "POST"])
@login_required
def thread(user_id):
    partner = db.get_or_404(User, user_id)
    in_circle = partner.id in connected_ids(current_user.id)
    if partner.id == current_user.id:
        abort(400)
    if partner.id in hidden_ids(current_user.id):
        abort(404)

    if request.method == "POST":
        if not in_circle:
            abort(403)
        body = clean(request.form.get("body"), 4000)
        if body:
            db.session.add(Message(sender_id=current_user.id, recipient_id=partner.id, body=body))
            db.session.commit()
        return redirect(url_for("messages.thread", user_id=partner.id))

    messages = thread_query(partner.id).all()
    if not messages and not in_circle:
        abort(404)
    mark_read(partner.id)
    return render_template("thread.html", partner=partner, messages=messages, in_circle=in_circle)


@bp.route("/<int:user_id>/since/<int:last_id>")
@login_required
def since(user_id, last_id):
    """New messages for the open chat window, fetched every few seconds."""
    if user_id in hidden_ids(current_user.id):
        return jsonify([])
    new = thread_query(user_id).filter(Message.id > last_id).all()
    if new:
        mark_read(user_id)
    return jsonify([{
        "id": m.id,
        "body": m.body,
        "mine": m.sender_id == current_user.id,
        "time": m.created_at.strftime("%H:%M"),
    } for m in new])
