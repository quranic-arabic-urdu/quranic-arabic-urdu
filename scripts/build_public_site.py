#!/usr/bin/env python3
"""Build the public website into public/ from the generated sections.

The Quran word by word, grammar book, vocabulary and hadith sections are published. Every HTML page gets:
  - a page-specific title and meta description, canonical URL, Open Graph and Twitter tags
  - JSON-LD structured data (WebSite, Person for the creator, BreadcrumbList, Book/Chapter)
  - a footer credit linking to the creator's LinkedIn profile
  - internal links rewritten to the clean URLs Cloudflare Pages serves (/surah/001, /dir/)
It also writes the home, about, sources, privacy, contribute and 404 pages, robots.txt, sitemap.xml,
llms.txt, _headers, _redirects and the web app manifest.

Settings come from site_config.json (SITE_URL in the environment overrides site_url).
Run scripts/check_public_site.py afterwards; it fails on any broken link or missing tag.

Usage: python3 scripts/build_public_site.py [--out public]
"""
import argparse
import datetime
import html
import json
import os
import re
import shutil
import subprocess
import sys
import urllib.parse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from qcommon import ROOT  # noqa: E402

esc = html.escape
MAX_ASSET_BYTES = 25 * 1024 * 1024  # Cloudflare Pages limit for one file
# The grammar book PDF is printed in six volumes so each file stays under that limit.
# scripts/make_grammar_pdf.py creates them after this script has run.
PDF_VOLUMES = [  # (file in 02-Grammar-Book/, Urdu label, first chapter, last chapter)
    ("Quranic-Arabic-Grammar-Urdu-Vol1.pdf", "جلد اول", 1, 9),
    ("Quranic-Arabic-Grammar-Urdu-Vol2.pdf", "جلد دوم", 10, 19),
    ("Quranic-Arabic-Grammar-Urdu-Vol3.pdf", "جلد سوم", 20, 28),
    ("Quranic-Arabic-Grammar-Urdu-Vol4.pdf", "جلد چہارم", 29, 37),
    ("Quranic-Arabic-Grammar-Urdu-Vol5.pdf", "جلد پنجم", 38, 44),
    ("Quranic-Arabic-Grammar-Urdu-Vol6.pdf", "جلد ششم", 45, 49),
]

# What gets published: (source relative to ROOT, file filter). Nothing else is copied.
COPY_RULES = [
    ("01-Quran-Word-by-Word", lambda p: p.endswith(".html")),
    ("02-Grammar-Book/html", lambda p: p.endswith(".html")),
    ("02-Grammar-Book/book.html", None),
    ("03-Vocabulary", lambda p: p.endswith((".html", ".tsv", ".csv"))),
    ("04-Hadith", lambda p: p.endswith(".html")),
    ("assets/app.js", None),
    ("assets/fonts", lambda p: p.endswith((".ttf", ".woff2", ".txt"))),
    ("assets/brand", lambda p: p.endswith((".png", ".svg", ".ico"))),
]
EXCLUDED_PREFIXES = ("05-", "06-")

SECTIONS = {
    "01-Quran-Word-by-Word": ("قرآن: لفظ بہ لفظ", "01-Quran-Word-by-Word/index.html"),
    "02-Grammar-Book": ("گرامر کی کتاب", "02-Grammar-Book/html/index.html"),
    "03-Vocabulary": ("ذخیرۂ الفاظ", "03-Vocabulary/index.html"),
    "04-Hadith": ("کتبِ حدیث", "04-Hadith/index.html"),
}

HADITH_EN = {
    "bukhari": "Sahih al-Bukhari", "muslim": "Sahih Muslim", "abudawud": "Sunan Abi Dawud",
    "tirmidhi": "Jami at-Tirmidhi", "nasai": "Sunan an-Nasai", "ibnmajah": "Sunan Ibn Majah",
    "malik": "Muwatta Imam Malik", "nawawi": "Forty Hadith of Imam an-Nawawi",
    "qudsi": "Forty Hadith Qudsi", "dehlawi": "Forty Hadith of Shah Waliullah Dehlawi",
    "riyad_assalihin": "Riyad as-Salihin", "bulugh_almaram": "Bulugh al-Maram",
    "mishkat_almasabih": "Mishkat al-Masabih", "aladab_almufrad": "Al-Adab al-Mufrad",
    "shamail_muhammadiyah": "Shamail Muhammadiyah (Shamail at-Tirmidhi)", "darimi": "Sunan ad-Darimi",
    "ahmed": "Musnad Ahmad (partial selection)",
}

FIXED_META = {  # rel path -> (title, description)
    "01-Quran-Word-by-Word/index.html": (
        "قرآنِ مجید لفظ بہ لفظ اردو ترجمہ: تمام 114 سورتیں | Quran Word by Word Urdu",
        "پورے قرآنِ مجید کا لفظ بہ لفظ اردو ترجمہ: ہر عربی لفظ کا اردو اور انگریزی معنی، مادّہ اور صرفی و نحوی تجزیہ، "
        "ساتھ دو مکمل اردو ترجمے (جالندھری، جوناگڑھی)۔ تمام 114 سورتوں کی فہرست۔"),
    "02-Grammar-Book/html/index.html": (
        "مِفتاحُ لُغَۃِ القرآن: قرآنی عربی گرامر اردو میں، 49 ابواب | Quranic Arabic Grammar in Urdu",
        "قرآنی عربی کی مکمل گرامر اردو میں: صرف، نحو اور بلاغت کے 49 ابواب، ہر قاعدہ قرآن کی آیات سے، "
        "ہر باب کے آخر میں مشق اور حل۔ مبتدی سے شروع کر کے قرآن خود سمجھنے تک۔"),
    "02-Grammar-Book/book.html": (
        "مِفتاحُ لُغَۃِ القرآن: پوری کتاب ایک صفحے پر",
        "قرآنی عربی گرامر کی پوری کتاب ایک صفحے پر: صرف، نحو اور بلاغت کے 49 ابواب اردو میں۔"),
    "03-Vocabulary/index.html": (
        "قرآن کا ذخیرۂ الفاظ: 4,828 الفاظ اور 1,651 مادّے | Quranic Vocabulary in Urdu",
        "قرآن کے الفاظ یاد کرنے کے لیے: کثرتِ استعمال کی ترتیب سے تمام الفاظ اردو معنی کے ساتھ، مادّوں کے خاندان، "
        "اور Anki فلیش کارڈ اور CSV فائلیں ڈاؤن لوڈ کے لیے۔"),
    "03-Vocabulary/frequency.html": (
        "قرآن کے الفاظ کثرتِ استعمال کی ترتیب سے، اردو معنی کے ساتھ | Quran Word Frequency List",
        "قرآن کے تمام 4,828 بنیادی الفاظ اس ترتیب سے کہ کون سا لفظ کتنی بار آیا ہے، ہر لفظ کا اردو معنی، مادّہ اور مثالیں۔ "
        "پہلے 300 الفاظ قرآن کے تقریباً 73 فیصد حصے میں آتے ہیں۔"),
    "03-Vocabulary/roots.html": (
        "قرآن کے 1,651 مادّے اور ان کے خاندان | Quranic Arabic Roots in Urdu",
        "قرآن میں آنے والے تمام 1,651 عربی مادّے (روٹ) اور ہر مادّے سے بننے والے الفاظ اردو معنی کے ساتھ۔ "
        "ایک مادّہ سیکھیں تو اس کا پورا خاندان سمجھ آ جاتا ہے۔"),
    "04-Hadith/index.html": (
        "کتبِ حدیث عربی اور اردو ترجمہ: 17 کتابیں، 51,111 احادیث | Hadith Books in Urdu",
        "صحیح بخاری، صحیح مسلم، ابو داود، ترمذی، نسائی، ابن ماجہ، مؤطا اور مزید دس کتب: عربی متن، اردو اور انگریزی ترجمہ، "
        "اور جہاں ماخذ میں موجود تھا وہاں حدیث کا درجہ۔"),
}


def load_config():
    cfg = json.load(open(os.path.join(ROOT, "site_config.json"), encoding="utf-8"))
    cfg["site_url"] = (os.environ.get("SITE_URL") or cfg["site_url"]).rstrip("/")
    for k in ("site_url", "site_name_ur", "site_name_en", "creator_name_en", "creator_url"):
        if not cfg.get(k):
            sys.exit(f"site_config.json: '{k}' is empty")
    if not re.match(r"^https://[a-z0-9.-]+(/[^\s]*)?$", cfg["site_url"]):
        sys.exit(f"site_config.json: site_url must look like https://example.com, got {cfg['site_url']}")
    # Feedback channels (all optional): the public GitHub repository, a form, an email address
    cfg["repo_url"] = (cfg.get("repo_url") or "").rstrip("/")
    if cfg["repo_url"] and not re.match(r"^https://github\.com/[A-Za-z0-9-]+/[A-Za-z0-9._-]+$", cfg["repo_url"]):
        sys.exit(f"site_config.json: repo_url must look like https://github.com/user/repository, got {cfg['repo_url']}")
    if cfg.get("feedback_form_url") and not cfg["feedback_form_url"].startswith("https://"):
        sys.exit("site_config.json: feedback_form_url must start with https://")
    if cfg.get("feedback_email") and not re.match(r"^[^@\s<>\"]+@[^@\s<>\"]+\.[a-z]{2,}$", cfg["feedback_email"]):
        sys.exit(f"site_config.json: feedback_email does not look like an email address: {cfg['feedback_email']}")
    if not cfg["repo_url"]:
        print("note: repo_url is empty in site_config.json, so the pages offer only the other feedback channels")
    return cfg


# ---------- URL helpers ----------

def clean_url(rel):
    """Path a page is served at on Cloudflare Pages: a/index.html -> /a/, a/b.html -> /a/b."""
    if rel == "index.html":
        return "/"
    if rel.endswith("/index.html"):
        return "/" + rel[: -len("index.html")]
    if rel.endswith(".html"):
        return "/" + rel[:-5]
    return "/" + rel


def rel_prefix(rel):
    """Relative path from a page back to the site root ('' for root pages)."""
    return "../" * rel.count("/")


HREF = re.compile(r'(\shref=")([^"]*)(")')


def rewrite_href(value):
    if not value or value.startswith(("#", "http:", "https:", "mailto:", "tel:", "//", "data:", "javascript:")):
        return value
    path, frag = (value.split("#", 1) + [""])[:2]
    if path.endswith(".html"):
        if path == "index.html":
            path = "./"
        elif path.endswith("/index.html"):
            path = path[: -len("index.html")]
        else:
            path = path[:-5]
    return path + ("#" + frag if frag else "")


def rewrite_links(page):
    return HREF.sub(lambda m: m.group(1) + rewrite_href(m.group(2)) + m.group(3), page)


# ---------- text helpers ----------

TAG = re.compile(r"<[^>]+>")


def text_of(fragment):
    return re.sub(r"\s+", " ", html.unescape(TAG.sub(" ", fragment))).strip()


def shorten(text, limit=160):
    if len(text) <= limit:
        return text
    cut = text[:limit].rsplit(" ", 1)[0].rstrip("،,؛:۔.")
    return cut + "…"


def first_paragraph(page):
    body = page.split("<main", 1)[-1]
    for m in re.finditer(r"<p[^>]*>(.*?)</p>", body, re.S):
        t = text_of(m.group(1))
        if len(t) > 60:
            return t
    return text_of(body)[:300]


# ---------- last modified dates ----------

def git_dates():
    """Map of path -> last commit date (YYYY-MM-DD), empty when not a git checkout."""
    try:
        out = subprocess.run(["git", "-C", ROOT, "log", "--format=@%cs", "--name-only"],
                             capture_output=True, text=True, check=True).stdout
    except (OSError, subprocess.CalledProcessError):
        return {}
    dates, current = {}, None
    for line in out.splitlines():
        if line.startswith("@"):
            current = line[1:]
        elif line.strip() and line not in dates:
            dates[line] = current
    return dates


def sources_of(rel):
    """Files (or folders) a published page is generated from, for its last-modified date."""
    parts = rel.split("/")
    if parts[0] == "01-Quran-Word-by-Word":
        if len(parts) == 3:
            return [f"data/raw/quran_com/ch_{parts[2][:3]}.json", "scripts/build_wbw.py", "scripts/grammar_labels.py"]
        return ["data/raw/quran_com/chapters.json", "scripts/build_wbw.py"]
    if parts[0] == "02-Grammar-Book":
        m = re.match(r"(\d\d)\.html$", parts[-1])
        if m:
            chap = [f for f in os.listdir(os.path.join(ROOT, "02-Grammar-Book/chapters")) if f.startswith(m.group(1) + "-")]
            return [f"02-Grammar-Book/chapters/{f}" for f in chap] + ["scripts/build_book.py"]
        return ["02-Grammar-Book/chapters/", "scripts/build_book.py"]
    if parts[0] == "03-Vocabulary":
        return ["scripts/build_vocab.py", "data/raw/corpus/"]
    if parts[0] == "04-Hadith":
        return ["scripts/build_hadith.py", "data/raw/hadith/"]
    return ["scripts/build_public_site.py"]


def last_modified(rel, gdates):
    """Newest git commit date among the page's sources; the file's own date outside git."""
    dates = []
    for src in sources_of(rel):
        if src.endswith("/"):
            dates += [d for f, d in gdates.items() if f.startswith(src)]
        elif src in gdates:
            dates.append(gdates[src])
    if dates:
        return max(dates)
    p = os.path.join(ROOT, rel)
    ts = os.path.getmtime(p) if os.path.exists(p) else datetime.datetime.now().timestamp()
    return datetime.date.fromtimestamp(ts).isoformat()


# ---------- page metadata ----------

def surah_index_names():
    page = open(os.path.join(ROOT, "01-Quran-Word-by-Word/index.html"), encoding="utf-8").read()
    names = {}
    for m in re.finditer(r'href="surah/(\d{3})\.html">([^<]+)</a></td><td>([^<]*)</td><td class="en">([^<]*)</td>'
                         r'<td>([^<]*)</td><td>(\d+)</td>', page):
        names[m.group(1)] = {"ar": m.group(2), "ur": m.group(3), "en": html.unescape(m.group(4)),
                             "place": m.group(5), "ayat": m.group(6)}
    if len(names) != 114:
        sys.exit(f"could not read all surah names from the Quran index (found {len(names)})")
    return names


def page_meta(rel, page, surahs):
    """Return dict: title, description, crumbs [(name, rel)], kind, extra (for JSON-LD)."""
    old_title = html.unescape(re.search(r"<title>(.*?)</title>", page, re.S).group(1)).strip()
    parts = rel.split("/")
    section = parts[0]
    crumbs = []
    if section in SECTIONS:
        crumbs.append(SECTIONS[section])
    meta = {"title": old_title, "description": "", "crumbs": crumbs, "kind": "WebPage", "extra": {}}

    if rel in FIXED_META:
        meta["title"], meta["description"] = FIXED_META[rel]
        if rel.endswith("index.html") and crumbs and crumbs[-1][1] == rel:
            crumbs.pop()
            meta["kind"] = "CollectionPage"
        if rel == "02-Grammar-Book/html/index.html":
            meta["extra"]["book"] = True
        if rel == "02-Grammar-Book/book.html":
            meta["noindex"] = True
        return meta

    if section == "01-Quran-Word-by-Word" and parts[1] == "surah":
        num = parts[2][:3]
        s = surahs[num]
        plain = re.sub(r"^\d+\.\s*", "", old_title).split(":")[0].strip()  # "سورۃ الفاتحة"
        meta["title"] = f"{plain} لفظ بہ لفظ اردو ترجمہ اور تجزیہ | Surah {s['en']} Word by Word"
        meta["description"] = (f"{plain} ({s['ur']}) کا لفظ بہ لفظ اردو ترجمہ: {s['ayat']} آیات، {s['place']}۔ "
                               "ہر عربی لفظ کا اردو و انگریزی معنی، مادّہ اور صرفی تجزیہ، اور دو مکمل اردو ترجمے۔")
        meta["extra"]["surah"] = (int(num), s)
        return meta

    if section == "02-Grammar-Book" and parts[1] == "html":
        num = int(parts[2][:2])
        meta["title"] = f"{old_title} | قرآنی عربی گرامر اردو میں"
        meta["description"] = shorten(first_paragraph(page))
        meta["kind"] = "Chapter"
        meta["extra"]["chapter"] = num
        return meta

    if section == "04-Hadith" and len(parts) == 3:
        book = parts[1]
        book_ur = old_title.split(":")[0].strip()
        en = HADITH_EN.get(book, "")
        idx = f"04-Hadith/{book}/index.html"
        if parts[2] == "index.html":
            m = re.search(r'<div class="meta">([^<]*)</div>', page)
            info = text_of(m.group(1)) if m else ""
            meta["title"] = f"{book_ur}: تمام احادیث، عربی متن اور ترجمہ | {en}"
            meta["description"] = (f"{book_ur} ({en}) کی احادیث ابواب کی ترتیب سے: {info}۔ "
                                   "ہر باب الگ صفحے پر، عربی متن اور ترجمے کے ساتھ۔")
            meta["kind"] = "CollectionPage"
            return meta
        crumbs.append((book_ur, idx))
        nums = re.findall(r'<div class="num">حدیث نمبر ([^<]+)</div>', page)
        chapter = old_title.split(":", 1)[1].strip() if ":" in old_title else ""
        langs = "عربی متن" + ("، اردو ترجمہ" if 'class="hur"' in page else "") + \
                ("، انگریزی ترجمہ" if 'class="hen"' in page else "")
        rng = f"احادیث {nums[0]} تا {nums[-1]}" if len(nums) > 1 else (f"حدیث {nums[0]}" if nums else "")
        meta["title"] = f"{book_ur}: {chapter} ({rng}) | {en}" if chapter else f"{book_ur} ({rng})"
        meta["description"] = shorten(f"{book_ur} ({en})، باب {chapter}: {rng}، {langs} کے ساتھ۔ "
                                      + text_of(re.search(r'<div class="hur">(.*?)</div>', page, re.S).group(1)
                                                if 'class="hur"' in page else ""), 165).strip()
        return meta

    meta["description"] = shorten(first_paragraph(page))
    return meta


# ---------- head, JSON-LD, footer ----------

def json_ld(graph):
    data = json.dumps({"@context": "https://schema.org", "@graph": graph}, ensure_ascii=False, separators=(",", ":"))
    return '<script type="application/ld+json">' + data.replace("</", "<\\/") + "</script>"


def person_node(cfg):
    return {"@type": "Person", "@id": cfg["site_url"] + "/#creator", "name": cfg["creator_name_en"],
            "alternateName": cfg.get("creator_name_ur", ""), "url": cfg["creator_url"],
            "sameAs": [cfg["creator_url"]], "jobTitle": cfg.get("creator_job_title", "")}


def website_node(cfg):
    return {"@type": "WebSite", "@id": cfg["site_url"] + "/#website", "url": cfg["site_url"] + "/",
            "name": cfg["site_name_ur"], "alternateName": cfg["site_name_en"], "description": cfg["tagline_en"],
            "inLanguage": "ur", "creator": {"@id": cfg["site_url"] + "/#creator"},
            "publisher": {"@id": cfg["site_url"] + "/#creator"}}


def build_graph(cfg, rel, meta, modified):
    site = cfg["site_url"]
    url = site + clean_url(rel)
    graph = [website_node(cfg), person_node(cfg)]
    page_node = {"@type": meta["kind"] if meta["kind"] in ("WebPage", "CollectionPage", "AboutPage") else "WebPage",
                 "@id": url + "#webpage", "url": url, "name": meta["title"], "description": meta["description"],
                 "inLanguage": "ur", "isPartOf": {"@id": site + "/#website"},
                 "author": {"@id": site + "/#creator"}, "dateModified": modified}
    crumbs = [("مرکزی صفحہ", "index.html")] + meta["crumbs"] + [(meta["title"].split(" | ")[0], rel)]
    if rel != "index.html":
        page_node["breadcrumb"] = {"@id": url + "#breadcrumb"}
        graph.append({"@type": "BreadcrumbList", "@id": url + "#breadcrumb", "itemListElement": [
            {"@type": "ListItem", "position": i, "name": name, "item": site + clean_url(r)}
            for i, (name, r) in enumerate(crumbs, 1)]})
    book_id = site + clean_url("02-Grammar-Book/html/index.html") + "#book"
    if meta["extra"].get("book"):
        graph.append({"@type": "Book", "@id": book_id, "name": "مِفتاحُ لُغَۃِ القرآن",
                      "alternateName": "Quranic Arabic Grammar in Urdu", "inLanguage": "ur", "url": url,
                      "author": {"@id": site + "/#creator"}, "numberOfPages": 2153,
                      "about": "Quranic Arabic grammar: morphology (sarf), syntax (nahw) and rhetoric (balagha)",
                      "educationalLevel": "Beginner to advanced", "isAccessibleForFree": True})
        page_node["mainEntity"] = {"@id": book_id}
    if "chapter" in meta["extra"]:
        graph.append({"@type": "Chapter", "@id": url + "#chapter", "name": meta["title"].split(" | ")[0],
                      "position": meta["extra"]["chapter"], "isPartOf": {"@id": book_id}, "inLanguage": "ur",
                      "url": url, "author": {"@id": site + "/#creator"}})
        page_node["mainEntity"] = {"@id": url + "#chapter"}
    if "surah" in meta["extra"]:
        n, s = meta["extra"]["surah"]
        page_node["about"] = {"@type": "CreativeWork", "name": f"Surah {s['en']} ({s['ar']})",
                              "position": n, "inLanguage": "ar"}
        page_node["inLanguage"] = ["ur", "ar", "en"]
    if meta.get("faq"):
        graph.append({"@type": "FAQPage", "@id": url + "#faq", "mainEntity": [
            {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in meta["faq"]]})
    graph.append(page_node)
    return graph


def head_block(cfg, rel, meta, modified):
    site = cfg["site_url"]
    url = site + clean_url(rel)
    up = rel_prefix(rel)
    title, desc = esc(meta["title"]), esc(meta["description"])
    robots = "noindex, follow" if meta.get("noindex") else \
        "index, follow, max-snippet:-1, max-image-preview:large, max-video-preview:-1"
    lines = [
        f'<meta name="description" content="{desc}">',
        f'<meta name="robots" content="{robots}">',
        f'<meta name="author" content="{esc(cfg["creator_name_en"])}">',
        f'<meta name="theme-color" content="{esc(cfg["theme_color"])}">',
    ]
    if not meta.get("noindex"):
        lines.append(f'<link rel="canonical" href="{esc(url)}">')
    lines += [
        f'<link rel="author" href="{esc(cfg["creator_url"])}">',
        f'<link rel="icon" href="{up}assets/brand/favicon.svg" type="image/svg+xml">',
        f'<link rel="icon" href="{up}favicon.ico" sizes="32x32">',
        f'<link rel="apple-touch-icon" href="{up}assets/brand/apple-touch-icon.png">',
        f'<link rel="manifest" href="{up}site.webmanifest">',
        f'<link rel="preload" href="{up}assets/fonts/NotoNastaliqUrdu-VF.woff2" as="font" type="font/woff2" crossorigin>',
        f'<meta property="og:type" content="{"website" if rel == "index.html" else "article"}">',
        f'<meta property="og:site_name" content="{esc(cfg["site_name_ur"])}">',
        f'<meta property="og:title" content="{title}">',
        f'<meta property="og:description" content="{desc}">',
        f'<meta property="og:url" content="{esc(url)}">',
        f'<meta property="og:image" content="{esc(site)}/assets/brand/og-image.png">',
        '<meta property="og:image:width" content="1200">',
        '<meta property="og:image:height" content="630">',
        f'<meta property="og:image:alt" content="{esc(cfg["site_name_ur"])}: {esc(cfg["site_name_en"])}">',
        '<meta property="og:locale" content="ur_PK">',
        '<meta name="twitter:card" content="summary_large_image">',
        f'<meta name="twitter:title" content="{title}">',
        f'<meta name="twitter:description" content="{desc}">',
        f'<meta name="twitter:image" content="{esc(site)}/assets/brand/og-image.png">',
    ]
    if rel == "index.html":
        if cfg.get("google_site_verification"):
            lines.append(f'<meta name="google-site-verification" content="{esc(cfg["google_site_verification"])}">')
        if cfg.get("bing_site_verification"):
            lines.append(f'<meta name="msvalidate.01" content="{esc(cfg["bing_site_verification"])}">')
    lines.append(json_ld(build_graph(cfg, rel, meta, modified)))
    return "\n".join(lines) + "\n"


_CHAPTER_FILES = None


def chapter_file(rel):
    """Source Markdown of a grammar chapter page (02-Grammar-Book/html/12.html -> 12-masadir.md), or None."""
    global _CHAPTER_FILES
    m = re.fullmatch(r"02-Grammar-Book/html/(\d\d)\.html", rel)
    if not m:
        return None
    if _CHAPTER_FILES is None:
        chap = os.path.join(ROOT, "02-Grammar-Book", "chapters")
        _CHAPTER_FILES = {f[:2]: f for f in os.listdir(chap) if re.match(r"\d\d-.*\.md$", f)}
    return _CHAPTER_FILES.get(m.group(1))


def report_url(cfg, rel):
    """A new GitHub issue on the mistake form, with this page's address already filled in."""
    page = cfg["site_url"] + clean_url(rel)
    return f'{cfg["repo_url"]}/issues/new?template=mistake.yml&page={urllib.parse.quote(page, safe="")}'


def credit_html(cfg, rel):
    up = rel_prefix(rel)
    direct = ""
    if cfg.get("repo_url"):
        direct = f' <a href="{esc(report_url(cfg, rel))}" rel="noopener" target="_blank">اس صفحے کی غلطی GitHub پر بتائیں</a>'
        src = chapter_file(rel)
        if src:
            direct += (f' · <a href="{esc(cfg["repo_url"])}/edit/main/02-Grammar-Book/chapters/{src}" rel="noopener" target="_blank">'
                       f'اس باب میں خود اصلاح تجویز کریں</a>')
    return (f'<p class="credit notice">اس ویب سائٹ میں غلطی ممکن ہے۔ کوئی غلطی نظر آئے یا آپ کچھ بہتر کرنا چاہیں تو '
            f'<a href="{up}contribute">اصلاح اور تعاون</a> کا صفحہ دیکھیں؛ آپ کا خیر مقدم ہے۔{direct}</p>'
            f'<p class="credit">تیار کردہ: <a href="{esc(cfg["creator_url"])}" rel="author noopener" target="_blank">'
            f'{esc(cfg["creator_name_ur"])}</a> <span class="en">({esc(cfg["creator_name_en"])})</span>'
            f' · <a href="{up}about">تعارف</a> · <a href="{up}sources">ماخذ اور حقوق</a>'
            f' · <a href="{up}privacy">رازداری</a> · <a href="{up}contribute">اصلاح اور تعاون</a></p>')


def add_footer(page, cfg, rel):
    credit = credit_html(cfg, rel)
    if "<footer>" in page:
        return page.replace("</footer>", credit + "</footer>", 1)
    m = re.search(r'<script src="[^"]*app\.js"></script>', page)
    pos = m.start() if m else page.rindex("</body>")
    return page[:pos] + f"<footer>{credit}</footer>" + page[pos:]


def ensure_h1(page):
    if "<h1" in page:
        return page
    return re.sub(r'<span class="title">(.*?)</span>', r'<h1 class="title">\1</h1>', page, count=1, flags=re.S)


def process_page(page, cfg, rel, meta, modified):
    page = re.sub(r"<title>.*?</title>", f"<title>{esc(meta['title'])}</title>", page, count=1, flags=re.S)
    page = page.replace("</head>", head_block(cfg, rel, meta, modified) + "</head>", 1)
    page = ensure_h1(page)
    page = add_footer(page, cfg, rel)
    return rewrite_links(page)


# ---------- generated pages ----------

def shell(cfg, rel, meta, body, modified, root_relative=False):
    """A complete page in the site's own style. root_relative is for 404.html, served at any depth."""
    up = "/" if root_relative else rel_prefix(rel)
    css = f"{up}assets/style.css"
    nav = (f'<a href="{up or "./"}">مرکزی صفحہ</a><a href="{up}02-Grammar-Book/html/">گرامر</a>'
           f'<a href="{up}01-Quran-Word-by-Word/">لفظی ترجمہ</a><a href="{up}03-Vocabulary/">الفاظ</a>'
           f'<a href="{up}04-Hadith/">حدیث</a>')
    head = head_block(cfg, rel, meta, modified)
    if root_relative:
        head = head.replace('href="assets/', 'href="/assets/').replace('href="favicon', 'href="/favicon') \
                   .replace('href="site.webmanifest', 'href="/site.webmanifest')
    tag = "h1" if "<h1" not in body else "span"
    credit = credit_html(cfg, rel)
    if root_relative:
        credit = credit.replace('href="about"', 'href="/about"').replace('href="sources"', 'href="/sources"') \
                       .replace('href="privacy"', 'href="/privacy"') \
                       .replace('href="contribute"', 'href="/contribute"')
    return (f'<!DOCTYPE html>\n<html lang="ur" dir="rtl"><head><meta charset="utf-8">\n'
            f'<meta name="viewport" content="width=device-width, initial-scale=1">\n'
            f'<title>{esc(meta["title"])}</title>\n<link rel="stylesheet" href="{css}">\n{head}</head><body>\n'
            f'<header class="top"><{tag} class="title">{esc(cfg["site_name_ur"])}</{tag}><span class="nav">{nav}</span></header>\n'
            f'<main>\n{body}\n</main>\n<footer>{credit}</footer>\n</body></html>\n')


FAQ = [
    ("کیا اس ویب سائٹ سے قرآن کی عربی سیکھنا واقعی ممکن ہے؟",
     "یہی اس ویب سائٹ کا مقصد ہے۔ گرامر کی کتاب مبتدی سے شروع ہوتی ہے، ہر قاعدہ قرآن کی آیات سے سمجھایا گیا ہے، اور ساتھ پورا قرآن لفظ بہ لفظ موجود ہے۔ "
     "کتاب کے پہلے باب میں روزانہ تقریباً ایک گھنٹے کا چھ مہینے کا منصوبہ دیا گیا ہے، جس میں گرامر، الفاظ اور قرآن ساتھ ساتھ چلتے ہیں۔"),
    ("مجھے عربی پڑھنی آتی ہے مگر سمجھ نہیں آتی، کہاں سے شروع کروں؟",
     "گرامر کی کتاب کا باب 1 (مقدمہ) پڑھیں، اس میں پورا منصوبہ ہے۔ ساتھ ذخیرۂ الفاظ کے پہلے 300 الفاظ یاد کریں جو قرآن کے تقریباً 73 فیصد حصے میں آتے ہیں، "
     "اور روزانہ سورۃ الفاتحہ اور پارہ 30 لفظ بہ لفظ پڑھیں۔"),
    ("لفظ بہ لفظ ترجمے میں کیا کیا دیا گیا ہے؟",
     "ہر عربی لفظ کے نیچے اس کا اردو معنی، انگریزی معنی، مادّہ اور صرفی و نحوی تجزیہ (مثلاً فعل مضارع، باب استفعال، جمع متکلم، مرفوع) دیا گیا ہے، "
     "اور ہر آیت کے ساتھ دو مکمل اردو ترجمے (فتح محمد جالندھری، محمد جوناگڑھی) اور ماخذ کے لنک ہیں۔ 'آزمائش' والا خانہ معنی چھپا دیتا ہے تاکہ آپ خود کو جانچ سکیں۔"),
    ("کیا یہ ویب سائٹ مفت ہے اور کیا اکاؤنٹ بنانا پڑتا ہے؟",
     "یہ مکمل طور پر مفت ہے، کوئی اکاؤنٹ یا لاگ اِن نہیں، اور کوئی اشتہار نہیں۔ گرامر کی کتاب PDF میں بھی مفت ڈاؤن لوڈ کی جا سکتی ہے۔"),
    ("کتبِ حدیث میں کون سی کتابیں ہیں؟",
     "صحیح بخاری، صحیح مسلم، سنن ابو داود، جامع ترمذی، سنن نسائی، سنن ابن ماجہ اور مؤطا امام مالک عربی، اردو اور انگریزی میں؛ "
     "اور اربعین نووی، احادیثِ قدسیہ، اربعین شاہ ولی اللہ، ریاض الصالحین، بلوغ المرام، مشکاۃ المصابیح، الادب المفرد، شمائلِ ترمذی، سنن دارمی اور مسند احمد کا جزوی حصہ عربی اور انگریزی میں۔ کل 51,111 احادیث۔"),
    ("کیا یہ مواد کسی عالم کا جانچا ہوا ہے؟",
     "قرآن کا عربی متن، ترجمے اور احادیث معروف ماخذوں سے لیے گئے ہیں (تفصیل 'ماخذ اور حقوق' والے صفحے پر)۔ گرامر کی کتاب میں ہر قرآنی حوالہ خودکار طریقے سے اصل متن سے جانچا گیا ہے، اور ہر بات کے ساتھ عربی گرامر کی کسی معتبر کتاب کے صفحے کا حوالہ ہے یا اسے «ادارتی وضاحت» لکھا گیا ہے، "
     "مگر کتاب کی تشریحات کی ابھی کسی عالم نے نظرِ ثانی نہیں کی، اس لیے غلطی کا امکان ہے۔ کسی بات پر شک ہو تو کسی مستند عالم سے تصدیق کر لیں، "
     "اور کوئی غلطی نظر آئے تو 'اصلاح اور تعاون' کے صفحے سے بتائیں؛ اصلاح اور تعاون کا خیر مقدم ہے۔"),
]


def pdf_links(prefix):
    """The PDF volumes as a list, one download link per line."""
    return '<ul class="pdf-list">' + "".join(f'<li><a href="{prefix}02-Grammar-Book/{f}">{label} (ابواب {a} تا {b})</a></li>'
                                             for f, label, a, b in PDF_VOLUMES) + "</ul>"


def home_page(cfg, modified):
    meta = {"title": f"{cfg['site_name_ur']}: قرآن لفظ بہ لفظ، عربی گرامر اردو میں، الفاظ اور احادیث | {cfg['site_name_en']}",
            "description": "قرآنِ مجید کو عربی میں پڑھ کر براہِ راست سمجھنا سیکھیں: پورا قرآن لفظ بہ لفظ اردو ترجمے اور صرفی تجزیے کے ساتھ، "
                           "قرآنی عربی گرامر کی 49 ابواب کی کتاب اردو میں، 4,828 قرآنی الفاظ اور 17 کتبِ حدیث۔ مفت، بغیر اکاؤنٹ۔",
            "crumbs": [], "kind": "WebPage", "extra": {}, "faq": FAQ}
    faq_html = "".join(f"<details><summary>{esc(q)}</summary><p>{esc(a)}</p></details>" for q, a in FAQ)
    body = f"""<div class="surah-head"><h1 class="name">فَهْمُ ٱلْقُرْآنِ</h1>
<p class="meta">{esc(cfg['tagline_ur'])}</p></div>
<p class="lead">اگر آپ عربی پڑھ سکتے ہیں مگر سمجھ نہیں سکتے، تو یہ ویب سائٹ آپ کے لیے ہے۔ یہاں قرآنی عربی کی گرامر اردو میں، پورا قرآن لفظ بہ لفظ، قرآن کے تمام الفاظ اور 17 کتبِ حدیث ایک جگہ مفت موجود ہیں۔</p>
<div class="grid">
<a class="cell" href="02-Grammar-Book/html/"><b>1. گرامر کی کتاب</b><br><span class="ar-text">مِفتاحُ لُغَۃِ القرآن</span><br>
<span class="muted">قرآنی عربی کا صرف، نحو اور بلاغت اردو میں، 49 ابواب، ہر قاعدہ قرآن کی مثالوں سے۔</span></a>
<a class="cell" href="01-Quran-Word-by-Word/"><b>2. قرآن: لفظ بہ لفظ</b><br><span class="ar-text">١١٤ سورتیں</span><br>
<span class="muted">ہر لفظ کا اردو معنی، مادّہ اور صرفی و نحوی تجزیہ، دو اردو ترجمے، ہر آیت کے ماخذ کا لنک، اور خود کو آزمانے کا طریقہ۔</span></a>
<a class="cell" href="03-Vocabulary/"><b>3. ذخیرۂ الفاظ</b><br><span class="ar-text">كَلِمَاتُ ٱلْقُرْآنِ</span><br>
<span class="muted">قرآن کے تمام الفاظ کثرتِ استعمال کی ترتیب سے، مادّوں کے خاندان، اور Anki فلیش کارڈ۔</span></a>
<a class="cell" href="04-Hadith/"><b>4. کتبِ حدیث</b><br><span class="ar-text">صحاح ستہ اور دیگر کتب</span><br>
<span class="muted">بخاری، مسلم، ابو داود، ترمذی، نسائی، ابن ماجہ، مؤطا (عربی اور اردو) اور مزید دس کتب۔</span></a>
</div>
<div class="card notice"><p>یہ ویب سائٹ پوری احتیاط سے بنائی گئی ہے، مگر اس میں غلطی ممکن ہے: گرامر کی کتاب AI کی مدد سے لکھی گئی ہے اور ابھی کسی عالم نے اس کی نظرِ ثانی نہیں کی۔ کوئی غلطی نظر آئے، یا آپ اصلاح یا تعاون کرنا چاہیں، تو آپ کا خیر مقدم ہے: <a href="contribute">اصلاح اور تعاون</a>۔</p></div>
<div class="card" style="margin-top:1.5rem">
<h2>مطالعے کا طریقہ (خلاصہ)</h2>
<ol>
<li>روزانہ تقریباً ایک گھنٹہ: 25 منٹ گرامر کی کتاب، 15 منٹ الفاظ (Anki یا فہرست)، 20 منٹ قرآن لفظ بہ لفظ۔</li>
<li>پہلے <a href="02-Grammar-Book/html/01">باب 1 (مقدمہ)</a> پڑھیں؛ اس میں پورا منصوبہ تفصیل سے ہے۔</li>
<li>قرآن کے صفحات میں "آزمائش" والا خانہ چُن کر معنی چھپائیں، خود سمجھنے کی کوشش کریں، پھر لفظ پر کلک کر کے دیکھیں۔</li>
<li>جو لفظ یا قاعدہ سمجھ نہ آئے، لفظ کے نیچے لکھا تجزیہ دیکھیں اور اس کی اصطلاح <a href="02-Grammar-Book/html/48">باب 48</a> میں تلاش کریں۔</li>
</ol>
<p>گرامر کی کتاب: <a href="02-Grammar-Book/html/">ابواب کی فہرست</a> · <a href="02-Grammar-Book/book">پوری کتاب ایک صفحے پر</a></p>
<p>PDF ڈاؤن لوڈ کریں (پرنٹ اور موبائل کے لیے):</p>
{pdf_links("")}
</div>
<div class="card">
<h2>عام سوالات</h2>
{faq_html}
</div>
<div class="card en" lang="en" dir="ltr">
<h2>About this site</h2>
<p>{esc(cfg['site_name_en'])} is a free site for Urdu speakers who can read Arabic script but do not yet understand it.
It has the whole Quran word by word (Urdu and English meaning, root and grammatical analysis of every word, two full Urdu translations),
a 49-chapter book of Quranic Arabic grammar written in Urdu with Quranic examples, the 4,828 most common Quranic words with Anki flashcards,
and 17 hadith collections (51,111 hadiths) in Arabic with English translation, and with Urdu translation for the six major books and the Muwatta. No account, no ads.</p>
</div>"""
    return shell(cfg, "index.html", meta, body, modified)


def book_counts():
    """(source notes, Quran quotations, Shamela books cited) in the grammar chapters, counted at build time."""
    import source_notes as sn
    from check_citations import CITE
    chap = os.path.join(ROOT, "02-Grammar-Book", "chapters")
    notes = cites = 0
    books = set()
    for f in sorted(os.listdir(chap)):
        if f.endswith(".md"):
            md = open(os.path.join(chap, f), encoding="utf-8").read()
            found = sn.NOTE.findall(md)
            notes += len(found)
            books |= {int(m[0]) for m in found}
            cites += len(CITE.findall(md))
    return notes, cites, books


def about_page(cfg, modified):
    meta = {"title": f"تعارف: {cfg['site_name_ur']} کس نے اور کیسے بنائی",
            "description": f"{cfg['site_name_ur']} کا مقصد، تیار کرنے والے {cfg['creator_name_ur']} کا تعارف، مواد کیسے تیار اور جانچا گیا، اور غلطی کی اطلاع کیسے دیں۔",
            "crumbs": [], "kind": "AboutPage", "extra": {}}
    notes, cites, _ = book_counts()
    body = f"""<div class="card">
<h1>تعارف</h1>
<h2>مقصد</h2>
<p>یہ ویب سائٹ ان لوگوں کے لیے ہے جو عربی پڑھ سکتے ہیں مگر سمجھ نہیں سکتے، اور چاہتے ہیں کہ قرآنِ مجید کو ترجمے کے بغیر عربی میں پڑھ کر سمجھیں۔ سب کچھ مفت ہے، کوئی اکاؤنٹ نہیں، اور کوئی اشتہار نہیں۔</p>
<h2>تیار کرنے والے</h2>
<p>یہ ویب سائٹ <a href="{esc(cfg['creator_url'])}" rel="author noopener" target="_blank">{esc(cfg['creator_name_ur'])}</a> <span class="en">({esc(cfg['creator_name_en'])}, {esc(cfg.get('creator_job_title', ''))})</span> نے تیار کی ہے۔ ان سے LinkedIn پر رابطہ کیا جا سکتا ہے۔</p>
<h2>مواد کیسے تیار ہوا</h2>
<ul>
<li>قرآن کا عربی متن، لفظی معنی اور ترجمے معروف ماخذوں سے لیے گئے ہیں، اور صرفی و نحوی تجزیہ Quranic Arabic Corpus سے ہے۔ پوری فہرست <a href="sources">ماخذ اور حقوق</a> کے صفحے پر ہے۔</li>
<li>گرامر کی کتاب "مِفتاحُ لُغَۃِ القرآن" اسی ویب سائٹ کے لیے AI (مصنوعی ذہانت) کی مدد سے لکھی گئی ہے۔ اس میں دی گئی ہر قرآنی آیت ({cites:,} حوالے) خودکار طریقے سے Tanzil کے اصل متن سے ملا کر جانچی گئی ہے۔</li>
<li>کتاب کی ہر بات کے ساتھ یا تو عربی نحو، صرف، بلاغت اور اعرابِ قرآن کی کسی معتبر کتاب کا حوالہ ہے، یا اسے «ادارتی وضاحت» لکھا گیا ہے۔ حوالے پر کلک کرنے سے المکتبۃ الشاملہ (shamela.ws) پر اس کتاب کا وہی صفحہ کھلتا ہے، اور ہر حوالے کا اقتباس ({notes:,} حوالے) خودکار طریقے سے اس صفحے کے متن سے ملا کر جانچا گیا ہے۔ کتابوں کی فہرست <a href="sources">ماخذ اور حقوق</a> کے صفحے پر ہے۔</li>
<li>لفظ بہ لفظ صفحات پر جہاں صرفی ڈیٹا کا تجزیہ ان کتابوں سے مختلف نکلا، وہاں لیبل درست کیا گیا ہے، اور لفظ کے نیچے ڈیٹا کی اصل بات، تبدیلی اور اس کا حوالہ دکھایا گیا ہے۔</li>
<li>کتاب کی تشریحات اور ترجموں کی ابھی کسی عالم نے نظرِ ثانی نہیں کی۔ کسی بات پر شک ہو تو کسی مستند عالم یا تفسیر سے تصدیق کر لیں۔</li>
<li>احادیث کا متن اور درجہ ماخذ سے لیا گیا ہے۔ ماخذ میں کچھ تکنیکی خرابیاں تھیں (ٹوٹے ہوئے حروف، دہرے نشاناتِ اقتباس، بچے ہوئے کوڈ کے نشان)، وہ درست کی گئی ہیں، اور صحیح بخاری کی آٹھ اردو روایات میں شروع کا گم شدہ لفظ "ہم" واپس لکھا گیا ہے۔ اس کے علاوہ کوئی لفظ نہیں بدلا گیا۔</li>
</ul>
<h2>غلطی کا امکان، اصلاح اور تعاون</h2>
<p>پوری احتیاط کے باوجود اس ویب سائٹ میں غلطیاں ہو سکتی ہیں۔ اگر آپ کو کوئی غلطی نظر آئے، یا آپ کوئی بات درست کرنا یا اس کام میں تعاون کرنا چاہیں تو آپ کا خیر مقدم ہے۔ طریقہ <a href="contribute">اصلاح اور تعاون</a> کے صفحے پر ہے۔</p>
</div>
<div class="card en" lang="en" dir="ltr">
<h2>About</h2>
<p>{esc(cfg['site_name_en'])} was built by <a href="{esc(cfg['creator_url'])}" rel="author noopener" target="_blank">{esc(cfg['creator_name_en'])}</a>.
The grammar book was written for this site with AI assistance; every Quran quotation in it ({cites:,}) was checked automatically against the Tanzil text,
and every statement either cites a classical Arabic grammar or i'rab book, with a link to the exact page on shamela.ws and a quotation checked against that page ({notes:,} notes),
or is marked as an editorial note. The explanations have not yet been reviewed by a scholar, so mistakes are possible.
Corrections and contributions are welcome: see the <a href="contribute">corrections and contributions</a> page. Quran text, translations, morphology and hadith come from the sources listed on the sources page.</p>
</div>"""
    return shell(cfg, "about.html", meta, body, modified)


TANZIL_NOTICE = """Tanzil Quran Text (Uthmani, Version 1.1)
Copyright (C) 2007-2026 Tanzil Project
License: Creative Commons Attribution 3.0

This copy of the Quran text is carefully produced, highly verified and continuously monitored by a group of specialists at Tanzil Project.

TERMS OF USE:
- Permission is granted to copy and distribute verbatim copies of this text, but CHANGING IT IS NOT ALLOWED.
- This Quran text can be used in any website or application, provided that its source (Tanzil Project) is clearly indicated, and a link is made to tanzil.net to enable users to keep track of changes.
- This copyright notice shall be included in all verbatim copies of the text, and shall be reproduced appropriately in all files derived from or containing substantial portion of this text.

Please check updates at: http://tanzil.net/updates/"""


def sources_page(cfg, modified):
    meta = {"title": "ماخذ اور حقوق: قرآن کا متن، ترجمے، صرفی تجزیہ، احادیث اور فونٹ",
            "description": "اس ویب سائٹ میں استعمال ہونے والے تمام ماخذ اور ان کے لائسنس: Tanzil، quran.com، Quranic Arabic Corpus، hadith-api، hadith-json، گرامر کی کتاب کے حوالوں والی عربی کتابیں اور فونٹ۔",
            "crumbs": [], "kind": "WebPage", "extra": {}}
    rows = [
        ("قرآن کا عربی متن", '<a href="https://tanzil.net" rel="noopener">Tanzil Project</a> (tanzil.net) اور quran.com', "Creative Commons Attribution 3.0، متن میں کوئی تبدیلی نہیں (نیچے مکمل شرائط)"),
        ("لفظی اردو و انگریزی معنی اور آیات کے ترجمے", '<a href="https://quran.com" rel="noopener">quran.com</a> API', "ترجمے: فتح محمد جالندھری اور محمد جوناگڑھی"),
        ("صرفی و نحوی تجزیہ، مادّے", '<a href="https://corpus.quran.com" rel="noopener">Quranic Arabic Corpus</a>، <a href="https://github.com/mustafa0x/quran-morphology" rel="noopener">mustafa0x/quran-morphology</a> کے نسخے سے', "GNU General Public License"),
        ("کتبِ حدیث (عربی، اردو، انگریزی، درجات)", '<a href="https://github.com/fawazahmed0/hadith-api" rel="noopener">fawazahmed0/hadith-api</a>', "ماخذ کے لائسنس کے مطابق"),
        ("کتبِ حدیث (عربی، انگریزی)", '<a href="https://github.com/AhmedBaset/hadith-json" rel="noopener">AhmedBaset/hadith-json</a>', "ماخذ کے لائسنس کے مطابق"),
        ("فونٹ", 'Amiri، Amiri Quran، Noto Nastaliq Urdu', f'SIL Open Font License (<a href="assets/fonts/OFL-Amiri.txt">Amiri</a>، <a href="assets/fonts/OFL-NotoNastaliq.txt">Noto Nastaliq</a>)'),
    ]
    table = "".join(f"<tr><td>{a}</td><td>{b}</td><td>{c}</td></tr>" for a, b, c in rows)
    repo_line = (f' پورا مواد اور کوڈ <a href="{esc(cfg["repo_url"])}" rel="noopener" target="_blank">GitHub</a> پر کھلا ہے۔'
                 if cfg.get("repo_url") else "")
    from sources_meta import SOURCES
    _, _, cited = book_counts()
    books = "".join(f'<tr><td class="ar">{esc(b["short"])}</td><td class="ar">{esc(b["author"])}</td><td class="ar">{esc(b["edition"])}</td>'
                    f'<td><a href="https://shamela.ws/book/{bid}" rel="noopener">shamela.ws/book/{bid}</a></td></tr>'
                    for bid, b in SOURCES.items() if bid in cited)
    body = f"""<div class="card">
<h1>ماخذ اور حقوق</h1>
<p>یہ ویب سائٹ غیر تجارتی ہے اور صرف تعلیم کے لیے ہے۔ اس میں استعمال ہونے والا مواد ان ماخذوں سے لیا گیا ہے:</p>
<table class="list"><tr><th>کیا</th><th>ماخذ</th><th>لائسنس اور نوٹ</th></tr>{table}</table>
<h2>گرامر کی کتاب کے حوالے</h2>
<p>گرامر کی کتاب اور لفظ بہ لفظ صفحات کی اصلاحات میں ان کتابوں کے حوالے دیے گئے ہیں۔ ہر حوالہ المکتبۃ الشاملہ (shamela.ws) پر کتاب کے اسی صفحے سے جڑا ہے، جس کی صفحہ بندی مطبوعہ نسخے کے مطابق ہے۔ یہاں صرف مختصر اقتباس دیے گئے ہیں۔</p>
<table class="list"><tr><th>کتاب</th><th>مصنف</th><th>نسخہ</th><th>شاملہ</th></tr>{books}</table>
<p>گرامر کی کتاب، صفحات کی ترتیب اور ویب سائٹ کا کوڈ <a href="{esc(cfg['creator_url'])}" rel="author noopener" target="_blank">{esc(cfg['creator_name_ur'])}</a> کی طرف سے ہیں۔ گرامر کی کتاب اور ویب سائٹ کی اپنی تحریریں <a href="https://creativecommons.org/licenses/by-nc-sa/4.0/" rel="noopener license" target="_blank">CC BY-NC-SA 4.0</a> کے تحت ہیں: حوالے اور لنک کے ساتھ انہیں بانٹا اور بدلا جا سکتا ہے، مگر فروخت نہیں کیا جا سکتا۔ کوڈ MIT لائسنس کے تحت ہے۔{repo_line}</p>
<p>اگر آپ کسی مواد کے حقوق رکھتے ہیں اور اس کے یہاں ہونے پر اعتراض ہے تو <a href="{esc(cfg['creator_url'])}" rel="noopener" target="_blank">LinkedIn پر رابطہ کریں</a>؛ وہ مواد فوراً ہٹا دیا جائے گا۔</p>
</div>
<div class="card en" lang="en" dir="ltr">
<h2>Tanzil Quran text: terms of use</h2>
<pre style="white-space:pre-wrap;font-size:.85rem">{esc(TANZIL_NOTICE)}</pre>
</div>"""
    return shell(cfg, "sources.html", meta, body, modified)


def privacy_page(cfg, modified):
    meta = {"title": "رازداری: یہ ویب سائٹ آپ کی کون سی معلومات رکھتی ہے",
            "description": "یہ ویب سائٹ کوئی اکاؤنٹ، کوکی یا ذاتی معلومات نہیں رکھتی۔ ڈسپلے کی ترجیحات صرف آپ کے براؤزر میں محفوظ ہوتی ہیں۔",
            "crumbs": [], "kind": "WebPage", "extra": {}}
    body = """<div class="card">
<h1>رازداری</h1>
<ul>
<li>اس ویب سائٹ پر کوئی اکاؤنٹ، لاگ اِن، فارم یا اشتہار نہیں، اور یہ کوئی کوکی نہیں لگاتی۔</li>
<li>قرآن اور حدیث کے صفحات پر آپ جو خانے چُنتے ہیں (مثلاً اردو معنی دکھائیں یا چھپائیں) وہ صرف آپ کے اپنے براؤزر کی localStorage میں محفوظ ہوتے ہیں اور کہیں نہیں بھیجے جاتے۔</li>
<li>ویب سائٹ Cloudflare پر چلتی ہے۔ ویب سائٹ کی حفاظت اور چلانے کے لیے Cloudflare عام سرور معلومات (مثلاً IP ایڈریس اور براؤزر کی قسم) کچھ عرصے کے لیے رکھ سکتا ہے۔</li>
<li>وزٹ گننے کے لیے Cloudflare Web Analytics استعمال ہو سکتا ہے، جو کوکی کے بغیر کام کرتا ہے اور کسی فرد کو پہچانتا یا ٹریک نہیں کرتا۔</li>
<li>غلطی کی اطلاع یا تجویز کے لنک دوسری ویب سائٹوں (GitHub، LinkedIn، اور اگر دیا گیا ہو تو Google Forms یا ای میل) پر لے جاتے ہیں۔ وہاں آپ جو لکھیں وہ انہی کی رازداری کی شرائط کے تحت ہے؛ GitHub پر لکھی گئی رپورٹ سب کو نظر آتی ہے۔ یہ ویب سائٹ خود کوئی فارم یا معلومات نہیں رکھتی۔</li>
</ul>
</div>
<div class="card en" lang="en" dir="ltr">
<h2>Privacy</h2>
<p>No accounts, forms, ads or cookies. Display preferences are kept only in your browser's localStorage. The site is served by Cloudflare,
which may keep standard server logs for security, and may use Cloudflare Web Analytics, which is cookie-free and does not track individuals.
Links for reporting mistakes lead to other services (GitHub, LinkedIn, and a form or email if listed), whose own privacy terms apply; reports on GitHub are public.</p>
</div>"""
    return shell(cfg, "privacy.html", meta, body, modified)


def contribute_page(cfg, modified):
    meta = {"title": "اصلاح اور تعاون: غلطی کی اطلاع دیں یا اس کام میں شامل ہوں",
            "description": "اس ویب سائٹ میں غلطی ممکن ہے۔ کوئی غلطی نظر آئے تو کیسے بتائیں، کیا لکھیں، اور اساتذہ، علما اور طلبہ اس کام میں کیسے تعاون کر سکتے ہیں۔",
            "crumbs": [], "kind": "WebPage", "extra": {}}
    repo, ways, en_ways = cfg.get("repo_url"), [], []

    def link(url, text):
        return f'<a href="{esc(url)}" rel="noopener" target="_blank">{text}</a>'
    if repo:
        ways.append(f'<li>{link(repo + "/issues/new/choose", "GitHub پر رپورٹ کھولیں")}: غلطی یا تجویز کا فارم۔ مفت GitHub اکاؤنٹ چاہیے، '
                    f'اور رپورٹ سب کو نظر آتی ہے، اس لیے پہلے {link(repo + "/issues", "پرانی رپورٹیں")} دیکھ لیں کہ یہ غلطی پہلے تو نہیں بتائی گئی۔ '
                    'ہر صفحے کے نیچے «اس صفحے کی غلطی GitHub پر بتائیں» کا لنک فارم میں صفحے کا پتا خود لکھ دیتا ہے۔</li>')
        ways.append(f'<li>{link(repo + "/discussions", "GitHub Discussions")}: سوال پوچھیں، کسی بات پر گفتگو کریں، یا نئی سہولت کی تجویز دیں۔</li>')
        en_ways += [link(repo + "/issues/new/choose", "a GitHub issue") + " (a form for mistakes and suggestions)",
                    link(repo + "/discussions", "GitHub Discussions") + " (questions and ideas)"]
    if cfg.get("feedback_form_url"):
        ways.append(f'<li>{link(cfg["feedback_form_url"], "فارم بھریں")}: GitHub اکاؤنٹ کے بغیر، ایک سادہ فارم میں غلطی یا تجویز لکھیں۔</li>')
        en_ways.append(link(cfg["feedback_form_url"], "a simple form") + " (no account needed)")
    if cfg.get("feedback_email"):
        mail = esc(cfg["feedback_email"])
        ways.append(f'<li>ای میل: <a href="mailto:{mail}" dir="ltr">{mail}</a></li>')
        en_ways.append(f'email <a href="mailto:{mail}">{mail}</a>')
    ways.append(f'<li>{link(cfg["creator_url"], "LinkedIn پر پیغام بھیجیں")}۔</li>')
    en_ways.append(link(cfg["creator_url"], "a LinkedIn message"))
    ways = "".join(ways)
    contribute_code = ""
    if repo:
        contribute_code = (
            "<h2>خود اصلاح کریں (GitHub)</h2>\n"
            f"<p>اس ویب سائٹ کا پورا مواد اور کوڈ {link(repo, 'GitHub')} پر کھلا ہے۔ گرامر کے ہر باب کے نیچے «اس باب میں خود اصلاح تجویز کریں» کا لنک "
            "GitHub پر اس باب کی اصل فائل کھولتا ہے؛ وہاں تبدیلی کر کے «Propose changes» دبائیں تو ایک pull request بن جاتی ہے۔ "
            "ہر تبدیلی پر خودکار جانچ چلتی ہے: ہر بات کا حوالہ اور ہر اقتباس اصل صفحے سے ملایا جاتا ہے، اور جانچ پاس ہونے اور نظرِ ثانی کے بعد ہی تبدیلی ویب سائٹ پر آتی ہے۔ "
            f"طریقہ {link(repo + '/blob/main/CONTRIBUTING.md', 'CONTRIBUTING.md')} میں لکھا ہے۔</p>\n")
    body = f"""<div class="card">
<h1>اصلاح اور تعاون</h1>
<h2>غلطی کا امکان</h2>
<p>یہ ویب سائٹ پوری احتیاط سے بنائی گئی ہے، مگر اس میں غلطیاں ہو سکتی ہیں۔ گرامر کی کتاب AI کی مدد سے لکھی گئی ہے اور ابھی کسی عالم نے اس کی نظرِ ثانی نہیں کی۔ ہر بات کے ساتھ حوالہ اور خودکار جانچ کے باوجود تشریح، ترجمے، لفظی معنی، صرفی و نحوی تجزیے یا ماخذ کے ڈیٹا میں غلطی رہ سکتی ہے۔ کسی دینی مسئلے میں صرف اس ویب سائٹ پر بھروسہ نہ کریں؛ کسی مستند عالم سے تصدیق کر لیں۔</p>
<p>اگر آپ کو کوئی غلطی نظر آئے، یا آپ کوئی بات درست کرنا یا اس کام میں تعاون کرنا چاہیں، تو آپ کا خیر مقدم ہے۔</p>
<h2>غلطی کی اطلاع کیسے دیں</h2>
<ul>{ways}</ul>
<p>اطلاع میں یہ باتیں لکھیں:</p>
<ol>
<li>صفحے کا لنک (براؤزر کے ایڈریس بار سے کاپی کریں)۔</li>
<li>کون سا لفظ، آیت، سطر یا حوالہ غلط ہے۔</li>
<li>آپ کے خیال میں درست بات کیا ہے۔</li>
<li>اگر ممکن ہو تو اس کا حوالہ: کتاب کا نام اور صفحہ، یا shamela.ws پر اس صفحے کا لنک۔ جو اصلاح کسی معتبر ماخذ سے ثابت ہو، وہ حوالے کے ساتھ شامل کی جائے گی۔</li>
</ol>
<h2>تعاون کیسے کریں</h2>
<ul>
<li>عربی کے اساتذہ اور علما: گرامر کی کتاب کا کوئی ایک باب، یا کسی سورت کا لفظی ترجمہ اور تجزیہ، پڑھ کر اس کی غلطیاں بتائیں۔</li>
<li>طلبہ اور قارئین: غلط معنی، ٹائپنگ کی غلطی، ٹوٹا ہوا لنک، یا کوئی صفحہ جو آپ کے فون یا کمپیوٹر پر ٹھیک نظر نہ آئے۔</li>
<li>تجاویز: کوئی بات جو سمجھ نہ آئی ہو، بہتر وضاحت، یا کوئی نئی سہولت جو مطالعے میں مدد دے۔</li>
</ul>
{contribute_code}</div>
<div class="card en" lang="en" dir="ltr">
<h2>Corrections and contributions</h2>
<p>This site was made with care, but it may contain mistakes. The grammar book was written with AI assistance and has not yet been reviewed by a scholar;
despite the source notes and automatic checks, an explanation, translation, word meaning, grammatical label or source record can still be wrong.
Corrections, suggestions and contributions are welcome, through {", ".join(en_ways)}.
Please send the page link, what is wrong, what you think is right, and a source (book and page) if you can.</p>
</div>"""
    return shell(cfg, "contribute.html", meta, body, modified)


def not_found_page(cfg, modified):
    meta = {"title": "صفحہ نہیں ملا", "description": "یہ صفحہ موجود نہیں۔ مرکزی صفحے سے گرامر، قرآن لفظ بہ لفظ، الفاظ یا احادیث کھولیں۔",
            "crumbs": [], "kind": "WebPage", "extra": {}, "noindex": True}
    body = """<div class="card" style="text-align:center">
<h1>صفحہ نہیں ملا</h1>
<p>جو صفحہ آپ ڈھونڈ رہے ہیں وہ یہاں موجود نہیں، یا اس کا پتا بدل گیا ہے۔</p>
<ul class="pdf-list"><li><a href="/">مرکزی صفحہ</a></li><li><a href="/02-Grammar-Book/html/">گرامر کی کتاب</a></li><li><a href="/01-Quran-Word-by-Word/">قرآن لفظ بہ لفظ</a></li><li><a href="/03-Vocabulary/">ذخیرۂ الفاظ</a></li><li><a href="/04-Hadith/">کتبِ حدیث</a></li></ul>
</div>"""
    return shell(cfg, "404.html", meta, body, modified, root_relative=True)


# ---------- site files ----------

def headers_file():
    csp = ("default-src 'self'; script-src 'self' https://static.cloudflareinsights.com; "
           "connect-src 'self' https://cloudflareinsights.com; style-src 'self' 'unsafe-inline'; "
           "img-src 'self' data:; font-src 'self'; object-src 'none'; base-uri 'self'; form-action 'none'; "
           "frame-ancestors 'none'; upgrade-insecure-requests")
    lines = ["/*", "  X-Content-Type-Options: nosniff", "  Referrer-Policy: strict-origin-when-cross-origin",
             "  X-Frame-Options: DENY", "  Permissions-Policy: camera=(), microphone=(), geolocation=(), payment=()",
             "  Strict-Transport-Security: max-age=31536000", f"  Content-Security-Policy: {csp}", "",
             "/assets/fonts/*", "  Cache-Control: public, max-age=31536000, immutable", "",
             "/assets/brand/*", "  Cache-Control: public, max-age=2592000", "",
             "/assets/style.css", "  Cache-Control: public, max-age=86400", "",
             "/assets/app.js", "  Cache-Control: public, max-age=86400", "",
             "/llms.txt", "  Content-Type: text/plain; charset=utf-8", ""]
    for f in sorted(os.listdir(os.path.join(ROOT, "03-Vocabulary"))):
        if f.endswith(".tsv"):
            lines += [f"/03-Vocabulary/{f}", "  Content-Type: text/tab-separated-values; charset=utf-8", ""]
        elif f.endswith(".csv"):
            lines += [f"/03-Vocabulary/{f}", "  Content-Type: text/csv; charset=utf-8", ""]
    return "\n".join(lines)


def redirects_file():
    lines = ["# Short addresses for sharing", "/grammar /02-Grammar-Book/html/ 301",
             "/quran /01-Quran-Word-by-Word/ 301", "/vocabulary /03-Vocabulary/ 301", "/hadith /04-Hadith/ 301",
             "/02-Grammar-Book /02-Grammar-Book/html/ 301", "/02-Grammar-Book/ /02-Grammar-Book/html/ 301"]
    lines += [f"/pdf/{i} /02-Grammar-Book/{f} 302" for i, (f, *_) in enumerate(PDF_VOLUMES, 1)]
    lines += [f"/quran/{n} /01-Quran-Word-by-Word/surah/{n:03d} 301" for n in range(1, 115)]
    return "\n".join(lines) + "\n"


def manifest(cfg):
    return json.dumps({
        "name": f"{cfg['site_name_ur']}: {cfg['site_name_en']}", "short_name": cfg["site_name_ur"],
        "description": cfg["tagline_en"], "lang": "ur", "dir": "rtl", "start_url": "/", "scope": "/",
        "display": "standalone", "background_color": "#fbf8f1", "theme_color": cfg["theme_color"],
        "icons": [{"src": "/assets/brand/icon-192.png", "sizes": "192x192", "type": "image/png"},
                  {"src": "/assets/brand/icon-512.png", "sizes": "512x512", "type": "image/png"},
                  {"src": "/assets/brand/icon-maskable-512.png", "sizes": "512x512", "type": "image/png",
                   "purpose": "maskable"}]}, ensure_ascii=False, indent=2)


def robots(cfg):
    return ("# Everyone, including search engines and AI assistants, may read this site.\n"
            "User-agent: *\nAllow: /\n\n"
            f"Sitemap: {cfg['site_url']}/sitemap.xml\n")


def sitemap(cfg, entries):
    urls = "".join(f"<url><loc>{esc(cfg['site_url'] + clean_url(rel))}</loc><lastmod>{d}</lastmod></url>\n"
                   for rel, d in sorted(entries, key=lambda e: (e[0] != "index.html", e[0])))
    return ('<?xml version="1.0" encoding="UTF-8"?>\n'
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + urls + "</urlset>\n")


def llms_txt(cfg, chapters, hadith_books):
    s = cfg["site_url"]
    out = [f"# {cfg['site_name_en']} ({cfg['site_name_ur']})", "",
           f"> {cfg['tagline_en']}. Free, no account, no ads. Interface and explanations are in Urdu; "
           "Quran and hadith text is in Arabic with Urdu and English translations.", "",
           f"Created by {cfg['creator_name_en']} ({cfg['creator_url']}). The grammar book was written with AI assistance; "
           "every Quran quotation in it was checked automatically against the Tanzil text, and every statement either cites a page of a classical "
           "Arabic grammar or i'rab book on shamela.ws (with a quotation checked against that page) or is marked as an editorial note. "
           f"It has not yet been reviewed by a scholar, so mistakes are possible; corrections are welcome at {s}/contribute", "",
           "## Main sections", "",
           f"- [Quran word by word in Urdu]({s}/01-Quran-Word-by-Word/): all 114 surahs; every word with Urdu and English meaning, root and morphology; two Urdu translations (Jalandhry, Junagarhi). One page per surah, e.g. {s}/01-Quran-Word-by-Word/surah/001",
           f"- [Quranic Arabic grammar in Urdu]({s}/02-Grammar-Book/html/): 49-chapter book (sarf, nahw, balagha) with Quranic examples and exercises",
           f"- [Quranic vocabulary]({s}/03-Vocabulary/): 4,828 words by frequency, 1,651 roots, Anki and CSV downloads",
           f"- [Hadith books]({s}/04-Hadith/): 17 collections, 51,111 hadiths in Arabic with Urdu and/or English translation and grades where the source has them",
           ""]
    out += [f"- [Grammar book PDF, volume {i} (chapters {a}-{b})]({s}/02-Grammar-Book/{f})"
            for i, (f, _, a, b) in enumerate(PDF_VOLUMES, 1)]
    out += [""]
    out += ["## Grammar book chapters", ""]
    out += [f"- [{t}]({s}{clean_url(rel)})" for rel, t in chapters]
    out += ["", "## Hadith collections", ""]
    out += [f"- [{t}]({s}{clean_url(rel)})" for rel, t in hadith_books]
    out += ["", "## About", "", f"- [About and how the content was made]({s}/about)", f"- [Sources and licenses]({s}/sources)", ""]
    return "\n".join(out)


def patch_css(css, cfg):
    css = css.replace("@font-face {", "@font-face { font-display: swap;")
    # WOFF2 first (about 60% smaller), TTF as the fallback
    css = re.sub(r'src: url\("fonts/([\w-]+)\.ttf"\);',
                 lambda m: f'src: url("fonts/{m.group(1)}.woff2") format("woff2"), url("fonts/{m.group(1)}.ttf") format("truetype");', css)
    for name in re.findall(r'url\("fonts/([\w-]+)\.woff2"\)', css):
        if not os.path.exists(os.path.join(ROOT, "assets", "fonts", name + ".woff2")):
            sys.exit(f"assets/fonts/{name}.woff2 is missing (see assets/fonts/README.txt)")
    css += """
/* Public site additions */
header.top h1.title { font-size: 1.1rem; margin: 0; line-height: inherit; font-weight: 700; }
h1.name { margin: 0; font-weight: normal; }
p.meta { margin: 0; }
.lead { font-size: 1.05rem; max-width: 52rem; margin: 0 auto 1.5rem; text-align: center; }
details { border-bottom: 1px solid var(--line); padding: .3rem 0; }
details summary { cursor: pointer; font-weight: 700; }
footer .credit { margin: .6rem 0 0; }
footer .credit .en { color: var(--muted); }
footer .credit.notice, .card.notice p { color: var(--gold); }
.card.notice { margin-top: 1.5rem; }
.card.notice p { margin: 0; }
.card.en h2 { font-family: Georgia, "Times New Roman", serif; }
:focus-visible { outline: 2px solid var(--accent); outline-offset: 2px; }
@media print { header.top, footer .credit { display: none; } }
"""
    return css


# ---------- main ----------

def copy_sources(out):
    copied = []
    for src, keep in COPY_RULES:
        sp = os.path.join(ROOT, src)
        if not os.path.exists(sp):
            sys.exit(f"missing source: {src} (run the section builders first)")
        if os.path.isfile(sp):
            files = [src]
        else:
            files = []
            for d, _, fs in os.walk(sp):
                for f in fs:
                    rel = os.path.relpath(os.path.join(d, f), ROOT).replace(os.sep, "/")
                    if keep(rel) and not os.path.basename(rel).startswith((".", "_")):
                        files.append(rel)
        for rel in sorted(files):
            if rel.startswith(EXCLUDED_PREFIXES):
                sys.exit(f"refusing to publish {rel}")
            dst = os.path.join(out, rel)
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copy2(os.path.join(ROOT, rel), dst)
            copied.append(rel)
    return copied


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(ROOT, "public"))
    args = ap.parse_args()
    cfg = load_config()
    out = os.path.abspath(args.out)
    if os.path.basename(out) in ("", "/") or out == ROOT:
        sys.exit("refusing to use that output folder")
    if os.path.exists(out):
        shutil.rmtree(out)
    os.makedirs(out)
    gdates = git_dates()

    copied = copy_sources(out)
    css = open(os.path.join(ROOT, "assets/style.css"), encoding="utf-8").read()
    open(os.path.join(out, "assets/style.css"), "w", encoding="utf-8").write(patch_css(css, cfg))
    favicon = os.path.join(out, "assets/brand/favicon.ico")
    if not os.path.exists(favicon):
        sys.exit("assets/brand is missing; run scripts/make_brand_images.py once")
    shutil.copy2(favicon, os.path.join(out, "favicon.ico"))

    surahs = surah_index_names()
    sitemap_entries, chapters, hadith_books = [], [], []
    for rel in copied:
        if not rel.endswith(".html"):
            continue
        path = os.path.join(out, rel)
        page = open(path, encoding="utf-8").read()
        meta = page_meta(rel, page, surahs)
        modified = last_modified(rel, gdates)
        if rel == "03-Vocabulary/index.html":  # file names shown as code become download links
            page = re.sub(r"<code>([\w.]+\.(?:tsv|csv))</code>", r'<a href="\1" download>\1</a>', page)
        if rel == "02-Grammar-Book/html/index.html":  # PDF download box under the cover
            page = page.replace("</div><nav", f'</div><div class="card"><p>PDF ڈاؤن لوڈ کریں:</p>{pdf_links("../../")}</div><nav', 1)
        page = process_page(page, cfg, rel, meta, modified)
        open(path, "w", encoding="utf-8").write(page)
        if not meta.get("noindex"):
            sitemap_entries.append((rel, modified))
        if meta["kind"] == "Chapter":
            chapters.append((rel, meta["title"].split(" | ")[0]))
        if rel.startswith("04-Hadith/") and rel.count("/") == 2 and rel.endswith("/index.html"):
            hadith_books.append((rel, meta["title"].split(" | ")[0].split(":")[0] + " (" + HADITH_EN.get(rel.split("/")[1], "") + ")"))

    own = last_modified("index.html", gdates)  # these pages come from this script
    pages = {"index.html": home_page(cfg, own),
             "about.html": about_page(cfg, own), "sources.html": sources_page(cfg, own),
             "privacy.html": privacy_page(cfg, own), "contribute.html": contribute_page(cfg, own),
             "404.html": not_found_page(cfg, own)}
    for rel, page in pages.items():
        open(os.path.join(out, rel), "w", encoding="utf-8").write(rewrite_links(page))
        if rel != "404.html":
            sitemap_entries.append((rel, last_modified(rel, gdates)))

    files = {"robots.txt": robots(cfg), "sitemap.xml": sitemap(cfg, sitemap_entries),
             "llms.txt": llms_txt(cfg, chapters, hadith_books), "_headers": headers_file(),
             "_redirects": redirects_file(), "site.webmanifest": manifest(cfg)}
    key = cfg.get("indexnow_key", "")
    if key:  # IndexNow proves site ownership with a text file named after the key
        if not re.match(r"^[A-Za-z0-9-]{8,128}$", key):
            sys.exit("site_config.json: indexnow_key must be 8-128 letters, digits or dashes")
        files[f"{key}.txt"] = key
    for name, content in files.items():
        open(os.path.join(out, name), "w", encoding="utf-8").write(content)

    n_files = sum(len(fs) for _, _, fs in os.walk(out))
    print(f"public site: {n_files} files, {len(sitemap_entries)} pages in sitemap, site_url {cfg['site_url']}")
    print("next: python3 scripts/make_grammar_pdf.py, then python3 scripts/check_public_site.py")


if __name__ == "__main__":
    main()
