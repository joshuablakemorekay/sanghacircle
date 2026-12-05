"""Database tables for SanghaCircle.

Each class below is one table. SQLAlchemy turns them into SQL for us, so we
never write CREATE TABLE by hand.
"""
from datetime import datetime, timezone

from flask_login import UserMixin
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import or_
from sqlalchemy.orm import selectinload
from werkzeug.security import check_password_hash, generate_password_hash

db = SQLAlchemy()


def now():
    """Current time in UTC, without a timezone attached (SQLite can't store one)."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


# Everyone is welcome; the role just tells others who you are.
ROLES = {
    "monk": "Monk",
    "nun": "Nun",
    "novice": "Novice",
    "laywoman": "Laywoman",
    "layman": "Layman",
    "friend": "Friend of the Sangha",
}
MONASTIC_ROLES = {"monk", "nun", "novice"}

# The only traditions a member can pick, grouped for the dropdown. Kept as a
# fixed list so profiles stay meaningful and searchable. To add one, add it here.
# For now SanghaCircle starts with the Theravada world only; Mahayana and
# Vajrayana can be added back here later.
TRADITIONS = [
    ("Forest traditions", [
        "Thai Forest Tradition",
        "Sri Lankan Forest Tradition",
        "Burmese Forest Tradition",
    ]),
    ("Theravada", [
        "Theravada – Thai",
        "Theravada – Sri Lankan",
        "Theravada – Burmese",
        "Theravada – Cambodian",
        "Theravada – Lao",
        "Theravada – other",
    ]),
]
TRADITION_NAMES = {name for _, names in TRADITIONS for name in names}


def valid_tradition(value):
    """Keep a tradition only if it's one from the list; anything else becomes blank."""
    return value if value in TRADITION_NAMES else ""


# Our version of Facebook's reactions.
REACTIONS = {
    "sadhu": ("🙏", "Sādhu"),
    "metta": ("💛", "Mettā"),
    "anumodana": ("🪷", "Anumodanā"),
}

GROUP_KINDS = {
    "monastery": "Monastery / Vihara",
    "tradition": "Tradition",
    "interest": "Interest",
    # One shared, private space where the people who look after each temple can
    # meet, share needs and plan together (see temple_contacts_group below).
    "contacts": "Temple contacts",
}
CONTACTS_SLUG = "temple-contacts"

EVENT_KINDS = {
    "event": "Event",
    "retreat": "Retreat",
    "dana": "Dana need",
    "offer": "Offer of help",
    "notice": "Notice",
}
# Kinds that can be posted without a date.
UNDATED_KINDS = {"notice", "offer"}


class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(255), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    display_name = db.Column(db.String(120), nullable=False)
    role = db.Column(db.String(20), nullable=False, default="friend")
    tradition = db.Column(db.String(120), default="")
    # Home monastery: one of the site's approved monastery groups.
    monastery_id = db.Column(db.Integer)
    location = db.Column(db.String(120), default="")
    bio = db.Column(db.Text, default="")
    vassa = db.Column(db.Integer)  # rains retreats completed (monastics only)
    is_admin = db.Column(db.Boolean, default=False)
    # pending = waiting for an admin, active = can use the site, suspended = blocked
    status = db.Column(db.String(20), nullable=False, default="pending")
    created_at = db.Column(db.DateTime, default=now)
    # When they ticked the privacy consent box. The law asks us to be able to
    # show that someone explicitly agreed before we held data about their religion.
    consented_at = db.Column(db.DateTime)
    # Goes up by one each time the password changes. It is part of the login
    # cookie, so a new password signs out every other device.
    session_version = db.Column(db.Integer, nullable=False, default=0, server_default="0")
    # Anyone can say they're a monk, nun or novice, but the site only treats them
    # as one (badge, monastics-only groups) once an admin or their temple's admin
    # has confirmed it. This stops people pretending to be monastics.
    monastic_confirmed = db.Column(db.Boolean, nullable=False, default=False, server_default=db.false())
    # Which Photo rows are their profile picture and cover photo (blank = none).
    # Kept here so showing an avatar never needs an extra query. A new upload
    # gets a new id, so browsers can keep each picture cached forever.
    avatar_id = db.Column(db.Integer)
    cover_id = db.Column(db.Integer)

    memberships = db.relationship("GroupMember", back_populates="user", cascade="all, delete-orphan")
    # No database-level foreign key here: user and group already point at each
    # other (group.created_by), and a second link both ways makes a loop.
    monastery = db.relationship("Group", primaryjoin="foreign(User.monastery_id) == Group.id",
                                viewonly=True)

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)
        # Here rather than in each route, so nothing that sets a password can
        # forget to sign the old sessions out.
        self.session_version = (self.session_version or 0) + 1

    def get_id(self):
        # What Flask-Login stores in the cookie: "<user id>:<session version>".
        return f"{self.id}:{self.session_version or 0}"

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

    @property
    def is_active(self):
        # Flask-Login refuses to log in users whose is_active is False.
        return self.status == "active"

    @property
    def says_monastic(self):
        """They chose monk, nun or novice, whether or not anyone has confirmed it yet."""
        return self.role in MONASTIC_ROLES

    @property
    def is_monastic(self):
        """A confirmed monastic: the only kind the site treats as ordained."""
        return self.says_monastic and bool(self.monastic_confirmed)

    @property
    def awaiting_monastic_check(self):
        return self.says_monastic and not self.monastic_confirmed

    @property
    def role_label(self):
        label = ROLES.get(self.role, "Member")
        return f"{label} (not yet confirmed)" if self.awaiting_monastic_check else label

    def can_manage(self, group):
        """Site admins manage every temple; a temple admin manages their own one."""
        if group is None or self.status != "active":
            return False
        return self.is_admin or (group.kind == "monastery" and group.approved
                                 and group.is_group_admin(self))

    def managed_temples(self):
        """The approved monastery groups this person is an admin of."""
        return [m.group for m in self.memberships
                if m.role == "admin" and m.group.kind == "monastery" and m.group.approved]

    @property
    def initials(self):
        parts = self.display_name.split()
        return "".join(p[0] for p in parts[:2]).upper() or "?"

    def group_ids(self):
        return {m.group_id for m in self.memberships}


class Connection(db.Model):
    """A friend request. Once accepted, the two people are in each other's circle."""
    id = db.Column(db.Integer, primary_key=True)
    requester_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    addressee_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    status = db.Column(db.String(20), nullable=False, default="pending")
    created_at = db.Column(db.DateTime, default=now)

    requester = db.relationship("User", foreign_keys=[requester_id])
    addressee = db.relationship("User", foreign_keys=[addressee_id])


def connection_between(a_id, b_id):
    return Connection.query.filter(
        or_(
            (Connection.requester_id == a_id) & (Connection.addressee_id == b_id),
            (Connection.requester_id == b_id) & (Connection.addressee_id == a_id),
        )
    ).first()


class Block(db.Model):
    """One member blocking another. It works both ways: neither sees the other's
    posts, comments or profile, and they can't connect, message or notify each other.
    The blocked person isn't told."""
    id = db.Column(db.Integer, primary_key=True)
    blocker_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    blocked_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    created_at = db.Column(db.DateTime, default=now)

    blocked = db.relationship("User", foreign_keys=[blocked_id])

    __table_args__ = (db.UniqueConstraint("blocker_id", "blocked_id"),)


def hidden_ids(user_id):
    """Everyone this member has blocked, plus everyone who has blocked them."""
    rows = Block.query.filter(or_(Block.blocker_id == user_id, Block.blocked_id == user_id)).all()
    return {r.blocked_id if r.blocker_id == user_id else r.blocker_id for r in rows}


def blocked_between(a_id, b_id):
    return Block.query.filter(or_(
        (Block.blocker_id == a_id) & (Block.blocked_id == b_id),
        (Block.blocker_id == b_id) & (Block.blocked_id == a_id),
    )).first() is not None


def connected_ids(user_id):
    """IDs of everyone in this user's circle."""
    rows = Connection.query.filter(
        Connection.status == "accepted",
        or_(Connection.requester_id == user_id, Connection.addressee_id == user_id),
    ).all()
    return {r.addressee_id if r.requester_id == user_id else r.requester_id for r in rows}


class Group(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    slug = db.Column(db.String(140), unique=True, nullable=False)
    description = db.Column(db.Text, default="")
    kind = db.Column(db.String(20), nullable=False, default="interest")
    # A space for ordained people only: only monks, nuns and novices can join.
    monastics_only = db.Column(db.Boolean, default=False)
    # Monastery groups started by members wait for an admin before anyone else sees them.
    approved = db.Column(db.Boolean, nullable=False, default=True)
    created_by = db.Column(db.Integer, db.ForeignKey("user.id"))
    created_at = db.Column(db.DateTime, default=now)
    # A temple's own note about the outside organisations it works with.
    neighbours = db.Column(db.Text, default="")

    members = db.relationship("GroupMember", back_populates="group", cascade="all, delete-orphan")

    @property
    def kind_label(self):
        return GROUP_KINDS.get(self.kind, "Group")

    def is_member(self, user):
        return any(m.user_id == user.id for m in self.members)

    def is_group_admin(self, user):
        return any(m.user_id == user.id and m.role == "admin" for m in self.members)

    def can_join(self, user):
        if self.kind == "contacts":
            return user.is_admin or bool(user.managed_temples())
        return user.is_monastic or not self.monastics_only

    def content_visible_to(self, user):
        if self.kind == "contacts":
            # Only people who still look after a temple; stepping down closes it.
            return self.is_member(user) and self.can_join(user)
        return self.is_member(user) or not self.monastics_only

    def listed_for(self, user):
        """Unapproved groups are only seen by the person who asked for them and admins."""
        if self.kind == "contacts":
            return self.can_join(user) or self.is_member(user)
        return self.approved or user.is_admin or self.created_by == user.id


def temple_contacts_group():
    """The shared space for temple contacts, made the first time anyone needs it."""
    group = Group.query.filter_by(slug=CONTACTS_SLUG).first()
    if group is None:
        group = Group(name="Temple contacts", slug=CONTACTS_SLUG, kind="contacts", approved=True,
                      description="A private space for the people who look after each temple: "
                                  "share what your temple needs and can offer, plan things together, "
                                  "and help each other.")
        db.session.add(group)
        db.session.commit()
    return group


def approved_monasteries():
    return Group.query.filter_by(kind="monastery", approved=True).order_by(Group.name).all()


def find_monastery(name):
    """The approved monastery group with exactly this name (any capitalisation), or None."""
    name = (name or "").strip()
    if not name:
        return None
    return Group.query.filter(Group.kind == "monastery", Group.approved.is_(True),
                              db.func.lower(Group.name) == name.lower()).first()


def set_home_monastery(user, group):
    """Make this group the user's home monastery and, if they can, join them to it."""
    user.monastery_id = group.id if group else None
    if group and user.status == "active" and group.can_join(user) and not group.is_member(user):
        db.session.add(GroupMember(group_id=group.id, user_id=user.id))


class GroupMember(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    group_id = db.Column(db.Integer, db.ForeignKey("group.id"), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    role = db.Column(db.String(20), default="member")  # admin or member
    joined_at = db.Column(db.DateTime, default=now)

    group = db.relationship("Group", back_populates="members")
    user = db.relationship("User", back_populates="memberships")

    __table_args__ = (db.UniqueConstraint("group_id", "user_id"),)


class Post(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    author_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    group_id = db.Column(db.Integer, db.ForeignKey("group.id"))
    body = db.Column(db.Text, nullable=False)
    # everyone = any member can see it; circle = only your connections
    visibility = db.Column(db.String(20), nullable=False, default="everyone")
    created_at = db.Column(db.DateTime, default=now)
    # Anumodanā from one temple to another: the temple this post thanks.
    thanks_to_id = db.Column(db.Integer, db.ForeignKey("group.id"))

    author = db.relationship("User")
    group = db.relationship("Group", foreign_keys=[group_id])
    thanks_to = db.relationship("Group", foreign_keys=[thanks_to_id])
    comments = db.relationship("Comment", back_populates="post", cascade="all, delete-orphan",
                               order_by="Comment.created_at")
    reactions = db.relationship("Reaction", cascade="all, delete-orphan")

    def reaction_counts(self):
        counts = {k: 0 for k in REACTIONS}
        for r in self.reactions:
            counts[r.kind] = counts.get(r.kind, 0) + 1
        return counts

    def reaction_of(self, user):
        return next((r.kind for r in self.reactions if r.user_id == user.id), None)


def with_post_details(query):
    """Fetch everything a post card shows (author, group, comments and their
    authors, reactions) in a few batched queries, instead of the page asking the
    database again for every post as it draws it."""
    return query.options(
        selectinload(Post.author),
        selectinload(Post.group),
        selectinload(Post.thanks_to),
        selectinload(Post.comments).selectinload(Comment.author),
        selectinload(Post.reactions),
    )


def can_view_post(user, post):
    if post.author_id != user.id and blocked_between(user.id, post.author_id):
        return False
    if post.group_id:
        return post.group.content_visible_to(user)
    if post.visibility == "everyone" or post.author_id == user.id:
        return True
    return post.author_id in connected_ids(user.id)


class Comment(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    post_id = db.Column(db.Integer, db.ForeignKey("post.id"), nullable=False)
    author_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    body = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, default=now)

    post = db.relationship("Post", back_populates="comments")
    author = db.relationship("User")


class Reaction(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    post_id = db.Column(db.Integer, db.ForeignKey("post.id"), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    kind = db.Column(db.String(20), nullable=False)

    __table_args__ = (db.UniqueConstraint("post_id", "user_id"),)


class Event(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(160), nullable=False)
    kind = db.Column(db.String(20), nullable=False, default="event")
    description = db.Column(db.Text, default="")
    starts_at = db.Column(db.DateTime)  # notices can leave this empty
    location = db.Column(db.String(200), default="")
    group_id = db.Column(db.Integer, db.ForeignKey("group.id"))
    # A second temple hosting the event together with the first.
    cohost_group_id = db.Column(db.Integer, db.ForeignKey("group.id"))
    created_by = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    created_at = db.Column(db.DateTime, default=now)

    creator = db.relationship("User")
    group = db.relationship("Group", foreign_keys=[group_id])
    cohost = db.relationship("Group", foreign_keys=[cohost_group_id])
    rsvps = db.relationship("RSVP", cascade="all, delete-orphan")

    @property
    def kind_label(self):
        return EVENT_KINDS.get(self.kind, "Event")

    def visible_to(self, user):
        return self.group is None or self.group.content_visible_to(user)

    def rsvp_of(self, user):
        return next((r.status for r in self.rsvps if r.user_id == user.id), None)

    def count(self, status):
        return sum(1 for r in self.rsvps if r.status == status)


class RSVP(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    event_id = db.Column(db.Integer, db.ForeignKey("event.id"), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    status = db.Column(db.String(20), nullable=False)  # going or interested

    user = db.relationship("User")

    __table_args__ = (db.UniqueConstraint("event_id", "user_id"),)


class Message(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    sender_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    recipient_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    body = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, default=now)
    read_at = db.Column(db.DateTime)

    sender = db.relationship("User", foreign_keys=[sender_id])
    recipient = db.relationship("User", foreign_keys=[recipient_id])


class Notification(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    actor_id = db.Column(db.Integer, db.ForeignKey("user.id"))
    text = db.Column(db.String(255), nullable=False)
    link = db.Column(db.String(255), default="/")
    is_read = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=now)

    actor = db.relationship("User", foreign_keys=[actor_id])


def notify(user_id, actor, text, link):
    """Queue a notification. Nobody is notified about their own actions, or by
    someone they've blocked (or who has blocked them)."""
    if actor and (user_id == actor.id or blocked_between(user_id, actor.id)):
        return
    db.session.add(Notification(user_id=user_id, actor_id=actor.id if actor else None,
                                text=text, link=link))


def erase_user(user):
    """Delete a member and everything they've put on the site, for a deletion request."""
    uid = user.id
    for post in Post.query.filter_by(author_id=uid).all():
        db.session.delete(post)  # also removes its comments and reactions
    for model, column in ((Comment, "author_id"), (Reaction, "user_id"), (RSVP, "user_id"),
                          (Message, "sender_id"), (Message, "recipient_id"),
                          (Notification, "user_id"), (Notification, "actor_id"),
                          (Connection, "requester_id"), (Connection, "addressee_id"),
                          (Block, "blocker_id"), (Block, "blocked_id"),
                          (GroupMember, "user_id"), (Report, "reporter_id"), (Photo, "user_id")):
        model.query.filter(getattr(model, column) == uid).delete(synchronize_session=False)
    for event in Event.query.filter_by(created_by=uid).all():
        db.session.delete(event)
    Group.query.filter_by(created_by=uid).update({"created_by": None})
    InviteCode.query.filter_by(created_by=uid).update({"created_by": None})
    Report.query.filter_by(target_type="user", target_id=uid).delete()
    db.session.delete(user)


class Photo(db.Model):
    """A member's profile picture or cover photo, already shrunk to a small JPEG.

    Kept in the database because Render's free plan forgets uploaded files
    whenever the app restarts.
    """
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    kind = db.Column(db.String(10), nullable=False)  # avatar or cover
    data = db.Column(db.LargeBinary, nullable=False)
    created_at = db.Column(db.DateTime, default=now)


def clear_photo(user, kind):
    """Remove a member's avatar or cover photo, if they have one."""
    column = f"{kind}_id"
    if getattr(user, column):
        Photo.query.filter_by(id=getattr(user, column)).delete()
        setattr(user, column, None)


class InviteCode(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(40), unique=True, nullable=False)
    note = db.Column(db.String(160), default="")  # e.g. "For Wat Pah Nanachat"
    # A temple's own code: people who join with it get that temple as their home.
    group_id = db.Column(db.Integer, db.ForeignKey("group.id"))
    group = db.relationship("Group")
    uses_left = db.Column(db.Integer, nullable=False, default=1)
    created_by = db.Column(db.Integer, db.ForeignKey("user.id"))
    created_at = db.Column(db.DateTime, default=now)


class Report(db.Model):
    """A member flagging a post, comment or person for an admin to look at."""
    id = db.Column(db.Integer, primary_key=True)
    reporter_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    target_type = db.Column(db.String(20), nullable=False)  # post, comment or user
    target_id = db.Column(db.Integer, nullable=False)
    reason = db.Column(db.Text, nullable=False)
    resolved = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=now)

    reporter = db.relationship("User")
