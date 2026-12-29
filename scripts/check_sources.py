#!/usr/bin/env python3
"""Check the source notes of the grammar book and that nothing is left without one.

1. Every {{مصدر|book|page|quote}}: the quote must be on that page of the downloaded book.
2. Every {{ترجمہ|s:a}} and {{لفظ|s:a:w}}: the verse or word must exist.
3. Coverage: every paragraph, list item, table and rule box must carry at least one {{مصدر}}
   or start with {{ادارتی}}. Exempt: headings, lines that are only a Quran quotation with its
   reference (checked by check_citations.py), lines that are only {{ترجمہ}}, the chapter's
   "اس باب میں آپ سیکھیں گے" topic list, and short cross references such as "(دیکھیے باب 25)".

  python3 scripts/check_sources.py [chapter files]     (default: all chapters)
  --report     print every uncovered block (default prints the first 15 per chapter)
Exit code 1 when anything fails.
"""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from qcommon import ROOT  # noqa: E402
import source_notes as sn  # noqa: E402

CH_DIR = os.path.join(ROOT, "02-Grammar-Book", "chapters")
QURAN_LINE = re.compile(r"^\s*(?:[-*]\s+|\d+[.)]\s+)?(?:\*\*[^*]{0,40}\*\*\s*)?(?:﴿[^﴾]+﴾\s*\[[^\]]*\d{1,3}:\d{1,3}(?:-\d{1,3})?\]\s*[،۔.؛:]?\s*)+$")
TRANS_LINE = re.compile(r"^\s*(?:\{\{ترجمہ\|[^}]+\}\}\s*)+$")
CROSS_REF = re.compile(r"^\(?\s*(?:دیکھیے|ملاحظہ کیجیے)[^.۔]{0,60}\)?[۔.]?$")
TOPIC_HEADING = "اس باب میں آپ سیکھیں گے"
LABEL = re.compile(r"(?:\*\*)?[^.۔:]{1,28}:(?:\*\*)?")  # a short caption such as "قرآن سے:"
LIST_ITEM = re.compile(r"^\s*(?:[-*+]|\d+[.)])\s+")


def covered(text):
    stripped = re.sub(r"^[>\s]*(?:[-*+]\s+|\d+[.)]\s+)?(?:\*\*[^*]{0,40}\*\*\s*)?", "", text)
    return bool(sn.NOTE.search(text) or sn.WORD.search(text) or sn.GLOSS.search(text)) or stripped.startswith(sn.EDITORIAL) or sn.EDITORIAL in text[:80]


def exempt_line(line):
    s = line.strip()
    plain = sn.ANY_MACRO.sub("", s).strip()
    return (not s or s.startswith("#") or QURAN_LINE.match(s) or TRANS_LINE.match(s)
            or CROSS_REF.match(plain) or re.fullmatch(r"[-|: ]+", s) is not None or s in ("---", "***")
            or LABEL.fullmatch(plain) is not None)


def blocks(md):
    """Yield (first line number, kind, text) for each unit that needs a source."""
    lines = md.split("\n")
    i, n, in_topics, in_code = 0, len(lines), False, False
    unit, start, kind = [], 0, None

    def flush():
        nonlocal unit, kind
        if unit:
            text = "\n".join(unit)
            if not all(exempt_line(x) for x in unit):
                yield_list.append((start, kind, text))
        unit, kind = [], None

    yield_list = []
    while i < n:
        line = lines[i]
        s = line.strip()
        if s.startswith("```"):
            in_code = not in_code
        if s.startswith("#"):
            flush()
            in_topics = TOPIC_HEADING in s
            i += 1
            continue
        if in_topics:
            i += 1
            continue
        if not s:
            flush()
            i += 1
            continue
        if in_code:
            if kind != "code":
                flush()
                start, kind = i + 1, "code"
            unit.append(line)
            i += 1
            continue
        this = "table" if s.startswith("|") else "quote" if s.startswith(">") else \
            "item" if LIST_ITEM.match(line) else "para"
        new_unit = (kind is None or this == "item" or (this != kind and not (kind == "item" and this == "para"))
                    or exempt_line(line) and kind != "table")
        if this == "para" and sn.NOTE.fullmatch(s.strip()) and unit:
            new_unit = False  # a note on its own line belongs to the unit above it
        if new_unit:
            flush()
            start, kind = i + 1, this
        unit.append(line)
        i += 1
    flush()
    return yield_list


def check_file(path, report):
    md = open(path, encoding="utf-8").read()
    errors = []
    notes = 0
    for m in sn.NOTE.finditer(md):
        notes += 1
        why = sn.check_note(int(m.group(1)), int(m.group(2)), int(m.group(3)) if m.group(3) else None, m.group(4))
        if why:
            errors.append((md.count("\n", 0, m.start()) + 1, f"source note: {why}"))
    for m in sn.TRANSLATION.finditer(md):
        why = sn.check_translation(int(m.group(1)), int(m.group(2)), int(m.group(3)) if m.group(3) else None)
        if why:
            errors.append((md.count("\n", 0, m.start()) + 1, why))
    for m in sn.WORD.finditer(md):
        why = sn.check_word(int(m.group(1)), int(m.group(2)), int(m.group(3)))
        if why:
            errors.append((md.count("\n", 0, m.start()) + 1, why))
    for m in sn.GLOSS.finditer(md):
        why = sn.check_gloss(int(m.group(1)), int(m.group(2)), int(m.group(3)))
        if why:
            errors.append((md.count("\n", 0, m.start()) + 1, why))
    for m in sn.ANY_MACRO.finditer(md):
        if not (sn.NOTE.fullmatch(m.group(0)) or sn.TRANSLATION.fullmatch(m.group(0)) or sn.WORD.fullmatch(m.group(0))
                or sn.GLOSS.fullmatch(m.group(0)) or m.group(0) == sn.EDITORIAL):
            errors.append((md.count("\n", 0, m.start()) + 1, f"unknown or malformed marker {m.group(0)[:60]}"))
    leftover = sn.ANY_MACRO.sub("", md)
    for m in re.finditer(r"\{\{|\}\}", leftover):  # e.g. a quote that itself contains { or }
        line = leftover.count("\n", 0, m.start()) + 1
        errors.append((line, "a marker is broken: stray " + m.group(0) + " (a quote may contain { or })"))
    units = blocks(md)
    uncovered = [(ln, kind, text) for ln, kind, text in units if not covered(text)]
    editorial = sum(1 for _, _, t in units if sn.EDITORIAL in t)
    name = os.path.basename(path)
    print(f"{name}: {notes} source notes, {len(units)} units, {len(uncovered)} without source, "
          f"{editorial} editorial, {len(errors)} errors")
    for ln, msg in errors[: None if report else 15]:
        print(f"  ERROR line {ln}: {msg}")
    for ln, kind, text in uncovered[: None if report else 15]:
        print(f"  NO SOURCE line {ln} ({kind}): {text.splitlines()[0][:110]}")
    return len(errors), len(uncovered), notes, len(units), editorial


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    report = "--report" in sys.argv
    files = args or sorted(os.path.join(CH_DIR, f) for f in os.listdir(CH_DIR) if f.endswith(".md"))
    tot = [0, 0, 0, 0, 0]
    for f in files:
        for k, v in enumerate(check_file(f, report)):
            tot[k] += v
    print(f"total: {tot[2]} source notes, {tot[3]} units, {tot[1]} without source, {tot[4]} editorial, {tot[0]} errors")
    st = sn.STATS
    print(f"quotes checked: {st['full']} against the full local books, {st['live']} against pages fetched from shamela.ws, "
          f"{st['index']} by fingerprint of an earlier check (data/source_index.json)")
    if tot[0] or tot[1]:
        sys.exit(1)


if __name__ == "__main__":
    main()
