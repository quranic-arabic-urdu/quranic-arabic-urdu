"""Match every و/ف prefix in the morphology data against Darwish's i'rab (book 2163), then write
data/corrections/darwish_waw_fa.json for the words where Darwish names the particle differently.

Run from the project root: python3 scripts/darwish_waw_fa.py
A match counts only when our word starts the phrase Darwish quotes and the words between it and his
"الواو"/"الفاء" are exactly the verse's next words. Every quote is checked before it is written."""
import os, sys, re, collections, json
sys.path.insert(0, 'scripts')
import qcommon as q, source_notes as sn
from source_search import darwish_sections
M = q.load_morphology()
simple = q.load_text('simple-clean')
secs = darwish_sections()
P = sn.book_pages(2163)
sec_text = {}
def text_for(s, a):
    for k, (pid, ss, a1, a2) in enumerate(secs):
        if ss == s and a1 <= a <= a2:
            end = secs[k + 1][0] if k + 1 < len(secs) else pid + 10
            key = (pid, end)
            if key not in sec_text:
                sec_text[key] = ' '.join(sn.norm(P[p]['text']) for p in range(pid, end + 1) if p in P)
            return sec_text[key], (key, ss, a1, a2)
    return None, None
CLS = [('MULTI', r'عاطفة او استئنافية|استئنافية او عاطفة|عاطفة او حالية|حالية او عاطفة|استئنافية او حالية|حالية او استئنافية|للعطف او|او للاستئناف|او للحال'),
       ('CONJ', r'عاطفة|حرف عطف|للعطف|عطف'), ('REM', r'استئنافية|للاستئناف|استئناف|مستانفة'), ('CIRC', r'حالية|للحال|واو الحال'),
       ('FASIH', r'الفصيحة'), ('RSLT', r'رابطة|واقعة في جواب|جواب'), ('CAUS', r'السببية|للسببية|سببية'), ('TALIL', r'تعليلية|للتعليل'),
       ('SUP', r'زائدة'), ('OATH', r'قسم'), ('COM', r'المعية|معية'), ('INTERJ', r'اعتراضية|للاعتراض')]
out = []
stats = collections.Counter()
RAW_SEG = {}
for _l in open('data/raw/corpus/quran-morphology.txt', encoding='utf-8'):
    _p = _l.rstrip('\n').split('\t')
    if len(_p) == 4:
        RAW_SEG[_p[0]] = (_p[1], _p[2], _p[3])
for (s, a, w), segs in sorted(M.items()):
    f, t, ft = RAW_SEG[f'{s}:{a}:{w}:1']   # the raw data, not the corrected one, so a rerun sees the same input
    fl = ft.split('|')
    if t != 'P' or 'PREF' not in fl or not re.search(r'LEM:(و|ف)$', ft):
        continue
    letter = 'الواو' if 'LEM:و' in ft else 'الفاء'
    words = simple.get((s, a), '').split()
    if w - 1 >= len(words):
        continue
    wn = sn.norm(words[w - 1])
    txt, info = text_for(s, a)
    key = info[0] if info else None
    if not txt:
        stats['nosection'] += 1; continue
    verdict = None; ctx = ''
    nxt = sn.norm(words[w]) if w < len(words) else ''
    keys = [wn + ' ' + nxt] if nxt else []
    sec_words = [sn.norm(x) for aa in range(info[2], info[3] + 1) for x in simple.get((s, aa), '').split()] if info else []
    if sec_words.count(wn) == 1:
        keys.append(wn)
    hits = [(m, len(k.split())) for k in keys for m in re.finditer(r'(?:^| )' + re.escape(k) + r'(?= )', txt)]
    prev_word = sn.norm(words[w - 2]) if w >= 2 else None
    for m, used in hits:
        before = txt[max(0, m.start() - 60):m.start()].split()
        if prev_word and before and before[-1] == prev_word:
            continue   # our word is inside a longer quoted phrase: Darwish's letter names its first word
        tail = txt[m.end():m.end() + 260]
        mm = re.search(r'(?:^|\s)(' + letter + r'|و' + letter[2:] + r')(?=\s)', tail)
        if not mm or mm.start() > 120:
            continue
        between = tail[:mm.start(1)].split()
        verse_after = [sn.norm(x) for x in words[w - 1 + used:w - 1 + used + len(between)]]
        if between != verse_after:
            continue
        after = tail[mm.end(1):mm.end(1) + 90]
        for c, pat in CLS:
            if re.match(r'\s*(?:هي |هنا |حرف )?(?:' + pat + r')', after):
                verdict = c
                ALT = {'عاطفة': 'CONJ', 'للعطف': 'CONJ', 'استئنافية': 'REM', 'للاستئناف': 'REM', 'حالية': 'CIRC', 'للحال': 'CIRC',
                       'سببية': 'CAUS', 'للسببية': 'CAUS', 'تعليلية': 'TALIL', 'للتعليل': 'TALIL', 'رابطة': 'RSLT', 'زائدة': 'SUP', 'الفصيحة': 'FASIH'}
                alt = re.search(r'(?:^|\s)(?:او (?:هي )?|او ان تكون )(' + '|'.join(ALT) + r')', after[:60]) or \
                      re.search(r'(?:ولك ان تجعلها|ولك ان تجعله|ويجوز ان تكون|ويجوز ان تجعلها|وقيل هي|وقيل) (' + '|'.join(ALT) + r')', tail[mm.end(1):mm.end(1) + 200])
                classes = [c] if c != 'MULTI' else []
                if c == 'MULTI':
                    classes = [ALT[x] for x in re.findall('|'.join(ALT), after[:60])][:2]
                elif alt and ALT[alt.group(1)] != c:
                    classes.append(ALT[alt.group(1)])
                verdict = 'MULTI' if len(classes) > 1 else c
                lead = [sn.norm(x) for x in words[w - 1:w - 1 + used]] + between
                q1 = ' '.join(lead[:4])
                aw = after.split()
                q2 = ' '.join([mm.group(1)] + aw[:3])
                ctx = q1 + ' ... ' + q2
                break
        if verdict:
            break
    data = fl[0]
    if not verdict:
        stats['unmatched'] += 1; continue
    stats[(data, verdict)] += 1
    out.append({'loc': f'{s}:{a}:{w}', 'seg': f'{s}:{a}:{w}:1', 'data': data, 'feats': ft, 'darwish': verdict, 'classes': classes,
                'p1': key[0], 'p2': key[1], 'q1': q1, 'q2': q2})
os.makedirs('.work', exist_ok=True)
json.dump(out, open('.work/waw_matches.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
for k, v in sorted(stats.items(), key=lambda x: -x[1]):
    print(k, v)
import qcommon as q, source_notes as sn, grammar_labels as g
L = {}
for i, l in enumerate(open('data/raw/corpus/quran-morphology.txt', encoding='utf-8'), 1):
    p = l.rstrip('\n').split('\t'); L[p[0]] = (i, p[3])
manual_words = {k.rsplit(':', 1)[0] for k in q.MANUAL_OVERRIDES}
manual_words |= {f'{a}:{b}:{c}' for a, b, c in re.findall(r'^    \((\d+), (\d+), (\d+)\):', open('scripts/build_wbw.py', encoding='utf-8').read(), re.M)}
FLAG = {'CONJ': 'CONJ', 'REM': 'REM', 'CIRC': 'CIRC', 'CAUS': 'CAUS', 'SUP': 'SUP', 'RSLT': 'RSLT', 'FASIH': 'FASIH',
        'TALIL': 'TALIL', 'INTERJ': 'ITRD', 'OATH': 'QASAM', 'COM': 'COM'}
def ur(flag):
    return g.CUSTOM_UR.get(flag) or g.PARTICLES_UR[flag]
out, skipped = [], {'manual': 0, 'oath_vs_P': 0, 'quote': 0, 'same': 0}
for x in json.load(open('.work/waw_matches.json', encoding='utf-8')):
    data = x['data']; cls = [FLAG[c] for c in x['classes'] if c in FLAG]
    if not cls or (len(cls) == 1 and cls[0] == data):
        skipped['same'] += 1; continue
    if data == 'P' and cls == ['QASAM']:
        skipped['oath_vs_P'] += 1; continue
    if x['seg'] in q.MANUAL_OVERRIDES:
        skipped['manual'] += 1; continue
    quote = x['q1'] + ' ... ' + x['q2']
    page = None
    for p in range(x['p1'], x['p2'] + 1):
        for span in (0, 1, 2):
            if sn.check_note(2163, p, p + span, quote) is None:
                page = (p, p + span); break
        if page: break
    if not page:
        skipped['quote'] += 1; continue
    fl = x['feats'].split('|')
    new = [cls[0]] + (['ALT_' + cls[1]] if len(cls) > 1 else []) + fl[1:]
    pg = f'{page[0]}' if page[0] == page[1] else f'{page[0]}-{page[1]}'
    if len(cls) > 1:
        text = f'درویش یہاں دو قول دیتے ہیں: {ur(cls[0])} یا {ur(cls[1])}۔'
    else:
        text = f'درویش کے مطابق یہ {ur(cls[0])} ہے۔'
    s_, a_, w_ = (int(v) for v in x['loc'].split(':'))
    out.append({'word': [s_, a_, w_], 'seg': x['seg'], 'line': L[x['seg']][0], 'orig': x['feats'], 'feats': '|'.join(new),
                'note': text + ' {{مصدر|2163|' + pg + '|' + quote + '}}'})
json.dump(out, open('data/corrections/darwish_waw_fa.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print(len(out), skipped)
