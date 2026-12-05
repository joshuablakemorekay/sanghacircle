"""Ready-made words for the post box, so caring for the community is one click away.

Two kinds, both written by the person posting and editable before they press Post:
- a community reflection, in the spirit of Pavāraṇā (the end-of-rains invitation
  for feedback), which a temple's admins can start in their temple group
- a thank-you after an event, naming the people who said they were going
"""
from models import Event, Group, db, now

REFLECTION = (
    "Community reflection\n\n"
    "In the spirit of Pavāraṇā, we warmly invite everyone's thoughts on how our community is doing:\n\n"
    "1. What has gone well lately?\n"
    "2. What has been hard?\n"
    "3. What would you like us to change or try?\n\n"
    "Please reply in the comments, kindly and honestly. Every voice is welcome."
)


def can_thank(user, event):
    """After an event has happened, the person who added it or its temple's admins can thank the helpers."""
    if event.starts_at is None or event.starts_at > now() or not event.visible_to(user):
        return False
    return event.created_by == user.id or user.is_admin or (event.group is not None and user.can_manage(event.group))


def thank_you_text(event, author):
    going = [r.user for r in event.rsvps
             if r.status == "going" and r.user.status == "active" and r.user_id != author.id]
    text = f"Thank you to everyone who came to {event.title}"
    if going:
        text += ": " + ", ".join(u.display_name for u in going)
    text += "."
    # Name the other temples helpers came from, so the thanks reaches across temples too.
    hosts = {event.group_id, event.cohost_group_id}
    temple_ids = {u.monastery_id for u in going if u.monastery_id and u.monastery_id not in hosts}
    if temple_ids:
        names = [g.name for g in Group.query.filter(Group.id.in_(temple_ids), Group.approved.is_(True))
                 .order_by(Group.name)]
        if names:
            text += " Special thanks to our friends from " + _and_list(names) + "."
    return text + " Your help made it possible. Anumodanā!"


def _and_list(names):
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]


def draft_for(user, args, group=None):
    """The words to put in the post box on this page, or "" for an empty box.

    Only builds a draft when the person is allowed to post it here, so a link
    can't put words in the wrong place.
    """
    if args.get("write") == "reflection":
        if group is not None and group.kind == "monastery" and user.can_manage(group) and group.is_member(user):
            return REFLECTION
        return ""
    event_id = args.get("thank", type=int)
    if event_id:
        event = db.session.get(Event, event_id)
        if event and can_thank(user, event) and thank_page_group(user, event) == group:
            return thank_you_text(event, user)
    return ""


def thank_page_group(user, event):
    """Where the thank-you is posted: the event's own group if you're in it, otherwise your feed."""
    if event.group is not None and event.group.is_member(user):
        return event.group
    return None

