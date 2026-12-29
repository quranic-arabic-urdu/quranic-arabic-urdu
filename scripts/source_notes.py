"""Source notes for the grammar book: syntax, checking and rendering.

Every statement in the book is tied to something a reader can open and compare. The chapters
(02-Grammar-Book/chapters/*.md) use these markers:

  {{مصدر|3284|20|exact Arabic sentence from that page}}
        A reference book page on shamela.ws (book id, page id from the URL), with the sentence the
        statement relies on, copied exactly. Several parts of one page may be joined with "...".
        A quote that runs onto the next page uses a page range: {{مصدر|3284|20-21|...}}.
        scripts/check_sources.py fails the build unless every part is found, in order, on that page.

  {{ترجمہ|2:255}}  or  {{ترجمہ|2:255-256}}
        Fateh Muhammad Jalandhry's Urdu translation of the verse(s), inserted word for word from the
        quran.com data with a link to quran.com. Never typed by hand.

  {{لفظ|2:255:3}}
        Link to the Quranic Arabic Corpus analysis of one word (surah:verse:word). The location is
        checked against the local copy of the corpus.

  {{لفظی|2:255:3}}
        The Urdu meaning of that word as given in quran.com's word-by-word translation, inserted
        from the data with a link. Never typed by hand.

  {{ادارتی}}
        At the start of a paragraph, list item or table caption: marks it as an editorial explanation
        (a comparison with Urdu, study advice, an example sentence made for teaching) that no source
        backs. The page shows it with a visible label.

Where the reference books come from
  The full downloaded pages (data/raw/sources/, made by scripts/fetch_sources.py) are copyrighted
  books, so the public repository does not contain them. Instead it keeps data/source_index.json:
  the printed volume and page number of every cited page, and a fingerprint of every note that has
  been checked against its page. A note whose fingerprint is there passes without the book. A new or
  changed note is checked against the page itself, fetched from shamela.ws one page at a time into
  data/cache/sources/ (not committed), and its fingerprint is then added to the index, so commit
  data/source_index.json with the chapter change. SOURCES_CACHE=/path/to/sources uses a full local
  copy of the books instead of the index.
"""
import atexit
import gzip
import hashlib
import html
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from qcommon import ROOT  # noqa: E402
from sources_meta import SOURCES, page_url  # noqa: E402

SRC_DIR = os.environ.get("SOURCES_CACHE") or os.path.join(ROOT, "data", "raw", "sources")
INDEX_PATH = os.path.join(ROOT, "data", "source_index.json")
LIVE_DIR = os.path.join(ROOT, "data", "cache", "sources")
QURAN_COM = os.path.join(ROOT, "data", "raw", "quran_com")
JALANDHRY = 234

NOTE = re.compile(r"\{\{مصدر\|(\d+)\|(\d+)(?:-(\d+))?\|([^{}]+?)\}\}")
TRANSLATION = re.compile(r"\{\{ترجمہ\|(\d{1,3}):(\d{1,3})(?:-(\d{1,3}))?\}\}")
WORD = re.compile(r"\{\{لفظ\|(\d{1,3}):(\d{1,3}):(\d{1,3})\}\}")
GLOSS = re.compile(r"\{\{لفظی\|(\d{1,3}):(\d{1,3}):(\d{1,3})\}\}")
EDITORIAL = "{{ادارتی}}"
ANY_MACRO = re.compile(r"\{\{[^{}]*\}\}")

TASHKEEL = re.compile(r"[\u0610-\u061a\u064b-\u065f\u0670\u06d6-\u06ed\u0640]")
NON_WORD = re.compile(r"[^\w\s]|_")
ALEF = str.maketrans({"أ": "ا", "إ": "ا", "آ": "ا", "ٱ": "ا", "ى": "ي", "ی": "ي", "ک": "ك", "ۀ": "ه", "ە": "ه"})
ARABIC_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")


def norm(text):
    """Comparison form: no diacritics or tatweel, one shape for alef and ya, no punctuation."""
    text = TASHKEEL.sub("", html.unescape(text)).translate(ALEF).translate(ARABIC_DIGITS)
    return " ".join(NON_WORD.sub(" ", text).split())


_BOOKS = {}


def book_pages(book_id):
    if book_id not in _BOOKS:
        import glob
        pages = {}
        for path in [os.path.join(SRC_DIR, f"{book_id}.jsonl.gz")] + sorted(glob.glob(os.path.join(SRC_DIR, f"{book_id}.part*.jsonl.gz"))):
            if not os.path.exists(path):
                continue
            with gzip.open(path, "rt", encoding="utf-8") as f:
                for line in f:
                    rec = json.loads(line)
                    pages[rec["id"]] = rec
        _BOOKS[book_id] = pages
    return _BOOKS[book_id]


def quote_parts(quote):
    return [norm(p) for p in re.split(r"\.\.\.|…", quote) if norm(p)]


# ---------- index of cited pages and checked notes (data/source_index.json) ----------

_INDEX = None
_INDEX_DIRTY = False
STATS = {"full": 0, "index": 0, "live": 0}


def _index():
    global _INDEX
    if _INDEX is None:
        _INDEX = {"books": {}, "checked": []}
        if os.path.exists(INDEX_PATH):
            _INDEX = json.load(open(INDEX_PATH, encoding="utf-8"))
        _INDEX["_checked"] = set(_INDEX["checked"])
    return _INDEX


def _save_index():
    if not _INDEX_DIRTY:
        return
    idx = _index()
    out = {"about": "Printed volume and page of every cited shamela.ws page, and a fingerprint of every source "
                    "note checked against its page. Written by scripts/source_notes.py; no book text is stored here.",
           "books": {b: {"multi_volume": v["multi_volume"],
                         "pages": {p: v["pages"][p] for p in sorted(v["pages"], key=int)}}
                     for b, v in sorted(idx["books"].items(), key=lambda kv: int(kv[0]))},
           "checked": sorted(idx["_checked"])}
    tmp = INDEX_PATH + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=0, separators=(",", ":"))
        f.write("\n")
    os.replace(tmp, INDEX_PATH)


def _mark_dirty():
    global _INDEX_DIRTY
    if not _INDEX_DIRTY:
        _INDEX_DIRTY = True
        atexit.register(_save_index)


def _record_page(book_id, pid, rec, multi=None):
    book = _index()["books"].setdefault(str(book_id), {"multi_volume": False, "pages": {}})
    meta = [rec.get("vol", ""), rec.get("page", "")]
    if book["pages"].get(str(pid)) != meta:
        book["pages"][str(pid)] = meta
        _mark_dirty()
    if multi is not None and book["multi_volume"] != multi:
        book["multi_volume"] = multi
        _mark_dirty()


def _fingerprint(book_id, p1, p2, parts):
    return hashlib.sha256(f"{book_id}|{p1}|{p2}|{'...'.join(parts)}".encode("utf-8")).hexdigest()[:24]


def _live_page(book_id, pid):
    """One page fetched from shamela.ws (kept in data/cache/sources/), or None if it does not exist."""
    path = os.path.join(LIVE_DIR, str(book_id), f"{pid}.json")
    if os.path.exists(path):
        return json.load(open(path, encoding="utf-8"))
    if os.environ.get("SOURCES_OFFLINE") == "1":
        raise RuntimeError("SOURCES_OFFLINE=1 is set")
    import fetch_sources as fs
    status, page = fs.fetch(f"https://shamela.ws/book/{book_id}/{pid}")
    m = fs.NASS.search(page) if status == 200 else None
    if not m or int(m.group(1)) != pid:
        return None
    t = fs.TITLE.search(page)
    rec = {"id": pid, "vol": (t.group(1) or "1") if t else "", "page": t.group(2) if t else "",
           "text": fs.page_text(m.group(2))}
    os.makedirs(os.path.dirname(path), exist_ok=True)
    json.dump(rec, open(path, "w", encoding="utf-8"), ensure_ascii=False)
    return rec


def _find(hay, parts):
    pos = 0
    for part in parts:
        i = hay.find(" " + part + " ", pos) if len(part.split()) < 3 else hay.find(part, pos)
        if i < 0:
            return f"not found on the page: «{part[:70]}»"
        pos = i + len(part)
    return None


def check_note(book_id, p1, p2, quote):
    """Return None when the note is valid, else the reason it is not."""
    if book_id not in SOURCES:
        return f"book {book_id} is not in scripts/sources_meta.py"
    p2 = p2 or p1
    if p2 < p1 or p2 - p1 > 2:
        return f"page range {p1}-{p2} is not allowed (at most 3 consecutive pages)"
    parts = quote_parts(quote)
    words = sum(len(p.split()) for p in parts)
    if words < 3:
        return "quote is too short to identify the passage (at least 3 words)"
    key = _fingerprint(book_id, p1, p2, parts)
    pages = book_pages(book_id)
    if pages:  # a full local copy of the book
        missing = [p for p in range(p1, p2 + 1) if p not in pages]
        if missing:
            return f"page {missing[0]} of book {book_id} is not in the downloaded copy"
        why = _find(" " + " ".join(norm(pages[p]["text"]) for p in range(p1, p2 + 1)) + " ", parts)
        if why:
            return why
        STATS["full"] += 1
        for p in range(p1, p2 + 1):
            _record_page(book_id, p, pages[p], _multi_volume(book_id))
    else:
        idx = _index()
        known = idx["books"].get(str(book_id), {}).get("pages", {})
        if key in idx["_checked"] and all(str(p) in known for p in range(p1, p2 + 1)):
            STATS["index"] += 1
            return None
        recs = []
        for p in range(p1, p2 + 1):
            try:
                rec = _live_page(book_id, p)
            except Exception as e:  # network failure: say so plainly, never pass the note unchecked
                return (f"this note is new or changed and could not be checked against shamela.ws ({e}); "
                        f"retry when the site is reachable")
            if rec is None:
                return f"page {p} of book {book_id} does not exist on shamela.ws"
            recs.append(rec)
        why = _find(" " + " ".join(norm(r["text"]) for r in recs) + " ", parts)
        if why:
            return why
        STATS["live"] += 1
        for r in recs:
            _record_page(book_id, r["id"], r, None if str(book_id) in idx["books"] else r["vol"] not in ("", "1"))
    if key not in _index()["_checked"]:
        _index()["_checked"].add(key)
        _mark_dirty()
    return None


def _page_meta(book_id, pid):
    pages = book_pages(book_id)
    if pages:
        return pages.get(pid, {})
    meta = _index()["books"].get(str(book_id), {}).get("pages", {}).get(str(pid))
    if meta:
        return {"vol": meta[0], "page": meta[1]}
    return _live_page(book_id, pid) or {}


def page_label(book_id, p1, p2=None):
    first = _page_meta(book_id, p1)
    vol, pg = first.get("vol", ""), first.get("page", "")
    if p2 and p2 != p1:
        last = _page_meta(book_id, p2).get("page", "")
        pg = f"{pg} تا {last}" if last and last != pg else pg
    return (f"ج {vol}، " if vol and _multi_volume(book_id) else "") + f"ص {pg}"


_MULTI = {}


def _multi_volume(book_id):
    if book_id not in _MULTI:
        pages = book_pages(book_id)
        _MULTI[book_id] = (any(p.get("vol") not in ("", "1") for p in pages.values()) if pages
                           else _index()["books"].get(str(book_id), {}).get("multi_volume", False))
    return _MULTI[book_id]


_JAL = {}


def jalandhry(s, a):
    if s not in _JAL:
        verses = json.load(open(os.path.join(QURAN_COM, f"ch_{s:03d}.json"), encoding="utf-8"))
        _JAL[s] = {}
        for v in verses:
            for t in v.get("translations", []):
                if t["resource_id"] == JALANDHRY:
                    text = re.sub(r"<sup[^>]*>.*?</sup>", "", t["text"], flags=re.S)
                    text = re.sub(r"<[^>]+>", "", html.unescape(text))
                    text = re.sub(r"[\u2010-\u2015\u2212]", "-", text)
                    _JAL[s][int(v["verse_key"].split(":")[1])] = " ".join(text.split())
    return _JAL[s].get(a)


def check_translation(s, a1, a2):
    a2 = a2 or a1
    if a2 < a1:
        return f"verse range {s}:{a1}-{a2} is reversed"
    for a in range(a1, a2 + 1):
        if not jalandhry(s, a):
            return f"no Jalandhry translation for {s}:{a} in data/raw/quran_com"
    return None


_MORPH = None


def check_word(s, a, w):
    global _MORPH
    if _MORPH is None:
        from qcommon import load_morphology
        _MORPH = load_morphology()
    return None if (s, a, w) in _MORPH else f"word {s}:{a}:{w} is not in the Quranic Arabic Corpus data"


_WORDS = {}


def quran_com_word(s, a, w):
    """(arabic, urdu gloss, english gloss) of word w of verse s:a in the quran.com data, or None."""
    if s not in _WORDS:
        _WORDS[s] = {}
        for v in json.load(open(os.path.join(QURAN_COM, f"ch_{s:03d}.json"), encoding="utf-8")):
            vs = int(v["verse_key"].split(":")[1])
            words = [x for x in v["words"] if x["char_type_name"] == "word"]
            for i, x in enumerate(words, 1):
                ur = re.sub(r"<[^>]+>", "", html.unescape((x.get("translation") or {}).get("text") or "")).strip()
                _WORDS[s][(vs, i)] = (x["text_uthmani"], " ".join(ur.split()), (x.get("translation_en") or "").strip())
    return _WORDS[s].get((a, w))


def check_gloss(s, a, w):
    rec = quran_com_word(s, a, w)
    if not rec:
        return f"word {s}:{a}:{w} is not in the quran.com data"
    if not rec[1]:
        return f"quran.com gives no Urdu meaning for word {s}:{a}:{w} (it is folded into a neighbouring word)"
    return None


# ---------- rendering (HTML placed inside Markdown before conversion) ----------

def render_note(m):
    book_id, p1 = int(m.group(1)), int(m.group(2))
    p2 = int(m.group(3)) if m.group(3) else None
    quote = " ".join(m.group(4).split())
    meta = SOURCES[book_id]
    label = f'{meta["short"]}، {page_label(book_id, p1, p2)}'
    return (f'<span class="src"><span class="src-k">ماخذ:</span> '
            f'<a href="{page_url(book_id, p1)}" rel="noopener" title="{html.escape(meta["author"])}">{html.escape(label)}</a>'
            f' <q class="src-q" lang="ar" dir="rtl">{html.escape(quote)}</q></span>')


def render_translation(m):
    s, a1 = int(m.group(1)), int(m.group(2))
    a2 = int(m.group(3)) if m.group(3) else a1
    text = " ".join(jalandhry(s, a) for a in range(a1, a2 + 1))
    ref = f"{s}:{a1}" + (f"-{a2}" if a2 != a1 else "")
    url = f"https://quran.com/{s}/{a1}" + (f"-{a2}" if a2 != a1 else "") + f"?translations={JALANDHRY}"
    return (f'<span class="trp">ترجمہ: {html.escape(text)} '
            f'<a class="trp-src" href="{url}" rel="noopener">(فتح محمد جالندھری، quran.com {ref})</a></span>')


def render_word(m):
    s, a, w = m.group(1), m.group(2), m.group(3)
    return (f'<a class="cw" href="https://corpus.quran.com/wordmorphology.jsp?location=({s}:{a}:{w})" rel="noopener">'
            f'(Corpus {s}:{a}:{w})</a>')


def render_gloss(m):
    s, a, w = int(m.group(1)), int(m.group(2)), int(m.group(3))
    arabic, ur, _ = quran_com_word(s, a, w)
    return (f'«{html.escape(ur)}» <a class="cw" href="https://quran.com/{s}/{a}" rel="noopener">'
            f'(quran.com لفظی ترجمہ {s}:{a}:{w})</a>')


EDITORIAL_HTML = '<span class="ed">ادارتی وضاحت</span> '


def render_macros(text):
    text = NOTE.sub(render_note, text)
    text = TRANSLATION.sub(render_translation, text)
    text = WORD.sub(render_word, text)
    text = GLOSS.sub(render_gloss, text)
    return text.replace(EDITORIAL, EDITORIAL_HTML)


CSS = """
.src { display: block; font-size: .82em; line-height: 2; margin: .25rem 0 .1rem; padding: .1rem .6rem;
       border-inline-start: 3px solid var(--gold); background: var(--card); border-radius: 4px; }
.src-k { color: var(--gold); font-weight: 700; }
.src-q { font-family: "Amiri", serif; quotes: "«" "»"; }
.trp { display: block; font-size: .95em; }
.trp-src, .cw { font-size: .8em; color: var(--gold); white-space: nowrap; }
.ed { display: inline-block; font-size: .72em; padding: 0 .45rem; border-radius: 4px; border: 1px solid var(--line);
      color: var(--muted, #777); background: var(--card); margin-inline-end: .3rem; }
"""
