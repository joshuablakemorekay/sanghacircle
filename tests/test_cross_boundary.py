"""Tests for temples working with each other and with the wider world:
thanks between temples, offers of help, events hosted together, the private
Temple contacts space, and each temple's "Working with others" note.
Run with: .\\.venv\\Scripts\\python.exe -m pytest"""
from datetime import timedelta

from models import RSVP, Block, Event, Group, GroupMember, Notification, Post, db, now
from tests.test_app import app, client, login, make_user  # noqa: F401  (pytest fixtures)
from tests.test_safety import switch_to  # noqa: F401
from tests.test_temples import make_temple


def join(user, temple, role="member"):
    db.session.add(GroupMember(group_id=temple.id, user_id=user.id, role=role))
    db.session.commit()


# ---------- Thanking helpers names the temples they came from ----------

def test_thank_you_names_the_helpers_temples(client):
    abbot = make_user("Abbot", role="monk")
    home = make_temple("Home Wat", admin=abbot)
    friend_temple = make_temple("Friendly Wat")
    helper = make_user("Helper")
    helper.monastery_id = friend_temple.id
    event = Event(title="Kathina", kind="event", starts_at=now() - timedelta(days=1),
                  group_id=home.id, created_by=abbot.id)
    db.session.add(event)
    db.session.flush()
    db.session.add(RSVP(event_id=event.id, user_id=helper.id, status="going"))
    db.session.commit()
    login(client, abbot)
    page = client.get(f"/groups/{home.slug}?thank={event.id}").data.decode()
    assert "Special thanks to our friends from Friendly Wat." in page


# ---------- Anumodanā between temples ----------

def test_a_member_of_another_temple_can_thank_a_temple(client):
    abbot = make_user("Abbot", role="monk")
    temple = make_temple("Helpful Wat", admin=abbot)
    visitor = make_user("Visitor")
    visiting = make_temple("Visiting Wat")
    join(visitor, visiting)
    visitor.monastery_id = visiting.id  # their home temple
    db.session.commit()
    login(client, visitor)
    assert "Send Anumodanā" in client.get(f"/groups/{temple.slug}").data.decode()
    client.post(f"/groups/{temple.slug}/thank", data={"body": "Thank you for the helpers"})
    post = Post.query.one()
    assert post.thanks_to_id == temple.id and post.group_id is None
    assert Notification.query.filter_by(user_id=abbot.id).count() == 1
    page = client.get(f"/groups/{temple.slug}").data.decode()
    assert "Thank you for the helpers" in page and "from Visiting Wat" in page


def test_you_cannot_thank_your_own_temple(client):
    member = make_user("Member")
    temple = make_temple()
    join(member, temple)
    login(client, member)
    assert "Send Anumodanā" not in client.get(f"/groups/{temple.slug}").data.decode()
    assert client.post(f"/groups/{temple.slug}/thank", data={"body": "Us!"}).status_code == 403


def test_thanks_from_someone_you_blocked_are_hidden(client):
    temple = make_temple()
    thanker, reader = make_user("Thanker"), make_user("Reader")
    db.session.add(Post(author_id=thanker.id, body="Lovely retreat", thanks_to_id=temple.id))
    db.session.add(Block(blocker_id=reader.id, blocked_id=thanker.id))
    db.session.commit()
    login(client, reader)
    assert "Lovely retreat" not in client.get(f"/groups/{temple.slug}").data.decode()


# ---------- Offers of help ----------

def test_an_offer_needs_no_date_and_shows_for_other_temples(client):
    giver, other = make_user("Giver"), make_user("Other")
    giving_temple = make_temple("Giving Wat")
    join(giver, giving_temple)
    login(client, giver)
    client.post("/events/new", data={"title": "Spare robes", "kind": "offer", "group_id": giving_temple.id})
    event = Event.query.one()
    assert event.kind == "offer" and event.starts_at is None
    switch_to(client, other)
    top = client.get("/events/").data.decode().split("<h2>Coming up</h2>")[0]
    assert "Spare robes" in top and "Offer of help" in top


# ---------- Hosting together ----------

def test_two_temples_can_host_an_event_together(client):
    abbot = make_user("Abbot", role="monk")
    partner_abbot = make_user("Partner Abbot", role="monk")
    temple = make_temple("First Wat", admin=abbot)
    partner = make_temple("Second Wat", admin=partner_abbot)
    login(client, abbot)
    client.post("/events/new", data={"title": "Joint Wan Phra", "kind": "event",
                                      "starts_at": (now() + timedelta(days=5)).strftime("%Y-%m-%dT%H:%M"),
                                      "group_id": temple.id, "cohost_group_id": partner.id})
    event = Event.query.one()
    assert event.cohost_group_id == partner.id
    assert Notification.query.filter_by(user_id=partner_abbot.id).count() == 1
    switch_to(client, partner_abbot)
    assert "Joint Wan Phra" in client.get(f"/groups/{partner.slug}").data.decode()
    client.post(f"/events/{event.id}/cohost/remove")
    assert db.session.get(Event, event.id).cohost_group_id is None


def test_cannot_cohost_with_your_own_temple_or_without_one(client):
    abbot = make_user("Abbot", role="monk")
    temple = make_temple(admin=abbot)
    login(client, abbot)
    when = (now() + timedelta(days=5)).strftime("%Y-%m-%dT%H:%M")
    same = client.post("/events/new", data={"title": "x", "kind": "event", "starts_at": when,
                                             "group_id": temple.id, "cohost_group_id": temple.id})
    no_group = client.post("/events/new", data={"title": "y", "kind": "event", "starts_at": when,
                                                 "cohost_group_id": temple.id})
    assert same.status_code == 400 and no_group.status_code == 400
    assert Event.query.count() == 0


def test_a_stranger_cannot_remove_a_cohost(client):
    abbot = make_user("Abbot", role="monk")
    temple, partner = make_temple("First Wat", admin=abbot), make_temple("Second Wat")
    event = Event(title="Joint", kind="event", starts_at=now() + timedelta(days=2),
                  group_id=temple.id, cohost_group_id=partner.id, created_by=abbot.id)
    db.session.add(event)
    db.session.commit()
    login(client, make_user("Stranger"))
    assert client.post(f"/events/{event.id}/cohost/remove").status_code == 403


# ---------- Temple contacts ----------

def test_temple_admins_meet_in_temple_contacts(client):
    abbot = make_user("Abbot", role="monk")
    make_temple(admin=abbot)
    login(client, abbot)
    client.get("/groups/contacts")
    group = Group.query.filter_by(kind="contacts").one()
    client.post(f"/groups/{group.slug}/join")
    assert group.is_member(abbot)
    client.post("/post", data={"body": "We need cooks for Kathina", "group_id": group.id})
    assert "We need cooks for Kathina" in client.get(f"/groups/{group.slug}").data.decode()


def test_ordinary_members_cannot_join_or_read_temple_contacts(client):
    abbot = make_user("Abbot", role="monk")
    make_temple(admin=abbot)
    login(client, abbot)
    client.get("/groups/contacts")
    group = Group.query.filter_by(kind="contacts").one()
    client.post(f"/groups/{group.slug}/join")
    client.post("/post", data={"body": "Private planning", "group_id": group.id})

    member = make_user("Member")
    switch_to(client, member)
    assert client.get("/groups/contacts").status_code == 404
    client.post(f"/groups/{group.slug}/join")
    assert not group.is_member(member)
    assert "Private planning" not in client.get(f"/groups/{group.slug}").data.decode()
    assert "Temple contacts" not in client.get("/groups/").data.decode()


def test_nobody_can_make_a_second_contacts_group(client):
    login(client, make_user("Member"))
    client.post("/groups/new", data={"name": "Fake contacts", "kind": "contacts"})
    assert Group.query.filter_by(kind="contacts").count() == 0


# ---------- Working with others ----------

def test_temple_admin_writes_a_working_with_others_note(client):
    abbot = make_user("Abbot", role="monk")
    temple = make_temple(admin=abbot)
    login(client, abbot)
    client.post(f"/groups/{temple.slug}/manage/neighbours",
                data={"neighbours": "We host Songkran with the local Thai community."})
    page = client.get(f"/groups/{temple.slug}").data.decode()
    assert "Working with others" in page and "We host Songkran" in page

    switch_to(client, make_user("Member"))
    assert client.post(f"/groups/{temple.slug}/manage/neighbours",
                       data={"neighbours": "Hijacked"}).status_code == 403
