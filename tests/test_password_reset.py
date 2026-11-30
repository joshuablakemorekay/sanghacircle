"""Tests for resetting a forgotten password. Run with: .\\.venv\\Scripts\\python.exe -m pytest"""
import re

import pytest
from flask import g

import accounts
from models import User, db
from tests.test_app import app, client, login, make_user  # noqa: F401  (pytest fixtures)


@pytest.fixture
def outbox(monkeypatch):
    """Catch emails instead of sending them."""
    sent = []
    monkeypatch.setattr(accounts, "send_in_background",
                        lambda to, subject, text: sent.append({"to": to, "subject": subject, "text": text}))
    return sent


def reset_link(email):
    return re.search(r"http://localhost(/reset-password/\S+)", email["text"]).group(1)


def ask_for_reset(client, email):
    return client.post("/forgot-password", data={"email": email})


def test_login_page_links_to_reset(client):
    assert b"/forgot-password" in client.get("/login").data


def test_reset_email_sent_to_a_member(client, outbox):
    user = make_user("Forgetful")
    response = ask_for_reset(client, user.email.upper())
    assert response.status_code == 302
    assert len(outbox) == 1 and outbox[0]["to"] == user.email


def test_same_reply_for_unknown_email(client, outbox):
    make_user("Member")
    known = ask_for_reset(client, "member@example.com")
    unknown = ask_for_reset(client, "nobody@example.com")
    assert known.status_code == unknown.status_code == 302
    assert known.headers["Location"] == unknown.headers["Location"]
    assert len(outbox) == 1  # only the real member got an email


def test_reset_changes_password_and_logs_in(client, outbox):
    user = make_user("Forgetful")
    ask_for_reset(client, user.email)
    link = reset_link(outbox[0])

    assert client.get(link).status_code == 200
    response = client.post(link, data={"password": "brand-new-pw", "confirm_password": "brand-new-pw"})
    assert response.status_code == 302

    db.session.expire_all()
    assert db.session.get(User, user.id).check_password("brand-new-pw")
    assert client.get("/").status_code == 200  # logged in
    assert outbox[-1]["subject"] == "Your SanghaCircle password was changed"


def test_link_works_only_once(client, outbox):
    user = make_user("Forgetful")
    ask_for_reset(client, user.email)
    link = reset_link(outbox[0])
    client.post(link, data={"password": "brand-new-pw", "confirm_password": "brand-new-pw"})
    client.post("/logout")

    response = client.post(link, data={"password": "another-pw1", "confirm_password": "another-pw1"})
    assert response.status_code == 400
    db.session.expire_all()
    assert db.session.get(User, user.id).check_password("brand-new-pw")


def test_forged_or_expired_link_refused(app, client, outbox, monkeypatch):
    user = make_user("Forgetful")
    assert client.get("/reset-password/not-a-real-token").status_code == 400

    ask_for_reset(client, user.email)
    link = reset_link(outbox[0])
    monkeypatch.setattr(accounts, "RESET_LINK_MAX_AGE", -1)
    assert client.get(link).status_code == 400


def test_password_rules_checked(client, outbox):
    user = make_user("Forgetful")
    ask_for_reset(client, user.email)
    link = reset_link(outbox[0])
    assert client.post(link, data={"password": "short", "confirm_password": "short"}).status_code == 400
    assert client.post(link, data={"password": "long-enough", "confirm_password": "different1"}).status_code == 400
    db.session.expire_all()
    assert db.session.get(User, user.id).check_password("password123")


def forget_cached_user():
    # The tests share one app context, so Flask-Login's remembered user would
    # carry over from one test client to the next. Real requests never share it.
    g.pop("_login_user", None)


def test_reset_signs_out_other_devices(app, client, outbox):
    user = make_user("Forgetful")
    other_device = app.test_client()
    login(other_device, user)
    assert other_device.get("/").status_code == 200
    forget_cached_user()

    ask_for_reset(client, user.email)
    link = reset_link(outbox[0])
    client.post(link, data={"password": "brand-new-pw", "confirm_password": "brand-new-pw"})
    forget_cached_user()

    response = other_device.get("/")
    assert response.status_code == 302 and "/login" in response.headers["Location"]


def test_old_cookies_without_a_version_still_work(app, client):
    # Cookies from before this change hold just the user id. Treat those as
    # version 0, so shipping this doesn't sign anyone out.
    user = make_user("Longtime")
    user.session_version = 0
    db.session.commit()
    with client.session_transaction() as session:
        session["_user_id"] = str(user.id)
        session["_fresh"] = True
    assert client.get("/").status_code == 200


def test_pending_member_can_reset_but_not_log_in(client, outbox):
    user = make_user("Waiting", status="pending")
    ask_for_reset(client, user.email)
    response = client.post(reset_link(outbox[0]),
                           data={"password": "brand-new-pw", "confirm_password": "brand-new-pw"})
    assert "/login" in response.headers["Location"]
    assert client.get("/").status_code == 302  # still logged out


# ---------- Changing your password while logged in ----------

def test_change_password_needs_the_current_one(client):
    user = make_user("Changer")
    login(client, user)
    client.post("/account/password", data={"current_password": "wrong", "new_password": "newpass123",
                                           "confirm_password": "newpass123"})
    assert user.check_password("password123")

    client.post("/account/password", data={"current_password": "password123", "new_password": "newpass123",
                                           "confirm_password": "newpass123"})
    assert user.check_password("newpass123")
    assert client.get("/profile/edit").status_code == 200  # this device stays logged in
