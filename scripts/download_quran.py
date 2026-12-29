#!/usr/bin/env python3
"""Download the full Quran with Urdu and English word-by-word meanings
and verse translations from the quran.com public API (v4).

Output: data/raw/quran_com/chapters.json and ch_001.json ... ch_114.json
Re-runnable: chapters already saved are skipped (resume support).
"""
import json
import os
import sys
import time
import urllib.request

API = "https://api.quran.com/api/v4"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "data", "raw", "quran_com")
# 234 Jalandhari (ur), 54 Junagarhi (ur). Tafheem ul Quran (97) and Saheeh International (20) are not
# downloaded: their publishers hold the copyright.
TRANSLATIONS = "234,54"


def get(url, tries=5):
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "quran-study-download/1.0"})
            with urllib.request.urlopen(req, timeout=60) as r:
                return json.load(r)
        except Exception as e:  # network hiccup: back off and retry
            print(f"  retry {i + 1} for {url}: {e}", file=sys.stderr)
            time.sleep(2 * (i + 1))
    raise RuntimeError(f"failed: {url}")


def fetch_chapter(ch, lang):
    verses, page = [], 1
    while True:
        url = (f"{API}/verses/by_chapter/{ch}?language={lang}&words=true"
               f"&word_fields=text_uthmani,text_imlaei,text_indopak"
               f"&fields=text_uthmani,text_imlaei,text_indopak"
               f"&translations={TRANSLATIONS}&per_page=50&page={page}")
        d = get(url)
        verses.extend(d["verses"])
        nxt = d.get("pagination", {}).get("next_page")
        if not nxt:
            return verses
        page = nxt


def main():
    os.makedirs(OUT, exist_ok=True)
    chap_path = os.path.join(OUT, "chapters.json")
    if not os.path.exists(chap_path):
        ur = get(f"{API}/chapters?language=ur")["chapters"]
        en = {c["id"]: c for c in get(f"{API}/chapters?language=en")["chapters"]}
        for c in ur:
            c["name_en_translated"] = en[c["id"]]["translated_name"]["name"]
        json.dump(ur, open(chap_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    for ch in range(1, 115):
        path = os.path.join(OUT, f"ch_{ch:03d}.json")
        if os.path.exists(path):
            continue
        ur = fetch_chapter(ch, "ur")
        en = fetch_chapter(ch, "en")
        en_words = {w["id"]: w["translation"]["text"] for v in en for w in v["words"]}
        for v in ur:
            for w in v["words"]:
                w["translation_en"] = en_words.get(w["id"])
        tmp = path + ".tmp"
        json.dump(ur, open(tmp, "w", encoding="utf-8"), ensure_ascii=False)
        os.replace(tmp, path)
        print(f"chapter {ch}: {len(ur)} verses", flush=True)
        time.sleep(0.3)


if __name__ == "__main__":
    main()
