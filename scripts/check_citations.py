#!/usr/bin/env python3
"""Check every Quran quotation in the grammar book against the Tanzil text.

Quotation format required in the book:   ﴿عربی متن﴾ [البقرة 2:255]
A range is allowed: [البقرة 2:255-256]. Parts of a verse may be joined with "..." .
Each part (diacritics ignored) must appear, in order, inside the cited verse(s).

  python3 scripts/check_citations.py [files or dirs]   (default: 02-Grammar-Book/chapters)
Exit code 1 if any quotation fails.
"""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from qcommon import ROOT, load_text, normalize  # noqa: E402

CITE = re.compile(r"﴿([^﴾]+)﴾\s*\[([^\]]*?)(\d{1,3}):(\d{1,3})(?:-(\d{1,3}))?\]")
BARE = re.compile(r"﴿([^﴾]+)﴾(?!\s*\[[^\]]*\d{1,3}:\d{1,3})")


def check_file(path, simple, uth):
    bad, ok = [], 0
    text = open(path, encoding="utf-8").read()
    for m in CITE.finditer(text):
        quote, s, a1 = m.group(1), int(m.group(3)), int(m.group(4))
        a2 = int(m.group(5) or a1)
        verse = " ".join(simple.get((s, a), "") for a in range(a1, a2 + 1))
        verse_u = " ".join(uth.get((s, a), "") for a in range(a1, a2 + 1))
        hay = [f" {normalize(verse)} ", f" {normalize(verse_u)} "]
        parts = [normalize(p) for p in re.split(r"\.\.\.|…", quote) if normalize(p)]
        good = False
        for h in hay:
            pos, fine = 0, True
            for part in parts:
                i = h.find(part, pos)
                if i < 0:
                    fine = False
                    break
                pos = i + len(part)
            if fine and parts:
                good = True
                break
        line = text.count("\n", 0, m.start()) + 1
        if good:
            ok += 1
        else:
            bad.append((line, f"{s}:{a1}" + (f"-{a2}" if a2 != a1 else ""), quote.strip()[:80]))
    bare = [(text.count("\n", 0, m.start()) + 1, m.group(1).strip()[:60]) for m in BARE.finditer(text)]
    return ok, bad, bare


def main():
    targets = sys.argv[1:] or [os.path.join(ROOT, "02-Grammar-Book", "chapters")]
    files = []
    for t in targets:
        if os.path.isdir(t):
            files += sorted(os.path.join(t, f) for f in os.listdir(t) if f.endswith(".md"))
        else:
            files.append(t)
    simple, uth = load_text("simple"), load_text("uthmani")
    total_ok = total_bad = total_bare = 0
    for f in files:
        ok, bad, bare = check_file(f, simple, uth)
        total_ok += ok
        total_bad += len(bad)
        total_bare += len(bare)
        for line, ref, q in bad:
            print(f"MISMATCH {os.path.basename(f)}:{line} [{ref}] {q}")
        for line, q in bare:
            print(f"NO-REF   {os.path.basename(f)}:{line} {q}")
    print(f"checked: {total_ok} ok, {total_bad} mismatched, {total_bare} without reference")
    sys.exit(1 if total_bad or total_bare else 0)


if __name__ == "__main__":
    main()
