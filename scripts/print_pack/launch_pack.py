"""The Pilot Launch Pack and the one-page "What I Need To Do" sheet.

The checklist (PART1) and the sheet's steps (SHEET_STEPS) are written by hand:
update their statuses and DATE before rebuilding. Run build.py, not this file.
"""
import html
import re
from pathlib import Path

from legal_papers import CSS as BASE_CSS, convert, inline

DATE = "1 December 2026"

PART1 = f"""
## Where SanghaCircle is now ({DATE})

Live at **sanghacircle.onrender.com**, invite-only, with profiles, a feed, circles, groups, events, private messages, notifications, search, reporting, blocking, password reset and change, profile pictures and cover photos, email alerts for admins, a privacy policy and terms of use.

**New since the 13 November pack:** temple admins (each temple looks after its own people), invite codes that belong to a temple, and confirming who is really a monk, nun or novice. The whole site was tested on 30 November 2026, three small bugs were fixed, and I checked the live site on my phone, logged in as the admin (joshua@smoald.com).

**New on 1 December 2026:** members can add a profile picture and cover photo. Photos are shrunk, the hidden location data phones add is removed, and only members can see them. The four safety and privacy papers were updated for photos and signed off. 80 automated tests pass.

**The plan:** a small trial at my own temple first. Monks and nuns plus a handful of trusted lay supporters, about 10 to 30 people, for about 4 weeks. Then temple by temple, the way Facebook spread one university at a time.

### Must be done before the first invite

| # | What | Who | Status |
|---|---|---|---|
| 1 | Ask the abbot to bless the trial: agree that the temple is named on the site, and who is invited | Josh | Asked by email 1 December 2026; waiting for a reply |
| 2 | Confirm the temple's name as shown on the site ("Wat Mahathat UK") | Josh | **Done** 30 November 2026 |
| 3 | ICO data protection fee: ask my Senior Advisor (Part 2), then pay or record why not | Josh | Asked by email 1 December 2026; waiting on advisor |
| 4 | Read and sign the four papers (Parts 4 to 7) | Josh | **Done** 1 December 2026 |

### Should be done before the first invite

| # | What | Who | Status |
|---|---|---|---|
| 5 | Test every feature on my phone | Josh | **Done** 30 November 2026 |
| 6 | Make the temple's invite code: Groups → Wat Mahathat UK → **Look after this temple** → about 30 uses. Write it on the join guide (Part 8) | Josh | To do |
| 7 | Start a "SanghaCircle feedback" group so people can say what's confusing or broken | Josh | **Done** 1 December 2026 |
| 8 | When the abbot or a trusted helper has joined, press **Make admin** next to them on the temple's page and give them Part 9 | Josh | To do |
| 9 | Warn people the first visit can take up to a minute (the free hosting sleeps) | In the guide | **Done** |

### Not needed for the trial

- Photos in posts or messages, email notifications for messages and paid hosting: wait until the trial shows what people actually want.

## How to judge the trial (after about 4 weeks)

- How many invited people joined, and how many came back in the last week.
- Whether people post, comment and message without needing help.
- What they say in the feedback group.
- Any reports, and whether they were handled within 2 days.

If people keep using it, add temples one at a time. Everything for that is already built: approve the temple's group, make its contact a temple admin, and give them Part 9.
"""

PARTS = [
    ("Getting ready for the temple pilot", "Work through the checklist"),
    ("ICO fee: note for my Senior Advisor", "Take to my Senior Advisor"),
    ("Terms of use and community guidelines", "Already live at /terms. Read to be familiar"),
    ("Illegal content risk assessment", "Signed 1 December 2026"),
    ("Children's access assessment", "Signed 1 December 2026"),
    ("Data protection impact assessment (DPIA)", "Signed 1 December 2026"),
    ("Record of processing", "Signed 1 December 2026"),
    ("How to join SanghaCircle (guide for temple members)", "Add the invite code, then print or share"),
    ("Looking after your temple (guide for temple admins)", "Give to the abbot or helper you make temple admin"),
]

EXTRA_CSS = """
.part { page-break-before: always; }
.ico-note h3 { font-family: Arial, sans-serif; font-size: 10pt; letter-spacing: 0.5px; color: #8a4b0f; margin-top: 12pt; }
.terms h1 { font-size: 15pt; }
.terms h2 { font-size: 12pt; }
"""


def ico_note_html(text):
    """The plain-text note: CAPITAL headings, numbered and dashed lists."""
    # Jaiway was called ThaiBridge AI until 21 November 2026.
    text = text.replace("ThaiBridge AI (thaibridge.smoald.com)", "@@SITE@@")
    text = text.replace("ThaiBridge", "Jaiway")
    text = text.replace("@@SITE@@", "Jaiway, formerly ThaiBridge AI (jaiway.smoald.com)")
    text = text.replace("(To Do,\n   sanghacircle, Jaiway, smoald.com)", "(To Do,\n   sanghacircle, thaibridge-ai, smoald.com)")
    blocks, out = re.split(r"\n\s*\n", text.strip()), []
    title = blocks.pop(0).splitlines()
    out.append(f"<h1>ICO Data Protection Fee: Note For My Senior Advisor</h1>")
    out.append(f"<p class='muted'>{inline(title[-1])} · updated {DATE}</p>")
    for block in blocks:
        lines = block.splitlines()
        head = re.match(r"^([A-Z'\" ]{4,})(\s*\(.*\))?$", lines[0])
        if head:
            words = head.group(1).strip().capitalize()
            words = re.sub(r"\bi\b", "I", words).replace("i've", "I've")
            out.append(f"<h3>{inline(words + ' ' + (head.group(2) or '').strip())}</h3>")
            lines = lines[1:]
        if not lines:
            continue
        if re.match(r"^(\d+\.|-)\s", lines[0].strip()):
            items = []  # [text, [sub-items]]; "-" lines under a numbered line nest inside it
            numbered = bool(re.match(r"^\d+\.", lines[0].strip()))
            for line in lines:
                s = line.strip()
                if re.match(r"^\d+\.\s", s) or (not numbered and s.startswith("- ")):
                    items.append([re.sub(r"^(\d+\.|-)\s", "", s), []])
                elif s.startswith("- "):
                    items[-1][1].append(s[2:])
                elif items[-1][1]:
                    items[-1][1][-1] += " " + s
                else:
                    items[-1][0] += " " + s
            tag = "ol" if numbered else "ul"
            out.append(f"<{tag}>" + "".join(
                f"<li>{inline(t)}" + ("<ul>" + "".join(f"<li>{inline(x)}</li>" for x in subs) + "</ul>"
                                      if subs else "") + "</li>" for t, subs in items) + f"</{tag}>")
        else:
            out.append(f"<p>{inline(' '.join(l.strip() for l in lines))}</p>")
    return "<div class='ico-note'>" + "".join(out) + "</div>"


def terms_html(page):
    section = re.search(r'<section class="narrow">(.*?)</section>', page, re.S).group(1)
    section = re.sub(r"<a [^>]*>(.*?)</a>", r"\1", section)  # links are read on paper
    return "<div class='terms'>" + section + "</div>"


def md(repo, path):
    return convert((repo / path).read_text(encoding="utf-8"))


def page(title, body, css=""):
    return ("<!doctype html><html><head><meta charset='utf-8'>"
            f"<title>{html.escape(title)}</title><style>{BASE_CSS}{EXTRA_CSS}{css}</style>"
            f"</head><body>{body}</body></html>")


def build_pack(repo, terms_page, ico_text):
    rows = "".join(f"<tr><td>{n}</td><td>{inline(w)}</td><td>{inline(d)}</td></tr>"
                   for n, (w, d) in enumerate(PARTS, 1))
    cover = (f"<section class='cover'><div class='tag'>SanghaCircle · Joshua Kay · {DATE}</div>"
             "<h1>Pilot launch pack</h1>"
             "<p>Everything for the trial at Wat Mahathat UK in one place. This replaces the 30 November pack, "
             "which was made before profile photos were added and the four papers were signed.</p>"
             "<table><thead><tr><th>Part</th><th>What it is</th><th>What to do with it</th></tr></thead>"
             f"<tbody>{rows}</tbody></table>"
             "<p style='font-size:9pt;color:#555'>Parts 4 to 7 were drafted with an AI assistant and are not "
             "legal advice. Check them against Ofcom's guidance (ofcom.org.uk/online-safety) and the ICO's "
             "(ico.org.uk). All four were signed off on 1 December 2026.</p></section>")
    sources = [
        convert(PART1),
        ico_note_html(ico_text),
        terms_html(terms_page),
        md(repo, "docs/online-safety/illegal-content-risk-assessment.md"),
        md(repo, "docs/online-safety/children-access-assessment.md"),
        md(repo, "docs/data-protection/dpia.md"),
        md(repo, "docs/data-protection/record-of-processing.md"),
        md(repo, "docs/pilot/how-to-join.md"),
        md(repo, "docs/pilot/temple-admin-guide.md"),
    ]
    body = [cover]
    for n, ((title, _), content) in enumerate(zip(PARTS, sources), 1):
        heading = f"<h1>{inline(title)}</h1>" if n == 1 else ""
        body.append(f"<section class='part'><div class='tag'>Part {n}</div>{heading}{content}</section>")
    return page("SanghaCircle Pilot Launch Pack", "".join(body))


SHEET_STEPS = [
    ("Ask the abbot", "Get their blessing for a small trial at the temple. Asked by email on 1 December "
     "2026: waiting for their reply. (The temple's name on the site, \"Wat Mahathat UK\", is confirmed.)", False),
    ("Ask my Senior Advisor about the ICO fee", "Asked by email on 1 December 2026: waiting for their reply. "
     "If they say pay, it's £47 a year by direct debit at ico.org.uk. The note is Part 2 of the pack.", False),
    ("Read and sign 4 papers", "Signed on 1 December 2026. The signed copy is <i>SanghaCircle Legal Papers "
     "(signed 1 December 2026).pdf</i>.", True),
    ("Try the site on my phone", "Done on 30 November 2026.", True),
    ("Make the temple's invite code", "Groups → Wat Mahathat UK → <b>Look after this temple</b>. Make a code "
     "with about 30 uses. Everyone who uses it gets the temple as their home. Write it on the join guide "
     "(Part 8).", False),
    ("Start a feedback group", "Done on 1 December 2026: \"SanghaCircle feedback\" is under Groups, ready "
     "for people to say what's broken or confusing.", True),
    ("Invite 10 to 30 people", "Monks, nuns and a few trusted lay supporters. Give them the join guide. "
     "After about 4 weeks, see if people kept using it.", False),
    ("Pick a temple admin", "When the abbot or a trusted helper has joined, press <b>Make admin</b> next to "
     "them on the temple's page and give them the temple admin guide (Part 9).", False),
]

SHEET_CSS = """
@page { margin: 14mm 16mm; }
body { font-size: 11pt; }
.step { display: flex; gap: 12pt; margin: 0 0 9pt; page-break-inside: avoid; }
.num { flex: 0 0 24pt; height: 24pt; border-radius: 50%; background: #c98a3a; color: #fff; font: bold 12pt Arial, sans-serif;
       display: flex; align-items: center; justify-content: center; }
.step.done .num { background: #6b8f5a; }
.step.done h3 { text-decoration: line-through; color: #555; }
.step h3 { margin: 2pt 0 2pt; font-size: 12pt; }
.step p { margin: 0; }
.foot { margin-top: 12pt; font-size: 9.5pt; color: #444; border-top: 1px solid #ccc; padding-top: 6pt; }
"""


def build_sheet():
    steps = "".join(
        f"<div class='step{' done' if done else ''}'><div class='num'>{'✓' if done else n}</div>"
        f"<div><h3>{html.escape(t)}</h3><p>{d}</p></div></div>"
        for n, (t, d, done) in enumerate(SHEET_STEPS, 1))
    body = (f"<div class='tag'>Updated {DATE}</div><h1>SanghaCircle trial: what I need to do</h1>"
            "<p>The website is ready. Before inviting people from the temple, do these things, in this order.</p>"
            f"{steps}<p class='foot'><b>Where things are:</b> the full pack is <i>SanghaCircle Pilot Launch Pack "
            f"({DATE}).pdf</i>, one folder up, and the signed papers are printed on their own in <i>SanghaCircle "
            "Legal Papers (signed 1 December 2026).pdf</i>, in the same folder as this sheet. Stuck on anything? "
            "Ask Claude.</p>")
    return page("SanghaCircle - What I Need To Do", body, SHEET_CSS)
