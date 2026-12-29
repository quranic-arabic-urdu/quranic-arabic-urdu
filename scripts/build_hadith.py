#!/usr/bin/env python3
"""Build offline hadith readers (Arabic with Urdu and English) from the downloaded JSON.

Input : data/raw/hadith/fawaz/*.json (fawazahmed0/hadith-api), data/raw/hadith/ahmedbaset/*.json (AhmedBaset/hadith-json)
Output: 04-Hadith/index.html, 04-Hadith/<book>/index.html and one page per kitab (section).
"""
import html
import json
import os
import re
import sys
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from qcommon import ROOT  # noqa: E402

RAW = os.path.join(ROOT, "data", "raw", "hadith")
OUT = os.path.join(ROOT, "04-Hadith")
VERIFY = os.path.join(RAW, "sunnah")  # results of checking every hadith against sunnah.com
SUNNAH = "https://sunnah.com"
# sunnah.com collection names, used in links and in the "source" line under each hadith
SUNNAH_NAME = {"bukhari": "Sahih al-Bukhari", "muslim": "Sahih Muslim", "abudawud": "Sunan Abi Dawud",
               "tirmidhi": "Jami` at-Tirmidhi", "nasai": "Sunan an-Nasa'i", "ibnmajah": "Sunan Ibn Majah",
               "malik": "Muwatta Malik", "nawawi": "40 Hadith Nawawi", "qudsi": "40 Hadith Qudsi",
               "dehlawi": "40 Hadith Shah Waliullah", "riyad_assalihin": "Riyad as-Salihin",
               "bulugh_almaram": "Bulugh al-Maram", "mishkat_almasabih": "Mishkat al-Masabih",
               "aladab_almufrad": "Al-Adab Al-Mufrad", "shamail_muhammadiyah": "Ash-Shama'il Al-Muhammadiyah",
               "darimi": "Sunan ad-Darimi", "ahmed": "Musnad Ahmad"}
BANNED_DASHES = re.compile(r"[\u2010-\u2015\u2212]")
esc = html.escape

FAWAZ_BOOKS = [  # (id, Urdu title, Arabic title)
    ("bukhari", "صحیح بخاری", "صحيح البخاري"), ("muslim", "صحیح مسلم", "صحيح مسلم"),
    ("abudawud", "سنن ابو داود", "سنن أبي داود"), ("tirmidhi", "جامع ترمذی", "جامع الترمذي"),
    ("nasai", "سنن نسائی", "سنن النسائي"), ("ibnmajah", "سنن ابن ماجہ", "سنن ابن ماجه"),
    ("malik", "مؤطا امام مالک", "موطأ مالك"), ("nawawi", "اربعین نووی", "الأربعون النووية"),
    ("qudsi", "چالیس احادیثِ قدسیہ", "الأحاديث القدسية الأربعون"), ("dehlawi", "اربعین شاہ ولی اللہ", "أربعون الدهلوي"),
]
AB_BOOKS = [
    ("riyad_assalihin", "ریاض الصالحین (امام نووی)"), ("bulugh_almaram", "بلوغ المرام (ابن حجر)"),
    ("mishkat_almasabih", "مشکاۃ المصابیح"), ("aladab_almufrad", "الادب المفرد (امام بخاری)"),
    ("shamail_muhammadiyah", "شمائلِ ترمذی"), ("darimi", "سنن دارمی"), ("ahmed", "مسند احمد (جزوی انتخاب)"),
]

# Defects in the downloaded text that would otherwise show on the pages:
#   literal "<br>" tags, doubled quotes from CSV escaping (""), empty editor tags such as
#   "<ہیڈنگ 1> </ہیڈنگ 1>", and verse markers replaced by a tanzil.net URL ("﴿<http : //tanzil.net/>﴾").
BR_TAG = re.compile(r"<br\s*/?>", re.I)
EMPTY_TAG_PAIR = re.compile(r"<([^<>/]{1,30})>\s*</\1\s*>")
URL_MARKER = re.compile(r"\s*﴿\s*<https?\s*:[^<>]*>\s*﴾|<https?\s*:[^<>]*>")
LONG_ANGLE = re.compile(r"<([^<>]{40,})>")  # brackets around a whole sentence, not a tag
STRAY_LT = re.compile(r"<(?![^<>]*>)")  # a lone "<" typo
BROKEN_MARKUP = re.compile(r",?/i>|(?:>|(?<![A-Za-z]))i>|>br>")  # "kuba,/i>", "i>talbiya", ">br>"
LATIN_GT = re.compile(r"(?<=[A-Za-z])>(?=[\s\"']|$)")  # "yes> The" typed for "yes. The"


def clean(t):
    t = BANNED_DASHES.sub("-", t or "")
    t = BR_TAG.sub("\n", t)
    t = EMPTY_TAG_PAIR.sub("", t)
    t = URL_MARKER.sub("", t)
    t = LONG_ANGLE.sub(r"\1", t)
    t = STRAY_LT.sub("", t)
    t = BROKEN_MARKUP.sub(lambda m: " " if m.group().startswith(">br") else "", t)
    t = LATIN_GT.sub(".", t)
    t = t.replace('""', '"')
    return t.strip()


# Some Arabic texts in the source lost single characters (each shows as one or more U+FFFD).
# Hadith wordings repeat across the collections, so each lost character is recovered from the
# same surrounding words elsewhere: a candidate is accepted only when it has the right UTF-8
# length and at least 90% of the matches agree. MANUAL_FIXES covers the cases that stay ambiguous.
MANUAL_FIXES = {("abudawud", 2706): ["ه"]}  # مِنْ��ُ مُمْلاَةٌ -> مِنْهُ (ه in 85% of 5,213 matches)
BROKEN = re.compile("\ufffd+")
_corpus = None


def arabic_corpus():
    global _corpus
    if _corpus is None:
        texts = []
        for f in sorted(os.listdir(os.path.join(RAW, "fawaz"))):
            if f.startswith("ara-"):
                texts += [h.get("text", "") for h in load(os.path.join(RAW, "fawaz", f))["hadiths"]]
        for f in sorted(os.listdir(os.path.join(RAW, "ahmedbaset"))):
            texts += [h.get("arabic", "") for h in load(os.path.join(RAW, "ahmedbaset", f))["hadiths"]]
        _corpus = "\n".join(t for t in texts if t and "\ufffd" not in t)
    return _corpus


def guess_lost_char(text, m):
    trail = re.compile(r"[\u200f.\u060c:;\"]+$")
    left = re.split(r"\s+", text[:m.start()])
    right = [trail.sub("", w) for w in re.split(r"\s+", text[m.end():])]
    nbytes = len(m.group())
    for nl, nr in [(2, 2), (1, 2), (2, 1), (1, 1), (0, 1), (1, 0), (0, 0)]:
        lctx = " ".join(left[-(nl + 1):]) if nl else left[-1]
        rctx = " ".join(right[:nr + 1]) if nr else right[0]
        if len(lctx) + len(rctx) < 4:
            continue
        found = re.findall(re.escape(lctx) + "(.)" + re.escape(rctx), arabic_corpus())
        votes = Counter(c for c in found if c.strip() and len(c.encode("utf-8")) == nbytes)
        if votes:
            ch, n = votes.most_common(1)[0]
            if n / sum(votes.values()) >= 0.9 and (nl + nr >= 1 or n >= 5):
                return ch
            return None
    return None


def repair_urdu(book, text):
    """Bukhari's Urdu narrations open with "ہم سے / ہم کو ... نے بیان کیا"; in a few the first word
    "ہم" was lost in the source ("سے قتیبہ نے بیان کیا"). Put it back."""
    if book == "bukhari" and text and re.match(r"(سے|کو) ", text.lstrip()):
        return "ہم " + text.lstrip()
    return text


def repair_arabic(book, num, text):
    if not text or "\ufffd" not in text:
        return text
    manual = list(MANUAL_FIXES.get((book, num), []))
    out, pos = [], 0
    for m in BROKEN.finditer(text):
        ch = guess_lost_char(text, m) or (manual.pop(0) if manual else None)
        if ch is None:
            print(f"WARNING: could not recover a lost character in {book} {num}")
            ch = m.group()
        out.append(text[pos:m.start()] + ch)
        pos = m.end()
    return "".join(out) + text[pos:]


def paras(t):
    return "".join(f"<p>{esc(x)}</p>" for x in clean(t).split("\n") if x.strip())


def page(title, body, depth, nav=""):
    up = "../" * depth
    return f"""<!DOCTYPE html><html lang="ur" dir="rtl"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>{esc(title)}</title>
<link rel="stylesheet" href="{up}assets/style.css"><style>
.h {{ background: var(--card); border: 1px solid var(--line); border-radius: 10px; padding: .6rem 1rem; margin-bottom: 1rem; }}
.h .num {{ color: var(--gold); font-weight: 700; font-size: .85rem; }}
.h .har {{ font-family: "Amiri", serif; font-size: 1.45rem; line-height: 2.1; }}
.h .hur {{ font-size: 1rem; border-inline-start: 3px solid var(--accent); padding-inline-start: .6rem; }}
.h .hen {{ direction: ltr; text-align: left; font-family: Georgia, serif; color: var(--en); font-size: .92rem; line-height: 1.6; }}
.h .hsrc {{ font-size: .78rem; color: var(--muted); margin-top: .4rem; line-height: 1.9; }}
.h .hsrc a {{ color: var(--gold); }}
.h .hmiss {{ font-size: .85rem; color: var(--muted); border: 1px dashed var(--line); border-radius: 6px; padding: .3rem .6rem; margin: .3rem 0; }}
.h .hmiss a {{ color: var(--gold); }}
body.hide-hen .hen, body.hide-hur .hur {{ display: none; }}
</style></head><body>
<header class="top"><span class="title">{esc(title)}</span><span class="nav">{nav}<a href="{up}04-Hadith/index.html">کتبِ حدیث</a><a href="{up}index.html">مرکزی صفحہ</a></span>
<div class="toggles"><label><input type="checkbox" data-toggle="hide-hur" checked> اردو ترجمہ</label><label><input type="checkbox" data-toggle="hide-hen"> English</label></div></header>
<main>{body}</main><script src="{up}assets/app.js"></script></body></html>"""


def hadith_block(num, label, ar, ur, en, src, ar_missing="", en_missing=""):
    out = f'<div class="h" id="h{esc(str(num))}"><div class="num">حدیث نمبر {esc(str(label or num))}</div>'
    out += f'<div class="har">{paras(ar)}</div>' if ar else ar_missing
    if ur:
        out += f'<div class="hur">{paras(ur)}</div>'
    out += f'<div class="hen">{paras(en)}</div>' if en else en_missing
    return out + src + "</div>"


def load(path):
    return json.load(open(path, encoding="utf-8")) if os.path.exists(path) else None


def letters(t):
    """Arabic letters only, the same normalisation used when the texts were compared with sunnah.com."""
    t = re.sub(r"[\u064B-\u065F\u0670\u0640]", "", t or "")
    t = re.sub("[أإآٱ]", "ا", t).replace("ى", "ي").replace("ة", "ه")
    return re.sub(r"[^\u0621-\u064A]", "", t)


def sunnah_num(num):
    """Our Bukhari numbers such as 690.2 are written 690b on sunnah.com."""
    s = str(num)
    if "." in s:
        a, b = s.split(".")
        return a + "abcdefghij"[int(b) - 1]
    return s


def ref_label(ref, kind):
    """sunnah.com reference shown as the hadith number: '1234', or 'کتاب 2، حدیث 15' for book/number references."""
    if not ref:
        return ""
    if kind == "book" and "/" in ref:
        b, n = ref.split("/", 1)
        return ("مقدمہ" if b == "introduction" else f"کتاب {b}") + f"، حدیث {n}"
    return ref


def label_from_share(share):
    tail = share.rsplit(":", 1)[-1] if ":" in share else ""
    if tail:
        return tail
    parts = share.strip("/").split("/")
    if len(parts) == 3 and parts[0] != "urn":
        return ref_label(f"{parts[1]}/{parts[2]}", "book")
    return ""


def source_line(book, share, label, iub=None, urdu_shown=False):
    """The line under each hadith that tells the reader where every part of it can be checked."""
    name = SUNNAH_NAME.get(book, book)
    out = (f'<div class="hsrc">عربی متن اور انگریزی ترجمہ: <a href="{SUNNAH}{esc(share)}" rel="noopener">sunnah.com، '
           f'<span class="en">{esc(name)}</span> {esc(label)}</a> (درجۂ حدیث بھی وہیں دیکھیں)')
    if urdu_shown:
        if iub:
            out += (f'<br>اردو ترجمہ: {esc(iub["by"])}، <a href="{esc(iub["url"])}" rel="noopener">islamicurdubooks.com، حدیث {esc(str(iub["n"]))}</a>')
        else:
            out += '<br>اردو ترجمہ: <span class="ed">مترجم اور ماخذ معلوم نہیں</span>'
    return out + "</div>"


def missing_text(kind, share):
    return (f'<div class="hmiss">{kind} یہاں نہیں دکھایا گیا: ہمارے ماخذ کا متن sunnah.com کے متن سے حرف بحرف نہیں ملتا۔ '
            f'<a href="{SUNNAH}{esc(share)}" rel="noopener">sunnah.com پر پڑھیں</a></div>')


def load_verify(book):
    v = load(os.path.join(VERIFY, f"verify-{book}.json"))
    if v is None:
        raise SystemExit(f"missing {VERIFY}/verify-{book}.json: run the sunnah.com check first")
    return v


# Section titles were compared with sunnah.com's book lists (same files, same hashes). All match except
# Nasa'i 35: the download names it after sunnah.com's book "35b" (Agriculture), whose entries are empty
# in the download and are left out, while the hadiths shown (3761-3856) are sunnah.com's book 35.
SECTION_TITLE_FIX = {("nasai", 35): "The Book of Oaths and Vows"}


def fawaz_checked(book, h, v, refs):
    """sunnah.com link and check result for one hadith of the fawazahmed0 download, or (None, reason)."""
    n = str(h["hadithnumber"])
    if n in {str(x) for x in v.get("empty", [])}:
        return None, "empty"
    if n in v.get("dup", {}):
        return None, "dup"
    d = v["diff"].get(n, {})
    share = d.get("share") or (v.get("map", {}).get(n) or {}).get("share")
    if not share and book == "muslim":
        r = h.get("reference") or {}
        tail = refs.get(f'{r.get("book")}|{r.get("hadith")}')
        share = (tail if tail and tail.startswith("/") else f"/muslim:{tail}") if tail else None
    if not share and book not in ("muslim", "malik", "nawawi", "qudsi", "dehlawi"):
        share = f"/{book}:{sunnah_num(n)}"
    if not share:
        return None, "no sunnah.com page"
    m = v.get("map", {}).get(n) or {}
    if book == "malik":  # sunnah.com gives Malik a book and "Arabic reference" number, not one running number
        return {"share": share, "head": n, "label": m.get("label", ""), "ar_ok": not d.get("ar"), "en_ok": not d.get("en")}, ""
    label = label_from_share(share) or n
    return {"share": share, "head": label, "label": label, "ar_ok": not d.get("ar"), "en_ok": not d.get("en")}, ""


def build_fawaz(book, title_ur, title_ar):
    ar = load(os.path.join(RAW, "fawaz", f"ara-{book}.json"))
    ur = load(os.path.join(RAW, "fawaz", f"urd-{book}.json"))
    en = load(os.path.join(RAW, "fawaz", f"eng-{book}.json"))
    v = load_verify(book)
    refs = (load(os.path.join(VERIFY, "muslim-refs.json")) or {}).get("refs", {}) if book == "muslim" else {}
    iub = load(os.path.join(RAW, "iub", f"match-{book}.json")) or {}
    base = ar or en
    sections = base["metadata"]["sections"]
    by = lambda d: {h["hadithnumber"]: h for h in d["hadiths"]} if d else {}  # noqa: E731
    urm, enm = by(ur), by(en)
    groups = {}
    for h in base["hadiths"]:
        sec = (h.get("reference") or {}).get("book", 0)
        groups.setdefault(sec, []).append(h)
    d = os.path.join(OUT, book)
    os.makedirs(d, exist_ok=True)
    rows, skipped, shown_total = [], Counter(), 0
    for sec in sorted(groups):
        hs = groups[sec]
        name = SECTION_TITLE_FIX.get((book, sec)) or (sections.get(str(sec)) or "").strip() or ("مقدمہ" if sec == 0 else f"Section {sec}")
        blocks, nums = [], []
        for h in hs:
            n = h["hadithnumber"]
            chk, why = fawaz_checked(book, h, v, refs)
            if chk is None:
                skipped[why] += 1
                continue
            share = chk["share"]
            raw_ar = h.get("text") if ar else ""
            fixed = repair_arabic(book, n, raw_ar)
            # show our Arabic only when its letters are exactly the letters on sunnah.com
            show_ar = fixed if (chk["ar_ok"] and raw_ar and letters(fixed) == letters(raw_ar.replace("\ufffd", ""))) else ""
            e = enm.get(n, {}).get("text", "") if en else ""
            show_en = e if chk["en_ok"] else ""
            m = iub.get(str(n))
            u = m["text"] if m else repair_urdu(book, urm.get(n, {}).get("text", ""))
            blocks.append(hadith_block(n, chk["head"], show_ar, u, show_en,
                                       source_line(book, share, chk["label"], m, bool(u)),
                                       "" if show_ar else missing_text("عربی متن", share),
                                       "" if (show_en or not e) else missing_text("انگریزی ترجمہ", share)))
            nums.append(chk["head"])
        if not blocks:
            continue
        shown_total += len(blocks)
        fn = f"{sec:03d}.html"
        nav = f'<a href="index.html">{esc(title_ur)}</a>'
        open(os.path.join(d, fn), "w", encoding="utf-8").write(
            page(f"{title_ur}: {name}", f'<h2 class="ar-text">{esc(title_ar)}</h2><h3 class="en">{esc(str(sec))}. {esc(name)}</h3>' + "".join(blocks), 2, nav))
        rows.append(f'<tr><td>{sec}</td><td><a class="en" href="{fn}">{esc(name)}</a></td><td>{len(blocks)}</td>'
                    f'<td>{esc(str(nums[0]))} تا {esc(str(nums[-1]))}</td></tr>')
    langs = "عربی" + ("، اردو" if ur else "") + ("، English" if en else "")
    note = ""
    if skipped:
        parts = {"empty": "خالی (ماخذ میں متن نہیں)", "dup": "دوہری (یہی حدیث دوسرے نمبر پر موجود ہے)", "no sunnah.com page": "sunnah.com پر صفحہ نہیں ملا"}
        note = '<p class="muted">شامل نہیں کی گئیں: ' + "، ".join(f"{parts.get(k, k)} {c:,}" for k, c in skipped.items()) + "۔</p>"
    body = (f'<div class="surah-head"><div class="name">{esc(title_ar)}</div><div class="meta">{shown_total:,} احادیث · {langs}</div></div>' + note +
            '<table class="list"><tr><th>#</th><th>کتاب (باب)</th><th>احادیث</th><th>نمبر (sunnah.com)</th></tr>' + "".join(rows) + "</table>")
    open(os.path.join(d, "index.html"), "w", encoding="utf-8").write(page(title_ur, body, 2))
    print(f"  {book}: {shown_total} shown, skipped {dict(skipped)}, Urdu from islamicurdubooks {len(iub)}")
    return shown_total, langs


def build_ab(book, title_ur):
    data = load(os.path.join(RAW, "ahmedbaset", f"{book}.json"))
    if not data:
        return 0, ""
    ver = load_verify(book)["entries"]
    title_ar = data["metadata"]["arabic"]["title"]
    chapters = {c["id"]: c for c in data.get("chapters", [])}
    groups = {}
    for h in data["hadiths"]:
        groups.setdefault(h.get("chapterId") or 0, []).append(h)
    d = os.path.join(OUT, book)
    os.makedirs(d, exist_ok=True)
    rows, skipped, shown_total = [], 0, 0
    for i, cid in enumerate(sorted(groups), 1):
        hs = groups[cid]
        c = chapters.get(cid, {})
        name_ar, name_en = clean(c.get("arabic", "")), clean(c.get("english", ""))
        blocks = []
        for h in hs:
            chk = ver.get(str(h["id"])) or {}
            share = chk.get("share")
            if not share:
                skipped += 1
                continue
            label = ref_label(chk.get("ref"), chk.get("ref_kind")) or label_from_share(share)
            raw_ar = h.get("arabic", "")
            fixed = repair_arabic(book, h.get("idInBook"), raw_ar)
            show_ar = fixed if (chk.get("ar") and letters(fixed) == letters(raw_ar.replace("\ufffd", ""))) else ""
            e = h.get("english") or {}
            etext = ((e.get("narrator") or "") + " " + (e.get("text") or "")).strip()
            show_en = etext if chk.get("en") in ("E", "T") else ""
            blocks.append(hadith_block(h.get("idInBook", h.get("id")), label, show_ar, "", show_en,
                                       source_line(book, share, label),
                                       "" if show_ar else missing_text("عربی متن", share),
                                       "" if (show_en or not etext) else missing_text("انگریزی ترجمہ", share)))
        if not blocks:
            continue
        shown_total += len(blocks)
        fn = f"{i:03d}.html"
        nav = f'<a href="index.html">{esc(title_ur)}</a>'
        open(os.path.join(d, fn), "w", encoding="utf-8").write(
            page(f"{title_ur}: {name_ar or name_en}", f'<h2 class="ar-text">{esc(title_ar)}: {esc(name_ar)}</h2><h3 class="en">{esc(name_en)}</h3>' + "".join(blocks), 2, nav))
        rows.append(f'<tr><td>{i}</td><td><a class="ar-text" style="font-size:1.2rem" href="{fn}">{esc(name_ar)}</a> <span class="en">{esc(name_en)}</span></td><td>{len(blocks)}</td></tr>')
    note = f'<p class="muted">{skipped:,} احادیث شامل نہیں کی گئیں کیونکہ sunnah.com پر ان کا صفحہ نہیں ملا، اس لیے ان کا متن جانچا نہیں جا سکا۔</p>' if skipped else ""
    body = (f'<div class="surah-head"><div class="name">{esc(title_ar)}</div><div class="meta">{shown_total:,} احادیث · عربی، English</div></div>' + note +
            '<table class="list"><tr><th>#</th><th>باب</th><th>احادیث</th></tr>' + "".join(rows) + "</table>")
    open(os.path.join(d, "index.html"), "w", encoding="utf-8").write(page(title_ur, body, 2))
    print(f"  {book}: {shown_total} shown, skipped {skipped}")
    return shown_total, "عربی، English"


def main():
    os.makedirs(OUT, exist_ok=True)
    rows, total = [], 0
    for book, tu, ta in FAWAZ_BOOKS:
        n, langs = build_fawaz(book, tu, ta)
        total += n
        rows.append(f'<tr><td><a href="{book}/index.html">{esc(tu)}</a></td><td class="ar-text">{esc(ta)}</td><td>{n:,}</td><td>{langs}</td></tr>')
    for book, tu in AB_BOOKS:
        n, langs = build_ab(book, tu)
        if n:
            total += n
            rows.append(f'<tr><td><a href="{book}/index.html">{esc(tu)}</a></td><td></td><td>{n:,}</td><td>{langs}</td></tr>')
    body = (f'<div class="card"><p>کل {total:,} احادیث، عربی متن کے ساتھ۔ جن کتب کا اردو ترجمہ دستیاب تھا وہ ساتھ دیا گیا ہے، باقی کے ساتھ انگریزی ترجمہ ہے۔ '
            'اوپر کے خانوں سے اردو یا انگریزی ترجمہ دکھائیں یا چھپائیں۔ عربی سیکھنے کے لیے مشورہ: پہلے اربعین نووی اور ریاض الصالحین کی مختصر احادیث کا عربی متن خود سمجھنے کی کوشش کریں، پھر ترجمہ دیکھیں۔</p>'
            '<p class="muted">ہر حدیث کے نیچے sunnah.com کا ربط ہے جہاں عربی متن، انگریزی ترجمہ اور درجۂ حدیث (صحیح، حسن، ضعیف) دیکھا جا سکتا ہے۔ '
            'عربی اور انگریزی متن یہاں صرف وہیں دکھایا گیا ہے جہاں وہ sunnah.com کے متن سے حرف بحرف ملتا ہے؛ باقی جگہ صرف ربط ہے۔ '
            'اردو ترجمے کے ساتھ مترجم کا نام اور islamicurdubooks.com کا ربط ہے؛ جہاں یہ نہیں مل سکا وہاں صاف لکھا ہے کہ مترجم اور ماخذ معلوم نہیں۔ '
            'متن کی فائلیں: github.com/fawazahmed0/hadith-api اور github.com/AhmedBaset/hadith-json۔ مسند احمد کا یہاں صرف ایک جزوی حصہ دستیاب ہے۔</p></div>'
            '<table class="list"><tr><th>کتاب</th><th>عربی نام</th><th>احادیث</th><th>زبانیں</th></tr>' + "".join(rows) + "</table>")
    open(os.path.join(OUT, "index.html"), "w", encoding="utf-8").write(page("کتبِ حدیث", body, 1))
    print(f"built {len(rows)} books, {total} hadiths")


if __name__ == "__main__":
    main()
