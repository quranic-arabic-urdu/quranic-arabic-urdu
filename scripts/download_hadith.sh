#!/usr/bin/env bash
# Download hadith collections (Arabic, Urdu, English) into data/raw/hadith/.
# Sources: github.com/fawazahmed0/hadith-api (via jsDelivr) and github.com/AhmedBaset/hadith-json
set -u
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
F="$ROOT/data/raw/hadith/fawaz"; A="$ROOT/data/raw/hadith/ahmedbaset"
mkdir -p "$F" "$A"
CDN="https://cdn.jsdelivr.net/gh/fawazahmed0/hadith-api@1/editions"
for book in bukhari muslim abudawud tirmidhi nasai ibnmajah malik nawawi qudsi dehlawi; do
  for lang in ara urd eng; do
    ed="$lang-$book"; out="$F/$ed.json"
    [ -s "$out" ] && continue
    curl -sfL --retry 4 "$CDN/$ed.min.json" -o "$out" || { rm -f "$out"; echo "not available: $ed"; }
  done
  [ -s "$F/ara-${book}1.json" ] || curl -sfL --retry 4 "$CDN/ara-${book}1.min.json" -o "$F/ara-${book}1.json" || rm -f "$F/ara-${book}1.json"
done
RAW="https://raw.githubusercontent.com/AhmedBaset/hadith-json/main/db/by_book"
for p in the_9_books/ahmed the_9_books/darimi other_books/riyad_assalihin other_books/bulugh_almaram \
         other_books/mishkat_almasabih other_books/aladab_almufrad other_books/shamail_muhammadiyah \
         forties/nawawi40 forties/qudsi40 forties/shahwaliullah40; do
  out="$A/$(basename "$p").json"
  [ -s "$out" ] || curl -sfL --retry 4 "$RAW/$p.json" -o "$out" || { rm -f "$out"; echo "not available: $p"; }
done
echo done
