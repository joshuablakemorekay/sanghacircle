# SanghaCircle

**A private social network for Buddhist temples: monks, nuns, lay people and friends, all in one safe, invite-only community.**

🌐 **Live:** https://sanghacircle.smoald.com (invite-only, currently in a trial at two UK temples)

![The SanghaCircle feed, with Sādhu, Mettā and Anumodanā reactions](docs/screenshots/feed.png)

| A temple's group page | Private chat between circle members |
|---|---|
| ![A temple group page with its events, who to contact and members](docs/screenshots/temple-group.png) | ![A private chat between a lay member and a monk](docs/screenshots/chat.png) |

_Screenshots use made-up demo members, not real people._

## What I Built and Why

I wanted a Facebook for the Sangha (the Buddhist community) that brings together "Monks, Nuns, Laywomen, Laymen, Even Wider society". So I built a small social network just for them: people join by invitation, every temple looks after its own members, and nobody can be messaged by a stranger.

It went from idea to a live site in two days, and the abbots of two temples have since given their blessing for a real trial.

## Features

- **Profiles and a feed.** Members post to everyone or just their circle. Instead of "likes", people react with 🙏 Sādhu, 💛 Mettā or 🪷 Anumodanā, and can comment.
- **Profile pictures and cover photos.** Photos are shrunk, and the hidden location data phones add is removed before saving.
- **Circles and private chat.** Like Facebook friends: send a request, they accept, then you can message privately. New replies appear without reloading the page.
- **Temple groups and events.** Every temple has its own group, and groups can be "monastics only". Retreats, Kathina and dana (offerings) needs go on a shared events board with Going / Interested.
- **Temple admins.** Each temple looks after its own people: invite codes that belong to the temple, and confirming who really is a monk, nun or novice.
- **Temples helping temples.** Needs and offers of help between temples, events two temples host together, and Anumodanā (thanks) sent from one temple to another. These ideas come from Druskat and Wolff's research on emotionally intelligent groups: good communities look outward as well as inward.
- **A safe community.** Invite codes or admin approval to join, reporting, blocking (both people disappear from each other's view), and admins are emailed about every join request and report.
- **Privacy first.** Joining shows someone is Buddhist, which UK law treats as sensitive data. So sign-up asks for explicit consent, the privacy policy is in plain English, and members can delete their own account at any time.

## Tech Stack

- **Python + Flask**: the web framework that runs the site
- **SQLAlchemy + Alembic (Flask-Migrate)**: database code and tracked structure changes
- **Flask-Login, Flask-WTF, Flask-Limiter**: logins, protected forms, limited login attempts
- **PostgreSQL on Neon**: the live database (SQLite on my computer)
- **Pillow**: shrinks photos and strips location data
- **Resend**: sends password-reset and admin emails
- **Render + Cloudflare DNS**: hosting and the custom web address
- **pytest**: 104 automated tests, including accessibility checks

## How to Run It Locally

You'll need **Python 3.12**. These commands are for Windows.

1. Download the code: `git clone https://github.com/joshuablakemorekay/sanghacircle.git` then `cd sanghacircle`
2. Make a virtual environment (a private space for this project's libraries): `py -3.12 -m venv .venv`
3. Install the libraries: `.\.venv\Scripts\python.exe -m pip install -r requirements.txt pytest`
4. Optional, add made-up demo members and posts: `.\.venv\Scripts\python.exe seed.py`
5. Start it: `.\.venv\Scripts\python.exe app.py`, then open http://127.0.0.1:5070

The demo accounts all use the password `password123` (for example `anando@example.com`). On a fresh database, the first account you register becomes the admin. On the live site, only the email in the `ADMIN_EMAIL` setting can claim admin.

Run the tests with `.\.venv\Scripts\python.exe -m pytest`.

## What I Learned

- **A free tier's limits are part of the design.** Render's free database deletes itself after 30 days, so I moved to Neon before anyone joined. It's ordinary Postgres, so no code had to change.
- **Measure before you optimise.** The feed was making 49 database queries per page. Loading the related data in batches cut it to 13, and a test now fails if a 20-post feed ever goes over 20.
- **Safety and privacy are features, not paperwork.** Writing the data-protection impact assessment and online-safety risk assessments (in [`docs/`](docs/)) changed the app itself: messages limited to your circle, photo location stripping, and blocking that works both ways.

## How It's Organised

- `models.py`: the database tables and the shared rules about them (who can see a post, how to erase an account)
- `routes/`: one blueprint (one area of the site) per file: `auth`, `main`, `groups`, `events`, `messages`, `admin`. Each only handles web requests and uses the rules in `models.py`
- `migrations/`: every change to the database structure, in order, applied safely when the app starts
- `templates/` and `static/`: the pages and styling, with repeated pieces shared in `_macros.html`
- `drafts.py`: ready-made words for community reflections and thank-you posts
- `starter_monasteries.py`: the first 15 UK Thai temples and forest monasteries, added once to an empty site

## Testing

The 104 tests cover:
- **joining**: invite codes, approval, and only the right email claiming admin
- **privacy**: consent at sign-up, circle-only posts, monastics-only groups, messages limited to your circle, account erasure
- **security**: limited login attempts; reset links that expire, work once and sign out other devices
- **safety**: blocking both ways, and the right emails to admins and new members
- **the database**: migrations build the same tables as the models, and an older database is adopted with its data kept
- **performance**: a 20-post feed stays under 20 database queries
- **community**: help between temples, co-hosting, thanks (never to your own temple), and private Temple contacts
- **accessibility**: 24 main pages are checked for the basics screen readers need (WCAG 2.2 level A): page language and title, one main heading, no skipped heading levels, labelled form fields, image alt text and named links and buttons. Colour contrast isn't covered

## Engineering Decisions

- **Neon instead of Render's database or Cloudflare D1.** Render's free database expires after 30 days. Cloudflare's database is built for its own Workers, so using it would have meant rewriting the app. Neon is ordinary Postgres.
- **Temples come from approved groups, not a big imported directory.** OpenStreetMap would have given thousands of entries, with duplicates and closed temples. Approved groups keep the list clean and make each temple a real community.
- **Messages only between people in each other's circle.** Less open than Facebook, but nobody in a community that includes monks and nuns can be messaged by a stranger.
- **Migrations, not hand-written database patches.** The first version added columns with its own startup code. Alembic records each change as a reviewable file and adopted the existing live database rather than rebuilding it.
- **The database sits in Frankfurt next to the app server, not in London.** Visitors never talk to the database directly; the server does, several times a page, so keeping them close makes every page faster.

## My Journey

The full story, from idea on 26 October 2026 to a live site two days later, is in [JOURNAL.md](JOURNAL.md).

**7 December 2026:** the repo went public. I removed the trial temples' names first, because the abbots blessed a trial, not being named in public code.

## What's Next

- **Colour contrast**: the accessibility tests read the HTML, so they can't check colours. A one-off check in a real browser would cover that
- **More traditions**: adding Mahayana and Vajrayana when the community grows beyond Theravada

## Copyright

© 2026 Joshua Kay. All rights reserved. This code may not be copied, changed or shared without permission.
