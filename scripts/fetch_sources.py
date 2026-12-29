#!/usr/bin/env python3
"""Download the reference books the grammar book cites, page by page, from shamela.ws.

Every source note in the grammar book quotes the exact Arabic sentence it relies on and names the
Shamela page it comes from. scripts/check_sources.py compares each quote with the local copy of that
page made by this script, so a note can only pass if the sentence really is on the page its link opens.

Shamela's robots.txt welcomes all crawlers. This script still goes slowly (one request a second by
default), resumes where it stopped, and never fetches a page twice.

Output: data/raw/sources/<book_id>.jsonl.gz, one JSON object per page:
  {"id": 20, "vol": "1", "page": "26", "text": "..."}   (id is the page number in the Shamela URL)

Usage:
  python3 scripts/fetch_sources.py              all books in SOURCES
  python3 scripts/fetch_sources.py 3284 9904    only these books
  python3 scripts/fetch_sources.py 2163:2001-3900   one page range (saved as a part file)
"""
import gzip
import html
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from qcommon import ROOT  # noqa: E402
from sources_meta import SOURCES  # noqa: E402

OUT = os.path.join(ROOT, "data", "raw", "sources")
UA = "Mozilla/5.0 (compatible; quranic-arabic-study-site/1.0)"
DELAY = float(os.environ.get("FETCH_DELAY", "1.0"))

TITLE = re.compile(r"<title>\s*(?:ج(\d+)\s*-\s*)?ص(\S+)\s*-")
NASS = re.compile(r'<div class="nass"[^>]*data-page-id="(\d+)"[^>]*>(.*?)(?:<div id="load_next_wrap"|<div id="appended_pages"|</article>)', re.S)


def page_text(fragment):
    fragment = re.sub(r"<br\s*/?>|</p>", "\n", fragment)
    fragment = re.sub(r"<button.*?</button>", "", fragment, flags=re.S)
    text = html.unescape(re.sub(r"<[^>]+>", "", fragment))
    text = re.sub(r"[ \t\u00a0]+", " ", text)
    return "\n".join(line.strip() for line in text.split("\n") if line.strip())


def fetch(url, tries=4):
    for attempt in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=40) as r:
                return r.status, r.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return 404, ""
            err = e
        except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
            err = e
        time.sleep(5 * (attempt + 1))
    raise RuntimeError(f"giving up on {url}: {err}")


def load_done(path):
    done = {}
    if os.path.exists(path):
        with gzip.open(path, "rt", encoding="utf-8") as f:
            for line in f:
                rec = json.loads(line)
                done[rec["id"]] = rec
    return done


def fetch_book(book_id, first=1, last=None):
    """Fetch pages first..last (all when last is None). A range is saved to its own part file,
    so several ranges of one big book can be fetched at the same time."""
    name = f"{book_id}.jsonl.gz" if first == 1 and last is None else f"{book_id}.part{first}.jsonl.gz"
    path = os.path.join(OUT, name)
    done = load_done(path)
    misses, pid, added = 0, first, 0
    while misses < 5 and (last is None or pid <= last):
        if pid in done:
            pid += 1
            misses = 0
            continue
        status, page = fetch(f"https://shamela.ws/book/{book_id}/{pid}")
        time.sleep(DELAY)
        m = NASS.search(page) if status == 200 else None
        if not m or int(m.group(1)) != pid:
            misses += 1
            pid += 1
            continue
        misses = 0
        t = TITLE.search(page)
        rec = {"id": pid, "vol": (t.group(1) or "1") if t else "", "page": t.group(2) if t else "",
               "text": page_text(m.group(2))}
        done[pid] = rec
        added += 1
        if added % 50 == 0:
            save(path, done)
            print(f"  {book_id}: {len(done)} pages", flush=True)
        pid += 1
    save(path, done)
    print(f"{book_id} {SOURCES[book_id]['short']}: {len(done)} pages ({added} new)", flush=True)


def save(path, done):
    os.makedirs(OUT, exist_ok=True)
    tmp = path + ".tmp"
    with gzip.open(tmp, "wt", encoding="utf-8") as f:
        for pid in sorted(done):
            f.write(json.dumps(done[pid], ensure_ascii=False) + "\n")
    os.replace(tmp, path)


def main():
    args = sys.argv[1:]
    if args and ":" in args[0]:  # BOOK:FIRST-LAST, e.g. 2163:2001-3900
        book, rng = args[0].split(":")
        first, last = (int(x) for x in rng.split("-"))
        fetch_book(int(book), first, last)
        return
    ids = [int(a) for a in args] or list(SOURCES)
    for book_id in ids:
        if book_id not in SOURCES:
            sys.exit(f"{book_id} is not in scripts/sources_meta.py")
        fetch_book(book_id)


if __name__ == "__main__":
    main()
