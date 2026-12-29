#!/usr/bin/env python3
"""Download the published Urdu hadith translations from islamicurdubooks.com, chapter by chapter.

The Urdu hadith texts on the site came from a dataset that names no translator. This script collects
the same books from islamicurdubooks.com, where each translation is shown with its translator's name
(for example Maulana Dawood Raaz for Sahih al-Bukhari). scripts/build_hadith.py then matches every
hadith to the published text, links it to its page there and names the translator. A hadith whose
Urdu cannot be matched is labelled as such on the site.

islamicurdubooks.com's robots.txt allows these pages. The script waits between requests (FETCH_DELAY,
default 1 second), resumes where it stopped, and never fetches a page twice.

Output: data/raw/hadith/iub/<book>.jsonl.gz, one line per hadith:
  {"n": "50", "bc_id": 2, "translations": [{"by": "مولانا داود راز", "text": "..."}]}

Usage: python3 scripts/fetch_hadith_urdu_sources.py [book ...]     (default: all books in IUB_BOOKS)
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

# our book key -> islamicurdubooks.com bookid
IUB_BOOKS = {"bukhari": 1, "muslim": 2, "abudawud": 3, "ibnmajah": 4, "nasai": 5, "tirmidhi": 6, "malik": 26}
BASE = "https://islamicurdubooks.com/hadith/"
OUT = os.path.join(ROOT, "data", "raw", "hadith", "iub")
UA = "Mozilla/5.0 (compatible; quranic-arabic-study-site/1.0)"
DELAY = float(os.environ.get("FETCH_DELAY", "1.0"))


def fetch(url, tries=4):
    err = None
    for attempt in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=60) as r:
                body = r.read().decode("utf-8", "replace")
            time.sleep(DELAY)
            return html.unescape(body)
        except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
            err = e
            time.sleep(5 * (attempt + 1))
    raise RuntimeError(f"giving up on {url}: {err}")


def flat(fragment):
    fragment = re.sub(r"<(script|style)\b.*?</\1>", "", fragment, flags=re.S)
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", fragment)).strip()


def parse_chapter_page(page, bc_id):
    labels = {m.group(1): flat(m.group(2)) for m in re.finditer(
        r'(?:data-bs-target|href|aria-controls)=["\']#?(tabcontent\d+_\d+)["\'][^>]*>(.*?)</(?:button|a)>', page, re.S)}
    starts = [m.start() for m in re.finditer(r'<div class="tab-content[^"]*" id="tabsContent\d+"', page)]
    out = []
    for k, s in enumerate(starts):
        nums = re.findall(r"hadith_number=([0-9A-Za-z]+)", page[:s])
        if not nums:
            continue
        prev = starts[k - 1] if k else 0
        arabic = re.findall(r'<div id="tashkeel_[^"]*_with" class="[^"]*hadith_arabic[^"]*"[^>]*>(.*?)</div>', page[prev:s], re.S)
        block = page[s:starts[k + 1] if k + 1 < len(starts) else len(page)]
        trs = []
        for pid, body in re.findall(r"id='(tabcontent\d+_\d+)'[^>]*>(.*?)(?=<div class='tab-pane|$)", block, re.S):
            trs.append({"by": labels.get(pid, ""), "text": flat(body)})
        out.append({"n": nums[-1], "bc_id": bc_id, "arabic": flat(arabic[-1]) if arabic else "", "translations": trs})
    return out


def fetch_book(book):
    bid = IUB_BOOKS[book]
    path = os.path.join(OUT, f"{book}.jsonl.gz")
    state_path = path + ".chapters"
    done_chapters = set(open(state_path).read().split()) if os.path.exists(state_path) else set()
    records = {}
    if os.path.exists(path):
        with gzip.open(path, "rt", encoding="utf-8") as f:
            for line in f:
                r = json.loads(line)
                records[r["n"]] = r
    index = fetch(f"{BASE}index.php?bookid={bid}")
    chapters = list(dict.fromkeys(re.findall(r"bc_id=(\d+)", index)))
    for bc in chapters:
        if bc in done_chapters:
            continue
        page_no = 1
        while True:
            page = fetch(f"{BASE}book.php?bc_id={bc}&page={page_no}")
            for r in parse_chapter_page(page, int(bc)):
                records[r["n"]] = r
            pages = [int(p) for p in re.findall(rf"book\.php\?bc_id={bc}&(?:amp;)?page=(\d+)", page)]
            if page_no >= max(pages or [1]):
                break
            page_no += 1
        done_chapters.add(bc)
        save(path, records)
        with open(state_path, "w") as f:
            f.write("\n".join(sorted(done_chapters)))
        print(f"  {book}: chapter {bc} done, {len(records)} hadiths", flush=True)
    print(f"{book}: {len(records)} hadiths from {len(chapters)} chapters", flush=True)


def save(path, records):
    os.makedirs(OUT, exist_ok=True)
    tmp = path + ".tmp"
    with gzip.open(tmp, "wt", encoding="utf-8") as f:
        for n in sorted(records, key=lambda x: (len(x), x)):
            f.write(json.dumps(records[n], ensure_ascii=False) + "\n")
    os.replace(tmp, path)


def main():
    for book in sys.argv[1:] or list(IUB_BOOKS):
        if book not in IUB_BOOKS:
            sys.exit(f"unknown book {book}; known: {', '.join(IUB_BOOKS)}")
        fetch_book(book)


if __name__ == "__main__":
    main()
