"""Tests for blocking and for the emails that alert admins.
Run with: .\\.venv\\Scripts\\python.exe -m pytest"""
import pytest

import accounts
from models import Block, Comment, Connection, Group, Message, Notification, Post, User, db, erase_user
from tests.test_app import app, client, connect, login, make_user, register  # noqa: F401  (pytest fixtures)


@pytest.fixture
def outbox(monkeypatch):
    """Catch emails instead of sending them."""
    sent = []
    monkeypatch.setattr(accounts, "send_in_background",
                        lambda to, subject, text: sent.append({"to": to, "subject": subject, "text": text}))
    return sent


def switch_to(client, user):
    client.post("/logout")
    login(client, user)


# ---------- Cookies ----------

def test_live_site_uses_secure_cookies(monkeypatch):
    from app import create_app
    monkeypatch.setenv("RENDER", "true")
    monkeypatch.setenv("SECRET_KEY", "a-real-secret")
    live = create_app({"TESTING": True, "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:"})
    assert live.config["SESSION_COOKIE_SECURE"] and live.config["REMEMBER_COOKIE_SECURE"]
    assert live.config["REMEMBER_COOKIE_DURATION"].days == 30


def test_live_site_refuses_to_start_without_a_secret_key(monkeypatch):
    from app import create_app
    monkeypatch.setenv("RENDER", "true")
    monkeypatch.delenv("SECRET_KEY", raising=False)
    with pytest.raises(RuntimeError, match="SECRET_KEY"):
        create_app({"TESTING": True, "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:"})


# ---------- Terms of use ----------

def test_terms_page_is_public_and_linked_from_sign_up(client):
    response = client.get("/terms")
    assert response.status_code == 200 and b"Reports and complaints" in response.data
    assert b"/terms" in client.get("/register").data


# ---------- Email alerts ----------

def test_join_request_emails_the_admins(client, outbox):
    admin = make_user("Admin", admin=True)
    register(client)  # no invite code, so it waits for approval
    assert [e["to"] for e in outbox] == [admin.email]
    assert "New Person" in outbox[0]["text"] and "/admin/" in outbox[0]["text"]


def test_joining_with_an_invite_sends_no_alert(client, outbox):
    from models import InviteCode
    make_user("Admin", admin=True)
    db.session.add(InviteCode(code="WELCOME", uses_left=1))
    db.session.commit()
    register(client, invite_code="WELCOME")
    assert outbox == []


def test_approval_emails_the_new_member(client, outbox):
    admin = make_user("Admin", admin=True)
    waiting = make_user("Waiting", status="pending")
    login(client, admin)
    client.post(f"/admin/users/{waiting.id}/approve")
    assert [e["to"] for e in outbox] == [waiting.email]
    assert "/login" in outbox[0]["text"]


def test_report_emails_the_admins(client, outbox):
    admin = make_user("Admin", admin=True)
    member = make_user("Member")
    other = make_user("Other")
    login(client, member)
    client.post("/report", data={"target_type": "user", "target_id": other.id, "reason": "rude"})
    assert [e["to"] for e in outbox] == [admin.email]
    assert "rude" in outbox[0]["text"]


def test_new_monastery_emails_the_admins(client, outbox):
    admin = make_user("Admin", admin=True)
    login(client, make_user("Member"))
    client.post("/groups/new", data={"name": "Hilltop Wat", "kind": "monastery"})
    assert [e["to"] for e in outbox] == [admin.email]


# ---------- Blocking ----------

def blocked_pair(client):
    """Alice blocks Bob. They were in each other's circle and had messaged."""
    alice, bob = make_user("Alice"), make_user("Bob")
    connect(alice, bob)
    db.session.add(Message(sender_id=bob.id, recipient_id=alice.id, body="hello alice"))
    db.session.add(Post(author_id=bob.id, body="bob's news"))
    db.session.add(Post(author_id=alice.id, body="alice's news"))
    db.session.commit()
    login(client, alice)
    client.post(f"/block/{bob.id}")
    client.get("/privacy")  # shows (and so clears) the "You've blocked Bob" message
    return alice, bob


def test_blocking_ends_the_connection_and_messaging(client):
    alice, bob = blocked_pair(client)
    assert Connection.query.count() == 0
    assert client.get(f"/messages/{bob.id}").status_code == 404
    assert b"Bob" not in client.get("/messages/").data

    switch_to(client, bob)
    # 404, not 403: to Bob it looks like Alice isn't there, rather than hinting at a block.
    assert client.post(f"/messages/{alice.id}", data={"body": "hi"}).status_code == 404
    assert Message.query.count() == 1
    assert client.post(f"/connect/{alice.id}").status_code == 404
    assert client.get(f"/messages/{alice.id}/since/0").get_json() == []


def test_blocked_people_vanish_from_each_others_feeds(client):
    alice, bob = blocked_pair(client)
    assert b"bob&#39;s news" not in client.get("/?tab=everyone").data
    switch_to(client, bob)
    page = client.get("/?tab=everyone").data
    assert b"alice&#39;s news" not in page and b"bob&#39;s news" in page
    alice_post = Post.query.filter_by(author_id=alice.id).one()
    assert client.get(f"/post/{alice_post.id}").status_code == 404
    assert client.post(f"/post/{alice_post.id}/comment", data={"body": "x"}).status_code == 404


def test_blocked_person_sees_a_missing_profile(client):
    alice, bob = blocked_pair(client)
    page = client.get(f"/u/{bob.id}")
    assert page.status_code == 200 and b"Unblock" in page.data and b"bob&#39;s news" not in page.data
    switch_to(client, bob)
    assert client.get(f"/u/{alice.id}").status_code == 404


def test_blocked_people_left_out_of_search_and_suggestions(client):
    alice, bob = blocked_pair(client)
    assert b"Bob" not in client.get("/search?q=bob").data
    assert b"Bob" not in client.get("/circle").data


def test_comments_from_blocked_people_are_hidden(client):
    alice, bob = make_user("Alice"), make_user("Bob")
    carol = make_user("Carol")
    db.session.add(Post(author_id=carol.id, body="carol's news"))
    db.session.commit()
    post = Post.query.one()
    db.session.add(Comment(post_id=post.id, author_id=bob.id, body="comment from bob"))
    db.session.commit()
    login(client, alice)
    assert b"comment from bob" in client.get(f"/post/{post.id}").data
    client.post(f"/block/{bob.id}")
    assert b"comment from bob" not in client.get(f"/post/{post.id}").data


def test_no_notifications_across_a_block(client):
    alice, bob = make_user("Alice"), make_user("Bob")
    db.session.add(Post(author_id=alice.id, body="alice's news"))
    db.session.add(Block(blocker_id=bob.id, blocked_id=alice.id))
    db.session.commit()
    login(client, bob)
    client.post(f"/connect/{alice.id}")
    assert Notification.query.filter_by(user_id=alice.id).count() == 0


def test_unblock_restores_visibility(client):
    alice, bob = blocked_pair(client)
    client.post(f"/unblock/{bob.id}")
    assert b"bob&#39;s news" in client.get("/?tab=everyone").data
    assert Block.query.count() == 0


def test_cannot_block_yourself(client):
    alice = make_user("Alice")
    login(client, alice)
    assert client.post(f"/block/{alice.id}").status_code == 400


def test_blocked_list_on_edit_profile(client):
    alice, bob = blocked_pair(client)
    page = client.get("/profile/edit").data
    assert b"Blocked people (1)" in page and b"Bob" in page


def test_erasing_an_account_removes_its_blocks(client):
    alice, bob = blocked_pair(client)
    erase_user(db.session.get(User, bob.id))
    db.session.commit()
    assert Block.query.count() == 0
