# Style guide for writing the grammar book chapters

The book: "مِفتاحُ لُغَۃِ القرآن: قرآنی عربی کی مکمل گرامر (اردو میں)". Scope of every chapter is in `OUTLINE.md`.

## Reader
An Urdu speaker who reads Arabic script fluently (reads the Quran) but knows no Arabic grammar. Goal: after this book, plus the word-by-word Quran in this folder, they can read the Quran in Arabic and understand it without a translation. So: start every topic from zero, go step by step, never assume a term that was not explained earlier (or point to the chapter that explains it), and show every rule working inside real Quran verses.

## Language and tone
- Write in clear standard Urdu (the register of good madrasa and university grammar books, but simpler). Arabic grammar terms in Arabic script, explained in Urdu; on first use in a chapter add the English term in brackets, e.g. مبتدا (subject of a nominal sentence).
- Use the traditional Urdu madrasa terminology and order, e.g. the 14 صیغے: واحد مذکر غائب، تثنیہ مذکر غائب، جمع مذکر غائب، واحد مؤنث غائب، تثنیہ مؤنث غائب، جمع مؤنث غائب، واحد مذکر حاضر، تثنیہ مذکر حاضر، جمع مذکر حاضر، واحد مؤنث حاضر، تثنیہ مؤنث حاضر، جمع مؤنث حاضر، واحد متکلم، جمع متکلم.
- Plain, warm, teacher-like sentences. No filler, no emoji, no hype words.
- All Arabic examples fully vowelled (with harakat).

## Banned characters (hard rule)
Never use: em dash (U+2014), en dash (U+2013), figure dash (U+2012), horizontal bar (U+2015), minus sign (U+2212), Unicode hyphen (U+2010), non-breaking hyphen (U+2011). Use the normal keyboard hyphen "-" or Urdu punctuation (، ؛ ۔ :) instead. For ranges write "1 تا 7" or "1-7".
Check before finishing:  grep -nP '[\x{2010}-\x{2015}\x{2212}]' <your files>   (must print nothing)

## Quran quotations (hard rule, accuracy is critical)
- NEVER quote the Quran from memory. For every verse you cite, run:  python3 scripts/ayah.py S:A   (from the repository folder) and copy the Arabic from the `simple :` line.
- Format, exactly:  ﴿Arabic text﴾ [سورة_name S:A]   for example  ﴿إِيَّاكَ نَعْبُدُ وَإِيَّاكَ نَسْتَعِينُ﴾ [الفاتحة 1:5]
  - Use the surah name in Arabic as printed by ayah.py, then the numbers. Ranges: [البقرة 2:1-5].
  - You may quote only part of a verse. To skip words inside the quote, use "..." between the parts. Parts must stay in the verse's order.
  - Waqf marks (ۚ ۖ ۗ ۛ ۘ) may be kept or dropped.
  - The ﴿ ﴾ brackets are ONLY for Quran text. Hadith, Arab sayings, and made-up example sentences go without them (mark made-up ones as مثال or plain).
- After the quote give the Urdu meaning. Base it on the meaning of the established Urdu translations (ayah.py prints Jalandhari); you may make it more literal to show the grammar, but never change the sense. Use words like "اللہ" not "خدا" in your own wording.
- To find examples: python3 scripts/ayah.py --find "phrase" [--word] [--limit N]
- To check grammar of a word against the Quranic Arabic Corpus: python3 scripts/ayah.py --morph S:A   (tags: N noun, V verb, P particle, PERF past, IMPF present, IMPV imperative, PASS passive, VF:n verb form, NOM/ACC/GEN case, MOOD:SUBJ/JUS, 3MS = third person masc. sing., ...). Use it to make sure every i'rab/sarf claim about a Quran word is right. If the corpus and a classical view differ, give the common classical view and you may mention the other.
- To list words of a root or a pattern: python3 scripts/ayah.py --root علم ;  python3 scripts/ayah.py --tag "VF:10" --limit 30
- When your chapter file is done, run:  python3 scripts/check_citations.py 02-Grammar-Book/chapters/<your-file>.md
  Fix every MISMATCH and NO-REF line until it prints 0 mismatched, 0 without reference.

## Structure of each chapter (Markdown)
- First line: `# باب N: عنوان`
- A short "اس باب میں آپ سیکھیں گے" list.
- Sections with `##` and `###`. For each rule:
  - the rule stated plainly as a blockquote line starting with `> **قاعدہ:**`
  - explanation in Urdu
  - first a simple made-up example if useful, then several Quran examples (format above), each with Urdu meaning and a one-line note on how the rule shows in it
  - exceptions and special cases that actually occur in the Quran
- Use Markdown tables for paradigms (gardan) and comparisons. Keep table cells short.
- Use `**نوٹ:**` for side notes and `**خبردار:**` for common mistakes of Urdu speakers.
- Cross-reference other chapters by number: (دیکھیے باب 17).
- End of chapter, in this order:
  - `## خلاصہ` bullet summary
  - `## مشق` at least 10-20 exercises, most of them on real Quran verses (translate, identify, parse, conjugate)
  - `## حلِ مشق` answers to all exercises

## Depth and length
- Be complete for what the Quran needs: every rule, form and exception a reader will meet in the Quran. Prefer more Quran examples over more theory. Rare classical details that never occur in the Quran can be one-line mentions.
- Typical chapter: 500 to 1200 lines of Markdown. Big chapters (verbs, particles dictionary, parsing chapters, tables) can be longer. Do not pad; add examples and explanation instead.
- Write the file in several parts (create it with the first sections, then append further sections) so that no single write is huge.

## Files
- Write only your assigned files in 02-Grammar-Book/chapters/ with the exact file names from OUTLINE.md. Do not edit other files.
