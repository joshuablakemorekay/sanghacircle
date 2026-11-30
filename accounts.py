"""Reset links and account emails.

Forgotten passwords are reset by emailed link. The link is signed with the
site's SECRET_KEY, so nobody can forge one, and it expires after 30 minutes.
It also carries a fingerprint of the current password, so once the password
changes, every older link stops working. That makes each link "use once".

This is the same design ThaiBridge AI has used since October 2026.
"""
import hashlib
import hmac
import json
import logging
import os
import threading
import urllib.request

from flask import current_app, request
from itsdangerous import BadSignature, URLSafeTimedSerializer

log = logging.getLogger(__name__)

RESET_LINK_MAX_AGE = 30 * 60  # seconds: long enough to find the email, short enough to go stale soon
CONTACT_EMAIL = "joshuablakemorekay@gmail.com"  # the same contact as the privacy policy


# ---------- Reset links ----------

def _serializer():
    return URLSafeTimedSerializer(current_app.secret_key, salt="password-reset")


def _password_fingerprint(user):
    return hashlib.sha256(user.password_hash.encode()).hexdigest()[:16]


def make_reset_token(user):
    return _serializer().dumps({"uid": user.id, "fp": _password_fingerprint(user)})


def user_from_reset_token(token, get_user):
    """The user a reset link belongs to, or None if it is forged, expired or used."""
    try:
        data = _serializer().loads(token, max_age=RESET_LINK_MAX_AGE)
    except BadSignature:  # an expired link is a kind of BadSignature, so this covers both
        return None
    user = get_user(data.get("uid"))
    if user is None or not hmac.compare_digest(data.get("fp", ""), _password_fingerprint(user)):
        return None
    return user


def public_base_url():
    """Where links in emails point.

    Set PUBLIC_BASE_URL on the live site: behind Render's proxy the request can
    look like plain http. Locally the request's own address is exactly right.
    """
    return (os.environ.get("PUBLIC_BASE_URL") or request.host_url).rstrip("/")


# ---------- Sending email ----------
#
# Resend (resend.com) sends the email. With no RESEND_API_KEY, the whole email
# is written to the server log instead, so the flow still works on a laptop and
# nothing crashes before the key is added.

def send_email(to, subject, text):
    """Send one plain-text email. Never raises: a failure is logged, not shown,
    so the page's reply is the same whether or not the email went."""
    key = os.environ.get("RESEND_API_KEY")
    if not key:
        log.warning("RESEND_API_KEY not set; email to %s not sent.\n%s\n\n%s", to, subject, text)
        return
    sender = os.environ.get("EMAIL_FROM", "SanghaCircle <no-reply@smoald.com>")
    body = json.dumps({"from": sender, "to": [to], "subject": subject, "text": text}).encode()
    req = urllib.request.Request(
        "https://api.resend.com/emails", data=body, method="POST",
        headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json",
                 "User-Agent": "SanghaCircle"},
    )
    try:
        with urllib.request.urlopen(req, timeout=20):
            pass
    except Exception:
        log.exception("Email to %s (%s) failed", to, subject)


def send_in_background(to, subject, text):
    """Send without making the page wait.

    The forgot-password page says the same thing for known and unknown emails.
    If a known email also made the page wait for Resend, someone timing the
    reply could still tell who has an account. A lost email is no disaster:
    the person just asks again.
    """
    threading.Thread(target=send_email, args=(to, subject, text), daemon=True).start()


def send_reset_email(user, link):
    send_in_background(user.email, "Reset your SanghaCircle password", (
        f"Hello {user.display_name},\n\n"
        "Someone asked to reset the password for your SanghaCircle account. "
        "If that was you, choose a new password here:\n\n"
        f"{link}\n\n"
        "The link works once and expires in 30 minutes.\n\n"
        "If you didn't ask for this, you can ignore this email. "
        "Your password hasn't changed.\n\n"
        "SanghaCircle"
    ))


def alert_admins(subject, text):
    """Email every active admin, so join requests and reports don't sit unseen
    on the admin page. The email says what happened and links to that page."""
    from models import User  # imported here: models doesn't need this module at startup
    link = public_base_url() + "/admin/"
    for admin in User.query.filter_by(is_admin=True, status="active"):
        send_in_background(admin.email, subject, (
            f"{text}\n\n"
            f"Take a look on the admin page: {link}\n\n"
            "SanghaCircle"
        ))


def alert_temple_admins(group, subject, text):
    """Email the admins of one temple, linking to that temple's admin page, so
    each temple can look after its own people without waiting for the site admin."""
    if group is None:
        return
    link = f"{public_base_url()}/groups/{group.slug}/manage"
    for member in group.members:
        person = member.user
        # Site admins already get the alert_admins email, so don't send twice.
        if member.role == "admin" and person.status == "active" and not person.is_admin:
            send_in_background(person.email, subject, (
                f"{text}\n\n"
                f"Take a look on {group.name}'s admin page: {link}\n\n"
                "SanghaCircle"
            ))


def send_approved_email(user):
    """Tell someone who asked to join that they're in. Without this they'd have
    to keep trying to log in to find out."""
    send_in_background(user.email, "Welcome to SanghaCircle", (
        f"Hello {user.display_name},\n\n"
        "Your request to join SanghaCircle has been approved. You can log in now:\n\n"
        f"{public_base_url()}/login\n\n"
        "SanghaCircle"
    ))


def send_changed_email(user, forgot_link):
    """Tell the owner their password changed, so a change they didn't make gets noticed."""
    send_in_background(user.email, "Your SanghaCircle password was changed", (
        f"Hello {user.display_name},\n\n"
        "The password for your SanghaCircle account was just changed.\n\n"
        "If that was you, there's nothing more to do.\n\n"
        f"If it wasn't, reset it now at {forgot_link} "
        f"and email {CONTACT_EMAIL} so we can help.\n\n"
        "SanghaCircle"
    ))
