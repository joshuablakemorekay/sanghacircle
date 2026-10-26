"""Signing up, logging in and logging out.

New members join with an invite code (instant access) or ask to join and
wait for an admin to approve them. The very first account becomes the admin.
"""
import os

from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required, login_user, logout_user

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
            error = "Please tick the box to confirm you're 18 or over and agree to the privacy policy."

        monastery = find_monastery(form.get("monastery"))
        if not error and form.get("monastery", "").strip() and not monastery:
            error = "We couldn't find that monastery. Pick one from the list, or leave it blank and add yours from the Groups page."

        invite = None
        if not error and code_text:
            invite = InviteCode.query.filter_by(code=code_text).first()
            if not invite or invite.uses_left < 1:
                error = "That invite code isn't valid. Leave it blank to ask to join instead."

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
            login_user(user)
            flash("Welcome to SanghaCircle.", "success")
            return redirect(url_for("main.edit_profile"))
        flash("Thank you. An admin will look at your request soon, then you can log in.", "success")
        return redirect(url_for("auth.login"))

    return render_template("register.html", form=form, monasteries=approved_monasteries())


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


@bp.route("/logout", methods=["POST"])
@login_required
def logout():
    logout_user()
    return redirect(url_for("auth.login"))
