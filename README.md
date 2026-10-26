# SanghaCircle

A social network for the Sangha: monks, nuns, novices, lay men and women, and anyone in the wider community who wants to be part of it. Think of Facebook, built around how a Buddhist community actually keeps in touch.

## What it does

- **Profiles.** Your name, role (monk, nun, novice, laywoman, layman or friend of the Sangha), tradition, monastery and, for monastics, your vassa count.
- **Feed.** Post to everyone or just your circle. Instead of likes, people react with 🙏 Sādhu, 💛 Mettā or 🪷 Anumodanā, and they can comment.
- **Circle.** Facebook's "friends". You send a request, they accept it, and you see each other's posts. There's also a "People you may know" list.
- **Groups.** One for each monastery, tradition or interest. A group can be **monastics only**, so only monks, nuns and novices can join or read it.
- **Events & notices.** Retreats, Kathina and dana needs. People can mark themselves Going or Interested.
- **Messages.** Private one-to-one chat with people in your circle. New messages show up without reloading the page.
- **Notifications** for comments, reactions, circle requests and RSVPs.
- **Safety.** You join with an invite code or wait for an admin to approve you. Members can report posts, comments and people. Admins can remove content and suspend accounts.

## Run it on your computer

```
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt pytest
.\.venv\Scripts\python.exe seed.py      # optional: adds demo members and posts
.\.venv\Scripts\python.exe app.py       # then open http://127.0.0.1:5070
```

The demo accounts all use the password `password123` (for example `anando@example.com`). On a fresh database, the **first account you register becomes the admin**.

Run the tests with `.\.venv\Scripts\python.exe -m pytest`.

## How it's built

Flask, Flask-SQLAlchemy, Flask-Login and Flask-WTF (CSRF protection). It uses SQLite on your machine and Postgres when deployed (set `DATABASE_URL` and `SECRET_KEY`). Each area of the site has its own blueprint in `routes/`, and all the tables live in `models.py`.
