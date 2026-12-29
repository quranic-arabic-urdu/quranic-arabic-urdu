# How every statement in the grammar book is sourced

The grammar book is read by the public as a guide to the Quran, so nothing in it may rest on the
writer's word alone. Every paragraph, list item, table and rule box carries a reference a reader can
click and compare. The build fails if a reference is wrong or missing, so a mistake can't reach the
website or the PDF.

This file is the working rule for anyone who edits a chapter in `chapters/`.

## The markers

| Marker | Use it for | What the reader sees |
| --- | --- | --- |
| `{{مصدر|BOOK|PAGE|exact quote}}` | Any grammar statement: a rule, a definition, a condition, an exception, a table of forms, a verse's i'rab | "ماخذ: book, volume and page" linked to that page on shamela.ws, followed by the quoted Arabic sentence |
| `{{ترجمہ|S:A}}` or `{{ترجمہ|S:A-B}}` | The Urdu translation of a quoted verse | Fateh Muhammad Jalandhry's translation, inserted from the data, with a quran.com link |
| `{{لفظی|S:A:W}}` | The Urdu meaning of one Quran word | quran.com's word-by-word Urdu gloss, inserted from the data, with a link |
| `{{لفظ|S:A:W}}` | A word's part of speech, case, mood, person, gender, number, root or verb form | A link to that word on the Quranic Arabic Corpus |
| `{{ادارتی}}` (start of the unit) | A comparison with Urdu, study advice, a teaching example made up for the chapter, a transition sentence | The label "ادارتی وضاحت" (editorial note) |

Verse quotations keep the existing form `﴿...﴾ [البقرة 2:255]`; `scripts/check_citations.py` checks
every one against the Tanzil text.

## The reference books

All are on al-Maktaba al-Shamela, whose page numbers follow the printed editions. The ids are in
`scripts/sources_meta.py`. The books themselves are not in this repository (they are copyrighted). `data/source_index.json` keeps the printed volume and page of every cited page and a fingerprint of every note already checked against its page; a new or changed note is checked against the page fetched live from shamela.ws, and its fingerprint is added to the index (commit it with your change). See the top of `scripts/source_notes.py`. A full local copy (`scripts/fetch_sources.py`, then `SOURCES_CACHE=data/raw/sources`) is only needed for the research tools `scripts/source_search.py` and `scripts/darwish_waw_fa.py`.

| Id | Book | Use it for |
| --- | --- | --- |
| 3284 | جامع الدروس العربية، الغلاييني | First choice for nahw and sarf: definitions, rules, conditions, particles |
| 9904 | شرح ابن عقيل على ألفية ابن مالك | Nahw rules and their details; the Alfiyya verse and its explanation |
| 11825 | أوضح المسالك، ابن هشام | Nahw rules, second opinion |
| 11243 | شذا العرف في فن الصرف، الحملاوي | Sarf: verb patterns, conjugation, weak verbs, derived nouns |
| 9256 | جواهر البلاغة، الهاشمي | Balagha |
| 2163 | إعراب القرآن وبيانه، محيي الدين درويش | The i'rab of a specific verse (who is mubtada, which word is hal, and so on) |
| 22916 | الجدول في إعراب القرآن، محمود صافي | The i'rab of every single word of a verse, and its sarf (pattern, derivation); use it where Darwish passes over a word. The sections headed البلاغة and الفوائد were added by the publisher, so don't quote them as Safi's words |
| 23636 | المفردات في غريب القرآن، الراغب | The meaning of a Quranic word or root |

## Rules

1. **Say only what the source says.** The Urdu is a faithful rendering of the quoted passage. If the
   chapter says more than the source, cut it back. If it contradicts the source, the source wins. If no
   source supports a grammar statement, delete it. Never mark a grammar statement as editorial to avoid
   finding its source.
2. **Quote exactly.** Copy the quote from `python3 scripts/source_search.py page BOOK PAGE`. Diacritics,
   alef and ya shapes and punctuation don't matter to the check; words and their order do. Use enough
   words to show the statement (usually 5 to 30). Join separate parts of one page with `...`. A passage
   that runs onto the next page uses a range: `{{مصدر|3284|20-21|...}}`.
3. **Verse translations** come only from `{{ترجمہ|S:A}}`. Don't type a translation yourself.
4. **Word meanings** come only from `{{لفظی|S:A:W}}` or from al-Mufradat (23636) with a quote.
5. **I'rab of a verse** comes from Darwish (2163): find the page with
   `python3 scripts/source_search.py verse S:A` and quote his words for that word. If Darwish says
   nothing about the word, quote al-Jadwal (22916) instead (`source_search.py find 22916 ...`). Where he gives two
   views, give both. `{{لفظ|S:A:W}}` may be used alone only when everything the unit says about the
   word is shown on the Corpus page (part of speech, case, mood, person, gender, number, root, form).
6. **Editorial notes** are allowed only for comparisons with Urdu, study advice, made-up teaching
   examples and transitions. Prefer replacing a made-up example with an example quoted from a source
   book (which then gets a source note) or a verse.
7. **Numbers and counts** (how often something occurs in the Quran) need a source or must go.
8. **One unit, at least one note.** A unit is a paragraph, a list item, a table or a rule box. Put the
   note at the end of the unit, on the same line or the next line with no blank line in between.
   Tables take the note on the line right after the table.

## Checking

```bash
python3 scripts/check_sources.py 02-Grammar-Book/chapters/27-jumla-ismiya.md
```
```bash
python3 scripts/check_citations.py 02-Grammar-Book/chapters/27-jumla-ismiya.md
```

Both must report no errors and nothing without a source. `scripts/build_site_ci.sh` runs both for every
chapter, so a pull request that breaks a reference can't be merged.

Tools for finding passages:

```bash
python3 scripts/source_search.py books
```
```bash
python3 scripts/source_search.py find 3284 المبتدأ الخبر
```
```bash
python3 scripts/source_search.py verse 2:255
```
```bash
python3 scripts/source_search.py word 2:255:3
```
```bash
python3 scripts/source_search.py check 3284 486 "the quote"
```
