"""Tests for the main rules of SanghaCircle. Run with: .\\.venv\\Scripts\\python.exe -m pytest"""
import pytest

from app import create_app
from models import Comment, Connection, Event, Group, GroupMember, InviteCode, Message, Notification, Post, User, db


@pytest.fixture
def app():
    app = create_app({
        "TESTING": True,
        "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:",
        "WTF_CSRF_ENABLED": False,
        "RATELIMIT_ENABLED": False,  # switched on only in the test that checks it
    })
    with app.app_context():
        yield app


@pytest.fixture
def client(app):
    return app.test_client()


def make_user(name, role="layman", status="active", admin=False, confirmed=True):
    # Monastics are made already confirmed unless a test says otherwise.
    user = User(email=f"{name.lower().replace(' ', '')}@example.com", display_name=name,
                role=role, status=status, is_admin=admin, monastic_confirmed=confirmed)
    user.set_password("password123")
    db.session.add(user)
    db.session.commit()
    return user


def login(client, user):
    return client.post("/login", data={"email": user.email, "password": "password123"})


def connect(a, b):
    db.session.add(Connection(requester_id=a.id, addressee_id=b.id, status="accepted"))
    db.session.commit()


def register(client, **extra):
    data = {"display_name": "New Person", "email": "new@example.com",
            "password": "password123", "role": "laywoman", "consent": "1"}
    data.update(extra)
    return client.post("/register", data=data)


# ---------- Joining ----------

def test_first_account_becomes_admin(client):
    register(client)
    user = User.query.one()
    assert user.is_admin and user.status == "active"


def test_without_a_code_you_wait_for_approval(client):
    make_user("Admin", admin=True)
    register(client)
    user = User.query.filter_by(email="new@example.com").one()
    assert user.status == "pending"
    response = client.post("/login", data={"email": "new@example.com", "password": "password123"})
    assert b"waiting for approval" in response.data


def test_invite_code_lets_you_straight_in_and_gets_used_up(client):
    make_user("Admin", admin=True)
    db.session.add(InviteCode(code="ABC123", uses_left=1))
    db.session.commit()
    register(client, invite_code="abc123")
    assert User.query.filter_by(email="new@example.com").one().status == "active"
    assert InviteCode.query.one().uses_left == 0

    client.post("/logout")
    response = register(client, email="other@example.com", invite_code="ABC123")
    assert response.status_code == 400  # code is used up


def test_admin_approves_a_pending_member(client):
    admin = make_user("Admin", admin=True)
    waiting = make_user("Waiting", status="pending")
    login(client, admin)
    client.post(f"/admin/users/{waiting.id}/approve")
    assert db.session.get(User, waiting.id).status == "active"


def test_non_admin_cannot_open_admin(client):
    login(client, make_user("Somebody"))
    assert client.get("/admin/").status_code == 403


def test_suspended_member_is_logged_out(client):
    user = make_user("Soon Suspended")
    login(client, user)
    user.status = "suspended"
    db.session.commit()
    response = client.get("/")
    assert response.status_code == 302 and "/login" in response.location


# ---------- Posts and reactions ----------

def test_post_react_and_comment(client):
    author = make_user("Author")
    friend = make_user("Friend")
    connect(author, friend)

    login(client, author)
    client.post("/post", data={"body": "May all beings be well"})
    post = Post.query.one()

    client.post("/logout")
    login(client, friend)
    client.post(f"/post/{post.id}/react", data={"kind": "sadhu"})
    client.post(f"/post/{post.id}/comment", data={"body": "Sādhu sādhu"})
    assert post.reaction_counts()["sadhu"] == 1
    assert len(post.comments) == 1
    assert Notification.query.filter_by(user_id=author.id).count() == 2

    client.post(f"/post/{post.id}/react", data={"kind": "sadhu"})  # pressing again removes it
    assert post.reaction_counts()["sadhu"] == 0


def test_circle_only_posts_are_hidden_from_strangers(client):
    author = make_user("Author")
    stranger = make_user("Stranger")
    db.session.add(Post(author_id=author.id, body="private news", visibility="circle"))
    db.session.commit()
    post = Post.query.one()

    login(client, stranger)
    assert client.get(f"/post/{post.id}").status_code == 404
    assert b"private news" not in client.get("/?tab=everyone").data


def test_cannot_delete_someone_elses_post(client):
    author = make_user("Author")
    db.session.add(Post(author_id=author.id, body="mine"))
    db.session.commit()
    login(client, make_user("Other"))
    assert client.post(f"/post/{Post.query.one().id}/delete").status_code == 403


# ---------- Circle ----------

def test_connection_request_and_accept(client):
    a = make_user("Asker")
    b = make_user("Answerer")
    login(client, a)
    client.post(f"/connect/{b.id}")
    assert Connection.query.one().status == "pending"

    client.post("/logout")
    login(client, b)
    client.post(f"/connect/{a.id}")
    assert Connection.query.one().status == "accepted"


# ---------- Groups ----------

def test_monastics_only_group(client):
    monk = make_user("Bhante", role="monk")
    lay = make_user("Lay Friend", role="layman")
    login(client, monk)
    client.post("/groups/new", data={"name": "Bhikkhu Sangha UK", "kind": "tradition", "monastics_only": "1"})
    group = Group.query.one()
    client.post("/post", data={"body": "Uposatha this Sunday", "group_id": group.id})

    client.post("/logout")
    login(client, lay)
    client.post(f"/groups/{group.slug}/join")
    assert GroupMember.query.filter_by(user_id=lay.id).count() == 0
    assert b"Uposatha this Sunday" not in client.get(f"/groups/{group.slug}").data
    assert client.get(f"/post/{Post.query.one().id}").status_code == 404


def test_cannot_post_in_a_group_you_have_not_joined(client):
    owner = make_user("Owner")
    login(client, owner)
    client.post("/groups/new", data={"name": "Meditation Friends", "kind": "interest"})
    group = Group.query.one()
    client.post("/logout")
    login(client, make_user("Outsider"))
    assert client.post("/post", data={"body": "hi", "group_id": group.id}).status_code == 403


# ---------- Events ----------

def test_create_event_and_rsvp(client):
    user = make_user("Organiser")
    login(client, user)
    client.post("/events/new", data={"title": "Kathina", "kind": "event",
                                     "starts_at": "2099-11-01T10:00", "location": "The vihara"})
    event = Event.query.one()
    client.post(f"/events/{event.id}/rsvp", data={"status": "going"})
    assert event.count("going") == 1
    assert b"Kathina" in client.get("/events/").data


def test_event_needs_a_date_but_notice_does_not(client):
    login(client, make_user("Organiser"))
    assert client.post("/events/new", data={"title": "No date", "kind": "retreat"}).status_code == 400
    client.post("/events/new", data={"title": "Robes needed", "kind": "notice"})
    assert Event.query.one().starts_at is None


# ---------- Messages ----------

def test_messages_only_within_your_circle(client):
    a = make_user("Sender")
    b = make_user("Friend")
    stranger = make_user("Stranger")
    connect(a, b)
    login(client, a)

    client.post(f"/messages/{b.id}", data={"body": "Hello friend"})
    assert Message.query.count() == 1
    assert client.post(f"/messages/{stranger.id}", data={"body": "hi"}).status_code == 403

    client.post("/logout")
    login(client, b)
    data = client.get(f"/messages/{a.id}/since/0").get_json()
    assert data[0]["body"] == "Hello friend" and data[0]["mine"] is False
    assert Message.query.one().read_at is not None


def test_pages_load(client):
    user = make_user("Visitor", role="monk")
    login(client, user)
    for url in ["/", "/?tab=everyone", "/circle", "/groups/", "/groups/new", "/events/",
                "/events/new", "/messages/", "/notifications", "/search?q=vis",
                f"/u/{user.id}", "/profile/edit"]:
        assert client.get(url).status_code == 200, url


def test_admin_email_stops_a_stranger_claiming_admin(client, monkeypatch):
    monkeypatch.setenv("ADMIN_EMAIL", "owner@example.com")
    register(client, email="stranger@example.com")
    stranger = User.query.one()
    assert not stranger.is_admin and stranger.status == "pending"

    register(client, email="Owner@example.com")
    owner = User.query.filter_by(email="owner@example.com").one()
    assert owner.is_admin and owner.status == "active"


def test_tradition_must_come_from_the_list(client):
    register(client, tradition="Jedi Order")
    assert User.query.one().tradition == ""

    client.post("/profile/edit", data={"display_name": "New Person", "role": "laywoman",
                                       "tradition": "Thai Forest Tradition"})
    assert User.query.one().tradition == "Thai Forest Tradition"
    assert b'<optgroup label="Theravada">' in client.get("/profile/edit").data


# ---------- Home monastery ----------

def make_monastery(name, approved=True):
    group = Group(name=name, slug=name.lower().replace(" ", "-"), kind="monastery", approved=approved)
    db.session.add(group)
    db.session.commit()
    return group


def test_pick_home_monastery_and_join_it(client):
    vihara = make_monastery("Riverside Vihara")
    user = make_user("Member")
    login(client, user)
    client.post("/profile/edit", data={"display_name": "Member", "role": "layman",
                                       "monastery": "riverside vihara"})
    assert db.session.get(User, user.id).monastery_id == vihara.id
    assert vihara.id in db.session.get(User, user.id).group_ids()
    assert b"Riverside Vihara" in client.get(f"/u/{user.id}").data


def test_made_up_monastery_is_refused(client):
    make_user("Admin", admin=True)
    response = register(client, monastery="Temple of Doom")
    assert response.status_code == 400
    assert User.query.filter_by(email="new@example.com").first() is None


def test_new_monastery_waits_for_admin(client):
    admin = make_user("Admin", admin=True)
    member = make_user("Member")
    login(client, member)
    client.post("/groups/new", data={"name": "Hilltop Wat", "kind": "monastery"})
    group = Group.query.one()
    assert not group.approved

    client.post("/logout")
    login(client, make_user("Someone Else"))
    assert client.get(f"/groups/{group.slug}").status_code == 404
    assert b"Hilltop Wat" not in client.get("/profile/edit").data  # not in the picker yet

    client.post("/logout")
    login(client, admin)
    client.post(f"/admin/groups/{group.id}/approve")
    assert db.session.get(Group, group.id).approved
    assert b'value="Hilltop Wat"' in client.get("/profile/edit").data


def test_migrations_build_the_same_schema_as_the_models(app):
    from sqlalchemy import inspect
    tables = set(inspect(db.engine).get_table_names()) - {"alembic_version"}
    assert tables == set(db.metadata.tables)
    for name, table in db.metadata.tables.items():
        columns = {c["name"] for c in inspect(db.engine).get_columns(name)}
        assert columns == {c.name for c in table.columns}, name


def test_database_from_before_migrations_is_adopted_not_rebuilt(tmp_path):
    """The live database was made by create_all(). Upgrading must keep its data,
    add any columns it lacks, and drop the old free-text monastery column."""
    from sqlalchemy import create_engine, inspect, text
    path = tmp_path / "old.db"
    engine = create_engine(f"sqlite:///{path}")
    with engine.begin() as conn:
        conn.execute(text('CREATE TABLE "user" (id INTEGER PRIMARY KEY, email VARCHAR(255) NOT NULL, '
                          'password_hash VARCHAR(255) NOT NULL, display_name VARCHAR(120) NOT NULL, '
                          'role VARCHAR(20) NOT NULL, tradition VARCHAR(120), monastery VARCHAR(160), '
                          'location VARCHAR(120), bio TEXT, vassa INTEGER, is_admin BOOLEAN, '
                          'status VARCHAR(20) NOT NULL, created_at DATETIME)'))
        conn.execute(text('CREATE TABLE "group" (id INTEGER PRIMARY KEY, name VARCHAR(120) NOT NULL, '
                          'slug VARCHAR(140) NOT NULL, description TEXT, kind VARCHAR(20) NOT NULL, '
                          'monastics_only BOOLEAN, created_by INTEGER, created_at DATETIME)'))
        conn.execute(text('CREATE TABLE invite_code (id INTEGER PRIMARY KEY, code VARCHAR(40) NOT NULL, '
                          'note VARCHAR(160), uses_left INTEGER NOT NULL, created_by INTEGER, '
                          'created_at DATETIME)'))
        conn.execute(text('CREATE TABLE post (id INTEGER PRIMARY KEY, author_id INTEGER NOT NULL, '
                          'group_id INTEGER, body TEXT NOT NULL, visibility VARCHAR(20) NOT NULL, '
                          'created_at DATETIME)'))
        conn.execute(text('CREATE TABLE event (id INTEGER PRIMARY KEY, title VARCHAR(160) NOT NULL, '
                          'kind VARCHAR(20) NOT NULL, description TEXT, starts_at DATETIME, '
                          'location VARCHAR(200), group_id INTEGER, created_by INTEGER NOT NULL, '
                          'created_at DATETIME)'))
        conn.execute(text("INSERT INTO \"user\" (email, password_hash, display_name, role, status, monastery) "
                          "VALUES ('old@example.com', 'x', 'Old Member', 'monk', 'active', 'Some Wat')"))
    engine.dispose()

    old_app = create_app({"TESTING": True, "SQLALCHEMY_DATABASE_URI": f"sqlite:///{path}",
                          "RATELIMIT_ENABLED": False})
    with old_app.app_context():
        user_columns = {c["name"] for c in inspect(db.engine).get_columns("user")}
        assert "consented_at" in user_columns and "monastery" not in user_columns
        assert User.query.one().display_name == "Old Member"  # data survived
        version = db.session.execute(text("SELECT version_num FROM alembic_version")).scalar()
        assert version == "a8bc26d7e348"  # the newest migration
        db.engine.dispose()


def test_starter_monasteries_fill_an_empty_site_only_once(app):
    from starter_monasteries import STARTER_MONASTERIES, add_starter_monasteries
    add_starter_monasteries()
    assert Group.query.filter_by(kind="monastery").count() == len(STARTER_MONASTERIES)

    db.session.delete(Group.query.filter_by(slug="amaravati").one())  # an admin removes one
    db.session.commit()
    add_starter_monasteries()  # the next restart must not bring it back
    assert Group.query.filter_by(slug="amaravati").first() is None


# ---------- Privacy ----------

def test_privacy_page_is_public(client):
    response = client.get("/privacy")
    assert response.status_code == 200 and b"special category" in response.data


def test_sign_up_needs_consent_and_records_it(client):
    response = register(client, consent="")
    assert response.status_code == 400 and User.query.count() == 0
    register(client)
    assert User.query.one().consented_at is not None


def test_admin_can_erase_an_account_and_everything_in_it(client):
    admin = make_user("Admin", admin=True)
    leaver = make_user("Leaver")
    friend = make_user("Friend")
    connect(leaver, friend)
    db.session.add_all([Post(author_id=leaver.id, body="bye"),
                        Message(sender_id=leaver.id, recipient_id=friend.id, body="hi"),
                        Message(sender_id=friend.id, recipient_id=leaver.id, body="hello")])
    db.session.commit()
    db.session.add(Notification(user_id=friend.id, actor_id=leaver.id, text="x"))
    db.session.commit()

    login(client, admin)
    client.post(f"/admin/users/{leaver.id}/erase")  # without ticking "sure": nothing happens
    assert db.session.get(User, leaver.id) is not None
    client.post(f"/admin/users/{leaver.id}/erase", data={"sure": "1"})
    assert db.session.get(User, leaver.id) is None
    assert Post.query.count() == 0 and Message.query.count() == 0
    assert Connection.query.count() == 0 and Notification.query.count() == 0


# ---------- Engineering pass ----------

def test_login_is_limited_after_ten_tries():
    limited = create_app({"TESTING": True, "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:",
                          "WTF_CSRF_ENABLED": False, "RATELIMIT_ENABLED": True})
    client = limited.test_client()
    for _ in range(10):
        assert client.post("/login", data={"email": "x@example.com", "password": "wrong"}).status_code == 200
    response = client.post("/login", data={"email": "x@example.com", "password": "wrong"})
    assert response.status_code == 429 and b"Please wait" in response.data


def test_member_can_delete_their_own_account(client):
    make_user("Admin", admin=True)
    member = make_user("Leaving Soon")
    db.session.add(Post(author_id=member.id, body="farewell"))
    db.session.commit()
    login(client, member)

    client.post("/account/delete", data={"password": "wrong-password"})
    assert db.session.get(User, member.id) is not None  # wrong password: nothing deleted

    response = client.post("/account/delete", data={"password": "password123"})
    assert response.status_code == 302 and "/login" in response.location
    assert db.session.get(User, member.id) is None and Post.query.count() == 0


def test_only_admin_cannot_delete_themselves(client):
    admin = make_user("Only Admin", admin=True)
    login(client, admin)
    client.post("/account/delete", data={"password": "password123"})
    assert db.session.get(User, admin.id) is not None


def test_feed_query_count_does_not_grow_with_posts(app, client):
    """Guards the batched loading: 20 posts must not mean 20+ extra database trips."""
    from sqlalchemy import event
    people = [make_user(f"Poster {i}") for i in range(5)]
    for i in range(20):
        db.session.add(Post(author_id=people[i % 5].id, body=f"post {i}"))
    db.session.commit()
    for post in Post.query.all():
        db.session.add(Comment(post_id=post.id, author_id=people[0].id, body="nice"))
    db.session.commit()
    login(client, people[0])
    db.session.expire_all()

    count = 0

    def counter(*args):
        nonlocal count
        count += 1

    event.listen(db.engine, "before_cursor_execute", counter)
    client.get("/?tab=everyone")
    event.remove(db.engine, "before_cursor_execute", counter)
    assert count < 20, count
