#!/usr/bin/env python3
"""Compile the grammar book chapters (Markdown) into:
  02-Grammar-Book/book.html                      the whole book on one page with a table of contents
  02-Grammar-Book/html/NN.html                   one page per chapter (prev/next links)
  02-Grammar-Book/Quranic-Arabic-Grammar-Urdu.md all chapters in one Markdown file
Quran references like [البقرة 2:255] link to the verse on quran.com (the source anyone can check) and,
in a small second link, to the word-by-word page of this collection. Source notes ({{مصدر|...}} and the
other markers described in scripts/source_notes.py) become visible references with the quoted text.
"""
import html
import os
import re
import sys

import markdown

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from qcommon import ROOT  # noqa: E402
import source_notes  # noqa: E402

BOOK = os.path.join(ROOT, "02-Grammar-Book")
CH_DIR = os.path.join(BOOK, "chapters")
TITLE = "مِفتاحُ لُغَۃِ القرآن: قرآنی عربی کی مکمل گرامر (اردو میں)"
PARTS = [(1, "حصہ اول: بنیادیں"), (5, "حصہ دوم: اسم"), (15, "حصہ سوم: فعل"), (27, "حصہ چہارم: نحو (جملے کی ساخت)"),
         (43, "حصہ پنجم: عملی تجزیہ"), (47, "حصہ ششم: ضمیمہ جات")]

QUOTE = re.compile(r"﴿([^﴾]+)﴾(\s*)\[([^\]]*?)(\d{1,3}):(\d{1,3})((?:-\d{1,3})?)\]")
QUOTE_BARE = re.compile(r"﴿[^﴾]+﴾")
URDU_ONLY = set("ٹڈڑںہھےیکگپچژۓۂ")
ARABIC_MARK = set("يكةىهٱ") | set("ًٌٍَُّْٰ")
ARABIC_LETTERS = re.compile(r"[؀-ۿ]")


def is_arabic_token(tok):
    if not ARABIC_LETTERS.search(tok) or any(c in URDU_ONLY for c in tok):
        return False
    if any(c in ARABIC_MARK for c in tok):
        return True
    # kasra inside the word (not only the Urdu izafat kasra at the end)
    core = tok.rstrip("ِ،۔:؛.,)(")
    return "ِ" in core


def wrap_arabic_runs(text):
    """Wrap runs of Arabic words inside Urdu prose in <span class="arr"> so they get a Naskh font."""
    # "*" runs are their own tokens: Markdown emphasis then always closes outside a span,
    # so <span> and <strong>/<em> never overlap (e.g. "**فَاعِل**۔", "وَ**الْأَرْضَ**").
    tokens = re.split(r"(\s+|\*+)", text)
    out, run = [], []

    def flush():
        if run:
            while run and run[-1].isspace():
                tail = run.pop()
                out_tail.append(tail)
            out.append('<span class="arr">' + "".join(run) + "</span>")
            run.clear()

    out_tail = []
    for t in tokens:
        if t == "":
            continue
        if t.isspace():
            (run if run else out).append(t)
            continue
        if is_arabic_token(t):
            if out_tail:
                out.extend(out_tail)
                out_tail.clear()
            run.append(t)
        else:
            flush()
            out.extend(out_tail)
            out_tail.clear()
            out.append(t)
    flush()
    out.extend(out_tail)
    return "".join(out)


def process_text_segment(seg, link_prefix):
    """seg is plain Markdown text (no Quran quote inside).

    Inline code spans (`...`) are left alone: Markdown escapes HTML inside them, so a
    wrapper added there would show up as literal <span> text on the page."""
    parts = re.split(r"(`[^`]*`)", seg)
    return "".join(p if p.startswith("`") and p.endswith("`") and len(p) > 1 else wrap_arabic_runs(p) for p in parts)


def preprocess(md, link_prefix):
    lines = []
    in_code = False
    for line in md.split("\n"):
        if line.strip().startswith("```"):
            in_code = not in_code
            lines.append(line)
            continue
        if in_code:
            lines.append(line)
            continue
        pieces, pos = [], 0
        for m in QUOTE.finditer(line):
            pieces.append(process_text_segment(line[pos:m.start()], link_prefix))
            s, a = int(m.group(4)), int(m.group(5))
            ref = f"{m.group(3)}{s}:{a}{m.group(6)}"
            span = f"{s}/{a}" + (f"-{m.group(6)[1:]}" if m.group(6) else "")
            pieces.append(f'<span class="q">﴿{m.group(1)}﴾</span>{m.group(2)}'
                          f'<a class="ref" href="https://quran.com/{span}" rel="noopener">[{ref}]</a>'
                          f'<a class="ref ref-wbw" href="{link_prefix}01-Quran-Word-by-Word/surah/{s:03d}.html#a{a}">لفظی</a>')
            pos = m.end()
        rest = line[pos:]
        rest = QUOTE_BARE.sub(lambda m: f'<span class="q">{m.group(0)}</span>', rest)
        pieces.append(process_text_segment(rest, link_prefix) if "<span class=\"q\">" not in rest else rest)
        lines.append("".join(pieces))
    return "\n".join(lines)


def separate_tables(md):
    """Python-Markdown only sees a table after a blank line; many chapters put one right
    under a line such as "**جواب 1:**", which left raw | pipes on the page."""
    out, prev, in_code = [], "", False
    for line in md.split("\n"):
        if line.strip().startswith("```"):
            in_code = not in_code
        if (not in_code and line.lstrip().startswith("|") and prev.strip()
                and not prev.lstrip().startswith("|")):
            out.append("")
        out.append(line)
        prev = line
    return "\n".join(out)


def protect_macros(md):
    """Swap each source marker for a plain token. The note HTML goes back in after Markdown and the
    Arabic-font pass, so neither can touch the quoted source text (which may itself contain ﴿...﴾)."""
    store = []

    def keep(m):
        store.append(source_notes.render_macros(m.group(0)))
        return f"SRCNOTE{len(store) - 1:05d}Z"
    return source_notes.ANY_MACRO.sub(keep, md), store


def md_to_html(md, link_prefix):
    md, store = protect_macros(separate_tables(md))
    out = markdown.markdown(preprocess(md, link_prefix), extensions=["tables", "sane_lists", "attr_list"])
    return re.sub(r"SRCNOTE(\d{5})Z", lambda m: store[int(m.group(1))], out)


CSS = """
<style>
body { line-height: 2.25; }
.book { display: grid; grid-template-columns: 300px 1fr; gap: 1.5rem; max-width: 1400px; margin: 0 auto; }
nav.toc { position: sticky; top: 3.5rem; height: calc(100vh - 4rem); overflow: auto; font-size: .82rem; padding: .5rem;
          border-inline-end: 1px solid var(--line); }
nav.toc .part { font-weight: 700; color: var(--gold); margin-top: .8rem; }
nav.toc a { display: block; line-height: 1.9; }
article { min-width: 0; padding: 0 1rem 4rem; }
article h1 { color: var(--accent); border-bottom: 2px solid var(--line); padding-top: 1.5rem; line-height: 2.2; }
article h2 { color: var(--accent); margin-top: 2.2rem; }
article h3 { color: var(--gold); }
article table { border-collapse: collapse; margin: .8rem 0; background: var(--card); max-width: 100%; display: block; overflow-x: auto; }
article th, article td { border: 1px solid var(--line); padding: .15rem .55rem; vertical-align: top; }
article th { background: var(--accent-soft); }
article blockquote { margin: .8rem 0; padding: .3rem 1rem; background: var(--accent-soft); border-inline-start: 4px solid var(--accent); border-radius: 6px; }
.q { font-family: "AmiriQuran", "Amiri", serif; font-size: 1.32em; color: var(--accent); line-height: 2.3; }
.arr { font-family: "Amiri", serif; font-size: 1.12em; }
a.ref { font-size: .8em; color: var(--gold); white-space: nowrap; }
a.ref-wbw { margin-inline-start: .3rem; font-size: .7em; opacity: .8; }
code { direction: ltr; unicode-bidi: isolate; font-size: .85em; }
.part-title { text-align: center; font-size: 2rem; color: var(--gold); margin: 4rem 0 1rem; page-break-before: always; }
.cover { text-align: center; padding: 4rem 1rem; }
.cover h1 { border: none; font-size: 2.4rem; }
.chap-nav { display: flex; justify-content: space-between; margin: 2rem 0; }
@media (max-width: 900px) { .book { grid-template-columns: 1fr; } nav.toc { position: static; height: auto; } }
@media print {
  header.top, nav.toc, .chap-nav { display: none !important; }
  .book { display: block; } article h1 { page-break-before: always; }
  body { background: #fff; color: #000; font-size: 12pt; }
  article table { display: table; }
}
</style>""".replace("</style>", source_notes.CSS + "</style>")


def page(title, body, up):
    return f"""<!DOCTYPE html><html lang="ur" dir="rtl"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>{html.escape(title)}</title>
<link rel="stylesheet" href="{up}assets/style.css">{CSS}</head><body>
<header class="top"><span class="title">{html.escape(TITLE)}</span><span class="nav">
<a href="{up}02-Grammar-Book/book.html">پوری کتاب</a><a href="{up}01-Quran-Word-by-Word/index.html">لفظی ترجمہ</a>
<a href="{up}03-Vocabulary/index.html">ذخیرۂ الفاظ</a><a href="{up}04-Hadith/index.html">حدیث</a><a href="{up}index.html">مرکزی صفحہ</a></span></header>
{body}</body></html>"""


def main():
    files = sorted(f for f in os.listdir(CH_DIR) if re.match(r"\d\d-.*\.md$", f))
    chapters = []
    for f in files:
        md = open(os.path.join(CH_DIR, f), encoding="utf-8").read()
        num = int(f[:2])
        m = re.search(r"^#\s+(.+)$", md, re.M)
        title = m.group(1).strip() if m else f
        chapters.append((num, f, title, md))
    os.makedirs(os.path.join(BOOK, "html"), exist_ok=True)

    toc, body, combined = [], [], [f"# {TITLE}\n"]
    part_iter = iter(PARTS + [(999, "")])
    next_part = next(part_iter)
    for i, (num, f, title, md) in enumerate(chapters):
        while num >= next_part[0]:
            toc.append(f'<div class="part">{html.escape(next_part[1])}</div>')
            body.append(f'<div class="part-title">{html.escape(next_part[1])}</div>')
            combined.append(f"\n\n# {next_part[1]}\n")
            next_part = next(part_iter)
        h = md_to_html(md, "../")
        h = h.replace("<h1>", f'<h1 id="ch{num}">', 1)
        toc.append(f'<a href="#ch{num}">{html.escape(title)}</a>')
        body.append(h)
        combined.append("\n\n" + md)
        # single chapter page
        prev_l = f'<a href="{chapters[i - 1][0]:02d}.html">پچھلا باب</a>' if i > 0 else "<span></span>"
        next_l = f'<a href="{chapters[i + 1][0]:02d}.html">اگلا باب</a>' if i + 1 < len(chapters) else "<span></span>"
        nav = f'<div class="chap-nav">{prev_l}<a href="index.html">فہرست</a>{next_l}</div>'
        ch_html = md_to_html(md, "../../")
        open(os.path.join(BOOK, "html", f"{num:02d}.html"), "w", encoding="utf-8").write(
            page(title, f'<main><article>{nav}{ch_html}{nav}</article></main>', "../../"))

    cover = (f'<div class="cover"><h1>{html.escape(TITLE)}</h1><p>اردو بولنے والوں کے لیے قرآنی عربی کے صرف، نحو اور بلاغت کی مکمل کتاب، '
             'ہر قاعدہ قرآنِ مجید کی آیات سے</p><p class="muted">ہر آیت کا حوالہ لفظ بہ لفظ ترجمے والے صفحے سے جڑا ہوا ہے: حوالے پر کلک کریں۔</p></div>')
    full = f'<div class="book"><nav class="toc">{"".join(toc)}</nav><article>{cover}{"".join(body)}</article></div>'
    open(os.path.join(BOOK, "book.html"), "w", encoding="utf-8").write(page(TITLE, full.replace('href="../01-', 'href="../01-'), "../"))
    # chapter index page: one heading per part and a list of its chapters (one link per line)
    groups, starts = [], [p for p in PARTS]
    for num, f, title, md in chapters:
        while starts and num >= starts[0][0]:
            groups.append((starts.pop(0)[1], []))
        groups[-1][1].append((num, title))
    idx = "".join(f'<section><h2 class="part">{html.escape(part)}</h2><ul class="ch-list">'
                  + "".join(f'<li><a href="{num:02d}.html">{html.escape(title)}</a></li>' for num, title in items)
                  + "</ul></section>" for part, items in groups)
    open(os.path.join(BOOK, "html", "index.html"), "w", encoding="utf-8").write(
        page(TITLE, f'<main>{cover}<nav class="card chapters">{idx}</nav></main>', "../../"))
    open(os.path.join(BOOK, "Quranic-Arabic-Grammar-Urdu.md"), "w", encoding="utf-8").write("".join(combined))
    lines = sum(md.count("\n") for *_, md in chapters)
    print(f"{len(chapters)} chapters, {lines} lines of Markdown")


if __name__ == "__main__":
    main()
