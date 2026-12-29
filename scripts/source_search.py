#!/usr/bin/env python3
"""Search the downloaded reference books (data/raw/sources) to find and quote passages.

  python3 scripts/source_search.py find BOOK|all WORD [WORD ...] [--limit 20]
        pages that contain every word (diacritics and alef/ya shapes ignored), with a snippet
  python3 scripts/source_search.py page BOOK PAGE_ID
        the full text of one page, exactly as stored, to copy a quote from
  python3 scripts/source_search.py verse S:A [--limit 8]
        pages of إعراب القرآن وبيانه (book 2163) most likely to discuss that verse
  python3 scripts/source_search.py check BOOK PAGE_ID "quote"
        test a quote before writing it into a chapter
  python3 scripts/source_search.py word S:A:W
        one Quran word: quran.com Urdu and English gloss, and the Quranic Arabic Corpus analysis
  python3 scripts/source_search.py books
        the books, their ids and how many pages are downloaded
"""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import source_notes as sn  # noqa: E402
from qcommon import load_text  # noqa: E402
from sources_meta import SOURCES, page_url  # noqa: E402


def snippet(text, word, width=220):
    n = sn.norm(text)
    i = n.find(word)
    if i < 0:
        return n[:width]
    return ("..." if i > width // 2 else "") + n[max(0, i - width // 2): i + width // 2] + "..."


def find(book, words, limit):
    ids = list(SOURCES) if book == "all" else [int(book)]
    words = [sn.norm(w) for w in words]
    hits = 0
    for b in ids:
        for pid, rec in sorted(sn.book_pages(b).items()):
            n = " " + sn.norm(rec["text"]) + " "
            if all(w in n for w in words):
                hits += 1
                print(f"[{b} {pid}] {SOURCES[b]['short']} ج{rec['vol']} ص{rec['page']}  {page_url(b, pid)}")
                print("    " + snippet(rec["text"], words[0]))
                if hits >= limit:
                    return
    if not hits:
        print("no page contains all of these words")


def show(book, pid):
    rec = sn.book_pages(book).get(pid)
    if not rec:
        sys.exit(f"page {pid} of book {book} is not downloaded")
    print(f"[{book} {pid}] {SOURCES[book]['short']} ج{rec['vol']} ص{rec['page']}  {page_url(book, pid)}\n")
    print(rec["text"])


HEADER = re.compile(r"سور[ةه] [^\d]{1,25}? (\d{1,3}) (?:الايات|الاية|الايه|اية|ايه) (\d{1,3})(?: (?:الي|و) (\d{1,3}))?")


def darwish_sections():
    """[(page id, surah, first ayah, last ayah)] from Darwish's section headers
    ("سورة البقرة 2 الآيات 26 إلى 27"), in page order."""
    out = []
    for pid, rec in sorted(sn.book_pages(2163).items()):
        for m in HEADER.finditer(sn.norm(rec["text"])):
            out.append((pid, int(m.group(1)), int(m.group(2)), int(m.group(3) or m.group(2))))
    return out


def verse(ref, limit):
    s, a = (int(x) for x in ref.split(":"))
    secs = darwish_sections()
    for k, (pid, ss, a1, a2) in enumerate(secs):
        if ss == s and a1 <= a <= a2:
            end = secs[k + 1][0] if k + 1 < len(secs) else pid + 10
            print(f"Darwish's section on {ss}:{a1}-{a2} starts on page id {pid} and runs to page id {end}"
                  f" (the i'rab follows the heading الإعراب). Read them with: source_search.py page 2163 <id>")
            for p in range(pid, end + 1):
                rec = sn.book_pages(2163).get(p)
                if rec:
                    print(f"  [2163 {p}] ج{rec['vol']} ص{rec['page']}  {page_url(2163, p)}")
            return
    print("no section heading found for this verse (not downloaded yet, or an unusual heading); pages that share its words:")
    simple = load_text()
    words = sorted(set(sn.norm(simple[(s, a)]).split()), key=len, reverse=True)
    key = words[:6]
    scored = []
    for pid, rec in sn.book_pages(2163).items():
        n = " " + sn.norm(rec["text"]) + " "
        score = sum(1 for w in key if f" {w} " in n)
        if score:
            scored.append((score, pid))
    for score, pid in sorted(scored, key=lambda x: (-x[0], x[1]))[:limit]:
        rec = sn.book_pages(2163)[pid]
        print(f"[2163 {pid}] ج{rec['vol']} ص{rec['page']} matched {score}/{len(key)}  {page_url(2163, pid)}")
        print("    " + snippet(rec["text"], key[0]))


def word(ref):
    from grammar_labels import word_analysis
    from qcommon import load_morphology
    s, a, w = (int(x) for x in ref.split(":"))
    rec = sn.quran_com_word(s, a, w)
    if not rec:
        sys.exit(f"{ref} is not a word position in the quran.com data")
    print(f"{ref}  {rec[0]}")
    print(f"  quran.com Urdu gloss : {rec[1] or '(none: folded into a neighbouring word)'}   -> {{{{لفظی|{ref}}}}}")
    print(f"  quran.com English    : {rec[2]}")
    morph = load_morphology()
    segs = morph.get((s, a, w))
    if segs:
        root, lemma, analysis = word_analysis(segs, morph.get((s, a, w - 1)))
        print(f"  Corpus root/lemma    : {root or '-'} / {lemma or '-'}   -> {{{{لفظ|{ref}}}}}")
        for form, pos, feats in segs:
            print(f"  Corpus segment       : {form}  {pos}  {feats}")
        for form, label in analysis:
            print(f"  (Urdu label)         : {form}  {label}")


def main():
    a = sys.argv[1:]
    limit = 20
    if "--limit" in a:
        k = a.index("--limit")
        limit = int(a[k + 1])
        del a[k:k + 2]
    if not a or a[0] in ("-h", "--help"):
        print(__doc__)
    elif a[0] == "books":
        for b, m in SOURCES.items():
            print(f"{b:6} {len(sn.book_pages(b)):5} pages  {m['short']} ({m['subject']})")
    elif a[0] == "find" and len(a) >= 3:
        find(a[1], a[2:], limit)
    elif a[0] == "page" and len(a) == 3:
        show(int(a[1]), int(a[2]))
    elif a[0] == "verse" and len(a) == 2:
        verse(a[1], limit if "--limit" in sys.argv else 8)
    elif a[0] == "word" and len(a) == 2:
        word(a[1])
    elif a[0] == "check" and len(a) == 4:
        p = a[2].split("-")
        why = sn.check_note(int(a[1]), int(p[0]), int(p[1]) if len(p) > 1 else None, a[3])
        print("OK" if why is None else f"FAIL: {why}")
    else:
        print(__doc__)
        sys.exit(2)


if __name__ == "__main__":
    main()
