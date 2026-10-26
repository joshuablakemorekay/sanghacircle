"""Fill a local database with made-up demo members, groups, posts and events.

Run with:  .\\.venv\\Scripts\\python.exe seed.py
Every demo account's password is "password123". The admin is admin@example.com.
Refuses to run if the database already has members, so it can't touch real data.
"""
from datetime import timedelta

from app import create_app
from models import (Comment, Connection, Event, Group, GroupMember, Message, Post, Reaction, User,
                    db, now)

PEOPLE = [
    # email name, display name, role, monastery, tradition
    ("admin", "Site Admin", "friend", "", ""),
    ("anando", "Bhante Anando", "monk", "Riverside Forest Vihara", "Thai Forest Tradition"),
    ("sumana", "Sister Sumana", "nun", "", "Theravada – Sri Lankan"),
    ("dhammika", "Samanera Dhammika", "novice", "Riverside Forest Vihara", "Thai Forest Tradition"),
    ("sarah", "Sarah Jones", "laywoman", "Riverside Forest Vihara", "Theravada – Thai"),
    ("tom", "Tom Patel", "layman", "", "Still exploring"),
    ("lin", "Lin Chen", "friend", "", ""),
]


def main():
    app = create_app()
    with app.app_context():
        if User.query.count():
            print("The database already has members, so nothing was added.")
            return

        users = {}
        for key, name, role, monastery, tradition in PEOPLE:
            u = User(email=f"{key}@example.com", display_name=name, role=role, status="active",
                     tradition=tradition, is_admin=(key == "admin"),
                     vassa=12 if key == "anando" else (8 if key == "sumana" else None))
            u.set_password("password123")
            db.session.add(u)
            u.home = monastery  # remembered until the monastery group exists
            users[key] = u
        db.session.flush()

        for a, b in [("anando", "sarah"), ("anando", "dhammika"), ("sarah", "tom"),
                     ("sumana", "sarah"), ("tom", "lin"), ("anando", "sumana")]:
            db.session.add(Connection(requester_id=users[a].id, addressee_id=users[b].id, status="accepted"))
        db.session.add(Connection(requester_id=users["lin"].id, addressee_id=users["anando"].id))

        vihara = Group(name="Riverside Forest Vihara", slug="riverside-forest-vihara", kind="monastery",
                       description="News, dana needs and events from the vihara community.",
                       created_by=users["anando"].id)
        sangha = Group(name="UK Monastic Sangha", slug="uk-monastic-sangha", kind="tradition",
                       monastics_only=True, description="For ordained members to keep in touch.",
                       created_by=users["sumana"].id)
        meditators = Group(name="Beginners' Meditation", slug="beginners-meditation", kind="interest",
                           description="Questions and encouragement for people just starting out.",
                           created_by=users["tom"].id)
        db.session.add_all([vihara, sangha, meditators])
        db.session.flush()
        for u in users.values():
            if u.home == vihara.name:
                u.monastery_id = vihara.id
        for group, members in [(vihara, ["anando", "dhammika", "sarah", "tom"]),
                               (sangha, ["sumana", "anando", "dhammika"]),
                               (meditators, ["tom", "lin", "sarah"])]:
            for i, key in enumerate(members):
                db.session.add(GroupMember(group_id=group.id, user_id=users[key].id,
                                           role="admin" if i == 0 else "member"))

        t = now()
        posts = [
            Post(author_id=users["anando"].id, body="The rains retreat has begun. May everyone's practice go well this vassa. 🙏",
                 created_at=t - timedelta(hours=5)),
            Post(author_id=users["sarah"].id, group_id=vihara.id,
                 body="The kitchen is low on rice and cooking oil. If anyone can help before Sunday, thank you!",
                 created_at=t - timedelta(hours=3)),
            Post(author_id=users["sumana"].id, group_id=sangha.id,
                 body="Reminder: Uposatha falls on Thursday this fortnight.", created_at=t - timedelta(hours=2)),
            Post(author_id=users["lin"].id, group_id=meditators.id,
                 body="First time sitting for 20 minutes without getting up. Small steps!",
                 created_at=t - timedelta(minutes=40)),
        ]
        db.session.add_all(posts)
        db.session.flush()
        db.session.add_all([
            Reaction(post_id=posts[0].id, user_id=users["sarah"].id, kind="sadhu"),
            Reaction(post_id=posts[0].id, user_id=users["tom"].id, kind="anumodana"),
            Reaction(post_id=posts[3].id, user_id=users["tom"].id, kind="metta"),
            Comment(post_id=posts[0].id, author_id=users["sarah"].id, body="Sādhu, Bhante."),
            Comment(post_id=posts[1].id, author_id=users["tom"].id, body="I'll bring some on Saturday."),
        ])

        db.session.add_all([
            Event(title="Kathina Ceremony", kind="event", starts_at=(t + timedelta(days=12)).replace(hour=10, minute=0),
                  location="Riverside Forest Vihara", group_id=vihara.id, created_by=users["anando"].id,
                  description="Offering of the Kathina cloth. Lunch offered at 11am. Everyone welcome."),
            Event(title="Weekend Meditation Retreat", kind="retreat", starts_at=(t + timedelta(days=20)).replace(hour=18, minute=0),
                  location="Hillside Nunnery", created_by=users["sumana"].id,
                  description="Friday evening to Sunday afternoon. Please book a place."),
            Event(title="Winter blankets needed", kind="notice", created_by=users["sarah"].id,
                  description="The vihara would welcome warm blankets for guests this winter."),
        ])

        db.session.add_all([
            Message(sender_id=users["sarah"].id, recipient_id=users["anando"].id,
                    body="Bhante, would Saturday morning suit for the house blessing?", created_at=t - timedelta(hours=1)),
            Message(sender_id=users["anando"].id, recipient_id=users["sarah"].id,
                    body="Saturday at 9 is good. I'll come with Samanera Dhammika.", created_at=t - timedelta(minutes=30)),
        ])
        db.session.commit()
        print("Demo data added. Log in as anando@example.com / password123")


if __name__ == "__main__":
    main()
