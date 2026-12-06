# SanghaCircle

A social network for the Sangha (monks, nuns, lay Buddhists and friends), built so communities can keep in touch.

**Live:** https://sanghacircle.smoald.com (invite-only while in early testing)

## What It Does

- **Profiles and a feed.** Members share posts with everyone or just their circle. Instead of likes, people react with 🙏 Sādhu, 💛 Mettā or 🪷 Anumodanā, and can comment.
- **Circles and messages.** Like Facebook friends: you send a request, they accept, and then you can message each other privately. Strangers can't cold-message anyone.
- **Monastery groups and events.** Every monastery has its own group. Members pick their home monastery from an approved list, and groups can be "monastics only". Retreats, Kathina and dana needs go on a shared events board with Going/Interested.
- **Temples helping temples.** Needs and offers of help from other temples are shown at the top of the events board, two temples can host an event together, and each temple's page says who to contact, what outside organisations it works with, and the Anumodanā (thanks) other temples have sent it. Temple admins share a private Temple contacts group, can start a community reflection (in the spirit of Pavāraṇā), and can thank the helpers of an event by name, temples included, in one click. These ideas come from Druskat and Wolff's research on the emotional intelligence of groups: good communities look outward as well as inward.
- **A safe community.** People join with an invite code or wait for an admin to approve them. Members can report posts and people, or block someone so the two never see each other. Admins are emailed about every join request and report, and can remove content and suspend accounts. Forgotten passwords are reset by a one-use emailed link.
- **Privacy first.** Joining shows someone is a Buddhist, which UK law treats as sensitive data. So sign-up asks for explicit consent, a plain-English privacy policy explains everything, and members can delete their own account at any time.

## Built With

- **Python (Flask)**: the web framework (a pre-built toolkit that gives the project structure) that runs the site
- **SQLAlchemy and Flask-Migrate (Alembic)**: talk to the database and record every change to its structure as a migration
- **Flask-Login, Flask-WTF and Flask-Limiter**: handle logging in, protect forms, and limit login attempts
- **Neon (PostgreSQL)**: the live database. SQLite is used on my own computer.
- **Render**: hosts the live site (makes it available on the internet)
- **pytest**: runs the automated tests

## Architecture

- `models.py` holds the database tables and the shared rules about them (who can see a post, what counts as a valid tradition, how to erase an account).
- `routes/` has one blueprint (one area of the site) per file: `auth`, `main` (feed, profiles, circle), `groups`, `events`, `messages`, `admin`. Each file only deals with web requests and uses the rules in `models.py`.
- `migrations/` records every change to the database structure, in order. Changes reach the live database safely when the app starts.
- `templates/` and `static/` hold the pages and styling. The repeated bits (post card, person chip, pickers) are shared macros in `_macros.html`.
- `drafts.py` writes the ready-made words for community reflections and thank-yous, and only offers them to people allowed to post them.
- `starter_monasteries.py` holds the first 15 UK Thai temples and forest monasteries, added once to an empty site.

## How to Run It

1. Make a virtual environment: `py -3.12 -m venv .venv`
2. Install the dependencies (the external libraries the project relies on): `.\.venv\Scripts\python.exe -m pip install -r requirements.txt pytest`
3. Optional, to add made-up demo members and posts: `.\.venv\Scripts\python.exe seed.py`
4. Start it: `.\.venv\Scripts\python.exe app.py`, then open http://127.0.0.1:5070

The demo accounts all use the password `password123` (for example `anando@example.com`). On a fresh database, the first account you register becomes the admin. On the live site, only the email in the `ADMIN_EMAIL` setting can claim admin.

## Testing

There are 99 automated tests: `.\.venv\Scripts\python.exe -m pytest`

They cover:
- joining rules: invite codes, approval, and only the right email claiming admin
- privacy: consent at sign-up, circle-only posts, monastics-only groups, messages limited to your circle, and account erasure
- profiles: only listed traditions and approved monasteries are accepted
- security: login attempts are limited, and password reset links expire, work once and sign out other devices
- safety: blocking hides people both ways, and admins and new members get the right emails
- the database: migrations build the same tables as the models, and an older database is adopted with its data kept
- performance: a feed of 20 posts must stay under 20 database queries
- community: needs and offers between temples, hosting together, thanks between temples (never to your own), Temple contacts kept private to temple admins, and reflection and thank-you posts only offered to the right people

## Engineering Decisions

- **Neon instead of Render's database or Cloudflare D1.** Render's free database expires after 30 days. Cloudflare's database is built for its own Workers, so using it would have meant rewriting the app. Neon is ordinary Postgres, so switching needed no code changes.
- **Monasteries come from approved groups, not a big imported directory.** OpenStreetMap would have given thousands of entries, but with duplicates and closed temples. Approved groups keep the list clean and turn each monastery into a real community on the site.
- **Messages only between people in each other's circle.** It's less open than Facebook, but nobody in a community that includes monastics can be messaged by a stranger.
- **Migrations, not hand-written database patches.** The first version added new columns with its own startup code. Alembic records each change as a reviewable file and adopts the existing live database rather than rebuilding it.
- **The database is in Frankfurt, next to the app server, not in London.** Visitors never talk to the database directly; the server does, several times a page. Keeping the two close makes every page faster.

## My Journey

**26 October 2026: from idea to live site.** I wanted a Facebook for the Sangha that includes "Monks, Nuns, Laywomen, Laymen, Even Wider society". In two days it went from that idea to a live, invite-only site with groups, events, messages and 15 UK temples. I learned that a free tier's limits are part of the architecture: Render's database would have expired, so I moved to Neon before anyone joined. Then I ran an engineering pass: login limits, self-service account deletion, batched feed loading (49 queries down to 13), and proper Alembic migrations. Full entry in [JOURNAL.md](JOURNAL.md).

## What's Next

- **Accessibility checks.** Run automated accessibility tests on the main pages, and fix what they find.
- **More traditions after launch.** Mahayana and Vajrayana can be added back to the traditions list when the community grows beyond Theravada.

## Copyright

© 2026 Joshua Kay. All rights reserved. This code may not be copied, changed or shared without permission.
