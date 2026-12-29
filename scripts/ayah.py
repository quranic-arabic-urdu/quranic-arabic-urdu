#!/usr/bin/env python3
"""Look up Quran verses offline (for writing and checking the grammar book).

  python3 scripts/ayah.py 2:255          one verse: Arabic (simple + uthmani) and Urdu (Jalandhari)
  python3 scripts/ayah.py 2:255-257      a range
  python3 scripts/ayah.py --morph 1:5    word-by-word morphology (Quranic Arabic Corpus tags)
  python3 scripts/ayah.py --find "لن"    verses containing a word/phrase (diacritics ignored), max 40
  python3 scripts/ayah.py --find "يا أيها الذين" --limit 10
  python3 scripts/ayah.py --root عبد     all lemmas of a root with counts and sample verses
  python3 scripts/ayah.py --tag "VF:10" --limit 20   words whose corpus tags contain a string

Always copy Quran quotations for the book from the "simple" line printed here.
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from qcommon import SURA_NAMES_AR, load_morphology, load_text, load_translation, normalize  # noqa: E402


def parse_ref(ref):
    s, a = ref.split(":")
    if "-" in a:
        a1, a2 = a.split("-")
        return int(s), int(a1), int(a2)
    return int(s), int(a), int(a)


def show(s, a, uthmani=True):
    simple, uth, ur = load_text("simple"), load_text("uthmani"), load_translation("ur.jalandhry")
    if (s, a) not in simple:
        print(f"[{s}:{a}] does not exist")
        return
    print(f"[{SURA_NAMES_AR[s - 1]} {s}:{a}]")
    print(f"  simple : {simple[(s, a)]}")
    if uthmani:
        print(f"  uthmani: {uth[(s, a)]}")
    print(f"  urdu   : {ur[(s, a)]}")


def morph(s, a):
    m = load_morphology()
    w = 1
    while (s, a, w) in m:
        segs = m[(s, a, w)]
        word = "".join(x[0] for x in segs)
        print(f"  {w:>2}. {word}")
        for form, tag, feats in segs:
            print(f"        {form:<10} {tag:<3} {feats}")
        w += 1


def main():
    p = argparse.ArgumentParser()
    p.add_argument("refs", nargs="*")
    p.add_argument("--morph", action="store_true")
    p.add_argument("--find")
    p.add_argument("--limit", type=int, default=40)
    p.add_argument("--word", action="store_true", help="with --find: match whole words only")
    p.add_argument("--root")
    p.add_argument("--tag")
    args = p.parse_args()
    if args.root or args.tag:
        m = load_morphology()
        lemmas, hits = {}, 0
        for (s, a, w), segs in m.items():
            feats = " ".join(f"{t}|{x}" for _, t, x in segs)
            if args.root and f"ROOT:{args.root}|" not in feats + "|":
                continue
            if args.tag and args.tag not in feats:
                continue
            word = "".join(x[0] for x in segs)
            lem = next((x.split("LEM:")[1].split("|")[0] for _, _, x in segs
                        if "LEM:" in x and "PREF" not in x and "SUFF" not in x), word)
            e = lemmas.setdefault(lem, {"n": 0, "ex": []})
            e["n"] += 1
            if len(e["ex"]) < 4:
                e["ex"].append(f"{word} ({s}:{a})")
            hits += 1
        for lem, e in sorted(lemmas.items(), key=lambda kv: -kv[1]["n"])[: max(args.limit, 40)]:
            print(f"  {lem:<14} x{e['n']:<5} " + "  ".join(e["ex"]))
        print(f"-- {hits} word(s), {len(lemmas)} lemma(s)")
        return
    if args.find:
        q = normalize(args.find)
        simple = load_text("simple")
        n = 0
        for (s, a), t in simple.items():
            nt = normalize(t)
            hit = (f" {q} " in f" {nt} ") if args.word else (q in nt)
            if hit:
                show(s, a, uthmani=False)
                n += 1
                if n >= args.limit:
                    break
        print(f"-- {n} result(s) shown")
        return
    for ref in args.refs:
        s, a1, a2 = parse_ref(ref)
        for a in range(a1, a2 + 1):
            show(s, a)
            if args.morph:
                morph(s, a)


if __name__ == "__main__":
    main()
