#!/usr/bin/env bash
# Build the public website from scratch and check it. Used by GitHub Actions on every pull
# request and every merge to main, and safe to run locally.
#
#   1. rebuild the Quran, vocabulary, hadith and grammar pages from data/raw and the chapters
#   2. verify every Quran quotation in the grammar book against the Tanzil text, and every source
#      note against the downloaded page of its reference book; fail if any unit has no source
#      (see 02-Grammar-Book/SOURCING.md)
#   3. build public/ (SEO tags, structured data, sitemap, robots.txt, llms.txt, headers)
#   4. print the grammar book PDF volumes (skip with SKIP_PDF=1 to reuse the last ones)
#   5. check public/ (links, anchors, tags, sizes); any error fails the build
#
# SITE_URL=https://your-domain overrides site_url from site_config.json.
set -euo pipefail
cd "$(dirname "$0")/.."

# Start from empty output folders, so a page from an earlier build can never be published
rm -rf 01-Quran-Word-by-Word 02-Grammar-Book/html 02-Grammar-Book/book.html 03-Vocabulary 04-Hadith

python3 scripts/build_wbw.py
python3 scripts/build_vocab.py
python3 scripts/build_hadith.py
python3 scripts/check_citations.py 02-Grammar-Book/chapters
python3 scripts/check_sources.py
python3 scripts/build_book.py
python3 scripts/build_public_site.py
if [ "${SKIP_PDF:-0}" = "1" ]; then
  python3 scripts/make_grammar_pdf.py --reuse
else
  python3 scripts/make_grammar_pdf.py
fi
python3 scripts/check_public_site.py
