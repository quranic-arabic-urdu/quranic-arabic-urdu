#!/usr/bin/env python3
"""Print the grammar book as PDF volumes for the public site.

Reads public/02-Grammar-Book/book.html (made by build_public_site.py), splits it into the
volumes listed in PDF_VOLUMES, and prints each with headless Chrome (scripts/print_pdf.mjs).
In the PDFs every link points to the live site, each volume has a cover and a closing page
with the creator credit, and pages are numbered. Each file must stay under 25 MiB
(the Cloudflare Pages limit for one file); the script fails otherwise.

The PDFs are written to public/02-Grammar-Book/ and copied to 02-Grammar-Book/ for offline use.

Usage: python3 scripts/make_grammar_pdf.py [--out public] [--reuse]
  --reuse  copy existing PDFs from 02-Grammar-Book/ instead of printing (quick local builds)
"""
import argparse
import datetime
import html
import os
import re
import shutil
import subprocess
import sys
from urllib.parse import urljoin

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_public_site import MAX_ASSET_BYTES, PDF_VOLUMES, load_config  # noqa: E402
from qcommon import ROOT  # noqa: E402

esc = html.escape
PRINT_FONTS = os.path.join(ROOT, "assets", "print-fonts")


def print_css(public):
    """The site stylesheet with the variable Nastaliq font swapped for fixed-weight copies."""
    css = open(os.path.join(public, "assets", "style.css"), encoding="utf-8").read()
    reg = "file://" + os.path.join(PRINT_FONTS, "NotoNastaliqUrdu-Regular.ttf")
    bold = "file://" + os.path.join(PRINT_FONTS, "NotoNastaliqUrdu-Bold.ttf")
    new_rule = (f'@font-face {{ font-family: "NotoNastaliq"; src: url("{reg}"); font-weight: 400; }}\n'
                f'@font-face {{ font-family: "NotoNastaliq"; src: url("{bold}"); font-weight: 700; }}')
    css, n = re.subn(r'@font-face \{[^}]*NotoNastaliqUrdu-VF\.ttf[^}]*\}', new_rule, css)
    if n != 1:
        sys.exit("could not find the Nastaliq @font-face rule in style.css")
    fonts = "file://" + os.path.join(public, "assets", "fonts") + "/"
    return css.replace('url("fonts/', f'url("{fonts}')


def volume_html(book, cfg, public, vol_no, label, first, last):
    site = cfg["site_url"]
    page_url = site + "/02-Grammar-Book/book"
    head_end = book.index("</head>")
    head = book[:head_end]
    # keep the book's own inline <style> (layout, print rules), swap the stylesheet link for print CSS
    head = re.sub(r'<link rel="stylesheet" href="[^"]*style\.css">', "<style>" + print_css(public) + "</style>", head)
    head = re.sub(r"<title>.*?</title>",
                  f"<title>{esc('مِفتاحُ لُغَۃِ القرآن')}: {label} (ابواب {first} تا {last})</title>", head, flags=re.S)
    art_start = book.index("<article>") + len("<article>")
    art_end = book.index("</article>")
    article = book[art_start:art_end]
    cover_end = article.index('<div class="part-title">')
    cover = article[:cover_end]
    content = article[cover_end:]
    # chapter boundaries: each chapter starts at its <h1 id="chN">, a part title may sit just before it
    starts = [(int(m.group(1)), m.start()) for m in re.finditer(r'<h1 id="ch(\d+)"', content)]
    pos = {n: p for n, p in starts}
    if first not in pos or (last + 1 not in pos and last != starts[-1][0]):
        sys.exit(f"chapters {first}-{last} not found in book.html")

    def back_to_part_title(p):
        q = content.rfind('<div class="part-title">', 0, p)
        return q if q != -1 and "</h1>" not in content[q:p] and content[q:p].count("<div") == 1 else p
    a = back_to_part_title(pos[first])
    b = back_to_part_title(pos[last + 1]) if last + 1 in pos else len(content)
    body = content[a:b]
    in_volume = {n for n, _ in starts if first <= n <= last}

    def fix_href(m):
        href = m.group(2)
        if href.startswith("#ch"):
            n = int(re.match(r"#ch(\d+)", href).group(1))
            href = href if n in in_volume else f"{site}/02-Grammar-Book/html/{n:02d}"
        elif not href.startswith("#"):
            href = urljoin(page_url, href)
        return m.group(1) + esc(href, quote=True) + m.group(3)
    body = re.sub(r'(\shref=")([^"]*)(")', lambda m: fix_href(m), body)
    cover = cover.replace("</h1>", f"</h1><p class=\"vol\">{label}: ابواب {first} تا {last}</p>", 1)
    cover = re.sub(r"<p class=\"muted\">.*?</p>", "", cover, flags=re.S)
    today = datetime.date.today().isoformat()
    closing = f"""<div class="closing">
<h2>{esc(cfg['site_name_ur'])}</h2>
<p>یہ کتاب مفت ہے۔ اسے پڑھیں، پرنٹ کریں اور دوسروں کو دیں، مگر فروخت نہ کریں۔ تازہ نسخہ، باقی جلد اور پورا قرآن لفظ بہ لفظ اس ویب سائٹ پر ہے:</p>
<p class="url">{esc(site)}</p>
<p>تیار کردہ: {esc(cfg['creator_name_ur'])} <span dir="ltr">({esc(cfg['creator_name_en'])})</span></p>
<p class="url" style="font-size:.8rem">{esc(cfg['creator_url'])}</p>
<p>اس کتاب کی تشریحات AI کی مدد سے لکھی گئی ہیں۔ ہر قرآنی حوالہ اصل متن سے جانچا گیا ہے، اور ہر بات کے ساتھ عربی گرامر کی کسی معتبر کتاب کے صفحے کا حوالہ ہے یا اسے «ادارتی وضاحت» لکھا گیا ہے، مگر کسی عالم نے ابھی نظرِ ثانی نہیں کی، اس لیے غلطی کا امکان ہے۔ قرآن کا متن: Tanzil.net</p>
<p>کوئی غلطی نظر آئے، یا آپ اصلاح یا تعاون کرنا چاہیں، تو آپ کا خیر مقدم ہے:</p>
<p class="url">{esc(site)}/contribute</p>
<p>اس نسخے کی تاریخ: <span dir="ltr">{today}</span></p>
</div>"""
    extra_css = """<style>
.vol { font-size: 1.6rem; color: var(--gold); }
.cover { page-break-after: always; text-align: center; padding-top: 6rem; }
.closing { page-break-before: always; text-align: center; padding-top: 6rem; }
.closing .url { direction: ltr; font-family: Georgia, serif; font-size: 1.3rem; word-break: break-all; }
a { color: inherit; }
</style>"""
    return (f"{head}{extra_css}</head><body><div class=\"book\" style=\"display:block\"><article>"
            f"{cover}{body}{closing}</article></div></body></html>")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(ROOT, "public"))
    ap.add_argument("--reuse", action="store_true")
    args = ap.parse_args()
    public = os.path.abspath(args.out)
    cfg = load_config()
    src = os.path.join(public, "02-Grammar-Book", "book.html")
    if not os.path.exists(src):
        sys.exit("public/02-Grammar-Book/book.html is missing; run build_public_site.py first")
    book = open(src, encoding="utf-8").read()
    host = re.sub(r"^https://", "", cfg["site_url"])
    for i, (fname, label, first, last) in enumerate(PDF_VOLUMES, 1):
        dst = os.path.join(public, "02-Grammar-Book", fname)
        offline = os.path.join(ROOT, "02-Grammar-Book", fname)
        if args.reuse:
            if not os.path.exists(offline):
                sys.exit(f"--reuse: {offline} does not exist yet; run once without --reuse")
            shutil.copy2(offline, dst)
            print(f"reused {fname}")
            continue
        tmp = os.path.join(public, "02-Grammar-Book", f".print-vol{i}.html")
        open(tmp, "w", encoding="utf-8").write(volume_html(book, cfg, public, i, label, first, last))
        try:
            subprocess.run(["node", os.path.join(ROOT, "scripts", "print_pdf.mjs"), tmp, dst,
                            "--footer", f"{host}  |  Vol {i}"], check=True)
        finally:
            os.remove(tmp)
        size = os.path.getsize(dst)
        if size > MAX_ASSET_BYTES:
            sys.exit(f"{fname} is {size / 2**20:.1f} MiB, over the 25 MiB limit: move the split point in PDF_VOLUMES")
        shutil.copy2(dst, offline)
        print(f"{fname}: {size / 2**20:.1f} MiB")


if __name__ == "__main__":
    main()
