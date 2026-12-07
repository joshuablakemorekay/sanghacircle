"""Accessibility checks on the main pages.

Each page's HTML is read and checked for the basics that screen readers and
keyboard users rely on (WCAG 2.2 level A). These checks can't see colour
contrast or how the page looks; they catch the missing labels and names that
are easy to slip in without noticing.
"""
from html.parser import HTMLParser

from models import Event, Group, Message, Post, db
from tests.test_app import app, client, connect, login, make_monastery, make_user  # noqa: F401  (pytest fixtures)

# Tags that never have a closing tag, so they never wrap other content.
VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}
# Form controls a person fills in or picks from. Buttons name themselves.
UNLABELLED_OK = {"hidden", "submit", "button", "reset", "image"}


class PageChecker(HTMLParser):
    """Reads one page and collects every accessibility problem it finds."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.problems = []
        self.lang = None
        self.title = ""
        self.h1_count = 0
        self.last_heading = 0
        self.ids = set()
        self.label_targets = set()   # ids named by <label for="...">
        self.controls = []           # (description, id, wrapped_in_label, has_aria_name)
        self.open = []               # stack of open tags: [tag, attrs, text]

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if attrs.get("id"):
            if attrs["id"] in self.ids:
                self.problems.append(f'id "{attrs["id"]}" is used twice')
            self.ids.add(attrs["id"])

        if tag == "html":
            self.lang = attrs.get("lang")
        elif tag == "img" and "alt" not in attrs:
            self.problems.append(f'<img src="{attrs.get("src")}"> has no alt text')
        elif tag == "label" and attrs.get("for"):
            self.label_targets.add(attrs["for"])
        elif tag in {"h1", "h2", "h3", "h4", "h5", "h6"}:
            level = int(tag[1])
            self.h1_count += level == 1
            if self.last_heading and level > self.last_heading + 1:
                self.problems.append(f"heading jumps from h{self.last_heading} to h{level}")
            self.last_heading = level

        if tag in {"input", "select", "textarea"} and attrs.get("type") not in UNLABELLED_OK:
            in_label = any(t == "label" for t, _, _ in self.open)
            aria = bool(attrs.get("aria-label") or attrs.get("aria-labelledby"))
            self.controls.append((f'<{tag} name="{attrs.get("name")}">', attrs.get("id"), in_label, aria))

        # Images inside a link or button give it a name through their alt text.
        if tag == "img" and attrs.get("alt"):
            for item in self.open:
                if item[0] in {"a", "button"}:
                    item[2] += " " + attrs["alt"]

        if tag not in VOID:
            self.open.append([tag, attrs, ""])

    def handle_endtag(self, tag):
        # Pop back to the matching tag, so a stray unclosed tag can't throw us off.
        for i in range(len(self.open) - 1, -1, -1):
            if self.open[i][0] == tag:
                name, attrs, text = self.open[i]
                del self.open[i:]
                if self.open:  # the parent's text includes its children's
                    self.open[-1][2] += " " + text
                self.closed(name, attrs, text.strip())
                return

    def handle_data(self, data):
        if self.open:
            self.open[-1][2] += data

    def closed(self, tag, attrs, text):
        if tag == "title":
            self.title = text
        elif tag in {"a", "button"} and not (text or attrs.get("aria-label") or attrs.get("aria-labelledby")):
            self.problems.append(f"<{tag}> has no name a screen reader can read out ({attrs})")

    def finish(self):
        if not self.lang:
            self.problems.append("<html> has no lang")
        if not self.title:
            self.problems.append("page has no <title>")
        if self.h1_count != 1:
            self.problems.append(f"page has {self.h1_count} <h1> headings, not 1")
        for description, control_id, in_label, aria in self.controls:
            if not (in_label or aria or (control_id and control_id in self.label_targets)):
                self.problems.append(f"{description} has no label")
        return self.problems


def problems_on(client, url):
    response = client.get(url)
    assert response.status_code == 200, url
    checker = PageChecker()
    checker.feed(response.get_data(as_text=True))
    return checker.finish()


def assert_accessible(client, urls):
    found = {url: problems for url in urls if (problems := problems_on(client, url))}
    report = "\n".join(f"{url}:\n  - " + "\n  - ".join(p) for url, p in found.items())
    assert not found, "Accessibility problems:\n" + report


# ---------- The checker itself ----------

def test_checker_catches_the_common_mistakes():
    checker = PageChecker()
    checker.feed("""<html><head><title></title></head><body>
        <h2>Skipped the h1</h2><h4>and jumped a level</h4>
        <img src="a.png"><a href="/x"></a><button></button>
        <input name="email" placeholder="Email"><div id="d"></div><div id="d"></div>
    </body></html>""")
    problems = " | ".join(checker.finish())
    for expected in ["no lang", "no <title>", "0 <h1>", "h2 to h4", "no alt text",
                     "<a> has no name", "<button> has no name", '"email"> has no label', '"d" is used twice']:
        assert expected in problems, expected


def test_checker_accepts_the_right_ways_to_name_things():
    checker = PageChecker()
    checker.feed("""<html lang="en"><head><title>Fine</title></head><body><h1>Fine</h1>
        <label for="e">Email</label><input id="e" name="email">
        <label>Bio <textarea name="bio"></textarea></label>
        <input name="q" aria-label="Search"><input type="hidden" name="csrf">
        <a href="/u/1"><img src="me.jpg" alt="Your profile"></a><button aria-label="Close">×</button>
    </body></html>""")
    assert checker.finish() == []


# ---------- The real pages ----------

def test_logged_out_pages_are_accessible(client):
    assert_accessible(client, ["/login", "/register", "/forgot-password", "/terms", "/privacy"])


def test_member_pages_are_accessible(client):
    me = make_user("Sarah")
    friend = make_user("Bhante Anando", role="monk")
    connect(me, friend)
    temple = make_monastery("Riverside Vihara")
    login(client, me)
    client.post(f"/groups/{temple.slug}/join")
    client.post("/post", data={"body": "The kitchen is low on rice"})
    client.post("/events/new", data={"title": "Kathina", "kind": "event",
                                     "starts_at": "2099-11-01T10:00", "location": "The vihara"})
    client.post(f"/messages/{friend.id}", data={"body": "Would Saturday suit?"})
    assert Post.query.count() and Event.query.count() and Message.query.count()

    assert_accessible(client, [
        "/", "/?tab=everyone", f"/post/{Post.query.first().id}",
        f"/u/{me.id}", f"/u/{friend.id}", "/profile/edit", "/circle",
        "/groups/", f"/groups/{temple.slug}", "/groups/new",
        "/events/", f"/events/{Event.query.first().id}", "/events/new",
        "/messages/", f"/messages/{friend.id}",
        "/notifications", "/search?q=sa",
    ])


def test_admin_pages_are_accessible(client):
    admin = make_user("Site Admin", admin=True)
    temple = make_monastery("Riverside Vihara")
    login(client, admin)
    assert db.session.get(Group, temple.id)
    assert_accessible(client, ["/admin/", f"/groups/{temple.slug}/manage"])
