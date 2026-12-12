#!/usr/bin/env python3
"""Checks site/ before it can replace the live site: required files, page basics, links and assets that resolve, the
header and footer shared by every page, the Content-Security-Policy against what the pages load, forms against the Pages
Function they post to, Cloudflare Pages' limits, and strings that look like credentials (in site/ and in the code that
deploys with it). Standard library only."""
import hashlib
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "site"
ORIGIN = "https://2dc5.com"
REQUIRED = [
    "index.html", "404.html", "style.css", "robots.txt", "sitemap.xml", "_headers", "favicon.ico", "icon-192.png",
    "apple-touch-icon.png", "images/logo.webp", "images/logo-clear.webp", "images/og.png",
    "fonts/montserrat-latin-wght-normal.woff2", "fonts/OFL.txt",
    "shop/index.html", "custom-cutting/index.html", "materials/index.html", "for-businesses/index.html",
    "quote/index.html", "quote/sent/index.html", "quote/problem/index.html", "_routes.json", "signage/index.html", "search/index.html", "account/index.html", "cart/index.html",
]
MAX_FILES = 20000
MAX_BYTES = 25 * 1024 * 1024
SECRET = re.compile(
    r"(-----BEGIN [A-Z ]*PRIVATE KEY-----|\bgh[pousr]_[A-Za-z0-9]{30,}|\bgithub_pat_[A-Za-z0-9_]{30,}|\bAKIA[0-9A-Z]{16}\b"
    r"|\bcfut_[A-Za-z0-9]{20,}|\bBearer\s+[A-Za-z0-9._~+/=-]{20,}|\bCLOUDFLARE_API_TOKEN\b)"
)
problems = []
STYLE_LINK = re.compile(r'(<link rel="stylesheet" href=")/style\.css(?:\?v=[0-9a-f]+)?(")')


def style_version():
    """A short fingerprint of style.css. Cloudflare and browsers keep a stylesheet for as long as its address stays the same, so
    a changed stylesheet needs a new address: the pages link /style.css?v=<this>, and the check fails when they do not."""
    return hashlib.sha256((SITE / "style.css").read_bytes()).hexdigest()[:10]


if "--stamp" in sys.argv:
    version = style_version()
    changed = 0
    for page in sorted(SITE.rglob("*.html")):
        text = page.read_text()
        stamped = STYLE_LINK.sub(rf"\g<1>/style.css?v={version}\g<2>", text)
        if stamped != text:
            page.write_text(stamped)
            changed += 1
    print(f"stamped style.css?v={version} into {changed} page(s)")
    sys.exit(0)


def fail(message):
    problems.append(message)


class Page(HTMLParser):
    def __init__(self):
        super().__init__()
        self.lang = self.title = self.canonical = self.viewport = self.description = None
        self.h1 = 0
        self.scripts = []
        self.refs = []          # local and external href/src values with the tag that carries them
        self.images = []
        self.forms = []
        self.preloads = []
        self.inline_script = self.inline_style = False
        self._in_title = False

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if "style" in a:
            self.inline_style = True
        if tag == "html":
            self.lang = a.get("lang")
        elif tag == "title":
            self._in_title = True
            self.title = ""
        elif tag == "style":
            self.inline_style = True
        elif tag == "h1":
            self.h1 += 1
        elif tag == "meta" and a.get("name") == "viewport":
            self.viewport = a.get("content")
        elif tag == "meta" and a.get("name") == "description":
            self.description = a.get("content")
        elif tag == "link" and a.get("rel") == "canonical":
            self.canonical = a.get("href")
        elif tag == "script":
            if a.get("src"):
                self.scripts.append(a["src"])
            else:
                self.inline_script = True
        elif tag == "img":
            self.images.append(a)
        elif tag == "form":
            self.forms.append(a)
        if tag == "link" and a.get("rel") == "preload" and a.get("href"):
            self.preloads.append(a["href"])
        for key in ("href", "src"):
            if key in a and tag != "script" and not (tag == "link" and a.get("rel") == "canonical"):
                self.refs.append((tag, a[key]))

    def handle_endtag(self, tag):
        if tag == "title":
            self._in_title = False

    def handle_data(self, data):
        if self._in_title:
            self.title += data


def resolve(ref, page):
    """The file a local reference points at, or None when it is not a local reference."""
    parsed = urlparse(ref)
    if parsed.scheme or parsed.netloc:
        return None
    path = parsed.path
    if not path:
        return page
    target = SITE / path.lstrip("/") if path.startswith("/") else page.parent / path
    return target / "index.html" if path.endswith("/") else target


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

for folder in ("src", "functions", "test"):
    for path in sorted((ROOT / folder).rglob("*")) if (ROOT / folder).is_dir() else []:
        if path.is_file() and SECRET.search(path.read_text(errors="replace")):
            fail(f"{path.relative_to(ROOT)} contains something that looks like a credential")

routes = SITE / "_routes.json"
if routes.is_file():
    try:
        spec = json.loads(routes.read_text())
        if spec.get("version") != 1 or spec.get("include") != ["/api/*"] or spec.get("exclude") != []:
            fail('_routes.json must be {"version":1,"include":["/api/*"],"exclude":[]}: only /api/ runs a Function, every other address is a file')
    except ValueError:
        fail("_routes.json is not valid JSON")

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

css = SITE / "style.css"
if css.is_file():
    for url in re.findall(r"url\(\s*[\"']?([^\"')]+)", css.read_text()):
        target = resolve(url, css)
        if target is None:
            fail(f"style.css loads {url}, which is not on this site")
        elif not target.is_file():
            fail(f"style.css refers to {url}, which does not exist")

shared = {}
for page in sorted(SITE.rglob("*.html")):
    rel = page.relative_to(SITE)
    name = str(rel)
    text = page.read_text()
    parser = Page()
    parser.feed(text)
    if parser.lang != "en-GB":
        fail(f"{name}: <html lang> is {parser.lang!r}, expected 'en-GB'")
    if not parser.title or not parser.title.strip():
        fail(f"{name}: no <title>")
    if not parser.viewport:
        fail(f"{name}: no viewport meta")
    expected_link = f'<link rel="stylesheet" href="/style.css?v={style_version()}">'
    if expected_link not in text:
        fail(f"{name}: the stylesheet link is not {expected_link}; run python3 -I scripts/check-site.py --stamp")
    if not parser.description:
        fail(f"{name}: no meta description")
    if parser.h1 != 1:
        fail(f"{name}: {parser.h1} <h1> elements, expected 1")
    for form in parser.forms:
        action = form.get("action") or ""
        function = ROOT / "functions" / (action.strip("/") + ".js") if action.startswith("/api/") else None
        external_site_search = name == "search/index.html" and action == "https://www.google.com/search" and (form.get("method") or "").lower() == "get"
        if not external_site_search and ((form.get("method") or "").lower() != "post" or function is None or not function.is_file()):
            fail(f"{name}: a <form> must post to a Pages Function under /api/ that exists in functions/ (method {form.get('method')!r}, action {action!r})")
        if "enctype" in form and form["enctype"] not in {"multipart/form-data", "application/x-www-form-urlencoded"}:
            fail(f"{name}: a <form> has an enctype the Function does not read ({form['enctype']})")
        if "form-action 'self'" not in (csp.group(1) if csp else ""):
            fail(f"{name}: a <form> needs form-action 'self' in the Content-Security-Policy")
        if external_site_search and "https://www.google.com" not in (csp.group(1) if csp else ""):
            fail(f"{name}: the site search needs Google in form-action in the Content-Security-Policy")
    if name == "quote/problem/index.html" and text.count("<!--problem-->") != 1:
        fail("quote/problem/index.html must hold the <!--problem--> marker exactly once: the Function writes the reasons there")
    if parser.inline_script:
        fail(f"{name}: an inline <script> would be blocked by the Content-Security-Policy")
    if parser.inline_style:
        fail(f"{name}: an inline style would be blocked by the Content-Security-Policy")
    for src in parser.scripts:
        origin = "{0.scheme}://{0.netloc}".format(urlparse(src))
        if origin not in script_src.split():
            fail(f"{name}: script {src} comes from {origin}, which script-src does not allow")
    for img in parser.images:
        if "alt" not in img:
            fail(f"{name}: an <img> ({img.get('src')}) has no alt attribute")
        if not (img.get("width") and img.get("height")):
            fail(f"{name}: <img {img.get('src')}> has no width and height, so the page would shift as it loads")
    for tag, ref in parser.refs + [("link", p) for p in parser.preloads]:
        parsed = urlparse(ref)
        if parsed.scheme == "mailto":
            continue
        if parsed.scheme or parsed.netloc:
            if tag == "meta":
                continue
            fail(f"{name}: <{tag}> points at {ref}, an address outside this site")
            continue
        target = resolve(ref, page)
        if target is not None and not target.is_file():
            fail(f"{name}: {ref} does not exist")
    # canonical: the page's own address, except the 404 page, which has none
    if name == "404.html":
        if parser.canonical:
            fail("404.html: a canonical link would point every missing address at one page")
    else:
        path = "/" if name == "index.html" else "/" + str(rel.parent) + "/"
        if parser.canonical != ORIGIN + path:
            fail(f"{name}: canonical is {parser.canonical!r}, expected {ORIGIN + path!r}")
    # header and footer must be identical on every page, apart from which link is current
    for part in ("header", "footer"):
        found = re.search(rf"<{part}\b.*?</{part}>", text, re.S)
        if not found:
            fail(f"{name}: no <{part}>")
        else:
            shared.setdefault(part, {})[name] = found.group(0).replace(' aria-current="page"', "")

for part, versions in shared.items():
    distinct = set(versions.values())
    if len(distinct) > 1:
        odd = [n for n, v in versions.items() if list(versions.values()).count(v) == min(list(versions.values()).count(d) for d in distinct)]
        fail(f"the <{part}> differs between pages ({', '.join(sorted(odd))})")

if problems:
    print("\n".join(f"::error::{p}" for p in problems))
    sys.exit(1)
print(f"site/ is fine: {len(files)} files, {len(list(SITE.rglob('*.html')))} pages")
