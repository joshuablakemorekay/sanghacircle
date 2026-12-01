"""Rebuild SanghaCircle's printouts as PDFs:

  - SanghaCircle Pilot Launch Pack (<date>).pdf    nine parts, everything for the pilot
  - SanghaCircle - What I Need To Do (<date>).pdf  the one-page to-do sheet
  - SanghaCircle - How to Join (guide for temple members, <date>).pdf  for temple members
  - SanghaCircle Legal Papers to Sign (<date>).pdf the four papers with signature boxes
    (or "Legal Papers (signed <date>).pdf", with names and dates filled in, once all four are signed off)

How it works: the repo's Markdown docs are turned into HTML, and Chrome (which is
already installed) prints that HTML to PDF. Nothing to pip install.

Run from the project folder:
    .venv\\Scripts\\python.exe scripts\\print_pack\\build.py ^
        --ico-note "C:\\Users\\joshk\\OneDrive\\Documents\\Documents\\SMOALD\\To Do\\ICO Fee - Note for my Senior Advisor.txt" ^
        --out "C:\\Users\\joshk\\OneDrive\\Documents\\Documents\\SMOALD\\sanghacircle"

The ICO note is read from OneDrive, not kept in the repo: it holds private
business details and this repo may be made public. The terms of use (Part 3)
are fetched from the live site so the printout matches what members agreed to.

Before rebuilding, update DATE and the hand-written statuses in launch_pack.py.
Existing PDFs with the same name are never overwritten.
"""
import argparse
import shutil
import subprocess
import sys
import tempfile
import urllib.request
from pathlib import Path

from launch_pack import DATE, build_pack, build_sheet, md, page
from legal_papers import build_legal

REPO = Path(__file__).resolve().parents[2]
TERMS_URL = "https://sanghacircle.onrender.com/terms"
CHROME_PLACES = [
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
]


def find_browser():
    for place in CHROME_PLACES:
        if Path(place).exists():
            return place
    return shutil.which("chrome") or shutil.which("msedge") or sys.exit("Couldn't find Chrome or Edge.")


def print_to_pdf(browser, html_file, pdf_file):
    subprocess.run([browser, "--headless=new", "--disable-gpu", "--no-pdf-header-footer",
                    f"--print-to-pdf={pdf_file}", html_file.as_uri()],
                   check=True, capture_output=True, timeout=120)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--ico-note", required=True, help="the ICO note .txt for Part 2")
    parser.add_argument("--out", required=True, help="folder to save the PDFs in")
    args = parser.parse_args()

    out = Path(args.out)
    print("Fetching the live terms of use (the site may take a minute to wake up)...")
    with urllib.request.urlopen(TERMS_URL, timeout=90) as reply:
        terms_page = reply.read().decode("utf-8")
    ico_text = Path(args.ico_note).read_text(encoding="utf-8")

    legal_name, legal_page = build_legal(REPO)  # named by its signing date once signed
    pages = {
        f"SanghaCircle Pilot Launch Pack ({DATE}).pdf": build_pack(REPO, terms_page, ico_text),
        f"SanghaCircle - What I Need To Do ({DATE}).pdf": build_sheet(),
        legal_name or f"SanghaCircle Legal Papers to Sign ({DATE}).pdf": legal_page,
        f"SanghaCircle - How to Join (guide for temple members, {DATE}).pdf":
            page("SanghaCircle - How to Join", md(REPO, "docs/pilot/how-to-join.md")),
    }
    browser = find_browser()
    with tempfile.TemporaryDirectory() as tmp:
        for name, html_text in pages.items():
            target = out / name
            if target.exists():
                print(f"Skipped (already exists, not overwritten): {target}")
                continue
            html_file = Path(tmp) / "page.html"
            html_file.write_text(html_text, encoding="utf-8")
            print_to_pdf(browser, html_file, target)
            print(f"Made: {target}")


if __name__ == "__main__":
    main()
