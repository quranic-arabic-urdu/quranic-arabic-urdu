#!/usr/bin/env python3
"""Find the published source of every Urdu hadith translation shown on the website.

The Urdu in our hadith download (fawazahmed0/hadith-api) names no translator. islamicurdubooks.com
publishes the same books with the translator named on every hadith, so each of our hadiths is
looked up there (data/raw/hadith/iub/<book>.jsonl.gz, made by fetch_hadith_urdu_sources.py):

  1. same hadith: the Arabic text on islamicurdubooks must match our Arabic (word-triple overlap
     at least MIN_ARABIC). The row with the same number is tried first, then the whole book.
  2. translation: of the translations on that page, the one closest to our Urdu is chosen.

The website then shows that published translation word for word, with the translator's name and
a link to the page, in place of our unattributed text. A hadith with no match keeps our text and
is labelled "مترجم اور ماخذ معلوم نہیں".

Output: data/raw/hadith/iub/match-<book>.json  {hadithnumber: {"n", "by", "text", "ar", "ur"}}
"""
import gzip
import json
import os
import re
import sys
from collections import Counter, defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from qcommon import ROOT  # noqa: E402

RAW = os.path.join(ROOT, "data", "raw", "hadith")
IUB = os.path.join(RAW, "iub")
MIN_ARABIC = 0.8
BOOKS = ["bukhari", "muslim", "abudawud", "tirmidhi", "nasai", "ibnmajah", "malik"]
IUB_IDS = {"bukhari": 1, "muslim": 2, "abudawud": 3, "ibnmajah": 4, "nasai": 5, "tirmidhi": 6, "malik": 26}

AR_MARKS = re.compile(r"[\u064B-\u065F\u0670\u0640\u06D6-\u06ED]")
UR_MARKS = re.compile(r"[\u064B-\u065F\u0670\u0640]")


def ar_words(t):
    t = AR_MARKS.sub("", t or "")
    t = re.sub("[أإآٱ]", "ا", t).replace("ى", "ي").replace("ة", "ه").replace("ی", "ي").replace("ک", "ك")
    return re.findall(r"[\u0621-\u064A]+", t)


def ur_words(t):
    t = UR_MARKS.sub("", t or "")
    t = t.replace("ي", "ی").replace("ى", "ی").replace("ك", "ک").replace("ه", "ہ").replace("ۃ", "ہ")
    t = re.sub("[أإآٱ]", "ا", t)
    return re.findall(r"[\u0621-\u06FF]+", t)


def triples(words):
    return {" ".join(words[i:i + 3]) for i in range(max(0, len(words) - 2))} or set(words)


def overlap(a, b):
    """Share of the shorter text's word triples found in the other one."""
    if not a or not b:
        return 0.0
    return len(a & b) / min(len(a), len(b))


def page_url(book, n):
    return f"https://islamicurdubooks.com/hadith/hadith-.php?bookid={IUB_IDS[book]}&hadith_number={n}"


def match_book(book):
    path = os.path.join(IUB, f"{book}.jsonl.gz")
    if not os.path.exists(path):
        print(f"{book}: no islamicurdubooks download, skipped")
        return
    rows = [json.loads(line) for line in gzip.open(path, "rt", encoding="utf-8")]
    rows = [r for r in rows if r.get("arabic")]
    by_n = {r["n"]: i for i, r in enumerate(rows)}
    ar_sets = [triples(ar_words(r["arabic"])) for r in rows]
    index = defaultdict(list)
    for i, s in enumerate(ar_sets):
        for t in s:
            index[t].append(i)

    ara = {h["hadithnumber"]: h.get("text", "") for h in json.load(open(os.path.join(RAW, "fawaz", f"ara-{book}.json"), encoding="utf-8"))["hadiths"]}
    urd = {h["hadithnumber"]: h.get("text", "") for h in json.load(open(os.path.join(RAW, "fawaz", f"urd-{book}.json"), encoding="utf-8"))["hadiths"]}
    out, stats = {}, Counter()
    for num, arabic in ara.items():
        mine = triples(ar_words(arabic))
        if not mine:
            stats["no Arabic"] += 1
            continue
        best, score = None, 0.0
        i = by_n.get(str(num))
        if i is not None:
            best, score = i, overlap(mine, ar_sets[i])
        if score < MIN_ARABIC:
            votes = Counter()
            for t in mine:
                post = index.get(t, ())
                if len(post) <= 50:  # skip triples common to many hadiths (chains of narrators)
                    votes.update(post)
            for j, _ in votes.most_common(5):
                s = overlap(mine, ar_sets[j])
                if s > score:
                    best, score = j, s
        if best is None or score < MIN_ARABIC:
            stats["no match"] += 1
            continue
        row = rows[best]
        my_ur = triples(ur_words(urd.get(num, "")))
        trs = [t for t in row["translations"] if t.get("text")]
        if not trs:
            stats["page has no Urdu"] += 1
            continue
        ranked = sorted(trs, key=lambda t: overlap(my_ur, triples(ur_words(t["text"]))), reverse=True)
        pick = ranked[0]
        out[str(num)] = {"n": row["n"], "by": pick["by"], "text": pick["text"], "ar": round(score, 3),
                         "ur": round(overlap(my_ur, triples(ur_words(pick["text"]))), 3), "url": page_url(book, row["n"])}
        stats["matched"] += 1
        stats["same number" if row["n"] == str(num) else "other number"] += 1
    json.dump(out, open(os.path.join(IUB, f"match-{book}.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=0)
    low_ur = sum(1 for v in out.values() if v["ur"] < 0.5)
    print(f"{book}: {len(ara)} hadiths, {dict(stats)}, Urdu differs from ours in {low_ur}")


def main():
    for book in sys.argv[1:] or BOOKS:
        match_book(book)


if __name__ == "__main__":
    main()
