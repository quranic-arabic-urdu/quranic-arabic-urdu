#!/usr/bin/env python3
"""Check the built public site before it is deployed. Exits with status 1 on any error.

Checks every HTML page for: one <title>, a meta description, canonical URL (indexable pages),
exactly one <h1> (indexable pages), valid JSON-LD, balanced tags, unique ids, internal links and
#anchors that resolve under Cloudflare Pages' clean URLs, no links into the excluded sections,
and no broken text (U+FFFD, leftover {{placeholders}}, escaped tags). Also checks sitemap.xml,
robots.txt, _redirects, site.webmanifest, llms.txt, the PDF volumes, file counts and sizes,
and banned dash characters in everything this project writes itself.

Usage: python3 scripts/check_public_site.py [--out public]
"""
import argparse
import json
import os
import re
import sys
import xml.etree.ElementTree as ET
from html.parser import HTMLParser
from urllib.parse import unquote, urljoin, urlparse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_public_site import MAX_ASSET_BYTES, PDF_VOLUMES, clean_url, load_config  # noqa: E402
from qcommon import ROOT  # noqa: E402

VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}
BANNED = re.compile(r"[\u2010-\u2015\u2212]")
GENERATED_PAGES = {"index.html", "about.html", "sources.html", "privacy.html", "contribute.html", "404.html"}
MAX_FILES = 20000


class Page(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack, self.errors, self.ids, self.links = [], [], [], []
        self.titles = self.h1 = 0
        self.meta, self.canonical, self.lang, self.ld = {}, None, None, []
        self._in_ld, self._buf = False, []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag not in VOID:
            self.stack.append((tag, self.getpos()[0]))
        if "id" in a:
            self.ids.append(a["id"])
        if tag == "html":
            self.lang = a.get("lang")
        if tag == "title":
            self.titles += 1
        if tag == "h1":
            self.h1 += 1
        if tag == "meta" and a.get("name"):
            self.meta[a["name"]] = a.get("content", "")
        if tag == "meta" and a.get("property"):
            self.meta[a["property"]] = a.get("content", "")
        if tag == "link" and a.get("rel") == "canonical":
            self.canonical = a.get("href")
        for attr in ("href", "src"):
            if tag == "link" and a.get("rel") == "canonical":
                continue  # canonical URLs are absolute by design; checked separately
            if a.get(attr) is not None:
                self.links.append((tag, a[attr]))
        if tag == "script" and a.get("type") == "application/ld+json":
            self._in_ld, self._buf = True, []

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag not in VOID and self.stack and self.stack[-1][0] == tag:
            self.stack.pop()

    def handle_endtag(self, tag):
        if tag in VOID:
            return
        if tag == "script" and self._in_ld:
            self.ld.append("".join(self._buf))
            self._in_ld = False
        if self.stack and self.stack[-1][0] == tag:
            self.stack.pop()
            return
        if any(t == tag for t, _ in self.stack):
            while self.stack and self.stack[-1][0] != tag:
                t, line = self.stack.pop()
                self.errors.append(f"<{t}> opened on line {line} is not closed before </{tag}>")
            self.stack.pop()
        else:
            self.errors.append(f"stray </{tag}> on line {self.getpos()[0]}")

    def handle_data(self, data):
        if self._in_ld:
            self._buf.append(data)


def url_to_file(public, path):
    """File Cloudflare Pages would serve for a URL path, or None."""
    path = unquote(path)
    if not path.startswith("/"):
        return None
    full = os.path.join(public, path.lstrip("/"))
    if path.endswith("/"):
        f = os.path.join(full, "index.html")
        return f if os.path.isfile(f) else None
    if os.path.isfile(full):
        return full
    if os.path.isfile(full + ".html"):
        return full + ".html"
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(ROOT, "public"))
    args = ap.parse_args()
    public = os.path.abspath(args.out)
    cfg = load_config()
    site = cfg["site_url"]
    errors, warnings = [], []
    err = errors.append

    if not os.path.isdir(public):
        sys.exit(f"{public} does not exist; build it first")

    all_files = []
    for d, _, fs in os.walk(public):
        for f in fs:
            all_files.append(os.path.relpath(os.path.join(d, f), public).replace(os.sep, "/"))
    if len(all_files) > MAX_FILES:
        err(f"{len(all_files)} files, over the Cloudflare Pages free limit of {MAX_FILES}")
    for rel in all_files:
        size = os.path.getsize(os.path.join(public, rel))
        if size > MAX_ASSET_BYTES:
            err(f"{rel} is {size / 2**20:.1f} MiB, over the 25 MiB limit")
        if rel.startswith(("05-", "06-")) or "/_local/" in "/" + rel:
            err(f"{rel} must not be published")
        if os.path.basename(rel).startswith(".") or rel.endswith((".py", ".md", ".sh", ".mjs", ".json")) \
                and rel != "site.webmanifest":
            err(f"{rel} looks like a working file and should not be published")

    html_files = sorted(r for r in all_files if r.endswith(".html"))
    pages = {}
    for rel in html_files:
        text = open(os.path.join(public, rel), encoding="utf-8").read()
        p = Page()
        p.feed(text)
        p.close()
        pages[rel] = (p, text)

    sitemap_should = set()
    ext_domains = {}
    linked = set()  # pages some other page links to
    banned_in_source = 0
    for rel, (p, text) in pages.items():
        where = rel
        for e in p.errors[:5]:
            err(f"{where}: {e}")
        for t, line in p.stack:
            if t not in ("html", "body", "head"):
                err(f"{where}: <{t}> opened on line {line} is never closed")
        dup = {i for i in p.ids if p.ids.count(i) > 1}
        if dup:
            err(f"{where}: duplicate ids {sorted(dup)[:5]}")
        if p.lang != "ur":
            err(f"{where}: <html lang> should be 'ur', got {p.lang!r}")
        if p.titles != 1:
            err(f"{where}: {p.titles} <title> elements")
        robots = p.meta.get("robots", "")
        noindex = "noindex" in robots
        desc = p.meta.get("description", "").strip()
        if len(desc) < 40:
            err(f"{where}: meta description missing or too short ({len(desc)} chars)")
        elif len(desc) > 220:
            warnings.append(f"{where}: meta description is {len(desc)} chars (search engines show about 155)")
        for key in ("og:title", "og:description", "og:image", "og:url", "twitter:card", "author"):
            if not p.meta.get(key):
                err(f"{where}: missing <meta {key}>")
        if not noindex:
            expected = site + clean_url(rel)
            if p.canonical != expected:
                err(f"{where}: canonical is {p.canonical!r}, expected {expected!r}")
            if p.h1 != 1:
                err(f"{where}: {p.h1} <h1> elements (expected 1)")
            sitemap_should.add(expected)
        if not p.ld:
            err(f"{where}: no JSON-LD structured data")
        for block in p.ld:
            try:
                data = json.loads(block)
                if data.get("@context") != "https://schema.org":
                    err(f"{where}: JSON-LD without schema.org context")
            except json.JSONDecodeError as e:
                err(f"{where}: JSON-LD does not parse: {e}")
        if "\ufffd" in text:
            err(f"{where}: contains U+FFFD (broken character) x{text.count(chr(0xFFFD))}")
        for bad in ("{{", "&lt;span", "&lt;br", "Traceback (most recent", ">undefined<", ">NaN<"):
            if bad in text:
                err(f"{where}: contains leftover text {bad!r}")
        # banned dashes: everything in generated pages; head and footer (our additions) elsewhere
        if rel in GENERATED_PAGES:
            if BANNED.search(text):
                err(f"{where}: banned dash character")
        else:
            ours = text[: text.find("</head>")] + "".join(re.findall(r"<footer>.*?</footer>", text, re.S))
            if BANNED.search(re.sub(r"<script type=\"application/ld\+json\">.*?</script>", "", ours, flags=re.S)):
                err(f"{where}: banned dash character in head or footer")
            banned_in_source += len(BANNED.findall(text))
        # links
        base = "/" if rel == "404.html" else clean_url(rel)
        for tag, href in p.links:
            if not href:
                err(f"{where}: empty link on <{tag}>")
                continue
            u = urlparse(href)
            if u.scheme in ("http", "https"):
                if u.scheme == "http" and u.netloc != "tanzil.net":
                    warnings.append(f"{where}: insecure http link {href}")
                ext_domains[u.netloc] = ext_domains.get(u.netloc, 0) + 1
                if href.startswith(site + "/") or href == site:
                    err(f"{where}: absolute link to own site (use a relative link): {href}")
                continue
            if u.scheme in ("mailto", "tel", "data"):
                continue
            if u.scheme:
                err(f"{where}: unexpected link scheme {href}")
                continue
            target_url = urlparse(urljoin("https://x" + base, href))
            path = target_url.path
            if href.startswith("#"):
                path = base
            target = url_to_file(public, path)
            if not target:
                if os.path.isdir(os.path.join(public, unquote(path).lstrip("/"))):
                    err(f"{where}: link {href} needs a trailing slash")
                else:
                    err(f"{where}: broken link {href}")
                continue
            trel = os.path.relpath(target, public).replace(os.sep, "/")
            if trel != rel:
                linked.add(trel)
            if target.endswith(".html") and target_url.fragment:
                if target_url.fragment not in pages[trel][0].ids:
                    err(f"{where}: anchor #{target_url.fragment} not found in {trel}")
            if tag == "a" and href.endswith(".html"):
                warnings.append(f"{where}: link still ends in .html: {href}")

    # orphans: a page nothing links to is usually a leftover from an old build
    for orphan in sorted(set(pages) - linked - {"index.html", "404.html"})[:20]:
        err(f"{orphan}: no other page links to it (a leftover from an earlier build?)")

    # sitemap
    sm_path = os.path.join(public, "sitemap.xml")
    try:
        root = ET.parse(sm_path).getroot()
        ns = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}
        locs = [e.text for e in root.findall("s:url/s:loc", ns)]
        for e in root.findall("s:url/s:lastmod", ns):
            if not re.match(r"^\d{4}-\d{2}-\d{2}$", e.text or ""):
                err(f"sitemap.xml: bad lastmod {e.text!r}")
        if len(locs) != len(set(locs)):
            err("sitemap.xml: duplicate URLs")
        if len(locs) > 50000:
            err("sitemap.xml: over 50,000 URLs, split it")
        for loc in locs:
            if not loc.startswith(site + "/"):
                err(f"sitemap.xml: URL outside the site: {loc}")
            elif not url_to_file(public, loc[len(site):]):
                err(f"sitemap.xml: URL has no page: {loc}")
        for missing in sorted(sitemap_should - set(locs))[:10]:
            err(f"sitemap.xml: indexable page missing: {missing}")
        for extra in sorted(set(locs) - sitemap_should)[:10]:
            err(f"sitemap.xml: lists a page that is noindex or missing: {extra}")
    except (ET.ParseError, FileNotFoundError) as e:
        err(f"sitemap.xml: {e}")
        locs = []

    robots_txt = open(os.path.join(public, "robots.txt"), encoding="utf-8").read()
    if f"Sitemap: {site}/sitemap.xml" not in robots_txt:
        err("robots.txt: Sitemap line does not match site_url")
    if re.search(r"^Disallow:\s*/\s*$", robots_txt, re.M):
        err("robots.txt blocks the whole site")

    for line in open(os.path.join(public, "_redirects"), encoding="utf-8"):
        parts = line.split()
        if not parts or parts[0].startswith("#"):
            continue
        if len(parts) != 3 or parts[2] not in ("301", "302", "307", "308"):
            err(f"_redirects: bad line {line.strip()!r}")
            continue
        if parts[1].startswith("/") and not url_to_file(public, parts[1].split("#")[0]):
            err(f"_redirects: target has no page: {parts[1]}")
        if url_to_file(public, parts[0]):
            warnings.append(f"_redirects: {parts[0]} is also a real page; the page wins on Cloudflare Pages")

    hdr = open(os.path.join(public, "_headers"), encoding="utf-8").read()
    if "Content-Security-Policy" not in hdr:
        err("_headers: no Content-Security-Policy")

    try:
        man = json.load(open(os.path.join(public, "site.webmanifest"), encoding="utf-8"))
        for ic in man.get("icons", []):
            if not url_to_file(public, ic["src"]):
                err(f"site.webmanifest: icon missing {ic['src']}")
    except (json.JSONDecodeError, KeyError) as e:
        err(f"site.webmanifest: {e}")

    llms = open(os.path.join(public, "llms.txt"), encoding="utf-8").read()
    for url in re.findall(r"\((https://[^)\s]+)\)", llms):
        if url.startswith(site) and not url_to_file(public, urlparse(url).path or "/"):
            err(f"llms.txt: link has no page: {url}")

    for fname, *_ in PDF_VOLUMES:
        f = os.path.join(public, "02-Grammar-Book", fname)
        if not os.path.isfile(f):
            err(f"PDF missing: 02-Grammar-Book/{fname} (run scripts/make_grammar_pdf.py)")
        elif open(f, "rb").read(5) != b"%PDF-":
            err(f"02-Grammar-Book/{fname} is not a PDF")

    for name in ("robots.txt", "llms.txt", "_headers", "_redirects", "site.webmanifest", "sitemap.xml"):
        if BANNED.search(open(os.path.join(public, name), encoding="utf-8").read()):
            err(f"{name}: banned dash character")

    print(f"checked {len(html_files)} pages, {len(all_files)} files, {len(locs)} sitemap URLs")
    print("external links by domain: " + ", ".join(f"{d} ({n})" for d, n in sorted(ext_domains.items())))
    if banned_in_source:
        print(f"note: {banned_in_source} dash characters come from the source texts (translations), left unchanged")
    for w in warnings[:30]:
        print("WARNING:", w)
    if len(warnings) > 30:
        print(f"WARNING: ... and {len(warnings) - 30} more")
    for e in errors[:100]:
        print("ERROR:", e)
    if len(errors) > 100:
        print(f"ERROR: ... and {len(errors) - 100} more")
    if errors:
        print(f"FAILED: {len(errors)} errors")
        sys.exit(1)
    print("OK: the public site is ready to deploy")


if __name__ == "__main__":
    main()
