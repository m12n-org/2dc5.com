#!/usr/bin/env python3
"""Checks site/ before it can replace the live site: required files, page basics, the Content-Security-Policy against
the scripts the pages load, Cloudflare Pages' limits, and strings that look like credentials. Standard library only."""
import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlparse

SITE = Path(__file__).resolve().parent.parent / "site"
REQUIRED = ["index.html", "404.html", "style.css", "favicon.svg", "robots.txt", "_headers"]
MAX_FILES = 20000
MAX_BYTES = 25 * 1024 * 1024
SECRET = re.compile(
    r"(-----BEGIN [A-Z ]*PRIVATE KEY-----|\bgh[pousr]_[A-Za-z0-9]{30,}|\bgithub_pat_[A-Za-z0-9_]{30,}|\bAKIA[0-9A-Z]{16}\b"
    r"|\bcfut_[A-Za-z0-9]{20,}|\bBearer\s+[A-Za-z0-9._~+/=-]{20,}|\bCLOUDFLARE_API_TOKEN\b)"
)
problems = []


def fail(message):
    problems.append(message)


class Page(HTMLParser):
    def __init__(self):
        super().__init__()
        self.lang = self.title = self.canonical = self.viewport = self.description = None
        self.h1 = 0
        self.scripts = []
        self.styles = []
        self.inline_script = False
        self._in_title = False

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "html":
            self.lang = a.get("lang")
        elif tag == "title":
            self._in_title = True
            self.title = ""
        elif tag == "h1":
            self.h1 += 1
        elif tag == "meta" and a.get("name") == "viewport":
            self.viewport = a.get("content")
        elif tag == "meta" and a.get("name") == "description":
            self.description = a.get("content")
        elif tag == "link" and a.get("rel") == "canonical":
            self.canonical = a.get("href")
        elif tag == "link" and a.get("rel") == "stylesheet":
            self.styles.append(a.get("href"))
        elif tag == "script":
            if a.get("src"):
                self.scripts.append(a["src"])
            else:
                self.inline_script = True

    def handle_endtag(self, tag):
        if tag == "title":
            self._in_title = False

    def handle_data(self, data):
        if self._in_title:
            self.title += data


for name in REQUIRED:
    path = SITE / name
    if not path.is_file() or path.stat().st_size == 0:
        fail(f"site/{name} is missing or empty")

files = [p for p in SITE.rglob("*") if p.is_file()]
if len(files) > MAX_FILES:
    fail(f"{len(files)} files; Cloudflare Pages allows {MAX_FILES}")
for path in files:
    if path.stat().st_size > MAX_BYTES:
        fail(f"{path.relative_to(SITE)} is over 25 MiB, the Pages limit")
    if path.suffix in {".html", ".css", ".svg", ".txt", ".js", ".json", ".xml"} or path.name == "_headers":
        if SECRET.search(path.read_text(errors="replace")):
            fail(f"{path.relative_to(SITE)} contains something that looks like a credential")

headers = (SITE / "_headers").read_text() if (SITE / "_headers").is_file() else ""
csp = re.search(r"Content-Security-Policy:\s*(.+)", headers)
script_src = ""
if not csp:
    fail("_headers sets no Content-Security-Policy")
else:
    match = re.search(r"script-src\s+([^;]+)", csp.group(1))
    script_src = match.group(1) if match else ""
    if "'unsafe-inline'" in csp.group(1) or "'unsafe-eval'" in csp.group(1):
        fail("the Content-Security-Policy allows unsafe-inline or unsafe-eval")

for page in sorted(SITE.glob("*.html")):
    parser = Page()
    parser.feed(page.read_text())
    name = page.name
    if parser.lang != "en-GB":
        fail(f"{name}: <html lang> is {parser.lang!r}, expected 'en-GB'")
    if not parser.title or not parser.title.strip():
        fail(f"{name}: no <title>")
    if not parser.viewport:
        fail(f"{name}: no viewport meta")
    if parser.h1 != 1:
        fail(f"{name}: {parser.h1} <h1> elements, expected 1")
    if parser.inline_script:
        fail(f"{name}: an inline <script> would be blocked by the Content-Security-Policy")
    for src in parser.scripts:
        origin = "{0.scheme}://{0.netloc}".format(urlparse(src))
        if origin not in script_src.split():
            fail(f"{name}: script {src} comes from {origin}, which script-src does not allow")
    if name == "index.html":
        if parser.canonical != "https://2dc5.com/":
            fail(f"index.html: canonical is {parser.canonical!r}, expected 'https://2dc5.com/'")
        if not parser.description:
            fail("index.html: no meta description")

if problems:
    print("\n".join(f"::error::{p}" for p in problems))
    sys.exit(1)
print(f"site/ is fine: {len(files)} files")
