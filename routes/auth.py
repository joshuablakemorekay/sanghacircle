"""Signing up, logging in, logging out and resetting a forgotten password.

New members join with an invite code (instant access) or ask to join and
wait for an admin to approve them. The very first account becomes the admin.
"""
import os

from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required, login_user, logout_user

import accounts
from models import (ROLES, InviteCode, User, approved_monasteries, db, find_monastery, now,
                    set_home_monastery, valid_tradition)
from routes import clean, limiter

bp = Blueprint("auth", __name__)


@bp.route("/register", methods=["GET", "POST"])
@limiter.limit("5 per hour", methods=["POST"])
def register():
    if current_user.is_authenticated:
        return redirect(url_for("main.feed"))

    form = request.form
    if request.method == "POST":
        email = clean(form.get("email"), 255).lower()
        name = clean(form.get("display_name"), 120)
        password = form.get("password", "")
        role = form.get("role", "friend")
        code_text = clean(form.get("invite_code"), 40).upper()

        error = None
        if not name or "@" not in email:
            error = "Please enter your name and a valid email address."
        elif len(password) < 8:
            error = "Your password needs at least 8 characters."
        elif role not in ROLES:
            error = "Please choose who you are."
        elif User.query.filter_by(email=email).first():
            error = "That email already has an account. Try logging in."
        elif not form.get("consent"):
            error = "Please tick the box to confirm you're 18 or over and agree to the terms and privacy policy."

        monastery = find_monastery(form.get("monastery"))
        if not error and form.get("monastery", "").strip() and not monastery:
            error = "We couldn't find that monastery. Pick one from the list, or leave it blank and add yours from the Groups page."

        invite = None
        if not error and code_text:
            invite = InviteCode.query.filter_by(code=code_text).first()
            if not invite or invite.uses_left < 1:
                error = "That invite code isn't valid. Leave it blank to ask to join instead."

        # A temple's own code makes that temple their home, unless they picked one.
        if invite and invite.group and invite.group.approved and not monastery:
            monastery = invite.group

        if error:
            flash(error, "error")
            return render_template("register.html", form=form, monasteries=approved_monasteries()), 400

        user = User(email=email, display_name=name, role=role, consented_at=now(),
                    tradition=valid_tradition(form.get("tradition")))
        user.set_password(password)

        # On a fresh site the first account becomes admin. If ADMIN_EMAIL is set
        # (always in production), only that email can claim it, so a stranger
        # who signs up first can't take over.
        admin_email = os.environ.get("ADMIN_EMAIL", "").strip().lower()
        no_admin_yet = not User.query.filter_by(is_admin=True).first()
        if no_admin_yet and (email == admin_email if admin_email else User.query.count() == 0):
            user.is_admin = True
            user.status = "active"
        elif invite:
            invite.uses_left -= 1
            user.status = "active"

        db.session.add(user)
        db.session.flush()  # gives the user an id so they can join their monastery
        set_home_monastery(user, monastery)
        db.session.commit()

        if user.status == "active":
            if user.awaiting_monastic_check and not user.is_admin:
                alert_monastic_check(user)
            login_user(user)
            flash("Welcome to SanghaCircle.", "success")
            return redirect(url_for("main.edit_profile"))
        message = f"{user.display_name} ({user.role_label}) has asked to join and is waiting for approval."
        accounts.alert_admins("Someone has asked to join SanghaCircle", message)
        accounts.alert_temple_admins(user.monastery, "Someone has asked to join SanghaCircle", message)
        flash("Thank you. An admin will look at your request soon. We'll email you when you can log in.",
              "success")
        return redirect(url_for("auth.login"))

    return render_template("register.html", form=form, monasteries=approved_monasteries())


def alert_monastic_check(user):
    """Ask the admins (and the person's temple admins) to confirm a new monastic."""
    message = (f"{user.display_name} says they are a {user.role_label.split(' (')[0].lower()}"
               f"{' at ' + user.monastery.name if user.monastery else ''}. Until someone who knows them "
               "confirms it, the site shows them as \"not yet confirmed\" and they can't join "
               "monastics-only groups.")
    accounts.alert_admins("Please confirm a new monastic on SanghaCircle", message)
    accounts.alert_temple_admins(user.monastery, "Please confirm a new monastic on SanghaCircle", message)


@bp.route("/login", methods=["GET", "POST"])
# Stops bots guessing passwords: a person mistyping a few times is never blocked.
@limiter.limit("10 per 15 minutes", methods=["POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("main.feed"))

    if request.method == "POST":
        email = clean(request.form.get("email"), 255).lower()
        user = User.query.filter_by(email=email).first()
        if not user or not user.check_password(request.form.get("password", "")):
            flash("That email and password don't match.", "error")
        elif user.status == "pending":
            flash("Your account is still waiting for approval.", "error")
        elif user.status != "active":
            flash("This account has been suspended. Please contact an admin.", "error")
        else:
            login_user(user, remember=True)
            next_page = request.args.get("next", "")
            # Only follow links inside our own site.
            if next_page.startswith("/") and not next_page.startswith("//"):
                return redirect(next_page)
            return redirect(url_for("main.feed"))

    return render_template("login.html")


@bp.route("/forgot-password", methods=["GET", "POST"])
# Each request can send an email, so this stops someone flooding a stranger's
# inbox as well as probing for accounts.
@limiter.limit("5 per 15 minutes; 20 per hour", methods=["POST"])
def forgot_password():
    if current_user.is_authenticated:
        return redirect(url_for("main.feed"))

    if request.method == "POST":
        email = clean(request.form.get("email"), 255).lower()
        if "@" not in email:
            flash("Please enter the email address you joined with.", "error")
            return render_template("forgot_password.html"), 400

        user = User.query.filter_by(email=email).first()
        if user:
            link = accounts.public_base_url() + url_for(
                "auth.reset_password", token=accounts.make_reset_token(user))
            accounts.send_reset_email(user, link)

        # The same reply either way, so this page can't reveal who has an account.
        flash("If an account uses that email, we've sent it a link to choose a new password. "
              "Check your inbox and spam folder. The link expires in 30 minutes.", "success")
        return redirect(url_for("auth.login"))

    return render_template("forgot_password.html")


@bp.route("/reset-password/<token>", methods=["GET", "POST"])
@limiter.limit("10 per 15 minutes", methods=["POST"])
def reset_password(token):
    user = accounts.user_from_reset_token(token, lambda uid: db.session.get(User, uid))
    if user is None:
        return render_template("reset_password.html", token_valid=False), 400

    if request.method == "POST":
        password = request.form.get("password", "")
        if len(password) < 8:
            flash("Your password needs at least 8 characters.", "error")
        elif password != request.form.get("confirm_password", ""):
            flash("The two passwords don't match.", "error")
        else:
            user.set_password(password)  # also signs out every other device
            db.session.commit()
            accounts.send_changed_email(
                user, accounts.public_base_url() + url_for("auth.forgot_password"))

            # Owning the inbox proves who you are, so log them straight in,
            # unless their account is still waiting for approval or suspended.
            if user.status == "active":
                login_user(user, remember=True)
                flash("Your password has been changed. Welcome back.", "success")
                return redirect(url_for("main.feed"))
            flash("Your password has been changed. You can log in once an admin has approved "
                  "your account.", "success")
            return redirect(url_for("auth.login"))
        return render_template("reset_password.html", token_valid=True), 400

    return render_template("reset_password.html", token_valid=True)


@bp.route("/logout", methods=["POST"])
@login_required
def logout():
    logout_user()
    return redirect(url_for("auth.login"))
