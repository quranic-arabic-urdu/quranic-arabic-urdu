#!/usr/bin/env python3
"""Build the Quran vocabulary section: words by frequency with Urdu meanings,
root families, coverage statistics, and CSV/TSV files for flashcards (Anki).

Output: 03-Vocabulary/
"""
import csv
import html
import json
import os
import sys
from collections import Counter, defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_wbw import clean  # noqa: E402
from grammar_labels import parse, segment_label  # noqa: E402
from qcommon import ROOT, SURA_NAMES_AR, load_morphology  # noqa: E402

SRC = os.path.join(ROOT, "data", "raw", "quran_com")
OUT = os.path.join(ROOT, "03-Vocabulary")
esc = html.escape

import source_notes as sn  # noqa: E402
from vocab_sources import PREFIX_SOURCES  # noqa: E402

MORPH_URL = "https://github.com/mustafa0x/quran-morphology/blob/8f38b39016824284f9ed16ae15069ff9102c4acf/quran-morphology.txt"
CORPUS_DICT = "https://corpus.quran.com/qurandictionary.jsp?q="
# Buckwalter transliteration, the spelling corpus.quran.com uses in its dictionary links
BUCKWALTER = dict(zip("ءآأؤإئابةتثجحخدذرزسشصضطظعغفقكلمنهوىيٱ",
                      "'|>&<}AbptvjHxd*rzs$SDTZEgfqklmnhwYy{"))


def root_link(root):
    bw = "".join(BUCKWALTER.get(c, "") for c in root)
    return f'<a href="{CORPUS_DICT}{bw}" rel="noopener" class="ar-text">{esc(" ".join(root))}</a>'


def verse_link(ref):
    s, a = ref.split(":")
    return f'<a class="en" href="https://quran.com/{s}/{a}" rel="noopener">{ref}</a>'


def prefix_rows(prefix_count):
    rows = []
    for lem, c in prefix_count.most_common():
        for ur, book, page_id, quote in PREFIX_SOURCES.get(lem, []):
            why = sn.check_note(book, page_id, None, quote)
            if why:
                sys.exit(f"scripts/vocab_sources.py, {lem}: {why}")
            note = sn.render_macros(f"{{{{مصدر|{book}|{page_id}|{quote}}}}}")
            rows.append(f'<tr><td class="big-ar">{esc(lem)}</td><td>{esc(ur)}{note}</td><td>{c:,}</td></tr>')
    return "".join(rows)


def main():
    morph = load_morphology()
    gloss_ur, gloss_en = defaultdict(Counter), defaultdict(Counter)
    any_ur = defaultdict(Counter)
    lemma_count, lemma_info, lemma_refs = Counter(), {}, defaultdict(list)
    gloss_ref = {}  # (lemma key, Urdu gloss) -> first verse where quran.com gives that gloss
    prefix_count = Counter()
    root_count, root_lemmas = Counter(), defaultdict(Counter)
    total_words = 0
    for ch in range(1, 115):
        for v in json.load(open(os.path.join(SRC, f"ch_{ch:03d}.json"), encoding="utf-8")):
            _, a = (int(x) for x in v["verse_key"].split(":"))
            words = [w for w in v["words"] if w["char_type_name"] == "word"]
            for i, w in enumerate(words, 1):
                segs = morph[(ch, a, i)]
                total_words += 1
                stems = []
                for form, tag, feats in segs:
                    d = parse(feats)
                    if "PREF" in d["flags"] and d["lemma"]:
                        prefix_count[d["lemma"]] += 1
                    elif "SUFF" not in d["flags"]:
                        stems.append((form, tag, feats, d))
                if not stems:
                    continue
                form, tag, feats, d = stems[0]
                lem = d["lemma"] or form
                key = (lem, tag)
                lemma_count[key] += 1
                if key not in lemma_info:
                    lab = segment_label(tag, feats)[0].split("، ")
                    if tag == "V":
                        lab = ["فعل"] + [x for x in lab if x.startswith(("باب", "ثلاثی", "رباعی"))]
                    else:
                        drop = ("مرفوع", "منصوب", "مجرور", "نکرہ", "واحد", "تثنیہ", "جمع", "مذکر", "مؤنث")
                        lab = [x for x in lab if not x.startswith(drop)] or lab[:1]
                    lemma_info[key] = {"root": d["root"], "label": "، ".join(lab[:2])}
                if len(lemma_refs[key]) < 3:
                    lemma_refs[key].append(f"{ch}:{a}")
                ur, en = clean(w["translation"]["text"]), clean(w.get("translation_en") or "")
                if ur:
                    any_ur[key][ur] += 1
                    gloss_ref.setdefault((key, ur), f"{ch}:{a}")
                if len(segs) == 1 and ur:
                    gloss_ur[key][ur] += 1
                if len(segs) == 1 and en:
                    gloss_en[key][en] += 1
                elif en and not gloss_en[key]:
                    gloss_en[key][en] += 0
                if d["root"]:
                    root_count[d["root"]] += 1
                    root_lemmas[d["root"]][key] += 1

    def best_ur(k):
        c = gloss_ur.get(k) or any_ur.get(k)
        return c.most_common(1)[0][0] if c else ""

    def best_en(k):
        c = gloss_en.get(k)
        return c.most_common(1)[0][0] if c else ""

    os.makedirs(OUT, exist_ok=True)
    ranked = lemma_count.most_common()
    rows, cum = [], 0
    for rank, (k, n) in enumerate(ranked, 1):
        cum += n
        ur = best_ur(k)
        rows.append({"rank": rank, "lemma": k[0], "type": lemma_info[k]["label"], "root": lemma_info[k]["root"] or "",
                     "count": n, "coverage": round(100 * cum / total_words, 2), "urdu": ur,
                     "english": best_en(k), "examples": " ".join(lemma_refs[k]),
                     "urdu_source": gloss_ref.get((k, ur), "")})

    with open(os.path.join(OUT, "quran_vocabulary_by_frequency.csv"), "w", encoding="utf-8-sig", newline="") as f:
        wr = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        wr.writeheader()
        wr.writerows(rows)
    # Anki import: front = Arabic word, back = Urdu / English / root / type.  Tab separated.
    for limit in (300, 1000, len(rows)):
        name = f"anki_top_{limit}.tsv" if limit != len(rows) else "anki_all_words.tsv"
        with open(os.path.join(OUT, name), "w", encoding="utf-8") as f:
            for r in rows[:limit]:
                back = f"{r['urdu']}<br>{r['english']}<br>مادّہ: {' '.join(r['root'])} · {r['type']} · {r['count']} بار"
                f.write(f"{r['lemma']}\t{back}\n")

    # Milestones: how many words cover what share of the Quran text.
    milestones = []
    for target in (25, 50, 60, 70, 75, 80, 85, 90, 95):
        r = next(x for x in rows if x["coverage"] >= target)
        milestones.append((target, r["rank"]))

    def page(title, body):
        return f"""<!DOCTYPE html><html lang="ur" dir="rtl"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>{esc(title)}</title>
<link rel="stylesheet" href="../assets/style.css"></head><body>
<header class="top"><span class="title">{esc(title)}</span><span class="nav"><a href="index.html">ذخیرۂ الفاظ</a>
<a href="frequency.html">کثرتِ استعمال</a><a href="roots.html">مادّے</a><a href="../01-Quran-Word-by-Word/index.html">لفظی ترجمہ</a>
<a href="../02-Grammar-Book/book.html">گرامر</a><a href="../index.html">مرکزی صفحہ</a></span></header><main>{body}</main>
<footer>ماخذ: مادّہ، بنیادی لفظ (lemma) اور تعداد: Quranic Arabic Corpus 0.4 (<a href="https://corpus.quran.com" rel="noopener">corpus.quran.com</a>)، <a href="{MORPH_URL}" rel="noopener">mustafa0x/quran-morphology</a> کی اصلاحات کے ساتھ؛ ہر مادّے پر Corpus کی لغت کا لنک ہے۔ اردو اور انگریزی معنی: quran.com کا لفظی ترجمہ؛ ہر لفظ کا وہ معنی دیا گیا ہے جو quran.com نے اس لفظ کے لیے سب سے زیادہ دیا ہے، اور ساتھ ایک آیت کا لنک ہے جہاں یہی معنی دیا گیا ہے۔ ہر جگہ سیاق دیکھیں۔</footer>
</body></html>"""

    # Frequency page in blocks of 100 with coverage markers
    parts = ['<p class="card">قرآنِ مجید میں کل <b>' + f"{total_words:,}" + '</b> الفاظ ہیں، مگر بنیادی الفاظ (lemma) صرف <b>'
             + f"{len(rows):,}" + '</b> ہیں۔ نیچے کی فہرست کثرتِ استعمال کی ترتیب سے ہے۔ آخری خانہ بتاتا ہے کہ اس لفظ تک کے تمام الفاظ یاد ہوں تو قرآن کے کتنے فیصد الفاظ پہچانے جائیں گے۔ '
             'یہ گنتی Quranic Arabic Corpus کے ڈیٹا سے کی گئی ہے۔</p>',
             '<p class="card"><span class="ed">ادارتی وضاحت</span> روزانہ 10 سے 20 الفاظ یاد کریں اور ہر لفظ کی مثال والی آیت لفظی ترجمے میں کھول کر دیکھیں۔</p>']
    parts.append('<table class="list"><tr><th>#</th><th>لفظ</th><th>اردو معنی</th><th>English</th><th>مادّہ</th><th>قسم</th><th>تعداد</th><th>مجموعی %</th><th>مثالیں</th></tr>')
    for r in rows:
        ex = " ".join(f'<a href="../01-Quran-Word-by-Word/surah/{int(e.split(":")[0]):03d}.html#a{e.split(":")[1]}">{e}</a>'
                      for e in r["examples"].split())
        parts.append(f'<tr id="w{r["rank"]}"><td>{r["rank"]}</td><td class="big-ar">{esc(r["lemma"])}</td><td>{esc(r["urdu"])} {verse_link(r["urdu_source"]) if r["urdu_source"] else ""}</td>'
                     f'<td class="en">{esc(r["english"])}</td><td>{root_link(r["root"]) if r["root"] else ""}</td>'
                     f'<td>{esc(r["type"])}</td><td>{r["count"]}</td><td>{r["coverage"]}</td><td class="en">{ex}</td></tr>')
    parts.append("</table>")
    open(os.path.join(OUT, "frequency.html"), "w", encoding="utf-8").write(page("قرآن کے الفاظ: کثرتِ استعمال کی ترتیب سے", "".join(parts)))

    # Roots page
    parts = [f'<p class="card">Quranic Arabic Corpus کے ڈیٹا میں {len(root_count):,} مادّے (roots) ہیں۔ ہر مادّے پر Corpus کی لغت کا لنک ہے جہاں اس کے تمام الفاظ اور مقامات دیکھے جا سکتے ہیں۔ '
             'تفصیل کے لیے گرامر کی کتاب کا باب 4 اور باب 49 دیکھیں۔</p>',
             '<table class="list"><tr><th>#</th><th>مادّہ</th><th>تعداد</th><th>اس مادّے کے قرآنی الفاظ (اردو معنی، تعداد)</th></tr>']
    for rank, (root, n) in enumerate(root_count.most_common(), 1):
        fam = "؛ ".join(f'<span class="ar-text" style="font-size:1.2rem">{esc(k[0])}</span> ({esc(best_ur(k))}، {c})'
                        for k, c in root_lemmas[root].most_common())
        parts.append(f'<tr><td>{rank}</td><td class="big-ar">{root_link(root)}</td><td>{n}</td><td>{fam}</td></tr>')
    parts.append("</table>")
    open(os.path.join(OUT, "roots.html"), "w", encoding="utf-8").write(page("قرآن کے مادّے اور ان کے خاندان", "".join(parts)))

    with open(os.path.join(OUT, "quran_roots.csv"), "w", encoding="utf-8-sig", newline="") as f:
        wr = csv.writer(f)
        wr.writerow(["rank", "root", "count", "words (lemma:count:urdu)"])
        for rank, (root, n) in enumerate(root_count.most_common(), 1):
            wr.writerow([rank, root, n, " | ".join(f"{k[0]}:{c}:{best_ur(k)}" for k, c in root_lemmas[root].most_common())])

    # Index page
    ms = "".join(f"<tr><td>{t}%</td><td>{n:,}</td></tr>" for t, n in milestones)
    pre = prefix_rows(prefix_count)
    body = f"""<div class="card"><p>یہ حصہ قرآن کے الفاظ یاد کرنے کے لیے ہے۔ <span class="ed">ادارتی وضاحت</span> گرامر کے ساتھ ساتھ الفاظ یاد کرنا ضروری ہے؛ قواعد جملہ کھولتے ہیں اور الفاظ معنی دیتے ہیں۔</p>
<ul><li><a href="frequency.html">کثرتِ استعمال کی ترتیب سے تمام {len(rows):,} الفاظ</a> (اردو معنی، مادّہ، مثالیں)</li>
<li><a href="roots.html">تمام {len(root_count):,} مادّے اور ان کے خاندان</a></li>
<li>فلیش کارڈ (Anki) کے لیے فائلیں: <code>anki_top_300.tsv</code>، <code>anki_top_1000.tsv</code>، <code>anki_all_words.tsv</code> (Anki میں File &gt; Import، فیلڈ الگ کرنے والا: Tab، "Allow HTML" کو چُنیں)</li>
<li>اسپریڈشیٹ: <code>quran_vocabulary_by_frequency.csv</code>، <code>quran_roots.csv</code></li></ul></div>
<div class="card"><h3>کتنے الفاظ سے قرآن کا کتنا حصہ؟</h3><p class="muted">گنتی: Quranic Arabic Corpus کا ڈیٹا۔</p><table class="list"><tr><th>قرآن کے الفاظ کا حصہ</th><th>اتنے بنیادی الفاظ یاد ہوں</th></tr>{ms}</table>
<p class="muted">یہ گنتی بنیادی لفظ (lemma) کی ہے: مثلاً عَلِمَ، يَعْلَمُ، عَلِمُوا سب ایک لفظ "عَلِمَ" میں گنے گئے ہیں۔ اس لیے صیغے پہچاننے کے لیے گرامر کی کتاب کے حصہ سوم (افعال) کی ضرورت ہے۔</p></div>
<div class="card"><h3>ساتھ جڑ کر لکھے جانے والے حروف (سابقے)</h3><p>یہ حروف اگلے لفظ کے ساتھ ملا کر لکھے جاتے ہیں، اس لیے فہرست میں الگ نہیں آتے۔ ہر معنی کے ساتھ اس کا ماخذ ہے؛ تعداد Corpus کے ڈیٹا سے۔ تفصیل: باب 4، باب 34، باب 40۔</p>
<table class="list"><tr><th>حرف</th><th>معنی</th><th>قرآن میں تعداد</th></tr>{pre}</table></div>"""
    open(os.path.join(OUT, "index.html"), "w", encoding="utf-8").write(page("قرآن کا ذخیرۂ الفاظ", body))
    print(f"{total_words} words, {len(rows)} lemmas, {len(root_count)} roots; milestones {milestones}")


if __name__ == "__main__":
    main()
