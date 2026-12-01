"""The four legal papers as one printable page, plus a small Markdown
converter for just the syntax the docs use (headings, tables, lists, bold,
italic, links, quotes, rules). Run build.py, not this file.
"""
import html
import re
from pathlib import Path

DOCS = [
    ("docs/online-safety/children-access-assessment.md", "Paper 1 of 4"),
    ("docs/online-safety/illegal-content-risk-assessment.md", "Paper 2 of 4"),
    ("docs/data-protection/record-of-processing.md", "Paper 3 of 4"),
    ("docs/data-protection/dpia.md", "Paper 4 of 4"),
]
SIGN_LINE = "Checked and agreed by: ______________________ (Joshua Kay)  Date: ____________"
# Once a paper is signed off, its last line becomes this, with the name and date filled in.
SIGNED_LINE = re.compile(r"Checked and agreed by: \*\*(.+?)\*\*\s+Date: \*\*(.+?)\*\*")
SIGNED_STATUS = re.compile(r"^\*\*Status:\*\* Signed off by (.+?) on (.+?)\.", re.MULTILINE)


def inline(text):
    text = html.escape(text, quote=False)
    text = re.sub(r"`([^`]+)`", r"<code>\1</code>", text)
    text = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", text)
    text = re.sub(r"(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])", r"<em>\1</em>", text)
    text = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r"\1 (\2)", text)
    return text


def cells(row):
    return [c.strip() for c in row.strip().strip("|").split("|")]


def convert(md):
    lines = md.splitlines()
    out, i = [], 0
    while i < len(lines):
        line = lines[i]
        if not line.strip():
            i += 1
        elif line.strip() == SIGN_LINE:
            out.append('<div class="sign"><div><span>Checked and agreed by</span><span class="line"></span>'
                       '<small>Joshua Kay</small></div><div><span>Date</span><span class="line short"></span>'
                       '</div></div>')
            i += 1
        elif SIGNED_LINE.fullmatch(line.strip()):
            name, date = SIGNED_LINE.fullmatch(line.strip()).groups()
            out.append(f'<div class="sign signed"><div><span>Checked and agreed by</span>'
                       f'<span class="filled">{html.escape(name)}</span></div><div><span>Date</span>'
                       f'<span class="filled">{html.escape(date)}</span></div></div>')
            i += 1
        elif line.startswith("#"):
            level = len(line) - len(line.lstrip("#"))
            out.append(f"<h{level}>{inline(line[level:].strip())}</h{level}>")
            i += 1
        elif line.strip() == "---":
            out.append("<hr>")
            i += 1
        elif line.startswith("|"):
            rows = []
            while i < len(lines) and lines[i].startswith("|"):
                rows.append(cells(lines[i]))
                i += 1
            head, body = rows[0], [r for r in rows[2:]]
            t = ["<table>"]
            if any(head):
                t.append("<thead><tr>" + "".join(f"<th>{inline(c)}</th>" for c in head) + "</tr></thead>")
            t.append("<tbody>" + "".join("<tr>" + "".join(f"<td>{inline(c)}</td>" for c in r) + "</tr>"
                                         for r in body) + "</tbody></table>")
            out.append("".join(t))
        elif line.startswith(">"):
            quote = []
            while i < len(lines) and lines[i].startswith(">"):
                quote.append(lines[i].lstrip("> ").rstrip())
                i += 1
            out.append(f"<blockquote>{inline(' '.join(quote))}</blockquote>")
        elif re.match(r"^\s*([-*]|\d+\.)\s", line):
            ordered = bool(re.match(r"^\s*\d+\.", line))
            items = []  # [text, [sub-items]]: an indented "-" line belongs to the item above it
            while i < len(lines) and (re.match(r"^\s*([-*]|\d+\.)\s", lines[i])
                                      or (lines[i].startswith("  ") and lines[i].strip())):
                text = re.sub(r"^\s*([-*]|\d+\.)\s", "", lines[i]).strip()
                marker = re.match(r"^\s*([-*]|\d+\.)\s", lines[i])
                if marker and lines[i].startswith(" ") and items:
                    items[-1][1].append(text)
                elif marker:
                    items.append([text, []])
                elif items[-1][1]:
                    items[-1][1][-1] += " " + text
                else:
                    items[-1][0] += " " + text
                i += 1
            tag = "ol" if ordered else "ul"
            out.append(f"<{tag}>" + "".join(
                f"<li>{inline(x)}" + ("<ul>" + "".join(f"<li>{inline(y)}</li>" for y in subs) + "</ul>"
                                      if subs else "") + "</li>" for x, subs in items) + f"</{tag}>")
        else:
            para = []
            while i < len(lines) and lines[i].strip() and not re.match(r"^(#|\||>|---$|\s*([-*]|\d+\.)\s)", lines[i]):
                para.append(lines[i].strip())
                i += 1
            out.append(f"<p>{inline(' '.join(para))}</p>")
    return "\n".join(out)


CSS = """
@page { size: A4; margin: 18mm 16mm 18mm 16mm; }
body { font-family: Georgia, 'Times New Roman', serif; font-size: 10.5pt; line-height: 1.45; color: #111; }
h1 { font-size: 19pt; margin: 0 0 6pt; color: #8a4b0f; }
h2 { font-size: 13pt; margin: 16pt 0 5pt; border-bottom: 1px solid #ccc; padding-bottom: 2pt; }
h3 { font-size: 11.5pt; margin: 12pt 0 4pt; }
p, li { margin: 0 0 6pt; }
table { width: 100%; border-collapse: collapse; margin: 6pt 0 10pt; font-size: 9.5pt; page-break-inside: auto; }
tr { page-break-inside: avoid; }
th, td { border: 1px solid #999; padding: 4pt 5pt; vertical-align: top; text-align: left; }
th { background: #f1e6d8; }
td:empty::after { content: ""; display: inline-block; min-height: 16pt; }
blockquote { margin: 8pt 0; padding: 6pt 10pt; border-left: 3px solid #c98a3a; background: #faf5ee; font-style: italic; }
code { font-family: Consolas, monospace; font-size: 9pt; }
hr { border: 0; border-top: 1px solid #ccc; margin: 12pt 0; }
.doc { page-break-before: always; }
.tag { font-family: Arial, sans-serif; font-size: 8.5pt; letter-spacing: 1px; text-transform: uppercase; color: #8a4b0f; margin-bottom: 2pt; }
.sign { margin-top: 26pt; padding: 12pt; border: 1.5px solid #333; display: flex; gap: 24pt; page-break-inside: avoid; }
.sign div { display: flex; flex-direction: column; flex: 2; }
.sign div + div { flex: 1; }
.sign span:first-child { font-weight: bold; font-family: Arial, sans-serif; font-size: 9.5pt; }
.sign .line { border-bottom: 1px solid #000; height: 30pt; }
.sign small { color: #555; margin-top: 2pt; }
.sign .filled { border-bottom: 1px solid #000; padding: 8pt 0 2pt; font-size: 12pt; }
.cover h1 { font-size: 24pt; margin-top: 40pt; }
.cover .box { border: 1.5px solid #c98a3a; padding: 12pt 16pt; margin: 16pt 0; background: #faf5ee; }
.cover ol li { margin-bottom: 8pt; }
.cover td:last-child { width: 30%; }
"""

COVER = """
<section class="cover">
<div class="tag">SanghaCircle</div>
<h1>Four papers to read and sign</h1>
<p>These are the safety and privacy papers SanghaCircle needs before real members join. They say, in short, that the site is <strong>low risk</strong>, that it's <strong>for adults only</strong>, and that <strong>members' information is protected</strong>.</p>
<div class="box">
<p><strong>How to do it</strong></p>
<ol>
<li>Read each paper with a pen in hand. Ask yourself: <em>"Is this true, and am I happy to stand behind it?"</em></li>
<li>Mark anything wrong or unclear in the margin. Don't sign that paper yet.</li>
<li>In Paper 4, tick the ☐ box for each measure you agree with (Step 6).</li>
<li>If a paper is right, sign and date the box at the end of it.</li>
<li>Tell Claude which papers you signed and what you marked. Claude will make any changes, record your sign-off in the project, and reprint any page that changed.</li>
</ol>
</div>
<table>
<thead><tr><th>Paper</th><th>What it's about</th><th>Signed?</th></tr></thead>
<tbody>
<tr><td>1. Children's access assessment</td><td>Is the site likely to be used by children? (Online Safety Act)</td><td>☐</td></tr>
<tr><td>2. Illegal content risk assessment</td><td>What harm could happen on the site, and what stops it (Online Safety Act)</td><td>☐</td></tr>
<tr><td>3. Record of processing</td><td>What personal information is kept, why, and for how long (UK GDPR)</td><td>☐</td></tr>
<tr><td>4. Data protection impact assessment (DPIA)</td><td>The privacy risks of holding members' religion and messages, and how they're reduced (UK GDPR)</td><td>☐</td></tr>
</tbody></table>
<p style="font-size:9pt;color:#555">These were drafted with an AI assistant and are not legal advice. Each paper says which official guidance (Ofcom or the ICO) to check it against. They replace Parts 4–7 of the 13 November Pilot Launch Pack, which was printed before temple admins and monastic confirmation were added.</p>
</section>
"""


SIGNED_COVER = """
<section class="cover">
<div class="tag">SanghaCircle</div>
<h1>Four safety and privacy papers: signed</h1>
<p>These are the safety and privacy papers SanghaCircle needs before real members join. They say, in short, that the site is <strong>low risk</strong>, that it's <strong>for adults only</strong>, and that <strong>members' information is protected</strong>.</p>
<p>All four were checked and signed off by <strong>{name}</strong> on <strong>{date}</strong>, after every safety measure they describe was checked against the live site.</p>
<table>
<thead><tr><th>Paper</th><th>What it's about</th><th>Signed off</th></tr></thead>
<tbody>
<tr><td>1. Children's access assessment</td><td>Is the site likely to be used by children? (Online Safety Act)</td><td>☑ {date}</td></tr>
<tr><td>2. Illegal content risk assessment</td><td>What harm could happen on the site, and what stops it (Online Safety Act)</td><td>☑ {date}</td></tr>
<tr><td>3. Record of processing</td><td>What personal information is kept, why, and for how long (UK GDPR)</td><td>☑ {date}</td></tr>
<tr><td>4. Data protection impact assessment (DPIA)</td><td>The privacy risks of holding members' religion, messages and photos, and how they're reduced (UK GDPR)</td><td>☑ {date}</td></tr>
</tbody></table>
<p>Each paper is reviewed at least once a year, and again before any big change to the site.</p>
<p style="font-size:9pt;color:#555">These were drafted with an AI assistant and are not legal advice. Each paper says which official guidance (Ofcom or the ICO) it follows. This copy replaces the unsigned "Legal Papers to Sign" of 30 November 2026.</p>
</section>
"""


def signed_off(texts):
    """(name, date) if every paper says it's signed off by the same person on the same day, else None."""
    found = {m.groups() if (m := SIGNED_STATUS.search(t)) else None for t in texts}
    return found.pop() if len(found) == 1 and None not in found else None


def build_legal(repo):
    """Return (file name, HTML): a signed copy once all four are signed off, otherwise papers to sign."""
    repo = Path(repo)
    texts = [(repo / path).read_text(encoding="utf-8") for path, _ in DOCS]
    signed = signed_off(texts)
    body = [SIGNED_COVER.format(name=html.escape(signed[0]), date=html.escape(signed[1])) if signed else COVER]
    for (_, tag), md in zip(DOCS, texts):
        body.append(f'<section class="doc"><div class="tag">{tag}</div>{convert(md)}</section>')
    page = ("<!doctype html><html><head><meta charset='utf-8'><title>SanghaCircle legal papers</title>"
            f"<style>{CSS}</style></head><body>{''.join(body)}</body></html>")
    return (f"SanghaCircle Legal Papers (signed {signed[1]}).pdf" if signed else None), page
