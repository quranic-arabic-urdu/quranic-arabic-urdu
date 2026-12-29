# اصلاح اور تعاون / Contributing

آپ کا خیر مقدم ہے۔ اس ویب سائٹ میں غلطی ممکن ہے، اور ہر درست اصلاح اسے بہتر بناتی ہے۔

You are welcome here. The site may contain mistakes, and every correction makes it better. Pick whichever way suits you.

## 1. Report a mistake (easiest, no code)

- At the bottom of every page, **«اس صفحے کی غلطی GitHub پر بتائیں»** opens the report form with the page address already filled in.
- Or open [a new issue](../../issues/new/choose) and pick «غلطی کی اطلاع».
- Write what is wrong, what is right, and a source if you can (book and page, or a shamela.ws link). A correction with a source can be added quickly.
- Without a GitHub account: the site's [corrections page](https://quranic-arabic-urdu.pages.dev/contribute) lists the other ways.

Questions, ideas and longer conversations go to [Discussions](../../discussions).

## 2. Fix a grammar chapter yourself

At the bottom of every grammar chapter, **«اس باب میں خود اصلاح تجویز کریں»** opens that chapter's file in GitHub's editor. Make the change, press "Propose changes", then "Create pull request". GitHub makes a copy (fork) for you; nothing else is needed.

Every pull request is built and checked automatically. It can only be merged when the checks pass and the change has been reviewed. The rules the checks enforce:

**Every statement needs a source or an editorial marker.** See `02-Grammar-Book/SOURCING.md` for the full syntax. The two you will use most:

- `{{مصدر|BOOK|PAGE|exact Arabic words from that page}}`
  - `BOOK` and `PAGE` are the two numbers in the shamela.ws address: `https://shamela.ws/book/3284/20` gives `{{مصدر|3284|20|...}}`.
  - The quotation must be the exact words on that page (at least 3 words; diacritics and punctuation don't matter). Join separate parts of one page with `...`. A passage that runs onto the next page uses a range: `{{مصدر|3284|20-21|...}}` (at most 3 pages).
  - Only the books listed in `scripts/sources_meta.py` can be cited. To propose another book, open an issue.
- `{{ادارتی}}` at the start of a paragraph marks an editorial explanation that no book states (a comparison with Urdu, study advice, a teaching example). Use it honestly and rarely.

**Quran quotations are checked against the Tanzil text.** Write them as `﴿Arabic text﴾ [البقرة 2:255]`, and copy the Arabic from `python3 scripts/ayah.py 2:255` (or from tanzil.net), never from memory.

**Verse translations** come from the data: write `{{ترجمہ|2:255}}` and the build inserts Jalandhry's translation.

**Use the normal keyboard hyphen** (-), not long dashes; the checker rejects them in the site's pages.

## 3. Word-by-word pages

The grammar labels under each Quran word come from the Quranic Arabic Corpus. When a label is wrong, please report it with a source (for example the i'rab in Darwish's إعراب القرآن وبيانه on shamela.ws). Fixes live in `MORPH_OVERRIDES` in `scripts/qcommon.py`, each with a visible note and source in `CORRECTIONS` in `scripts/build_wbw.py`. If you want to make the fix yourself, follow the existing entries exactly.

## Building and checking on your computer

```bash
python3 -m pip install -r requirements.txt
```
```bash
SKIP_PDF=1 bash scripts/build_site_ci.sh
```

It must end with `OK: the public site is ready to deploy`. Preview with `python3 scripts/serve_public.py` and open http://127.0.0.1:8788/.

The reference books themselves are not in this repository (they are copyrighted). A quotation that has been checked before passes by its fingerprint in `data/source_index.json`. A new or changed one is checked against its page fetched live from shamela.ws, and the build adds its fingerprint to `data/source_index.json`. Commit that file together with your change.

## Licence of contributions

By contributing you agree that your contribution is published under the same licences as the rest of the repository (see [LICENSE.md](LICENSE.md)): code under MIT, text under CC BY-NC-SA 4.0.
