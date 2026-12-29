# قرآنی عربی سیکھیں (Learn Quranic Arabic in Urdu)

اردو بولنے والوں کے لیے ایک مفت ویب سائٹ، جو عربی پڑھ سکتے ہیں مگر سمجھ نہیں سکتے: پورا قرآن لفظ بہ لفظ، قرآنی عربی گرامر کی 49 ابواب کی کتاب اردو میں، قرآن کے الفاظ کثرتِ استعمال کی ترتیب سے، اور 17 کتبِ حدیث۔ کوئی اکاؤنٹ نہیں، کوئی اشتہار نہیں۔

ویب سائٹ: https://quranic-arabic-urdu.pages.dev

**غلطی ممکن ہے۔** گرامر کی کتاب AI کی مدد سے لکھی گئی ہے اور ابھی کسی عالم نے اس کی نظرِ ثانی نہیں کی۔ ہر بات کے ساتھ کسی معتبر عربی کتاب کے صفحے کا حوالہ ہے یا اسے ادارتی وضاحت لکھا گیا ہے، پھر بھی غلطی رہ سکتی ہے۔ کوئی غلطی نظر آئے یا آپ تعاون کرنا چاہیں تو آپ کا خیر مقدم ہے: [غلطی کی رپورٹ](../../issues/new/choose)، [سوال اور تجاویز](../../discussions)، یا [تعاون کا طریقہ](CONTRIBUTING.md)۔ GitHub اکاؤنٹ کے بغیر طریقے ویب سائٹ کے [اصلاح اور تعاون](https://quranic-arabic-urdu.pages.dev/contribute) کے صفحے پر ہیں۔

---

A free website for Urdu speakers who can read Arabic script but don't yet understand it: the whole Quran word by word (meaning, root and grammatical analysis of every word), a 49-chapter Quranic Arabic grammar book in Urdu, the Quranic vocabulary by frequency, and 17 hadith collections.

Mistakes are possible. Every statement in the grammar book links to the page of the classical Arabic book it comes from, or is marked as an editorial note, and every quotation is checked automatically. The explanations have not yet been reviewed by a scholar. Corrections and contributions are welcome: open an [issue](../../issues/new/choose), start a [discussion](../../discussions), or read [CONTRIBUTING.md](CONTRIBUTING.md).

## What is in this repository

| Path | What it is |
| --- | --- |
| `02-Grammar-Book/chapters/` | The grammar book, one Markdown file per chapter. This is where most corrections go. |
| `02-Grammar-Book/SOURCING.md` | How every statement is tied to a source, and the marker syntax |
| `data/raw/` | Quran text (Tanzil), morphology (Quranic Arabic Corpus), quran.com word-by-word data, hadith collections |
| `data/corrections/`, `scripts/qcommon.py` | Corrections to word grammar labels, each with its source |
| `data/source_index.json` | Page numbers of every cited reference-book page, and fingerprints of every checked quotation (no book text) |
| `scripts/` | The build: word-by-word pages, vocabulary, hadith, grammar book, the public site, the PDFs, and every check |
| `assets/` | CSS, JavaScript, fonts, icons |
| `.github/workflows/deploy.yml` | Builds and checks every pull request; deploys to Cloudflare Pages on every merge |

The generated pages, the site in `public/` and the PDFs are not committed; the build makes them.

## Build it yourself

Needs Python 3.12 or newer, Node.js 18 or newer, and Google Chrome (only for the PDFs).

```bash
python3 -m pip install -r requirements.txt
```
```bash
SKIP_PDF=1 bash scripts/build_site_ci.sh
```
```bash
python3 scripts/serve_public.py
```

Then open http://127.0.0.1:8788/. Leave out `SKIP_PDF=1` to print the grammar book PDFs too (about 5 minutes).

## Licence

See [LICENSE.md](LICENSE.md). In short: the code is MIT; the grammar book and the site's own text are CC BY-NC-SA 4.0 (free to share and adapt, with credit, not for sale); the Quran text, translations, morphology, hadith data and fonts keep their own licences, listed there and on the site's [sources page](https://quranic-arabic-urdu.pages.dev/sources).
