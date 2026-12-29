"""Shared helpers: load the Quran texts, translations and morphology,
and normalize Arabic for diacritic-insensitive comparison."""
import os
import re
from functools import lru_cache

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(ROOT, "data", "raw")

# Tanzil text files prepend the basmala to verse 1 of every surah except 1 and 9;
# load_text() removes it so each verse holds only its own words.

_DIACRITICS = re.compile(r"[ؐ-ًؚ-ٰٟۖ-ۭـࣰ-ࣿ]")
_SPACES = re.compile(r"\s+")


def normalize(text):
    """Strip harakat, Quranic marks and tatweel; unify alif, hamza, ya and ta marbuta."""
    t = _DIACRITICS.sub("", text)
    for a, b in (("أ", "ا"), ("إ", "ا"), ("آ", "ا"), ("ٱ", "ا"), ("ى", "ي"), ("ئ", "ي"),
                 ("ؤ", "و"), ("ة", "ه"), ("ء", ""), ("ک", "ك"), ("ی", "ي"), ("ۡ", "")):
        t = t.replace(a, b)
    t = re.sub(r"[^ء-ي\s]", " ", t)
    return _SPACES.sub(" ", t).strip()


@lru_cache(maxsize=None)
def load_text(kind="simple"):
    """Return {(sura, aya): text} for a Tanzil Quran text (simple, uthmani, simple-clean)."""
    out = {}
    path = os.path.join(RAW, "tanzil", f"quran-{kind}.txt")
    with open(path, encoding="utf-8") as f:
        for line in f:
            if not line.strip() or line.startswith("#"):
                continue
            s, a, t = line.rstrip("\n").split("|", 2)
            s, a = int(s), int(a)
            if a == 1 and s not in (1, 9):
                words = t.split(" ")
                if normalize(" ".join(words[:4])) == "بسم الله الرحمن الرحيم":
                    t = " ".join(words[4:])
            out[(s, a)] = t
    return out


@lru_cache(maxsize=None)
def load_translation(name="ur.jalandhry"):
    out = {}
    with open(os.path.join(RAW, "tanzil", f"{name}.txt"), encoding="utf-8") as f:
        for line in f:
            if not line.strip() or line.startswith("#"):
                continue
            s, a, t = line.rstrip("\n").split("|", 2)
            out[(int(s), int(a))] = t
    return out


# Known tagging errors in the corpus data, corrected here: location -> features.
MORPH_OVERRIDES = {
    "65:7:20:1": "PERF|VF:4|ROOT:أتي|LEM:آتَى|3MS",  # مَا آتَاهَا: past tense, not 1st person present
    "2:186:11:1": "PERF|VF:1|ROOT:دعو|LEM:دَعا|3MS",  # إِذَا دَعَانِ: "when he calls me", 3MS not 2MS
    "9:40:20:1": "IMPF|VF:1|ROOT:حزن|LEM:يَحْزُن|2MS|MOOD:JUS",  # لَا تَحْزَنْ: "do not grieve", 2MS not 3FS
    # Jussive, not subjunctive, per Darwish's i'rab (notes and quotes in build_wbw.py CORRECTIONS)
    "22:29:2:1": "IMPV|PREF|LEM:ل",  # لْيَقْضُوا: lam al-amr, not lam of purpose
    "22:29:2:2": "IMPF|VF:1|ROOT:قضي|LEM:قَضَى|3MP|MOOD:JUS",
    "15:3:2:1": "IMPF|VF:1|ROOT:أكل|LEM:أَكَلَ|3MP|MOOD:JUS",
    "15:3:3:2": "IMPF|VF:5|ROOT:متع|LEM:تَمَتَّعَ|3MP|MOOD:JUS",
    "17:110:9:1": "IMPF|VF:1|ROOT:دعو|LEM:دَعا|2MP|MOOD:JUS",
    "14:31:5:1": "IMPF|VF:4|ROOT:قوم|LEM:أَقامَ|3MP|MOOD:JUS",
    "14:31:7:2": "IMPF|VF:4|ROOT:نفق|LEM:أَنفَقَ|3MP|MOOD:JUS",
    "63:9:5:1": "IMPF|VF:4|ROOT:لهو|LEM:أَلْهَى|3FS|MOOD:JUS",  # لَا تُلْهِكُمْ أَمْوَالُكُمْ: subject أموالكم, not "you"
    "31:15:13:1": "IMPF|VF:4|ROOT:طوع|LEM:أَطاعَ|2MS|MOOD:JUS",  # فَلَا تُطِعْهُمَا: hidden subject أنت
    # يَعْفُونَ (the women): the waw is the root letter, the nun is nun al-niswa. A tuple also fixes the segment's form.
    "2:237:16:1": ("يَعْفُو", "IMPF|VF:1|ROOT:عفو|LEM:عَفا|3FP|MOOD:SUBJ"),
    "2:237:16:2": ("نَ", "PRON|SUFF|3FP"),
    "46:17:6:2": "IMPF|VF:1|ROOT:وعد|LEM:وَعَدَ|2D|MOOD:IND",  # أَتَعِدَانِنِي: the parents are addressed
    "46:17:6:3": "PRON|SUFF|2D",
    "22:46:16:1": "IMPF|VF:1|ROOT:عمي|LEM:عَمِيَ|3FS|MOOD:IND",  # لَا تَعْمَى: the alif stays, so not jussive
    # مِتُّمْ / مِتْنَا: active past of مات يمات, not passive (see MIT_NOTE in build_wbw.py)
    "23:35:4:1": "PERF|VF:1|ROOT:موت|LEM:ماتَ|2MP",
    "23:82:3:1": "PERF|VF:1|ROOT:موت|LEM:ماتَ|1P",
    "37:16:2:1": "PERF|VF:1|ROOT:موت|LEM:ماتَ|1P",
    "37:53:2:1": "PERF|VF:1|ROOT:موت|LEM:ماتَ|1P",
    "50:3:2:1": "PERF|VF:1|ROOT:موت|LEM:ماتَ|1P",
    "56:47:4:1": "PERF|VF:1|ROOT:موت|LEM:ماتَ|1P",
    # إِنْ / أَنْ that Darwish calls مخففة من الثقيلة (notes in build_wbw.py CORRECTIONS)
    "2:198:21:2": "MKHF|LEM:إِن",
    "7:102:6:2": "MKHF|LEM:إِن",
    "17:73:1:2": "MKHF|LEM:إِن",
    "25:42:1:1": "MKHF|LEM:إِن",
    "73:20:21:1": "MKHF|LEM:أَن",
    "73:20:32:1": "MKHF|LEM:أَن",
    "90:5:2:1": "MKHF|LEM:أَن",
    "75:3:3:1": "MKHF|LEM:أَن",
    "34:14:18:1": "MKHF|LEM:أَن",
    "10:10:10:1": "MKHF|LEM:أَن",
    "53:39:1:2": "MKHF|LEM:أَن",
    "7:185:12:2": "MKHF|LEM:أَن",
    "9:118:16:1": "MKHF|LEM:أَن",
    "53:38:1:1": "MKHF|LEM:أَن",
    "3:120:14:1": "IMPF|VF:1|ROOT:ضرر|LEM:يَضُرَّ|3MS|MOOD:JUS",  # jawab al-shart (Darwish 2163/606)
    "12:33:7:1": ("يَدْعُو", "IMPF|VF:1|ROOT:دعو|LEM:دَعا|3FP|MOOD:IND"),  # nun al-niswa, waw is a root letter
    "12:33:7:2": ("نَ", "PRON|SUFF|3FP"),
    "50:41:3:1": "IMPF|VF:3|ROOT:ندي|LEM:نادَى|3MS|MOOD:IND",  # ya dropped for the rasm only, no jazim
    "53:40:4:1": "IMPF|VF:1|PASS|ROOT:رأي|LEM:رَأَى|3MS|MOOD:IND",  # khabar of أنّ, no nasb particle
    "80:10:3:1": "IMPF|VF:5|ROOT:لهو|LEM:تَلَهَّى|2MS|MOOD:IND",  # تَلَهَّى = تتلهى (Darwish 2163/5534)
    "26:227:18:1": "VN|VF:7|ROOT:قلب|LEM:مُنقَلَب|M|INDEF|GEN",  # masdar mimi (Jami 3284/167)
    # Mudaf vocatives the data tags NOM with no pronoun: mansub (Jami 3284/700)
    "11:72:2:2": "LEM:وَيْل|ACC",
    "25:28:1:2": "LEM:وَيْل|ACC",
    "39:56:4:2": "ROOT:حسر|LEM:حَسْرَتَى|F|ACC",
    "36:60:4:2": "ROOT:بني|LEM:بُنَىّ|MP|ACC",
    "55:33:1:2": "ROOT:عشر|LEM:مَعْشَر|ACC",
    "33:30:1:2": "ROOT:نسو|LEM:نِساء|FP|ACC",
    "9:2:9:1": "ACT_PCPL|VF:4|ROOT:عجز|LEM:مُعْجِز|MP|GEN",  # غَيْرُ مُعْجِزِي اللَّهِ: mudaf ilayh (Darwish 2163/1726)
    "9:3:26:1": "ACT_PCPL|VF:4|ROOT:عجز|LEM:مُعْجِز|MP|GEN",
    # لا that Darwish calls زائدة (notes in build_wbw.py CORRECTIONS)
    "1:7:8:2": "ZAID|LEM:لا",
    "7:12:4:2": "ZAID|LEM:لا",
    "40:58:9:2": "ZAID|LEM:لا",
    "57:29:1:2": [("ئَ", "SUB|LEM:أَن"), ("لَّا", "ZAID|LEM:لا")],  # the data merges أن and لا here
    "4:165:4:2": [("ئَ", "SUB|LEM:أَن"), ("لَّا", "NEG|LEM:لا")],  # split as in 2:150:15 (Darwish 2163/946)
    "70:40:1:2": "ZAID|LEM:لا",
    "56:75:1:2": "ZAID|LEM:لا",
    "4:65:1:2": "ZAID|LEM:لا",
    "12:91:7:2": "MKHF|LEM:إِن",
    "12:91:9:1": "FARQ|PREF|LEM:ل",
    "26:97:2:1": "MKHF|LEM:إِن",
    "26:97:4:1": "FARQ|PREF|LEM:ل",
    # إِنْ مخففة (data: CERT) and the lam after it, اللام الفارقة (data: EMPH), per Darwish
    "2:143:28:2": "MKHF|LEM:إِن",
    "15:78:1:2": "MKHF|LEM:إِن",
    "20:63:2:1": "MKHF|LEM:إِن",
    "23:30:5:2": "MKHF|LEM:إِن",
    "26:186:6:2": "MKHF|LEM:إِن",
    "28:10:6:1": "MKHF|LEM:إِن",
    "30:49:1:2": "MKHF|LEM:إِن",
    "68:51:1:2": "MKHF|LEM:إِن",
    "2:143:30:1": "FARQ|PREF|LEM:ل",
    "15:78:5:1": "FARQ|PREF|LEM:ل",
    "20:63:4:1": "FARQ|PREF|LEM:ل",
    "23:30:7:1": "FARQ|PREF|LEM:ل",
    "26:186:8:1": "FARQ|PREF|LEM:ل",
    "28:10:8:1": "FARQ|PREF|LEM:ل",
    "30:49:10:1": "FARQ|PREF|LEM:ل",
    "68:51:5:1": "FARQ|PREF|LEM:ل",
    "7:102:9:1": "FARQ|PREF|LEM:ل",
    "2:198:25:1": "FARQ|PREF|LEM:ل",
    # waw/fa types per Darwish (notes in build_wbw.py CORRECTIONS)
    "2:7:10:1": "CONJ|PREF|LEM:و",
    "2:255:45:1": "CONJ|PREF|LEM:و",
    "2:255:48:1": "CONJ|PREF|LEM:و",
    "2:285:26:1": "CONJ|PREF|LEM:و",
    "2:286:46:1": "TALIL|PREF|LEM:ف",
    "20:14:8:1": "FASIH|PREF|LEM:ف",
    "2:186:12:1": "FASIH|PREF|LEM:ف",
    "2:152:1:1": "FASIH|PREF|LEM:ف",
    "2:137:15:1": "CONJ|PREF|LEM:ف",
    # chapter 46 checks against Darwish (notes in build_wbw.py CORRECTIONS)
    "49:10:6:1": "ROOT:أخو|LEM:أَخ|MD|GEN",
    "49:13:7:2": "ROOT:أنث|LEM:أُنثَى|F|GEN",
    "31:12:3:1": "PN|LEM:لُقْمان|ACC",
    "25:70:11:1": "ROOT:سوأ|LEM:سَيِّئَة|FP|ACC",
    "25:70:12:1": "ROOT:حسن|LEM:حَسَنَة|FP|INDEF|ACC",
    "49:11:34:2": "COND|LEM:مَن",
    "31:12:8:2": "COND|LEM:مَن",
    "31:12:13:2": "COND|LEM:مَن",
    "25:68:18:2": "COND|LEM:مَن",
    "25:71:1:2": "COND|LEM:مَن",
    "31:13:8:1": "PRO|LEM:لا",
    "31:15:12:2": "PRO|LEM:لا",
    "31:18:1:2": "PRO|LEM:لا",
    "49:10:4:1": "FASIH|PREF|LEM:ف",
    "49:12:25:1": "FASIH|PREF|LEM:ف",
    "25:77:8:1": "FASIH|PREF|LEM:ف",
    "49:11:37:1": "RABT|PREF|LEM:ف",
    "31:12:10:1": "RABT|PREF|LEM:ف",
    "25:70:8:1": "RABT|PREF|LEM:ف",
    "25:71:5:1": "RABT|PREF|LEM:ف",
    "31:15:12:1": "RABT|PREF|LEM:ف",
    "31:15:26:1": "CONJ|PREF|LEM:ف",
    "25:70:1:1": "EXP|LEM:إِلّا",
    "25:70:13:1": "REM|PREF|LEM:و",
    "25:75:4:2": [("مَا", "P", "SUB|LEM:ما")],  # ما مصدرية is a particle
    # chapter 45 checks against Darwish
    "102:2:1:1": "HATTA2|LEM:حَتَّى",
    "106:3:1:1": "FASIH|PREF|LEM:ف",
    "107:2:1:1": "FASIH|PREF|LEM:ف",
    "107:4:1:1": "FASIH|PREF|LEM:ف",
    "108:2:1:1": "CONJ|PREF|LEM:ف",
    # case checks against Darwish (.work list; notes in build_wbw.py CORRECTIONS)
    "9:52:7:2": "ROOT:حسن|LEM:حُسْنَيَيْن|FD|ADJ|GEN",
    "9:101:17:1": "ROOT:مرر|LEM:مَرَّة|FD|ACC",
    "10:37:14:1": "ROOT:يدي|LEM:يَد|FD|GEN",
    "11:24:2:2": "ROOT:فرق|LEM:فَرِيق|MD|GEN",
    "11:40:12:1": "ROOT:زوج|LEM:زَوْج|MD|ACC",
    "11:40:13:1": "ROOT:ثني|LEM:اثْنَيْن|MD|ACC",
    "12:99:7:1": "ROOT:أبو|LEM:أَبَوان|MD|ACC",
    "12:100:2:1": "ROOT:أبو|LEM:أَبَوان|MD|ACC",
    "12:111:16:1": "ROOT:يدي|LEM:يَد|FD|GEN",
    "13:3:14:1": "ROOT:زوج|LEM:زَوْج|MD|ACC",
    "13:3:15:1": "ROOT:ثني|LEM:اثْنَيْن|MD|ACC",
    "13:11:5:1": "ROOT:يدي|LEM:يَد|FD|GEN",
    "13:14:14:1": "ROOT:كفف|LEM:كَفَّي|MD|GEN",
    "14:33:5:1": "ACT_PCPL|VF:1|ROOT:دأب|LEM:دائِبَيْن|MD|ACC",
    "15:88:3:1": "ROOT:عين|LEM:عَيْن|FD|ACC",
    "16:76:4:1": "ROOT:رجل|LEM:رَجُل|MD|ACC",
    "17:4:10:1": "ROOT:مرر|LEM:مَرَّة|FD|ACC",
    "18:18:12:1": "ROOT:ذرع|LEM:ذِراع|MD|ACC",
    "18:32:7:1": "ROOT:جنن|LEM:جَنَّة|FD|ACC",
    "18:33:2:2": "ROOT:جنن|LEM:جَنَّة|FD|GEN",
    "18:42:5:1": "ROOT:كفف|LEM:كَفَّي|MD",
    "18:82:5:1": "ROOT:يتم|LEM:يَتِيم|MD|ADJ|GEN",
    "18:93:5:2": "ROOT:سدد|LEM:سَدّ|MD|GEN",
    "18:96:8:2": "ROOT:صدف|LEM:صَدَفَيْن|MD|GEN",
    "23:27:17:1": "ROOT:زوج|LEM:زَوْج|MD|ACC",
    "23:27:18:1": "ROOT:ثني|LEM:اثْنَيْن|MD|ACC",
    "25:53:4:2": "ROOT:بحر|LEM:بَحْر|MD",
    "27:61:13:2": "ROOT:بحر|LEM:بَحْر|MD",
    "28:15:10:1": "ROOT:رجل|LEM:رَجُل|MD|ACC",
    "28:23:14:1": "ROOT:مرأ|LEM:امْرَأَت|FD|ACC",
    "28:28:6:2": "ROOT:أجل|LEM:أَجَل|MD|GEN",
    "28:54:4:1": "ROOT:مرر|LEM:مَرَّة|FD|ACC",
    "33:30:11:1": "ROOT:ضعف|LEM:ضِعْف|MD|ADJ|ACC",
    "33:31:10:1": "ROOT:مرر|LEM:مَرَّة|FD|ACC",
    "33:68:3:1": "ROOT:ضعف|LEM:ضِعْف|MD|ACC",
    "34:12:16:1": "ROOT:يدي|LEM:يَد|FD|GEN",
    "34:16:8:1": "ROOT:جنن|LEM:جَنَّة|FD|ACC",
    "34:31:11:1": "ROOT:يدي|LEM:يَد|FD|GEN",
    "35:31:11:1": "ROOT:يدي|LEM:يَد|FD|GEN",
    "36:14:4:1": "ROOT:ثني|LEM:اثْنَيْن|MD|ACC",
    "40:11:4:1": "ROOT:ثني|LEM:اثْنَتَيْن|FD|ACC",
    "40:11:6:1": "ROOT:ثني|LEM:اثْنَتَيْن|FD|ACC",
    "41:42:6:1": "ROOT:يدي|LEM:يَد|FD|GEN",
    "43:38:9:2": "ROOT:شرق|LEM:مَشْرِق|MD|GEN",
    "46:21:13:1": "ROOT:يدي|LEM:يَد|FD|GEN",
    "46:30:13:1": "ROOT:يدي|LEM:يَد|FD|GEN",
    "51:49:5:1": "ROOT:زوج|LEM:زَوْج|MD|ACC",
    "53:9:3:1": "ROOT:قوس|LEM:قَوْسَيْن|MD|GEN",
    "53:45:3:2": "ROOT:زوج|LEM:زَوْج|MD|ACC",
    "55:17:2:2": "ROOT:شرق|LEM:مَشْرِق|MD|GEN",
    "55:17:4:2": "ROOT:غرب|LEM:مَغْرِب|MD|GEN",
    "57:28:9:1": "ROOT:كفل|LEM:كِفْل|MD|ACC",
    "7:160:18:1": "ROOT:ثني|LEM:اثْنَتَيْن|FD|NOM",
    "9:10:10:2": "ROOT:عدو|LEM:مُعْتَدي|MP|NOM",
    "49:9:2:1": "ROOT:طوف|LEM:طائِفَة|FD|NOM",
    "23:50:9:1": "LEM:ذُو|FS|GEN",
    "51:7:2:1": "LEM:ذُو|FS|GEN",
    "18:18:6:1": "LEM:ذُو|FS|ACC",
    "18:18:8:2": "LEM:ذُو|FS|ACC",
    "27:60:13:1": "LEM:ذُو|FS|ACC",
    "26:19:2:1": "VN|VF:1|ROOT:فعل|LEM:فَعْلَت|ACC",
    "26:198:5:2": "ROOT:عجم|LEM:أَعْجَمِين|M|GEN",
    "69:25:10:1": [("كِتَٰبِ", "N", "ROOT:كتب|LEM:كِتاب|M|ACC"), ("يَهْ", "N", "PRON|SUFF|1S")],
    "69:25:10:2": [],
    "55:12:4:3": "ROOT:روح|LEM:رَيْحان|M|NOM",
    "15:2:1:1": [("رُّبَ", "P", "P|LEM:رُب")],
    "3:26:2:1": "PN|ROOT:أله|LEM:اللَّهُمَّ|MUNADA",
    "5:114:5:1": "PN|ROOT:أله|LEM:اللَّهُمَّ|MUNADA",
    "8:32:3:1": "PN|ROOT:أله|LEM:اللَّهُمَّ|MUNADA",
    "10:10:4:1": "PN|ROOT:أله|LEM:اللَّهُمَّ|MUNADA",
    "39:46:2:1": "PN|ROOT:أله|LEM:اللَّهُمَّ|MUNADA",
    "7:77:8:2": "PN|ROOT:صلح|LEM:صالِح|MUNADA",
    "7:88:8:2": "PN|LEM:شُعَيْب|MUNADA",
    "7:104:3:2": "PN|LEM:فِرْعَوْن|M|MUNADA",
    "5:110:4:2": "PN|LEM:عِيسَى|MUNADA",
    "5:112:4:2": "PN|LEM:عِيسَى|MUNADA",
    "5:116:4:2": "PN|LEM:عِيسَى|MUNADA",
    "34:10:6:2": "ROOT:جبل|LEM:جَبَل|MP|MUNADA_NM",
    # chapter 48 checks against Darwish
    "2:132:12:2": "PRO|LEM:لا",
    "2:282:15:2": "PRO|LEM:لا",
    "12:90:15:1": "COND|LEM:مَن",
    # يُظْلَمُونَ / تُظْلَمُونَ keep their nun, so they are not jussive (Ibn Aqil 9904/78)
    "2:272:28:1": "IMPF|VF:1|PASS|ROOT:ظلم|LEM:ظَلَمَ|2MP|MOOD:IND",
    "2:279:17:1": "IMPF|VF:1|PASS|ROOT:ظلم|LEM:ظَلَمَ|2MP|MOOD:IND",
    "2:281:15:1": "IMPF|VF:1|PASS|ROOT:ظلم|LEM:ظَلَمَ|3MP|MOOD:IND",
    "3:25:15:1": "IMPF|VF:1|PASS|ROOT:ظلم|LEM:ظَلَمَ|3MP|MOOD:IND",
    "3:161:21:1": "IMPF|VF:1|PASS|ROOT:ظلم|LEM:ظَلَمَ|3MP|MOOD:IND",
    "4:49:13:1": "IMPF|VF:1|PASS|ROOT:ظلم|LEM:ظَلَمَ|3MP|MOOD:IND",
    "4:77:47:1": "IMPF|VF:1|PASS|ROOT:ظلم|LEM:ظَلَمَ|2MP|MOOD:IND",
    "4:124:15:1": "IMPF|VF:1|PASS|ROOT:ظلم|LEM:ظَلَمَ|3MP|MOOD:IND",
    "6:160:16:1": "IMPF|VF:1|PASS|ROOT:ظلم|LEM:ظَلَمَ|3MP|MOOD:IND",
    "8:60:33:1": "IMPF|VF:1|PASS|ROOT:ظلم|LEM:ظَلَمَ|2MP|MOOD:IND",
    "10:47:12:1": "IMPF|VF:1|PASS|ROOT:ظلم|LEM:ظَلَمَ|3MP|MOOD:IND",
    "10:54:21:1": "IMPF|VF:1|PASS|ROOT:ظلم|LEM:ظَلَمَ|3MP|MOOD:IND",
    "16:111:15:1": "IMPF|VF:1|PASS|ROOT:ظلم|LEM:ظَلَمَ|3MP|MOOD:IND",
    "17:71:14:1": "IMPF|VF:1|PASS|ROOT:ظلم|LEM:ظَلَمَ|3MP|MOOD:IND",
    "23:62:12:1": "IMPF|VF:1|PASS|ROOT:ظلم|LEM:ظَلَمَ|3MP|MOOD:IND",
    "39:69:15:1": "IMPF|VF:1|PASS|ROOT:ظلم|LEM:ظَلَمَ|3MP|MOOD:IND",
    "45:22:13:1": "IMPF|VF:1|PASS|ROOT:ظلم|LEM:ظَلَمَ|3MP|MOOD:IND",
    "46:19:9:1": "IMPF|VF:1|PASS|ROOT:ظلم|LEM:ظَلَمَ|3MP|MOOD:IND",
    # weak-final verbs the data marks jussive with no jazim present
    "2:87:22:1": "IMPF|VF:1|ROOT:هوي|LEM:هَوَى|3FS|MOOD:IND",
    "5:70:14:1": "IMPF|VF:1|ROOT:هوي|LEM:هَوَى|3FS|MOOD:IND",
    "20:107:2:1": "IMPF|VF:1|ROOT:رأي|LEM:رَأَى|2MS|MOOD:IND",
    "36:78:8:1": "IMPF|VF:4|ROOT:حيي|LEM:أَحْيا|3MS|MOOD:IND",
    "3:102:7:1": "VN|VF:1|ROOT:وقي|LEM:تُقاة|FS|GEN",  # masdar, as the data tags 3:28 (Darwish 2163/574)
    # chapter 32 conflicts (Darwish)
    "4:95:6:1": "ROOT:غير|LEM:غَيْر|M|NOM",
    "21:22:5:1": "GHAYR|LEM:إِلّا",
    "44:56:7:2": "ROOT:أول|LEM:أَوَّل|F|ACC",
    "2:3:6:1": "CONJ|PREF|LEM:و",
    "2:4:10:1": "CONJ|PREF|LEM:و",
    # لا checked against Darwish (.work/gr/case/la_fixes.tsv) and verb moods next to it
    "2:102:33:2": "PRO|LEM:لا",
    "2:147:4:2": "PRO|LEM:لا",
    "2:282:72:2": "PRO|LEM:لا",
    "3:102:8:2": "PRO|LEM:لا",
    "3:102:9:1": "IMPF|VF:1|ROOT:موت|LEM:ماتَ|2MP|MOOD:JUS",
    "3:176:1:2": "PRO|LEM:لا",
    "3:180:1:2": "PRO|LEM:لا",
    "3:188:1:1": "PRO|LEM:لا",
    "4:105:12:2": "PRO|LEM:لا",
    "4:107:1:2": "PRO|LEM:لا",
    "5:26:10:2": "PRO|LEM:لا",
    "6:14:21:2": "PRO|LEM:لا",
    "6:35:25:2": "PRO|LEM:لا",
    "6:114:20:2": "PRO|LEM:لا",
    "7:27:3:1": "PRO|LEM:لا",
    "7:150:35:2": "PRO|LEM:لا",
    "7:169:25:1": "NEG|ALT_PRO|LEM:لا",
    "7:169:26:1": "IMPF|VF:1|ROOT:قول|LEM:قالَ|3MP",
    "8:25:3:1": "NEG|ALT_PRO|LEM:لا",
    "8:59:1:2": "PRO|LEM:لا",
    "9:28:7:2": "PRO|LEM:لا",
    "9:49:6:2": "PRO|LEM:لا",
    "9:80:4:1": "PRO|LEM:لا",
    "9:84:1:2": "PRO|LEM:لا",
    "9:120:14:2": "NEG|ALT_PRO|LEM:لا",
    "9:120:15:1": "IMPF|VF:1|ROOT:رغب|LEM:يَرْغَبُ|3MP",
    "10:65:1:2": "PRO|LEM:لا",
    "10:71:24:1": "PRO|LEM:لا",
    "10:88:24:2": "NEG|ALT_PRO|LEM:لا",
    "10:88:25:1": "IMPF|VF:4|ROOT:أمن|LEM:آمَنَ|3MP",
    "10:94:19:2": "PRO|LEM:لا",
    "11:17:26:2": "PRO|LEM:لا",
    "11:36:13:2": "PRO|LEM:لا",
    "11:46:11:2": "PRO|LEM:لا",
    "11:81:14:2": "PRO|LEM:لا",
    "11:89:2:1": "PRO|LEM:لا",
    "14:42:1:2": "PRO|LEM:لا",
    "14:47:1:2": "PRO|LEM:لا",
    "15:65:8:2": "PRO|LEM:لا",
    "15:88:1:1": "PRO|LEM:لا",
    "16:127:6:2": "PRO|LEM:لا",
    "17:22:1:1": "PRO|LEM:لا",
    "17:26:8:2": "PRO|LEM:لا",
    "17:29:1:2": "PRO|LEM:لا",
    "17:33:16:2": "PRO|LEM:لا",
    "17:36:1:2": "PRO|LEM:لا",
    "17:37:1:2": "PRO|LEM:لا",
    "17:110:13:2": "PRO|LEM:لا",
    "18:19:35:2": "PRO|LEM:لا",
    "18:70:4:2": "PRO|LEM:لا",
    "18:76:7:2": "PRO|LEM:لا",
    "18:110:20:2": "PRO|LEM:لا",
    "20:117:8:2": "PRO|LEM:لا",
    "21:89:6:1": "PRO|LEM:لا",
    "22:67:7:2": "PRO|LEM:لا",
    "23:27:26:2": "PRO|LEM:لا",
    "25:52:1:2": "PRO|LEM:لا",
    "26:213:1:2": "PRO|LEM:لا",
    "27:18:13:1": "PRO|LEM:لا",
    "27:70:1:2": "PRO|LEM:لا",
    "28:76:23:1": "PRO|LEM:لا",
    "28:86:12:2": "PRO|LEM:لا",
    "28:87:1:2": "PRO|LEM:لا",
    "28:87:2:1": "IMPF|VF:1|ROOT:صدد|LEM:صَدَّ|3MP|MOOD:JUS",
    "28:87:13:2": "PRO|LEM:لا",
    "28:88:1:2": "PRO|LEM:لا",
    "29:8:14:2": "PRO|LEM:لا",
    "30:60:6:2": "PRO|LEM:لا",
    "31:23:3:2": "PRO|LEM:لا",
    "35:8:16:2": "PRO|LEM:لا",
    "38:26:11:2": "PRO|LEM:لا",
    "40:4:9:2": "PRO|LEM:لا",
    "43:61:4:2": "PRO|LEM:لا",
    "43:61:5:1": "IMPF|VF:8|ROOT:مري|LEM:يَمْتَرُ|2MP|MOOD:JUS",
    "43:62:1:2": "PRO|LEM:لا",
    "45:18:8:2": "PRO|LEM:لا",
    "46:35:8:2": "PRO|LEM:لا",
    "51:59:8:2": "PRO|LEM:لا",
    "59:10:13:2": "PRO|LEM:لا",
    "71:23:2:1": "PRO|LEM:لا",
    "71:23:3:1": "IMPF|VF:1|ROOT:وذر|LEM:يَذَرَ|2MP|MOOD:JUS",
    "21:47:7:1": "IMPF|VF:1|PASS|ROOT:ظلم|LEM:ظَلَمَ|3FS|MOOD:IND",
    "36:54:3:1": "IMPF|VF:1|PASS|ROOT:ظلم|LEM:ظَلَمَ|3FS|MOOD:IND",
    "5:106:45:1": "IMPF|VF:1|ROOT:كتم|LEM:كَتَمَ|1P|MOOD:IND",
    "36:23:15:1": "IMPF|VF:4|ROOT:نقذ|LEM:أَنقَذَ|3MP|MOOD:IND",
    "4:3:28:1": "IMPF|VF:1|ROOT:عول|LEM:تَعُولُ|2MP|MOOD:SUBJ",
    "26:3:5:1": "IMPF|VF:1|ROOT:كون|LEM:كانَ|FAM:كَان|3MP|MOOD:SUBJ",
    "4:65:12:1": "IMPF|VF:1|ROOT:وجد|LEM:وَجَدَ|3MP|MOOD:SUBJ",
    # verbs the data tags منصوب, checked against Darwish (.work/gr/case/subj_fixes.tsv)
    "4:108:14:1": "IMPF|VF:1|ROOT:رضو|LEM:رَضِيَ|3MS",
    "4:127:9:1": "IMPF|VF:1|PASS|ROOT:تلو|LEM:تَلَى|3MS",
    "6:160:11:1": "IMPF|VF:1|PASS|ROOT:جزي|LEM:جَزَى|3MS",
    "9:32:7:2": "IMPF|VF:1|ROOT:أبي|LEM:أَبَى|3MS",
    "9:50:14:2": "IMPF|VF:5|ROOT:ولي|LEM:تَوَلَّى|3MP",
    "9:94:17:3": "IMPF|VF:1|ROOT:رأي|LEM:رَأَى|3MS",
    "9:105:3:3": "IMPF|VF:1|ROOT:رأي|LEM:رَأَى|3MS",
    "9:127:10:1": "IMPF|VF:1|ROOT:رأي|LEM:رَأَى|3MS",
    "10:104:21:1": "IMPF|VF:5|ROOT:وفي|LEM:تَوَفَّى|3MS",
    "10:109:3:1": "IMPF|VF:4|PASS|ROOT:وحي|LEM:أَوْحَى|3MS",
    "11:12:5:1": "IMPF|VF:4|PASS|ROOT:وحي|LEM:أَوْحَى|3MS",
    "11:27:8:1": "IMPF|VF:1|ROOT:رأي|LEM:رَأَى|1P",
    "11:27:13:1": "IMPF|VF:1|ROOT:رأي|LEM:رَأَى|1P",
    "12:109:16:2": "IMPF|VF:1|ROOT:نظر|LEM:نَظَرَ|3MP",
    "12:111:11:1": "IMPF|VF:8|PASS|ROOT:فري|LEM:افْتَرَى|3MS",
    "14:38:9:1": "IMPF|VF:1|ROOT:خفي|LEM:يَخْفَى|3MS",
    "16:59:1:1": "IMPF|VF:6|ROOT:وري|LEM:تَوارَتْ|3MS",
    "16:70:4:1": "IMPF|VF:5|ROOT:وفي|LEM:تَوَفَّى|3MS",
    "16:90:9:2": "IMPF|VF:1|ROOT:نهي|LEM:نَهَى|3MS",
    "17:13:12:1": "IMPF|VF:1|ROOT:لقي|LEM:لَقُ|3MS",
    "17:18:16:1": "IMPF|VF:1|ROOT:صلي|LEM:يَصْلَى|3MS",
    "17:53:3:1": "IMPF|VF:1|ROOT:قول|LEM:قالَ|3MP|MOOD:JUS",
    "18:20:7:1": "IMPF|VF:4|ROOT:عود|LEM:أُعِيدُ|3MP",
    "22:30:16:1": "IMPF|VF:1|PASS|ROOT:تلو|LEM:تَلَى|3MS",
    "23:37:7:2": "IMPF|VF:1|ROOT:حيي|LEM:حَىَّ|1P",
    "24:40:23:1": "IMPF|VF:1|ROOT:رأي|LEM:رَأَى|3MS",
    "24:47:7:1": "IMPF|VF:5|ROOT:ولي|LEM:تَوَلَّى|3MS|MOOD:IND",
    "26:37:1:1": "IMPF|VF:1|ROOT:أتي|LEM:أَتَى|3MP|MOOD:JUS",
    "26:218:2:1": "IMPF|VF:1|ROOT:رأي|LEM:رَأَى|3MS",
    "28:20:6:1": "IMPF|VF:1|ROOT:سعي|LEM:سَعَى|3MS",
    "28:57:14:1": "IMPF|VF:1|PASS|ROOT:جبي|LEM:يُجْبَى|3MS",
    "28:80:14:1": "IMPF|VF:2|PASS|ROOT:لقي|LEM:لَقَّى|3MS",
    "28:84:11:1": "IMPF|VF:1|PASS|ROOT:جزي|LEM:جَزَى|3MS",
    "30:9:5:2": "IMPF|VF:1|ROOT:نظر|LEM:نَظَرَ|3MP",
    "32:11:2:1": "IMPF|VF:5|ROOT:وفي|LEM:تَوَفَّى|3MS",
    "33:2:3:1": "IMPF|VF:4|PASS|ROOT:وحي|LEM:أَوْحَى|3MS",
    "33:34:3:1": "IMPF|VF:1|PASS|ROOT:تلو|LEM:تَلَى|3MS",
    "34:6:1:2": "IMPF|VF:1|ROOT:رأي|LEM:رَأَى|3MS",
    "35:36:7:1": "IMPF|VF:1|PASS|ROOT:قضي|LEM:قَضَى|3MS",
    "35:44:5:2": "IMPF|VF:1|ROOT:نظر|LEM:نَظَرَ|3MP|MOOD:JUS",
    "36:20:6:1": "IMPF|VF:1|ROOT:سعي|LEM:سَعَى|3MS",
    "39:7:8:1": "IMPF|VF:1|ROOT:رضو|LEM:رَضِيَ|3MS",
    "39:42:2:1": "IMPF|VF:5|ROOT:وفي|LEM:تَوَفَّى|3MS",
    "40:16:5:1": "IMPF|VF:1|ROOT:خفي|LEM:يَخْفَى|3MS",
    "40:40:5:1": "IMPF|VF:1|PASS|ROOT:جزي|LEM:جَزَى|3MS",
    "41:35:2:1": "IMPF|VF:2|PASS|ROOT:لقي|LEM:لَقَّى|3MS",
    "41:35:7:1": "IMPF|VF:2|PASS|ROOT:لقي|LEM:لَقَّى|3MS",
    "43:83:2:1": "IMPF|VF:1|ROOT:خوض|LEM:خاضُ|3MP|MOOD:JUS",
    "43:83:3:2": "IMPF|VF:1|ROOT:لعب|LEM:يَلْعَبْ|3MP|MOOD:JUS",
    "45:14:4:1": "IMPF|VF:1|ROOT:غفر|LEM:غَفَرَ|3MP|MOOD:JUS",
    "45:24:8:2": "IMPF|VF:1|ROOT:حيي|LEM:حَىَّ|1P",
    "45:34:3:1": "IMPF|VF:1|ROOT:نسي|LEM:نَسِيَ|1P",
    "46:25:8:1": "IMPF|VF:1|PASS|ROOT:رأي|LEM:رَأَى|3MS",
    "50:17:2:1": "IMPF|VF:5|ROOT:لقي|LEM:تَلَقَّى|3MS",
    "52:44:7:1": "IMPF|VF:1|ROOT:قول|LEM:قالَ|3MP",
    "53:12:4:1": "IMPF|VF:1|ROOT:رأي|LEM:رَأَى|3MS",
    "53:35:5:1": "IMPF|VF:1|ROOT:رأي|LEM:رَأَى|3MS",
    "53:41:2:1": "IMPF|VF:1|PASS|ROOT:جزي|LEM:جَزَى|3MS",
    "55:27:1:2": "IMPF|VF:1|ROOT:بقي|LEM:بَقِيَ|3MS|MOOD:IND",
    "57:16:15:1": "IMPF|VF:1|ROOT:كون|LEM:كانَ|FAM:كَان|3MP",
    "62:3:4:1": "IMPF|VF:1|ROOT:لحق|LEM:يَلْحَقُ|3MP|MOOD:JUS",
    # tense and person errors (.work/gr/case: prefix and gloss scans, checked in Darwish, Jami, Raghib)
    "9:75:6:1": "PERF|VF:4|ROOT:أتي|LEM:آتَى|3MS",
    "26:61:2:1": "PERF|VF:6|ROOT:رأي|LEM:تَراءَتِ|3MS",
    "9:74:20:1": "PERF|VF:4|ROOT:غني|LEM:أَغْنَى|3MS",
    "4:105:10:1": "PERF|VF:4|ROOT:رأي|LEM:أَرَيْ|3MS",
    "7:189:13:1": "PERF|VF:5|ROOT:غشو|LEM:تَغَشَّى|3MS",
    "7:190:2:1": "PERF|VF:4|ROOT:أتي|LEM:آتَى|3MS",
    "7:190:8:1": "PERF|VF:4|ROOT:أتي|LEM:آتَى|3MS",
    "59:7:29:1": "PERF|VF:1|ROOT:نهي|LEM:نَهَى|3MS",
    "79:32:2:1": "PERF|VF:4|ROOT:رسو|LEM:أَرْسَى|3MS",
    "7:17:2:2": [('ءَاتِيَ', 'V', 'IMPF|VF:1|ROOT:أتي|LEM:أَتَى|1S|MOOD:IND'), ('نَّ', 'P', 'EMPH|SUFF|LEM:ن')],
    "69:25:9:1": "IMPF|VF:4|PASS|ROOT:أتي|LEM:آتَى|1S|MOOD:JUS",
    "12:101:18:1": "IMPV|VF:5|ROOT:وفي|LEM:تَوَفَّى|2MS",
    # second منصوب list (.work/gr/case/subj_fixes2.tsv)
    "3:5:4:1": "IMPF|VF:1|ROOT:خفي|LEM:يَخْفَى|3MS",
    "3:23:16:1": "IMPF|VF:5|ROOT:ولي|LEM:تَوَلَّى|3MS|MOOD:IND",
    "6:50:20:1": "IMPF|VF:4|PASS|ROOT:وحي|LEM:أَوْحَى|3MS",
    "7:203:12:1": "IMPF|VF:4|PASS|ROOT:وحي|LEM:أَوْحَى|3MS",
    "9:96:11:1": "IMPF|VF:1|ROOT:رضو|LEM:رَضِيَ|3MS",
    "10:15:30:1": "IMPF|VF:4|PASS|ROOT:وحي|LEM:أَوْحَى|3MS",
    "11:84:19:1": "IMPF|VF:1|ROOT:رأي|LEM:رَأَى|1S",
    "11:88:20:1": "IMPF|VF:1|ROOT:نهي|LEM:نَهَى|1S",
    "11:91:9:2": "IMPF|VF:1|ROOT:رأي|LEM:رَأَى|1P",
    "12:36:8:1": "IMPF|VF:1|ROOT:رأي|LEM:رَأَى|1S",
    "12:36:14:1": "IMPF|VF:1|ROOT:رأي|LEM:رَأَى|1S",
    "12:36:25:1": "IMPF|VF:1|ROOT:رأي|LEM:رَأَى|1P",
    "12:78:13:1": "IMPF|VF:1|ROOT:رأي|LEM:رَأَى|1P",
    "17:107:14:1": "IMPF|VF:1|PASS|ROOT:تلو|LEM:تَلَى|3MS",
    "18:110:6:1": "IMPF|VF:4|PASS|ROOT:وحي|LEM:أَوْحَى|3MS",
    "28:53:2:1": "IMPF|VF:1|PASS|ROOT:تلو|LEM:تَلَى|3MS",
    "29:51:7:1": "IMPF|VF:1|PASS|ROOT:تلو|LEM:تَلَى|3MS",
    "35:28:9:1": "IMPF|VF:1|ROOT:خشي|LEM:خَشِيَ|3MS",
    "38:70:2:1": "IMPF|VF:4|PASS|ROOT:وحي|LEM:أَوْحَى|3MS",
    "39:10:17:1": "IMPF|VF:2|PASS|ROOT:وفي|LEM:وَفَّى|3MS",
    "40:67:23:1": "IMPF|VF:5|PASS|ROOT:وفي|LEM:تَوَفَّى|3MS",
    "41:6:6:1": "IMPF|VF:4|PASS|ROOT:وحي|LEM:أَوْحَى|3MS",
    "46:9:18:1": "IMPF|VF:4|PASS|ROOT:وحي|LEM:أَوْحَى|3MS",
    "53:4:5:1": "IMPF|VF:4|PASS|ROOT:وحي|LEM:أَوْحَى|3MS",
    "53:26:18:2": "IMPF|VF:1|ROOT:رضو|LEM:رَضِيَ|3MS",
    # 3FS verbs checked for person in Darwish (.work/gr/case/f3s_a.tsv, f3s_b.tsv)
    "4:105:13:1": "IMPF|VF:1|ROOT:كون|LEM:كانَ|FAM:كَان|2MS|MOOD:JUS",
    "4:113:28:1": "IMPF|VF:1|ROOT:علم|LEM:عَلِمَ|MOOD:IND",
    "7:23:9:2": "IMPF|VF:1|ROOT:رحم|LEM:رَحِمَ|2MS|MOOD:JUS",
    "7:150:32:1": "IMPF|VF:4|ROOT:شمت|LEM:تُشْمِتْ|2MS|MOOD:JUS",
    "9:49:7:1": "IMPF|VF:1|ROOT:فتن|LEM:فَتَنُ|MOOD:JUS",
    "9:84:2:1": "IMPF|VF:2|ROOT:صلو|LEM:صَلَّى|2MS|MOOD:JUS",
    "9:103:5:1": "IMPF|VF:2|ROOT:طهر|LEM:طَهَّرَ|MOOD:IND",
    "9:103:6:2": "IMPF|VF:2|ROOT:زكو|LEM:زَكَّى|MOOD:IND",
    "10:42:6:1": "IMPF|VF:4|ROOT:سمع|LEM:أَسْمَعَ|2MS|MOOD:IND",
    "10:43:6:1": "IMPF|VF:1|ROOT:هدي|LEM:هَدَى|2MS|MOOD:IND",
    "10:78:3:2": "IMPF|VF:1|ROOT:لفت|LEM:تَلْفِتَ|MOOD:SUBJ",
    "10:94:20:1": "IMPF|VF:1|ROOT:كون|LEM:كانَ|FAM:كَان|2MS|MOOD:IND",
    "10:95:2:1": "IMPF|VF:1|ROOT:كون|LEM:كانَ|FAM:كَان|2MS|MOOD:IND",
    "10:99:11:1": "IMPF|VF:4|ROOT:كره|LEM:أُكْرِهَ|2MS|MOOD:IND",
    "11:17:27:1": "IMPF|VF:1|ROOT:كون|LEM:كانَ|FAM:كَان|2MS|MOOD:JUS",
    "11:36:14:1": "IMPF|VF:8|ROOT:بأس|LEM:تَبْتَئِسْ|MOOD:JUS",
    "11:46:12:1": "IMPF|VF:1|ROOT:سأل|LEM:سَأَلَ|2MS|MOOD:JUS",
    "11:49:9:1": "IMPF|VF:1|ROOT:علم|LEM:عَلِمَ|2MS|MOOD:IND",
    "16:127:7:1": "IMPF|VF:1|ROOT:حزن|LEM:يَحْزُن|MOOD:JUS",
    "20:131:2:1": "IMPF|VF:1|ROOT:مدد|LEM:مَدَّ|2MS|MOOD:JUS",
    "21:89:7:1": "IMPF|VF:1|ROOT:وذر|LEM:يَذَرَ|2MS|MOOD:JUS",
    "23:27:27:1": "IMPF|VF:3|ROOT:خطب|LEM:خاطَبَ|2MS|MOOD:JUS",
    "25:45:2:1": "IMPF|VF:1|ROOT:رأي|LEM:رَأَى|MOOD:JUS",
    "25:52:2:1": "IMPF|VF:4|ROOT:طوع|LEM:أَطاعَ|2MS|MOOD:JUS",
    "26:87:2:1": "IMPF|VF:4|ROOT:خزي|LEM:أَخْزَيْ|MOOD:JUS",
    "26:213:2:1": "IMPF|VF:1|ROOT:دعو|LEM:دَعا|2MS|MOOD:JUS",
    "27:70:2:1": "IMPF|VF:1|ROOT:حزن|LEM:يَحْزُن|2MS|MOOD:JUS",
    "27:80:3:1": "IMPF|VF:4|ROOT:سمع|LEM:أَسْمَعَ|2MS|MOOD:IND",
    "27:88:3:1": "IMPF|VF:1|ROOT:حسب|LEM:حَسِبَ|MOOD:IND",
    "28:19:14:1": "IMPF|VF:1|ROOT:قتل|LEM:قَتَلَ|MOOD:SUBJ",
    "28:45:13:1": "IMPF|VF:1|ROOT:تلو|LEM:تَلَى|2MS|MOOD:IND",
    "28:56:3:1": "IMPF|VF:1|ROOT:هدي|LEM:هَدَى|2MS|MOOD:IND",
    "28:76:24:1": "IMPF|VF:1|ROOT:فرح|LEM:فَرِحَ|2MS|MOOD:JUS",
    "28:86:3:1": "IMPF|VF:1|ROOT:رجو|LEM:يَرْجُوا۟|2MS|MOOD:IND",
    "28:86:13:1": "IMPF|VF:1|ROOT:كون|LEM:كانَ|FAM:كَان|2MS|MOOD:IND",
    "28:87:14:1": "IMPF|VF:1|ROOT:كون|LEM:كانَ|FAM:كَان|2MS|MOOD:IND",
    "28:88:2:1": "IMPF|VF:1|ROOT:دعو|LEM:دَعا|2MS|MOOD:JUS",
    "29:8:15:1": "IMPF|VF:4|ROOT:طوع|LEM:أَطاعَ|2MS|MOOD:JUS",
    "29:48:3:1": "IMPF|VF:1|ROOT:تلو|LEM:تَلَى|2MS|MOOD:IND",
    "33:37:20:2": "IMPF|VF:1|ROOT:خشي|LEM:خَشِيَ|2MS|MOOD:IND",
    "36:10:6:1": "IMPF|VF:4|ROOT:نذر|LEM:أَنذَرَ|2MS|MOOD:JUS",
    "37:56:5:2": "IMPF|VF:4|ROOT:ردي|LEM:أَرْدَى|2MS|MOOD:IND",
    "38:22:19:1": "IMPF|VF:4|ROOT:شطط|LEM:تُشْطِطْ|MOOD:JUS",
    "39:19:7:1": "IMPF|VF:4|ROOT:نقذ|LEM:أَنقَذَ|2MS|MOOD:IND",
    "39:46:10:1": "IMPF|VF:1|ROOT:حكم|LEM:حَكَمَ|2MS|MOOD:IND",
    "41:39:4:1": "IMPF|VF:1|ROOT:رأي|LEM:رَأَى|2MS|MOOD:IND",
    "42:7:11:2": "IMPF|VF:4|ROOT:نذر|LEM:أَنذَرَ|2MS|MOOD:SUBJ",
    "2:233:22:1": "PRO|LEM:لا",  # لَا تُضَارَّ: la nahiya, verb jussive (Darwish 2163/344)
    "2:233:23:1": "IMPF|VF:3|PASS|ROOT:ضرر|LEM:يُضارَّ|3FS|MOOD:JUS",
    "2:282:111:1": "CONJ|PREF|LEM:و",  # Darwish: الواو عاطفة
    "2:282:111:2": "PRO|LEM:لا",  # وَلَا يُضَارَّ: la nahiya, verb jussive (Darwish 2163/436)
    "2:282:112:1": "IMPF|VF:3|PASS|ROOT:ضرر|LEM:يُضارَّ|3MS|MOOD:JUS",
}
MANUAL_OVERRIDES = dict(MORPH_OVERRIDES)

# Generated corrections (data/corrections/*.json): each entry carries its own Darwish quote, which
# build_wbw.py validates and shows on the word. A hand-written entry above always wins.
CORRECTIONS_DIR = os.path.join(ROOT, "data", "corrections")


def generated_corrections():
    import json
    out = []
    if os.path.isdir(CORRECTIONS_DIR):
        for name in sorted(os.listdir(CORRECTIONS_DIR)):
            if name.endswith(".json"):
                with open(os.path.join(CORRECTIONS_DIR, name), encoding="utf-8") as f:
                    out.extend(json.load(f))
    return out


for _e in generated_corrections():
    MORPH_OVERRIDES.setdefault(_e["seg"], _e["feats"])


@lru_cache(maxsize=None)
def load_morphology():
    """Return {(sura, aya, word): [(form, tag, features), ...]} from the Quranic Arabic Corpus."""
    out = {}
    with open(os.path.join(RAW, "corpus", "quran-morphology.txt"), encoding="utf-8") as f:
        for line in f:
            parts = line.rstrip("\n").split("\t")
            if len(parts) != 4:
                continue
            loc, form, tag, feats = parts
            fix = MORPH_OVERRIDES.get(loc, feats)
            s, a, w, _seg = (int(x) for x in loc.split(":"))
            if isinstance(fix, list):  # (form, features) or (form, tag, features) segments replacing this one
                for item in fix:
                    f, tg, ft = item if len(item) == 3 else (item[0], tag, item[1])
                    out.setdefault((s, a, w), []).append((f, tg, ft))
                continue
            form, feats = fix if isinstance(fix, tuple) else (form, fix)
            out.setdefault((s, a, w), []).append((form, tag, feats))
    return out


SURA_NAMES_AR = """الفاتحة البقرة آل_عمران النساء المائدة الأنعام الأعراف الأنفال التوبة يونس هود يوسف الرعد إبراهيم الحجر النحل الإسراء الكهف مريم طه الأنبياء الحج المؤمنون النور الفرقان الشعراء النمل القصص العنكبوت الروم لقمان السجدة الأحزاب سبأ فاطر يس الصافات ص الزمر غافر فصلت الشورى الزخرف الدخان الجاثية الأحقاف محمد الفتح الحجرات ق الذاريات الطور النجم القمر الرحمن الواقعة الحديد المجادلة الحشر الممتحنة الصف الجمعة المنافقون التغابن الطلاق التحريم الملك القلم الحاقة المعارج نوح الجن المزمل المدثر القيامة الإنسان المرسلات النبأ النازعات عبس التكوير الانفطار المطففين الانشقاق البروج الطارق الأعلى الغاشية الفجر البلد الشمس الليل الضحى الشرح التين العلق القدر البينة الزلزلة العاديات القارعة التكاثر العصر الهمزة الفيل قريش الماعون الكوثر الكافرون النصر المسد الإخلاص الفلق الناس""".split()
SURA_NAMES_AR = [n.replace("_", " ") for n in SURA_NAMES_AR]
assert len(SURA_NAMES_AR) == 114
