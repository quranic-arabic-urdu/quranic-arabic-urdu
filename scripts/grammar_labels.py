"""Turn Quranic Arabic Corpus tags into short Urdu grammar descriptions.

Each Urdu label renders the Arabic term the data itself gives for the tag in
data/raw/corpus/morphology-terms-ar.json (mustafa0x/quran-morphology). build_wbw.py prints the
full table of tag, Arabic term and Urdu label on the word-by-word index page so readers can check it.
"""

TYPES_UR = {
    "N": "اسم", "PN": "اسمِ علم", "PRON": "ضمیر", "DEM": "اسمِ اشارہ", "REL": "اسمِ موصول",
    "T": "ظرفِ زمان", "LOC": "ظرفِ مکان", "NV": "اسمِ فعل", "COND": "اسمِ شرط", "INTG": "اسمِ استفہام",
}
# Particle labels for flags that only MORPH_OVERRIDES and data/corrections set, each where Darwish (2163) names the particle.
CUSTOM_UR = {
    "GHAYR": "إِلَّا بمعنی غَيْر (صفت)", "HATTA2": "حرفِ عطف یا حرفِ غایت و جر", "RABT": "فائے رابطہ",
    "FASIH": "فائے فصیحہ", "TALIL": "حرفِ تعلیل", "FARQ": "لامِ فارقہ", "ZAID": "حرفِ زائد (تاکید کے لیے)",
    "ITRD": "حرفِ اعتراض", "QASAM": "حرفِ قسم و جر",
}
CUSTOM_AR = {  # Darwish's own term for each, as he writes it
    "GHAYR": "إلا بمعنى غير", "HATTA2": "عاطفة أو حرف غاية وجر", "RABT": "الفاء رابطة", "FASIH": "الفاء الفصيحة",
    "TALIL": "للتعليل", "FARQ": "اللام الفارقة", "ZAID": "زائدة", "ITRD": "اعتراضية", "QASAM": "حرف قسم وجر",
}

PARTICLES_UR = {
    "P": "حرفِ جر", "EMPH": "لامِ تاکید", "IMPV": "لامِ امر", "PRP": "لامِ تعلیل", "CONJ": "حرفِ عطف",
    "SUB": "حرفِ مصدری", "ACC": "حرفِ نصب", "AMD": "حرفِ استدراک", "ANS": "حرفِ جواب",
    "AVR": "حرفِ ردع", "CAUS": "حرفِ سببیہ", "CERT": "حرفِ تحقیق", "CIRC": "حرفِ حال",
    "COM": "واوِ معیت", "EQ": "حرفِ تسویہ", "EXH": "حرفِ تحضیض", "EXL": "حرفِ تفصیل",
    "EXP": "حرفِ استثناء", "FUT": "حرفِ استقبال", "INC": "حرفِ ابتدا", "INT": "حرفِ تفسیر",
    "NEG": "حرفِ نفی", "PREV": "حرفِ کافّ", "PRO": "حرفِ نہی", "REM": "حرفِ استیناف",
    "RES": "حرفِ حصر", "RET": "حرفِ اضراب", "RSLT": "جوابِ شرط میں آنے والا حرف", "SUP": "حرفِ زائد",
    "SUR": "حرفِ مفاجات", "VOC": "حرفِ ندا", "ATT": "حرفِ تنبیہ", "DIST": "لامِ بُعد",
    "ADDR": "حرفِ خطاب", "INL": "حروفِ مقطعات", "DET": "الف لام تعریف",
    "COND": "حرفِ شرط", "INTG": "حرفِ استفہام",
}
NOUN_FORMS_UR = {"ACT_PCPL": "اسمِ فاعل", "PASS_PCPL": "اسمِ مفعول", "VN": "مصدر"}
CASE_UR = {"NOM": "مرفوع", "ACC": "منصوب", "GEN": "مجرور"}
MOOD_UR = {"IND": "مرفوع", "SUBJ": "منصوب", "JUS": "مجزوم"}
TENSE_UR = {"PERF": "ماضی", "IMPF": "مضارع", "IMPV": "امر"}
FORM_UR = {
    1: "ثلاثی مجرد", 2: "باب تفعیل", 3: "باب مفاعلہ", 4: "باب اِفعال", 5: "باب تفعُّل",
    6: "باب تفاعُل", 7: "باب انفعال", 8: "باب افتعال", 9: "باب افعِلال", 10: "باب استفعال",
    11: "باب افعیلال", 12: "باب افعیعال",
}
QUAD_FORM_UR = {1: "رباعی مجرد", 2: "رباعی مزید (تفعلُل)", 3: "رباعی مزید (افعنلال)", 4: "رباعی مزید (افعلّال)"}
PERSON_UR = {"1": "متکلم", "2": "حاضر", "3": "غائب"}
NUMBER_UR = {"S": "واحد", "D": "تثنیہ", "P": "جمع"}
GENDER_UR = {"M": "مذکر", "F": "مؤنث"}
# data: "FAM": {"إِنّ": "حروف ناسخة", "كان": "أفعال ناقصة", "كاد": "أفعال المقاربة والرجاء والشروع"}
FAM_UR = {"إِنّ": "حروفِ ناسخہ", "كَان": "افعالِ ناقصہ", "كَاد": "افعالِ مقاربہ و رجاء و شروع"}
ATTR_UR = {"ADJ": "صفت", "INDEF": "نکرہ", "PASS": "مجہول"}


def person_label(code):
    """'3MS' -> 'واحد مذکر غائب', '1P' -> 'جمع متکلم', 'MP' -> 'جمع مذکر'."""
    p = code[0] if code[0] in "123" else ""
    rest = code[1:] if p else code
    g = next((GENDER_UR[c] for c in rest if c in GENDER_UR), "")
    n = next((NUMBER_UR[c] for c in rest if c in NUMBER_UR), "")
    parts = [n, g, PERSON_UR.get(p, "")]
    return " ".join(x for x in parts if x)


def is_png(tok):
    """Person/gender/number code such as 3MS, 1P, MP, F, D. A bare "P" is the preposition tag."""
    import re
    return tok != "P" and re.fullmatch(r"[123]?[MF]?[SDP]?", tok) is not None and tok != ""


def parse(feats):
    d = {"flags": [], "root": None, "lemma": None, "vf": None, "mood": None, "fam": None, "png": None}
    for t in feats.split("|"):
        if t.startswith("ROOT:"):
            d["root"] = t[5:]
        elif t.startswith("LEM:"):
            d["lemma"] = t[4:]
        elif t.startswith("VF:"):
            d["vf"] = int(t[3:])
        elif t.startswith("MOOD:"):
            d["mood"] = t[5:]
        elif t.startswith("FAM:"):
            d["fam"] = t[4:]
        elif t.startswith("SP:"):
            pass
        elif is_png(t):
            d["png"] = t
        else:
            d["flags"].append(t)
    return d


def segment_label(tag, feats):
    d = parse(feats)
    fl = [f for f in d["flags"] if f not in ("PREF", "SUFF")]
    out = []
    if tag == "V":
        tense = next((TENSE_UR[f] for f in fl if f in TENSE_UR), "")
        s = f"فعل {tense}".strip()
        if "PASS" in fl:
            s += " مجہول"
        out.append(s)
        if d["vf"]:
            quad = d["root"] and len(d["root"]) == 4
            out.append((QUAD_FORM_UR if quad else FORM_UR).get(d["vf"], f"باب {d['vf']}"))
        if d["png"]:
            out.append(person_label(d["png"]))
        if d["mood"]:
            out.append(MOOD_UR.get(d["mood"], d["mood"]))
    elif tag == "N" and "INTG" in fl and d["lemma"] == "أ":
        out.append("حرفِ استفہام")  # the data tags hamza al-istifham N; Jami 3284/816 counts it a harf
    elif tag == "N":
        kind = next((TYPES_UR[f] for f in fl if f in TYPES_UR), None)
        form = next((NOUN_FORMS_UR[f] for f in fl if f in NOUN_FORMS_UR), None)
        out.append(form or kind or "اسم")
        if form and kind and kind != "اسم":
            out.append(kind)
        if "ADJ" in fl:
            out.append("صفت")
        if d["vf"] and d["vf"] > 1:
            out.append(FORM_UR.get(d["vf"], ""))
        if d["png"]:
            lab = person_label(d["png"])
            out.append(lab)
        if "INDEF" in fl:
            out.append("نکرہ")
        case = next((CASE_UR[f] for f in fl if f in CASE_UR), None)
        if case:
            out.append(case)
    else:  # particle
        main = next((PARTICLES_UR[f] for f in fl if f in PARTICLES_UR), "حرف")
        for f in fl:  # flags set only by overrides where Darwish names the particle differently
            if f in CUSTOM_UR:
                main = CUSTOM_UR[f]
        alt = [f[4:] for f in fl if f.startswith("ALT_")]  # Darwish gives a second view
        if alt:
            main += " یا " + (CUSTOM_UR.get(alt[0]) or PARTICLES_UR.get(alt[0], alt[0]))
        if "MKHF" in fl:  # set only by MORPH_OVERRIDES, where Darwish calls the particle mukhaffafa
            main = "أَنْ مخففہ (أَنَّ سے)" if d["lemma"] == "أَن" else "إِنْ مخففہ (إِنَّ سے)"
        if "EMPH" in fl and d["lemma"] == "ن":
            main = "نونِ تاکید"  # the data tags nun al-tawkid EMPH too (243 times), same as lam al-tawkid
        out.append(main)
        if d["fam"] == "إِنّ":
            out.append(FAM_UR["إِنّ"])
        if d["fam"] == "كَان":
            out.append(FAM_UR["كَان"])
    if d["fam"] == "كَان" and tag == "V":
        out.append(FAM_UR["كَان"])
    if d["fam"] == "كَاد" and tag == "V":
        out.append(FAM_UR["كَاد"])
    return "، ".join(x for x in out if x), d


# A present-tense verb is mabni when nun al-tawkid is attached directly to it (on fatha) or when it
# carries nun al-niswa (on sukun): Jami al-Durus 3284/24. The corpus data still gives such verbs a
# mood (often not their real position, e.g. 2:38:6), so for them the mood is replaced by this label.
MABNI_FATH = "مبنی بر فتح (نونِ تاکید کی وجہ سے)"
MABNI_SUKUN = "مبنی بر سکون (نونِ نسوہ کی وجہ سے)"


def mabni_label(segs, i, d):
    if "IMPF" not in d["flags"] or not d["mood"]:
        return None
    nxt = parse(segs[i + 1][2]) if i + 1 < len(segs) else None
    if not nxt or "SUFF" not in nxt["flags"]:
        return None
    if "PRON" in nxt["flags"] and nxt["png"] in ("3FP", "2FP"):
        kind = MABNI_SUKUN
    elif "EMPH" in nxt["flags"] and d["png"] in ("1S", "1P", "2MS", "3MS", "3FS"):
        kind = MABNI_FATH  # dual, plural and 2FS verbs stay mu'rab before nun al-tawkid (3284/383)
    else:
        return None
    feats = "|".join(t for t in segs[i][2].split("|") if not t.startswith("MOOD:"))
    return segment_label(segs[i][1], feats)[0] + "، " + kind


# The vocative (munada) is always mansub: in form when it is mudaf (or a non-specific nakira), and in
# position when it is a single proper noun or a specific nakira, which is then mabni on what marks its
# raf' (Jami al-Durus 3284/700). The corpus data tags the single munada NOM and often the mudaf one NOM
# too; أَيّ in يا أيها is tagged ACC though Darwish calls it mabni on damma (2163/5260).
MUNADA_MABNI = "مبنی (منادیٰ مفرد)، محلاً منصوب"
MUNADA_AYY = "مبنی بر ضمہ (منادیٰ نکرہ مقصودہ)، محلاً منصوب"
MUNADA_MUDAF = "منصوب (منادیٰ مضاف)"


def is_voc(seg):
    return seg[1] == "P" and "VOC" in seg[2].split("|")


def munada_label(segs, i, d, prev):
    if "SUFF" in d["flags"] or "PREF" in d["flags"]:
        return None
    flags = segs[i][2].split("|")
    forced = {"MUNADA": MUNADA_MABNI, "MUNADA_NM": MUNADA_AYY}  # set only by MORPH_OVERRIDES (data has ACC)
    for flag, kind in forced.items():
        if flag in flags:
            feats = "|".join(t for t in flags if t not in ("NOM", "ACC", "GEN", flag))
            return segment_label(segs[i][1], feats)[0] + "، " + kind
    if not (any(is_voc(x) for x in segs[:i]) or (prev and any(is_voc(x) for x in prev) and all(x[1] == "P" for x in prev))):
        return None
    if d["lemma"] == "أَيّ" and "ACC" in flags:
        kind = MUNADA_AYY
    elif "NOM" in flags:
        pron_suffix = any("SUFF" in x[2].split("|") and "PRON" in x[2].split("|") for x in segs[i + 1:])
        kind = MUNADA_MUDAF if pron_suffix else MUNADA_MABNI
    else:
        return None
    feats = "|".join(t for t in flags if t not in ("NOM", "ACC"))
    return segment_label(segs[i][1], feats)[0] + "، " + kind


def word_analysis(segs, prev=None):
    """segs: [(form, tag, feats)] -> (root, lemma, [(form, label), ...]). prev: the previous word's segs."""
    root = lemma = None
    parts = []
    seen_noun = False
    for i, (form, tag, feats) in enumerate(segs):
        label, d = segment_label(tag, feats)
        built = mabni_label(segs, i, d) if tag == "V" else None
        if tag == "N" and not seen_noun:
            built = munada_label(segs, i, d, prev)
            if "SUFF" not in d["flags"] and "PREF" not in d["flags"]:
                seen_noun = True
        if built:
            label = built
        if "SUFF" in d["flags"] and tag == "N" and "PRON" in d["flags"]:
            label = f"ضمیر متصل ({person_label(d['png'])})" if d["png"] else "ضمیر متصل"
        if d["root"] and not root:
            root = d["root"]
        if d["lemma"] and "PREF" not in d["flags"] and "SUFF" not in d["flags"] and not lemma:
            lemma = d["lemma"]
        parts.append((form, label))
    return root, lemma, parts
