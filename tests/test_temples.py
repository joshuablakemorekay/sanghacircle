"""Tests for running SanghaCircle across many temples: temple admins, each
temple's own invite codes, and confirming who really is a monk, nun or novice.
Run with: .\\.venv\\Scripts\\python.exe -m pytest"""
from models import Group, GroupMember, InviteCode, User, db
from tests.test_app import app, client, login, make_user, register  # noqa: F401  (pytest fixtures)
from tests.test_safety import outbox, switch_to  # noqa: F401


def make_temple(name="Wat Example", admin=None):
    temple = Group(name=name, slug=name.lower().replace(" ", "-"), kind="monastery", approved=True)
    db.session.add(temple)
    db.session.flush()
    if admin:
        db.session.add(GroupMember(group_id=temple.id, user_id=admin.id, role="admin"))
    db.session.commit()
    return temple


# ---------- Confirming monastics ----------

def test_a_new_monk_is_shown_as_unconfirmed_until_checked(client, outbox):
    admin = make_user("Admin", admin=True)
    db.session.add(InviteCode(code="WELCOME", uses_left=5))
    db.session.commit()
    register(client, role="monk", invite_code="WELCOME")
    monk = User.query.filter_by(email="new@example.com").one()
    assert not monk.is_monastic and monk.role_label == "Monk (not yet confirmed)"
    assert any("confirm a new monastic" in e["subject"] for e in outbox)

    switch_to(client, admin)
    assert b"New Person" in client.get("/admin/").data
    client.post(f"/admin/users/{monk.id}/confirm")
    monk = db.session.get(User, monk.id)
    assert monk.is_monastic and monk.role_label == "Monk"


def test_an_unconfirmed_monk_cannot_join_a_monastics_only_group(client):
    group = Group(name="Bhikkhu Sangha", slug="bhikkhu-sangha", kind="tradition", monastics_only=True)
    db.session.add(group)
    db.session.commit()
    login(client, make_user("Pretender", role="monk", confirmed=False))
    client.post("/groups/bhikkhu-sangha/join")
    assert GroupMember.query.count() == 0


def test_changing_role_needs_a_fresh_confirmation(client):
    monk = make_user("Bhante", role="monk")
    login(client, monk)
    client.post("/profile/edit", data={"display_name": "Bhante", "role": "nun"})
    assert not db.session.get(User, monk.id).is_monastic


# ---------- Temple invite codes ----------

def test_a_temple_code_makes_that_temple_your_home(client):
    make_user("Admin", admin=True)
    temple = make_temple()
    db.session.add(InviteCode(code="WATCODE", uses_left=5, group_id=temple.id))
    db.session.commit()
    register(client, invite_code="WATCODE")
    person = User.query.filter_by(email="new@example.com").one()
    assert person.status == "active" and person.monastery_id == temple.id
    assert temple.is_member(person)


def test_site_admin_can_make_a_code_for_a_temple(client):
    admin = make_user("Admin", admin=True)
    temple = make_temple()
    login(client, admin)
    client.post("/admin/invites", data={"uses": "20", "group_id": temple.id})
    assert InviteCode.query.one().group_id == temple.id


# ---------- Temple admins ----------

def test_temple_admin_lets_in_their_own_people_only(client):
    make_user("Admin", admin=True)
    abbot = make_user("Abbot", role="monk")
    temple = make_temple(admin=abbot)
    other = make_temple("Other Wat")
    ours = make_user("Ours", status="pending")
    ours.monastery_id = temple.id
    theirs = make_user("Theirs", status="pending")
    theirs.monastery_id = other.id
    db.session.commit()

    login(client, abbot)
    page = client.get(f"/groups/{temple.slug}/manage").data
    assert b"Ours" in page and b"Theirs" not in page
    client.post(f"/groups/{temple.slug}/manage/people/{ours.id}/approve")
    assert db.session.get(User, ours.id).status == "active"
    assert temple.is_member(db.session.get(User, ours.id))

    response = client.post(f"/groups/{temple.slug}/manage/people/{theirs.id}/approve")
    assert response.status_code == 403
    assert db.session.get(User, theirs.id).status == "pending"


def test_temple_admin_confirms_their_monks_but_not_themselves(client):
    abbot = make_user("Abbot", role="monk", confirmed=False)
    temple = make_temple(admin=abbot)
    novice = make_user("Novice", role="novice", confirmed=False)
    abbot.monastery_id = novice.monastery_id = temple.id
    db.session.commit()

    login(client, abbot)
    page = client.get(f"/groups/{temple.slug}/manage").data
    assert b"Novice" in page and b"aren't confirmed yet yourself" in page
    assert f"/people/{abbot.id}/confirm".encode() not in page  # no button to confirm yourself
    client.post(f"/groups/{temple.slug}/manage/people/{novice.id}/confirm")
    assert db.session.get(User, novice.id).is_monastic
    assert client.post(f"/groups/{temple.slug}/manage/people/{abbot.id}/confirm").status_code == 403
    assert not db.session.get(User, abbot.id).is_monastic


def test_temple_admin_makes_codes_for_their_temple(client):
    abbot = make_user("Abbot")
    temple = make_temple(admin=abbot)
    login(client, abbot)
    client.post(f"/groups/{temple.slug}/manage/invites", data={"uses": "30"})
    code = InviteCode.query.one()
    assert code.group_id == temple.id and code.uses_left == 30


def test_ordinary_members_cannot_open_the_temple_admin_page(client):
    temple = make_temple(admin=make_user("Abbot"))
    member = make_user("Member")
    db.session.add(GroupMember(group_id=temple.id, user_id=member.id))
    db.session.commit()
    login(client, member)
    assert client.get(f"/groups/{temple.slug}/manage").status_code == 403
    assert client.post(f"/groups/{temple.slug}/manage/invites").status_code == 403


def test_an_unapproved_temple_has_no_admin_page(client):
    asker = make_user("Asker")
    temple = make_temple(admin=asker)
    temple.approved = False
    db.session.commit()
    login(client, asker)
    assert client.get(f"/groups/{temple.slug}/manage").status_code == 404


def test_site_admin_appoints_a_temple_admin(client):
    admin = make_user("Admin", admin=True)
    temple = make_temple()
    helper = make_user("Helper")
    db.session.add(GroupMember(group_id=temple.id, user_id=helper.id))
    db.session.commit()
    login(client, admin)
    client.post(f"/groups/{temple.slug}/members/{helper.id}/promote")
    assert helper.can_manage(temple)


def test_join_request_for_a_temple_emails_its_admins(client, outbox):
    make_user("Admin", admin=True)
    abbot = make_user("Abbot")
    make_temple(admin=abbot)
    register(client, monastery="Wat Example")
    assert abbot.email in [e["to"] for e in outbox]
    assert any("/groups/wat-example/manage" in e["text"] for e in outbox)


# ---------- Temples helping temples ----------

def test_another_temples_dana_need_is_shown_at_the_top(client):
    from datetime import timedelta
    from models import Event, now
    me = make_user("Me")
    home = make_temple("Home Wat")
    other = make_temple("Other Wat")
    db.session.add(GroupMember(group_id=home.id, user_id=me.id))
    soon = now() + timedelta(days=3)
    db.session.add_all([
        Event(title="Helpers for their Kathina", kind="dana", starts_at=soon, group_id=other.id, created_by=me.id),
        Event(title="Helpers for our Kathina", kind="dana", starts_at=soon, group_id=home.id, created_by=me.id),
    ])
    db.session.commit()
    login(client, me)
    page = client.get("/events/").data.decode()
    assert "Between temples: needs and offers" in page
    top, rest = page.split("<h2>Coming up</h2>")
    assert "Helpers for their Kathina" in top and "Helpers for our Kathina" not in top
    assert "Helpers for our Kathina" in rest and "Helpers for their Kathina" not in rest


def test_temple_page_names_who_to_contact(client):
    abbot = make_user("Abbot", role="monk")
    temple = make_temple(admin=abbot)
    login(client, make_user("Visitor"))
    page = client.get(f"/groups/{temple.slug}").data.decode()
    assert "Who to contact" in page and "Abbot" in page.split("Who to contact")[1].split("Members")[0]


# ---------- Community reflection and thank-yous ----------

def test_temple_admin_can_start_a_community_reflection(client):
    abbot = make_user("Abbot", role="monk")
    temple = make_temple(admin=abbot)
    login(client, abbot)
    page = client.get(f"/groups/{temple.slug}").data.decode()
    assert "Start a community reflection" in page
    page = client.get(f"/groups/{temple.slug}?write=reflection").data.decode()
    assert "In the spirit of Pavāraṇā" in page


def test_ordinary_member_gets_no_reflection_draft(client):
    member = make_user("Member")
    temple = make_temple(admin=make_user("Abbot", role="monk"))
    db.session.add(GroupMember(group_id=temple.id, user_id=member.id))
    db.session.commit()
    login(client, member)
    page = client.get(f"/groups/{temple.slug}?write=reflection").data.decode()
    assert "Start a community reflection" not in page and "Pavāraṇā" not in page


def make_event(temple, creator, days_ago):
    from datetime import timedelta
    from models import Event, now
    event = Event(title="Kathina", kind="event", starts_at=now() - timedelta(days=days_ago),
                  group_id=temple.id, created_by=creator.id)
    db.session.add(event)
    db.session.commit()
    return event


def test_thank_the_helpers_after_an_event(client):
    from models import RSVP
    abbot = make_user("Abbot", role="monk")
    temple = make_temple(admin=abbot)
    helper = make_user("Helper")
    event = make_event(temple, abbot, days_ago=1)
    db.session.add(RSVP(event_id=event.id, user_id=helper.id, status="going"))
    db.session.commit()
    login(client, abbot)
    page = client.get(f"/events/{event.id}").data.decode()
    assert "Thank the helpers" in page
    page = client.get(f"/groups/{temple.slug}?thank={event.id}").data.decode()
    assert "Thank you to everyone who came to Kathina: Helper." in page


def test_no_thank_you_before_the_event_or_for_others(client):
    abbot = make_user("Abbot", role="monk")
    temple = make_temple(admin=abbot)
    future = make_event(temple, abbot, days_ago=-3)
    login(client, abbot)
    assert "Thank the helpers" not in client.get(f"/events/{future.id}").data.decode()
    past = make_event(temple, abbot, days_ago=1)
    switch_to(client, make_user("Stranger"))
    assert "Thank the helpers" not in client.get(f"/events/{past.id}").data.decode()
    assert "Thank you to everyone" not in client.get(f"/?thank={past.id}").data.decode()
