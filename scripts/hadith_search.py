#!/usr/bin/env python3
"""Search the downloaded hadith books offline.

  python3 scripts/hadith_search.py "الأرض تطوى"            Arabic, diacritics ignored (all books)
  python3 scripts/hadith_search.py "Buraq" --lang en         English text
  python3 scripts/hadith_search.py "معراج" --lang ur         Urdu text
  python3 scripts/hadith_search.py --show bukhari 3207       one hadith in full (Arabic, Urdu, English, grades)
  python3 scripts/hadith_search.py --batch queries.txt --short   one query per line, all searched in one pass
  options: --book bukhari  --limit 30  --all-words (every word must appear, any order)
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from qcommon import ROOT, normalize  # noqa: E402

RAW = os.path.join(ROOT, "data", "raw", "hadith")
FAWAZ = ["bukhari", "muslim", "abudawud", "tirmidhi", "nasai", "ibnmajah", "malik", "nawawi", "qudsi", "dehlawi"]
AB = ["riyad_assalihin", "bulugh_almaram", "mishkat_almasabih", "aladab_almufrad", "shamail_muhammadiyah", "darimi", "ahmed"]


CACHE = os.path.join(ROOT, "data", "cache", "hadith_index_v2.pickle")


def load_all():
    """Return the list of hadiths (cached after the first run), each with a normalized Arabic field."""
    import pickle
    if os.path.exists(CACHE):
        return pickle.load(open(CACHE, "rb"))
    rows = list(_iter_raw())
    for r in rows:
        r["norm"] = normalize(r["ar"])
    os.makedirs(os.path.dirname(CACHE), exist_ok=True)
    pickle.dump(rows, open(CACHE, "wb"))
    return rows


def _iter_raw():
    """Yield dicts: book, num, ar, ur, en, grades."""
    for b in FAWAZ:
        def ld(lang):
            p = os.path.join(RAW, "fawaz", f"{lang}-{b}.json")
            return {h["hadithnumber"]: h for h in json.load(open(p, encoding="utf-8"))["hadiths"]} if os.path.exists(p) else {}
        ar, ur, en = ld("ara"), ld("urd"), ld("eng")
        for n in sorted(set(ar) | set(en), key=float):
            a, u, e = ar.get(n, {}), ur.get(n, {}), en.get(n, {})
            num = int(n) if float(n).is_integer() else n
            yield {"book": b, "num": num, "ar": a.get("text", ""), "ur": u.get("text", ""), "en": e.get("text", ""),
                   "grades": a.get("grades") or e.get("grades") or [],
                   "std": str(a.get("arabicnumber") or e.get("arabicnumber") or "")}
    for b in AB:
        p = os.path.join(RAW, "ahmedbaset", f"{b}.json")
        if not os.path.exists(p):
            continue
        for h in json.load(open(p, encoding="utf-8"))["hadiths"]:
            en = h.get("english") or {}
            yield {"book": b, "num": h.get("idInBook"), "ar": h.get("arabic", ""), "ur": "",
                   "en": (en.get("narrator", "") + " " + en.get("text", "")).strip(), "grades": [], "std": ""}


def show(h):
    std = h.get("std", "")
    print(f"=== [{h['book']} {h['num']}]" + (f" (standard number {std})" if std and std != str(h["num"]) else ""))
    if h["grades"]:
        print("grades:", "; ".join(f"{g.get('name')}: {g.get('grade')}" for g in h["grades"]))
    for k in ("ar", "ur", "en"):
        if h[k]:
            print(f"{k}: {h[k].strip()}")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("query", nargs="?")
    p.add_argument("--lang", default="ar", choices=["ar", "ur", "en"])
    p.add_argument("--book")
    p.add_argument("--limit", type=int, default=30)
    p.add_argument("--all-words", action="store_true")
    p.add_argument("--show", nargs=2, metavar=("BOOK", "NUM"))
    p.add_argument("--short", action="store_true", help="print only the first 300 characters")
    p.add_argument("--batch", help="file with one query per line")
    a = p.parse_args()
    if a.show:
        for h in load_all():
            if h["book"] == a.show[0] and str(h["num"]) == a.show[1]:
                show(h)
        return
    queries = [x.strip() for x in open(a.batch, encoding="utf-8") if x.strip()] if a.batch else [a.query]
    rows = load_all()
    for q in queries:
        if a.batch:
            print(f"##### {q}")
        search(rows, q, a)


def search(rows, q, a):
    terms = q.split() if a.all_words else [q]
    terms = [normalize(t) if a.lang == "ar" else t.lower() for t in terms]
    n = 0
    for h in rows:
        if a.book and h["book"] != a.book:
            continue
        text = h["norm"] if a.lang == "ar" else h[a.lang].lower()
        if all(t in text for t in terms):
            n += 1
            if n <= a.limit:
                if a.short:
                    g = "; ".join(f"{x.get('name')}: {x.get('grade')}" for x in h["grades"])[:80]
                    print(f"[{h['book']} {h['num']}] {(h['en'] or h['ar'][-300:])[:320]}" + (f"  <{g}>" if g else ""))
                else:
                    show(h)
    print(f"-- {n} match(es), {min(n, a.limit)} shown")


if __name__ == "__main__":
    main()
