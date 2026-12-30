"""Automated full-Quran statistical analysis of five German Quran translations."""

import argparse
import difflib
import json
import re
import sys
import unicodedata
from collections import Counter
from pathlib import Path

from build_sample import ROOT, TRANSLATIONS, load_translation

FOOTNOTE_SEP = " [حاشية: "
INLINE_NOTE_RE = re.compile(r"\s*\[\d+\]")
WORD_RE = re.compile(r"[^\W_]+(?:[-'’][^\W_]+)*", re.UNICODE)
SIM_WORD_RE = re.compile(r"[a-zäöü0-9]+")
ABBREV_RE = re.compile(
    r"\b(?:z\.\s*B\.|d\.\s*h\.|u\.\s*a\.|bzw\.|usw\.|vgl\.|Nr\.|arab\.)"
)
SENT_SPLIT_RE = re.compile(r"[.!?]+")

DASS_OLD_RE = re.compile(r"\bdaß\b", re.IGNORECASE)
DASS_NEW_RE = re.compile(r"\bdass\b", re.IGNORECASE)
COMMA_QUOTE_RE = re.compile(r"(?:^|\s),[A-ZÄÖÜ]")

OCR_L_FOR_I_RE = re.compile(r"\b(l[bcdfghjklmnpqrstvwxzß][A-Za-zÄÖÜäöüß']*)\b")
OCR_I_FOR_L_RE = re.compile(r"\b([A-ZÄÖÜ]I[a-zäöüß-]*)\b")
OCR_DIGIT_WORD_RE = re.compile(
    r"\b(?:[A-Za-zÄÖÜäöüß]+[0-9]+[A-Za-zÄÖÜäöüß]*|[0-9]+[A-Za-zÄÖÜäöüß]+)\b"
)
OCR_FUSED_RE = re.compile(
    r"\b(?:[a-zäöüß]+[A-ZÄÖÜ][A-Za-zÄÖÜäöüß]*|ALLAH[a-zäöüß]{2,})\b"
)
OCR_STANDALONE_UMLAUT_RE = re.compile(
    r"(?<![A-Za-zÄÖÜäöüß])[ÖÜÄöüä](?![A-Za-zÄÖÜäöüß])"
)
ENGLISH_STOPWORDS = frozenset(
    {
        "the",
        "and",
        "that",
        "they",
        "with",
        "from",
        "this",
        "have",
        "their",
        "shall",
        "will",
        "there",
        "which",
        "your",
    }
)

BASMALA_NORM = "بسم الله الرحمن الرحيم "

COMMON_LOANWORDS = frozenset(
    {
        "Quran/Koran",
        "Sura/Sure/Surah",
        "Islam",
        "Muslim",
        "Dschinn/Ginn/Jinn/Djinn",
    }
)

LOANWORD_PATTERNS = {
    "Iman": re.compile(r"\bIman\w*\b", re.IGNORECASE),
    "Kufr": re.compile(r"\bKufr\b", re.IGNORECASE),
    "Kafir": re.compile(r"\bKafir\w*\b", re.IGNORECASE),
    "Mumin": re.compile(r"\bMu['’]?min\w*\b", re.IGNORECASE),
    "Taqwa": re.compile(r"\bTaqwa\b", re.IGNORECASE),
    "Muttaqi": re.compile(r"\bMuttaqi\w*\b", re.IGNORECASE),
    "Sudschud": re.compile(r"\b(?:Sudschud|Sujud)\w*\b", re.IGNORECASE),
    "Ruku": re.compile(r"\bRuku['’]?\w*\b", re.IGNORECASE),
    "Siyam": re.compile(r"\bSiyam\b", re.IGNORECASE),
    "Ghibah": re.compile(r"\bGhibah?\b", re.IGNORECASE),
    "Salat/Salah": re.compile(r"\bSal(?:at|ah)\b", re.IGNORECASE),
    "Zakat/Zakah": re.compile(r"\bZak(?:at|ah)\b", re.IGNORECASE),
    "Hadsch/Haddsch": re.compile(r"\bHa(?:dd?sch|jj)\b", re.IGNORECASE),
    "Umra": re.compile(r"\bUmrah?\b", re.IGNORECASE),
    "Dschihad": re.compile(r"\b(?:Dsch|Dj|G|J)ihad\b", re.IGNORECASE),
    "Din": re.compile(r"\bDin\b", re.IGNORECASE),
    "Rizq": re.compile(r"\bRizq\b", re.IGNORECASE),
    "Aya/Ayat": re.compile(r"\bAya(?:t|h)?\b", re.IGNORECASE),
    "Wali/Auliya": re.compile(r"\b(?:Wali|Auliya|Awliya)\b", re.IGNORECASE),
    "Schirk": re.compile(r"\b(?:Schirk|Shirk)\b", re.IGNORECASE),
    "Muschrik": re.compile(r"\bMu(?:sch|sh)rik\w*\b", re.IGNORECASE),
    "Wahy": re.compile(r"\bWahy\b", re.IGNORECASE),
    "Fitna": re.compile(r"\bFitna\b", re.IGNORECASE),
    "Umma/Umam": re.compile(r"\bUmm?a[hm]?\b", re.IGNORECASE),
    "Haram": re.compile(r"\bharam\b", re.IGNORECASE),
    "Halal": re.compile(r"\bhalal\b", re.IGNORECASE),
    "Tawakkul": re.compile(r"\bTawakkul\b", re.IGNORECASE),
    "Dschinn/Ginn/Jinn/Djinn": re.compile(r"\b(?:Dsch|Dj|G|J)inn\b", re.IGNORECASE),
    "Dschanna/Dschannat": re.compile(r"\bDschannat?\b", re.IGNORECASE),
    "Dschahannam": re.compile(r"\bDschahannam\b", re.IGNORECASE),
    "Baraka": re.compile(r"\bBaraka\b", re.IGNORECASE),
    "Fasiq/Fisq": re.compile(r"\b(?:Fasiq|Fisq)\w*\b", re.IGNORECASE),
    "Munafiq/Nifaq": re.compile(r"\b(?:Munafiq|Nifaq)\w*\b", re.IGNORECASE),
    "Muhsin/Ihsan": re.compile(r"\b(?:Muhsin\w*|Ihsan)\b", re.IGNORECASE),
    "Sabilillah": re.compile(r"\b(?:fi-)?sabilil-?lah\b", re.IGNORECASE),
    "Salam": re.compile(r"\bSalam\b", re.IGNORECASE),
    "Hidschra": re.compile(r"\b(?:Hidschra|Hijra)\b", re.IGNORECASE),
    "Hanif": re.compile(r"\bHanif\w*\b", re.IGNORECASE),
    "Taghut": re.compile(r"\bTaghut\b", re.IGNORECASE),
    "Wakil": re.compile(r"\bWakil\b", re.IGNORECASE),
    "Maula": re.compile(r"\bMaula\b", re.IGNORECASE),
    "Al'ahrsch": re.compile(r"\bAl['’]?ahrsch\b", re.IGNORECASE),
    "Ruhh": re.compile(r"\bRuhh\b", re.IGNORECASE),
    "An'am": re.compile(r"\bAn['’]am\b", re.IGNORECASE),
    "Tayyibat": re.compile(r"\bTay-?yibat\b", re.IGNORECASE),
    "Alhamdulillah": re.compile(r"\bAl-?hamdulil-?lahi?\b", re.IGNORECASE),
    "Bismillah": re.compile(r"\bBismil-?lah\S*\b", re.IGNORECASE),
    "Qibla": re.compile(r"\bQibla\b", re.IGNORECASE),
    "Sadaqa": re.compile(r"\bSadaqa\w*\b", re.IGNORECASE),
    "Riba": re.compile(r"\bRiba\b", re.IGNORECASE),
    "Sura/Sure/Surah": re.compile(r"\bSur(?:a|e|ah)\b", re.IGNORECASE),
    "Quran/Koran": re.compile(r"\b(?:Qur['’]?an|Koran)\w*\b", re.IGNORECASE),
    "Islam": re.compile(r"\bIslam\w*\b", re.IGNORECASE),
    "Muslim": re.compile(r"\bMuslim\w*\b", re.IGNORECASE),
}

ARABIC_TERM_WORDS = {
    "لفظ الجلالة": frozenset(
        {
            "الله",
            "والله",
            "بالله",
            "لله",
            "ولله",
            "تالله",
            "فالله",
            "فلله",
            "اللهم",
            "ءالله",
            "ابالله",
            "وتالله",
        }
    ),
    "الرحمن": frozenset({"الرحمن", "للرحمن", "بالرحمن"}),
    "التقوى ومشتقاتها": frozenset(
        {
            "واتقوا",
            "اتقوا",
            "المتقين",
            "تتقون",
            "للمتقين",
            "يتقون",
            "فاتقوا",
            "وتتقوا",
            "المتقون",
            "التقوى",
            "اتقى",
            "فاتقون",
            "للتقوى",
            "واتقوه",
            "يتق",
            "تقيا",
            "اتق",
            "وليتق",
            "تتقوا",
            "واتقى",
            "بالمتقين",
            "والتقوى",
            "تقوى",
            "واتقون",
            "تقىة",
            "فليتقوا",
            "ولتتقوا",
            "ويتقه",
            "اتقيتن",
            "واتق",
            "واتقين",
            "يتقى",
            "تقوىهم",
            "اتقىكم",
            "وتقوىها",
            "الاتقى",
            "بالتقوى",
            "تقاته",
        }
    ),
    "الصلاة": frozenset(
        {
            "الصلوة",
            "والصلوة",
            "بالصلوة",
            "للصلوة",
            "صلوة",
            "صلاتهم",
            "صلوتهم",
            "صلاتى",
            "صلاته",
            "صلوتك",
            "اصلوتك",
            "بصلاتك",
            "الصلوت",
            "صلوت",
            "وصلوت",
        }
    ),
    "الزكاة": frozenset({"الزكوة", "والزكوة", "للزكوة", "زكوة", "وزكوة"}),
    "المشركين": frozenset(
        {
            "المشركين",
            "للمشركين",
            "والمشركين",
            "المشركون",
            "مشركين",
            "مشركون",
            "لمشركون",
            "مشرك",
            "مشركة",
            "المشركت",
            "والمشركت",
        }
    ),
    "الجن": frozenset({"الجن", "والجن"}),
    "الفاسقين": frozenset(
        {
            "الفسقين",
            "الفسقون",
            "فسقين",
            "فسقون",
            "لفسقين",
            "لفسقون",
            "فاسق",
            "فاسقا",
        }
    ),
}

ARABIC_TERM_PHRASES = {
    "الذين كفروا": "الذين كفروا",
    "الذين آمنوا": "الذين ءامنوا",
}

TERM_ORDER = (
    "لفظ الجلالة",
    "الرحمن",
    "التقوى ومشتقاتها",
    "الصلاة",
    "الزكاة",
    "الذين كفروا",
    "الذين آمنوا",
    "المشركين",
    "الجن",
    "الفاسقين",
)

DE_TERM_PATTERNS = {
    "لفظ الجلالة": [
        ("ALLAH", re.compile(r"\bALLAH(?:s)?\b")),
        ("Allah", re.compile(r"\bAllah(?:s)?\b")),
        ("Gott", re.compile(r"\bGott(?:es)?\b")),
        (
            "عبارة عربية فيها لفظ الجلالة (sabilillah/Alhamdulillah...)",
            re.compile(
                r"sabilil-?lah|hamdulil-?lah|bismil-?lah|lilahi|subhanakal-?lahumma",
                re.IGNORECASE,
            ),
        ),
    ],
    "الرحمن": [
        ("Allerbarmer", re.compile(r"\bAllerbarmer(?:s|n)?\b", re.IGNORECASE)),
        (
            "Allgnade Erweisender",
            re.compile(r"Allgnade\s+Erweisende\w*", re.IGNORECASE),
        ),
        ("Sich-Erbarmender", re.compile(r"\bSich-Erbarmende\w*\b", re.IGNORECASE)),
        ("Erbarmer", re.compile(r"\bErbarmer(?:s|n)?\b", re.IGNORECASE)),
        ("Barmherziger", re.compile(r"\bBarmherzige\w*\b", re.IGNORECASE)),
        (
            "Rahman (عربي)",
            re.compile(r"\b(?:ar-)?rahman\b|rahmanir-rahim", re.IGNORECASE),
        ),
    ],
    "التقوى ومشتقاتها": [
        ("Taqwa / Muttaqi", re.compile(r"\b(?:Taqwa|Muttaqi\w*)\b", re.IGNORECASE)),
        (
            "gottesfürchtig / Gottesfurcht",
            re.compile(r"\b(?:Gottesfurcht|gottesfürchtig\w*)\b", re.IGNORECASE),
        ),
        (
            "fürchten / Furcht",
            re.compile(
                r"\b(?:fürchte\w*|gefürchtet|Furcht|fürchtig\w*)\b", re.IGNORECASE
            ),
        ),
        (
            "sich hüten / bewahren / schützen",
            re.compile(
                r"\b(?:hüte\w*|gehütet|bewahr\w*|schütz\w*|Schutz|in\s+Acht)\b",
                re.IGNORECASE,
            ),
        ),
        (
            "fromm / Frömmigkeit",
            re.compile(r"\b(?:fromm\w*|frömm\w*)\b", re.IGNORECASE),
        ),
        ("Ehrfurcht", re.compile(r"\b(?:Ehrfurcht|ehrfürchtig\w*)\b", re.IGNORECASE)),
        (
            "rechtschaffen / gerecht",
            re.compile(r"\b(?:Rechtschaffen\w*|Gerecht\w*)\b", re.IGNORECASE),
        ),
        ("meiden", re.compile(r"\bmeide\w*\b", re.IGNORECASE)),
    ],
    "الصلاة": [
        ("rituelles Gebet", re.compile(r"\brituelle\w*\s+Gebet\w*\b", re.IGNORECASE)),
        (
            "Gebet (بمركّباته دون Bittgebet)",
            re.compile(r"\b(?!Bittgebet)\w*[Gg]ebet(?:e|en|es|s)?\b"),
        ),
        (
            "Segen / Segnungen",
            re.compile(r"\b(?:Segen\w*|Segnung\w*)\b", re.IGNORECASE),
        ),
        (
            "Synagogen / Gebetshäuser / Gebetsstätten",
            re.compile(
                r"\b(?:Synagoge\w*|Gebetshäus\w*|Gebetsstätte\w*"
                r"|Bethäus\w*|Gotteshäus\w*)\b",
                re.IGNORECASE,
            ),
        ),
        ("Bittgebet", re.compile(r"\bBittgebet\w*\b", re.IGNORECASE)),
        ("Vergebungen", re.compile(r"\bVergebung\w*\b", re.IGNORECASE)),
    ],
    "الزكاة": [
        ("Pflichtabgabe", re.compile(r"\bPflichtabgabe\w*\b", re.IGNORECASE)),
        (
            "Abgabe",
            re.compile(r"\b(?:Läuterungs|Armen)?[Aa]bgabe\w*\b", re.IGNORECASE),
        ),
        ("Zakah", re.compile(r"\bZakah\b", re.IGNORECASE)),
        ("Zakat", re.compile(r"\bZakat\b", re.IGNORECASE)),
        ("Almosen", re.compile(r"\bAlmosen\w*\b", re.IGNORECASE)),
        ("Steuer", re.compile(r"\b(?:Armen)?[Ss]teuer\w*\b", re.IGNORECASE)),
        (
            "Reinheit / Lauterkeit",
            re.compile(
                r"\b(?:Reinheit|Lauterkeit|rein\w*|lauter\w*|redlich\w*)\b",
                re.IGNORECASE,
            ),
        ),
    ],
    "الذين كفروا": [
        ("Kufr / Kafir", re.compile(r"\b(?:Kufr|Kafir\w*)\b", re.IGNORECASE)),
        ("ungläubig / Ungläubige", re.compile(r"\b[Uu]ngläubig\w*\b")),
        (
            "leugnen / verleugnen / ableugnen",
            re.compile(r"\b(?:ab|ver)?leugne\w*\b", re.IGNORECASE),
        ),
        (
            "nicht glauben",
            re.compile(r"\bnicht\s+(?:an\s+(?:\S+\s+){1,6})?glaub\w*\b", re.IGNORECASE),
        ),
        ("undankbar", re.compile(r"\bundankbar\w*\b", re.IGNORECASE)),
    ],
    "الذين آمنوا": [
        ("Iman / Mumin", re.compile(r"\b(?:Iman|Mumin\w*)\b", re.IGNORECASE)),
        (
            "glauben (الفعل)",
            re.compile(r"\b(?:glaubt|glauben|glaubte\w*|geglaubt|glaubend\w*)\b", re.I),
        ),
        ("Gläubige / gläubig", re.compile(r"\b[Gg]läubig\w*\b")),
    ],
    "المشركين": [
        ("Götzendiener", re.compile(r"\bGötzendiener\w*\b", re.IGNORECASE)),
        ("Götzenanbeter", re.compile(r"\bGötzenanbeter\w*\b", re.IGNORECASE)),
        ("Polytheist", re.compile(r"\bPolytheist\w*\b", re.IGNORECASE)),
        ("Muschrik / Schirk", re.compile(r"\b(?:Muschrik\w*|Schirk)\b", re.IGNORECASE)),
        (
            "beigesellen / zur Seite stellen / Teilhaber",
            re.compile(
                r"\b(?:Beigeseller\w*|beigesell\w*|beizugesell\w*"
                r"|zur\s+Seite\s+(?:zu\s+)?stell\w*|Teilhaber\w*"
                r"|Götter\s+(?:neben\s+\w+\s+)?setz\w*)\b",
                re.IGNORECASE,
            ),
        ),
        ("Ungläubige / Heiden", re.compile(r"\b(?:Heide\w*|Ungläubig\w*)\b", re.I)),
    ],
    "الجن": [
        ("Ginn", re.compile(r"\bGinn\b")),
        ("Jinn", re.compile(r"\bJinn\b")),
        ("Dschinn", re.compile(r"\bDschinn\b")),
        ("Djinn", re.compile(r"\bDjinn\b")),
        ("Geister / Dämonen", re.compile(r"\b(?:Geist\w*|Dämon\w*)\b", re.IGNORECASE)),
    ],
    "الفاسقين": [
        ("Frevler / frevlerisch / frevelhaft", re.compile(r"\b[Ff]rev(?:l|el)\w*\b")),
        ("Fasiq / Fisq", re.compile(r"\b(?:Fasiq\w*|Fisq\w*)\b", re.IGNORECASE)),
        ("Ungehorsame / ungehorsam", re.compile(r"\b[Uu]ngehorsam\w*\b")),
        ("Aufrührer / aufrührerisch", re.compile(r"\b[Aa]ufrühr\w*\b")),
        ("Ruchlose / ruchlos", re.compile(r"\b[Rr]uchlos\w*\b")),
        ("Übertreter", re.compile(r"\bÜbertreter\w*\b", re.IGNORECASE)),
        ("Sünder / sündhaft", re.compile(r"\b[Ss]ünd\w*\b")),
        ("Verdorbene / verdorben", re.compile(r"\b[Vv]erdorben\w*\b")),
        (
            "Übeltäter / Missetäter / Bösewicht",
            re.compile(r"\b(?:Übeltäter\w*|Missetäter\w*|Bösewicht\w*)\b", re.I),
        ),
    ],
}


def split_body_and_footnote(raw_text):
    """Separate body text (without inline [1] markers) from footnote text."""
    if FOOTNOTE_SEP in raw_text:
        body, rest = raw_text.split(FOOTNOTE_SEP, 1)
        note = rest[:-1] if rest.endswith("]") else rest
    else:
        body, note = raw_text, ""
    clean_body = INLINE_NOTE_RE.sub("", body).strip()
    return clean_body, note.strip()


def normalize_arabic(text):
    """Strip Arabic diacritics and normalize alif forms."""
    chars = []
    for ch in text:
        if ch in ("\u0671", "\u0622", "\u0623", "\u0625"):
            chars.append("\u0627")
        elif unicodedata.category(ch) == "Mn" or ch in ("\u0640", "\u06e5", "\u06e6"):
            continue
        else:
            chars.append(ch)
    return "".join(chars)


def prepare_quran(quran):
    """Return normalized Quran ayahs with prepended surah Basmalah removed."""
    normalized = {}
    for key, text in quran.items():
        norm = normalize_arabic(text)
        if key != "1:1":
            norm = norm.removeprefix(BASMALA_NORM)
        normalized[key] = norm
    return normalized


def count_words(text):
    return len(WORD_RE.findall(text))


def count_sentences(text):
    masked = ABBREV_RE.sub("ABBR", text)
    parts = [p for p in SENT_SPLIT_RE.split(masked) if WORD_RE.search(p)]
    return max(1, len(parts))


def analyze_parens(text):
    """Return (balanced_pair_count, words_inside_parens, is_unbalanced)."""
    depth = 0
    pairs = 0
    unbalanced = False
    inside_chunks = []
    current = []
    for ch in text:
        if ch == "(":
            if depth > 0:
                current.append(ch)
            else:
                current = []
            depth += 1
        elif ch == ")":
            if depth > 0:
                depth -= 1
                pairs += 1
                if depth == 0:
                    inside_chunks.append("".join(current))
                    current = []
                else:
                    current.append(ch)
            else:
                unbalanced = True
        elif depth > 0:
            current.append(ch)
    if depth != 0:
        unbalanced = True
    inside_words = sum(count_words(chunk) for chunk in inside_chunks)
    return pairs, inside_words, unbalanced


def check_bracket_balance(text):
    """Return list of unbalanced bracket types among (), [], {}."""
    issues = []
    for open_ch, close_ch, label in (
        ("(", ")", "()"),
        ("[", "]", "[]"),
        ("{", "}", "{}"),
    ):
        depth = 0
        bad = False
        for ch in text:
            if ch == open_ch:
                depth += 1
            elif ch == close_ch:
                depth -= 1
                if depth < 0:
                    bad = True
        if depth != 0 or bad:
            issues.append(label)
    return issues


def analyze_translation(bodies, footnotes, keys):
    """Compute metrics 1-5 for a single translation."""
    total_words = 0
    total_sentences = 0
    paren_pairs = 0
    ayahs_with_parens = 0
    words_in_parens = 0

    fn_count = 0
    fn_words = 0
    fn_ayahs = []

    unbalanced = []
    quote_counts = Counter()
    comma_quotes = 0
    stray_angles = Counter()

    dass_old = 0
    dass_new = 0

    ocr_l_for_i = []
    ocr_i_for_l = []
    ocr_digit_word = []
    ocr_ctrl_chars = []
    ocr_fused = []
    ocr_umlaut = []
    non_german = []

    loanwords = Counter()

    for key in keys:
        body = bodies[key]
        note = footnotes[key]

        total_words += count_words(body)
        total_sentences += count_sentences(body)

        if "(" in body or ")" in body:
            ayahs_with_parens += 1
        pairs, in_words, _ = analyze_parens(body)
        paren_pairs += pairs
        words_in_parens += in_words

        if note:
            fn_count += 1
            fn_words += count_words(note)
            fn_ayahs.append(key)

        bad_brackets = check_bracket_balance(body)
        if bad_brackets:
            unbalanced.append({"ayah": key, "brackets": bad_brackets})

        for ch in ("„", "“", "”", "‚", "‘", "’", "«", "»", '"', "'", "\x94"):
            n = body.count(ch)
            if n:
                quote_counts[ch] += n
        comma_quotes += len(COMMA_QUOTE_RE.findall(body))
        for ch in ("<", ">", "{", "}"):
            n = body.count(ch)
            if n:
                stray_angles[ch] += n

        dass_old += len(DASS_OLD_RE.findall(body))
        dass_new += len(DASS_NEW_RE.findall(body))

        for m in OCR_L_FOR_I_RE.finditer(body):
            ocr_l_for_i.append({"ayah": key, "word": m.group(1)})
        for m in OCR_I_FOR_L_RE.finditer(body):
            ocr_i_for_l.append({"ayah": key, "word": m.group(1)})
        for m in OCR_DIGIT_WORD_RE.finditer(body):
            ocr_digit_word.append({"ayah": key, "word": m.group(0)})
        ctrl_hits = [f"U+{ord(c):04X}" for c in body if 0x80 <= ord(c) <= 0x9F]
        if ctrl_hits:
            ocr_ctrl_chars.append({"ayah": key, "codes": ctrl_hits})
        for m in OCR_FUSED_RE.finditer(body):
            ocr_fused.append({"ayah": key, "word": m.group(0)})
        for m in OCR_STANDALONE_UMLAUT_RE.finditer(body):
            ocr_umlaut.append({"ayah": key, "char": m.group(0)})

        lower_words = set(re.findall(r"\b[a-z]+\b", body.lower()))
        if len(lower_words & ENGLISH_STOPWORDS) >= 3:
            non_german.append(key)

        for term, pattern in LOANWORD_PATTERNS.items():
            hits = len(pattern.findall(body))
            if hits:
                loanwords[term] += hits

    if dass_old > 0 and dass_new == 0:
        ortho_style = "قديم (daß)"
    elif dass_new > 0 and dass_old == 0:
        ortho_style = "حديث (dass)"
    else:
        ortho_style = "مختلط"

    n_ayahs = len(keys)
    quote_report = {
        "german_double": {
            "opening_„": quote_counts["„"],
            "closing_“": quote_counts["“"],
            "closing_”": quote_counts["”"],
            "mojibake_closing_U+0094": quote_counts["\x94"],
        },
        "guillemets": {
            "opening_«": quote_counts["«"],
            "closing_»": quote_counts["»"],
        },
        "single_curly": {
            "opening_‚": quote_counts["‚"],
            "closing_‘": quote_counts["‘"],
            "right_single_or_apostrophe_’": quote_counts["’"],
        },
        "neutral_straight": {
            'double_"': quote_counts['"'],
            "single_'": quote_counts["'"],
        },
        "comma_as_opening_quote": comma_quotes,
        "stray_angle_or_brace": dict(sorted(stray_angles.items())),
    }

    sorted_loanwords = dict(sorted(loanwords.items(), key=lambda kv: (-kv[1], kv[0])))
    excl_common = sum(
        cnt for term, cnt in sorted_loanwords.items() if term not in COMMON_LOANWORDS
    )

    return {
        "size": {
            "word_count": total_words,
            "avg_words_per_ayah": round(total_words / n_ayahs, 2),
            "sentence_count": total_sentences,
            "avg_words_per_sentence": round(total_words / total_sentences, 2),
        },
        "brackets": {
            "pair_count": paren_pairs,
            "ayahs_with_brackets": ayahs_with_parens,
            "ayahs_with_brackets_pct": round(ayahs_with_parens / n_ayahs * 100, 2),
            "words_in_brackets": words_in_parens,
            "words_in_brackets_pct": round(words_in_parens / total_words * 100, 2),
        },
        "footnotes": {
            "count": fn_count,
            "word_count": fn_words,
            "ayahs": fn_ayahs,
        },
        "defects": {
            "unbalanced_brackets_count": len(unbalanced),
            "unbalanced_brackets": unbalanced,
            "quote_marks": quote_report,
            "orthography": {
                "daß": dass_old,
                "dass": dass_new,
                "style": ortho_style,
            },
            "ocr_suspects": {
                "lowercase_l_for_I": {
                    "count": len(ocr_l_for_i),
                    "items": ocr_l_for_i,
                },
                "uppercase_I_for_l": {
                    "count": len(ocr_i_for_l),
                    "items": ocr_i_for_l,
                },
                "digit_in_word": {
                    "count": len(ocr_digit_word),
                    "items": ocr_digit_word,
                },
                "control_characters": {
                    "count": sum(len(x["codes"]) for x in ocr_ctrl_chars),
                    "ayah_count": len(ocr_ctrl_chars),
                    "items": ocr_ctrl_chars,
                },
                "fused_words": {
                    "count": len(ocr_fused),
                    "items": ocr_fused,
                },
                "standalone_umlaut": {
                    "count": len(ocr_umlaut),
                    "items": ocr_umlaut,
                },
                "non_german_ayahs": {
                    "count": len(non_german),
                    "ayahs": non_german,
                },
            },
        },
        "arabic_loanwords": {
            "distinct_terms": len(sorted_loanwords),
            "total_occurrences": sum(sorted_loanwords.values()),
            "total_excluding_common": excl_common,
            "counts": sorted_loanwords,
        },
    }


def compute_similarity(all_bodies, keys):
    """Compute pairwise SequenceMatcher similarity across all 10 pairs."""
    names = list(all_bodies.keys())
    tokens = {}
    for name in names:
        tokens[name] = {
            k: SIM_WORD_RE.findall(all_bodies[name][k].lower().replace("ß", "ss"))
            for k in keys
        }

    pairs = []
    n_ayahs = len(keys)
    for i in range(len(names)):
        for j in range(i + 1, len(names)):
            a_name, b_name = names[i], names[j]
            tok_a, tok_b = tokens[a_name], tokens[b_name]
            total_ratio = 0.0
            exact = 0
            ge_08 = 0
            for key in keys:
                wa, wb = tok_a[key], tok_b[key]
                if wa == wb:
                    ratio = 1.0
                    exact += 1
                    ge_08 += 1
                else:
                    ratio = difflib.SequenceMatcher(
                        None, wa, wb, autojunk=False
                    ).ratio()
                    if ratio >= 0.8:
                        ge_08 += 1
                total_ratio += ratio
            pairs.append(
                {
                    "pair": f"{a_name} × {b_name}",
                    "translation_a": a_name,
                    "translation_b": b_name,
                    "mean_similarity": round(total_ratio / n_ayahs, 4),
                    "exact_matches": exact,
                    "ge_0_8_count": ge_08,
                    "ge_0_8_pct": round(ge_08 / n_ayahs * 100, 2),
                }
            )
    return pairs


def compute_terminology(norm_quran, all_bodies, keys):
    """Measure consistency of German equivalents for 10 Quranic terms."""
    results = {}
    for term in TERM_ORDER:
        if term in ARABIC_TERM_PHRASES:
            phrase = ARABIC_TERM_PHRASES[term]
            matched_keys = [k for k in keys if phrase in norm_quran[k]]
        else:
            word_set = ARABIC_TERM_WORDS[term]
            matched_keys = [
                k for k in keys if any(w in word_set for w in norm_quran[k].split())
            ]

        n_matched = len(matched_keys)
        per_trans = {}
        patterns = DE_TERM_PATTERNS[term]
        for tname, bodies in all_bodies.items():
            counts = Counter()
            unclassified = []
            for key in matched_keys:
                body = bodies[key]
                hit = None
                for label, pattern in patterns:
                    if pattern.search(body):
                        hit = label
                        break
                if hit is not None:
                    counts[hit] += 1
                else:
                    unclassified.append(key)

            sorted_eq = dict(sorted(counts.items(), key=lambda kv: (-kv[1], kv[0])))
            if sorted_eq:
                dom_label, dom_count = next(iter(sorted_eq.items()))
            else:
                dom_label, dom_count = None, 0

            per_trans[tname] = {
                "dominant_equivalent": dom_label,
                "dominant_count": dom_count,
                "dominant_pct": (
                    round(dom_count / n_matched * 100, 2) if n_matched else 0.0
                ),
                "equivalents": sorted_eq,
                "unclassified_count": len(unclassified),
                "unclassified_pct": (
                    round(len(unclassified) / n_matched * 100, 2) if n_matched else 0.0
                ),
                "unclassified_ayahs": unclassified,
            }

        results[term] = {
            "arabic_ayah_count": n_matched,
            "translations": per_trans,
        }
    return results


def render_summary_md(stats):
    """Build a concise Arabic Markdown summary (<= 600 words) from stats."""
    tr = stats["translations"]
    sim_map = {item["pair"]: item for item in stats["similarity"]}
    term = stats["terminology"]

    bub = tr["بوبنهايم"]
    rww = tr["رواد"]
    abr = tr["ابن رسول"]
    zai = tr["زيدان"]
    kho = tr["خوري"]

    sim_br = sim_map["بوبنهايم × رواد"]
    sim_bk = sim_map["بوبنهايم × خوري"]
    sim_ba = sim_map["بوبنهايم × ابن رسول"]
    sim_bz = sim_map["بوبنهايم × زيدان"]
    sim_rk = sim_map["رواد × خوري"]
    sim_az = sim_map["ابن رسول × زيدان"]

    bub_q = bub["defects"]["quote_marks"]["german_double"]
    rww_ocr = rww["defects"]["ocr_suspects"]["lowercase_l_for_I"]["count"]
    abr_ocr = abr["defects"]["ocr_suspects"]["lowercase_l_for_I"]["count"]
    abr_ai = abr["defects"]["ocr_suspects"]["uppercase_I_for_l"]["count"]
    zai_ctrl = zai["defects"]["ocr_suspects"]["control_characters"]["count"]
    zai_fused = zai["defects"]["ocr_suspects"]["fused_words"]["count"]
    kho_en = kho["defects"]["ocr_suspects"]["non_german_ayahs"]["ayahs"]
    kho_ang = kho["defects"]["quote_marks"]["stray_angle_or_brace"]

    lines = [
        "# ملخص الإحصاء الآلي للترجمات الألمانية الخمس",
        "",
        f"شمل القياس آيات القرآن كلها ({stats['metadata']['ayah_count']} آية) "
        "بعد استبعاد الحواشي من المتن.",
        "",
        "## ما يميّز كل ترجمة",
        "",
        f"- **بوبنهايم:** {bub['size']['word_count']} كلمة "
        f"(متوسط {bub['size']['avg_words_per_ayah']} للآية، "
        f"و{bub['size']['avg_words_per_sentence']} للجملة)، "
        f"وفيها {bub['brackets']['pair_count']} زوج أقواس "
        f"في {bub['brackets']['ayahs_with_brackets_pct']}% من الآيات، بلا حواشٍ. "
        f"إملاؤها قديم ({bub['defects']['orthography']['daß']} موضع daß)، "
        f"وبالنسخة خللٌ بارز في الاقتباس: {bub_q['opening_„']} علامات فتح „ "
        f"مقابل {bub_q['closing_“']} للإغلاق “، مع آيتين بأقواس غير متوازنة "
        "(7:28 و34:1).",
        f"- **رواد:** أطول الترجمات متناً ({rww['size']['word_count']} كلمة، "
        f"ومتوسط {rww['size']['avg_words_per_ayah']} للآية)، "
        f"وأكثرها أقواساً ({rww['brackets']['pair_count']} زوجاً "
        f"في {rww['brackets']['ayahs_with_brackets_pct']}% من الآيات؛ "
        f"{rww['brackets']['words_in_brackets_pct']}% من المتن)، "
        f"وتنفرد بوجود الحواشي ({rww['footnotes']['count']} حاشية؛ "
        f"{rww['footnotes']['word_count']} كلمة خارج المتن) "
        f"وبالإملاء الحديث ({rww['defects']['orthography']['dass']} dass بلا daß). "
        f"ورُصدت {rww_ocr} أخطاء l مكان I في أسماء الأعلام، وقوس غير متوازن (6:48).",
        f"- **ابن رسول:** {abr['size']['word_count']} كلمة وأطول الجمل متوسطاً "
        f"({abr['size']['avg_words_per_sentence']} كلمة للجملة)، "
        f"بإملاء قديم ({abr['defects']['orthography']['daß']} daß). "
        f"تكثر فيها عيوب الرقمنة: {abr_ocr} كلمة بـ l مكان I (أغلبها lch وlhr)، "
        f"و{abr_ai} مواضع AI-، ولفظ 8a مكان Ba'l (37:125)، "
        "وثلاث آيات بأقواس غير متوازنة.",
        f"- **زيدان:** {zai['size']['word_count']} كلمة، وأقل من بوبنهايم ورواد "
        f"أقواساً ({zai['brackets']['ayahs_with_brackets_pct']}% من الآيات). "
        "سمتها الأبرز إبقاء الألفاظ العربية غير مترجمة: "
        f"{zai['arabic_loanwords']['total_excluding_common']} مواضع بعد استبعاد "
        "الشائع، أبرزها Iman وAya/Ayat وKufr وMumin وTaqwa وSudschud. "
        f"وتعاني النسخة {zai_fused} كلمة ملتصقة بلا مسافة، "
        f"و{zai_ctrl} محرف تحكم تالف (U+0094 وU+0096).",
        f"- **خوري:** أقصر الترجمات متناً ({kho['size']['word_count']} كلمة)، "
        f"وأقلها أقواساً ({kho['brackets']['pair_count']} زوجاً؛ "
        f"{kho['brackets']['words_in_brackets_pct']}% من المتن). "
        f"وبنسختها خلل خطير: آيتان بالإنجليزية ({' و'.join(kho_en)})، "
        f"ورموز زائدة مكان الاقتباس ({kho_ang.get('>', 0)} علامة > "
        f"و{kho_ang.get('<', 0)} علامات <)، وDhu1 (38:48)، وÖ (24:58)، "
        "وثلاث آيات بأقواس غير متوازنة.",
        "",
        "## القرابة بين الترجمات",
        "",
        f"- **بوبنهايم ورواد** الأشد قرباً (متوسط {sim_br['mean_similarity']:.2f}؛ "
        f"{sim_br['exact_matches']} آية متطابقة، و{sim_br['ge_0_8_count']} "
        "بتشابه 0.8 فأكثر)، وهي قرينة قوية على صلة رواد ببوبنهايم، "
        "ولم يثبت ذلك في مصدر صريح.",
        f"- تليهما قرابة **بوبنهايم وخوري** ({sim_bk['mean_similarity']:.2f}؛ "
        f"{sim_bk['ge_0_8_count']} آية >= 0.8)، ثم **رواد وخوري** "
        f"({sim_rk['mean_similarity']:.2f}).",
        f"- **ابن رسول** أبعد عن بوبنهايم ({sim_ba['mean_similarity']:.2f})، "
        f"و**زيدان** الأبعد عن الجميع ({sim_bz['mean_similarity']:.2f} مع بوبنهايم، "
        f"و{sim_az['mean_similarity']:.2f} مع ابن رسول).",
        "",
        "## اتساق المصطلحات",
        "",
        "- **لفظ الجلالة:** يستعمل خوري Gott "
        f"({term['لفظ الجلالة']['translations']['خوري']['dominant_pct']}%)، "
        "وتلتزم الأربع الأخرى Allah (وبحروف كبيرة ALLAH عند زيدان).",
        "- **الرحمن:** Allerbarmer عند بوبنهايم ورواد وابن رسول، "
        "وErbarmer عند خوري (100%)، وAllgnade Erweisender عند زيدان "
        f"({term['الرحمن']['translations']['زيدان']['dominant_pct']}%).",
        "- **الزكاة والصلاة والجن:** يتسق الجن 100% في الخمس "
        "(Ginn/Jinn/Dschinn/Djinn)، "
        "والصلاة على Gebet (وrituelles Gebet عند زيدان)، وتتوزع الزكاة بين Abgabe "
        "(بوبنهايم وخوري) وPflichtabgabe (رواد) وZakah (ابن رسول) وZakat (زيدان).",
        "- **التقوى والمشركون والفاسقون:** يثبّت زيدان اللفظ العربي "
        "(Taqwa/Muschrik/Fasiq)، "
        "ويستبدل رواد بـ gottesfürchtig عبارة fürchten، ويختار خوري Polytheist "
        "مقابل Götzendiener، ويتشتت ابن رسول في الفاسقين "
        f"({term['الفاسقين']['translations']['ابن رسول']['dominant_pct']}% "
        "للمقابل الغالب مقابل 100% في الأربع).",
        "",
        "## حدود القياس",
        "",
        "- التقسيم إلى جمل يعتمد علامات الترقيم النهائية، ولا يميّز التركيب النحوي.",
        "- مطابقة المصطلحات تعتمد تجريد النص العربي من التشكيل، وقد تتأثر بالاشتراك "
        "اللفظي (نحو زكاة بمعنى الطهارة في آيتين وصلوات بمعنى البركة أو المعابد) "
        "وبانفراد الضمير أو عيوب الرقمنة؛ وقد أُبقيت الآيات غير المصنّفة ظاهرة "
        "بأرقامها في stats.json.",
        "- التشابه اللفظي يقيس تقارب الألفاظ لا دقة المعنى ولا سلامة العقيدة.",
        "- حُذفت البسملة الملحقة بأول كل سورة في quran.json (عدا الفاتحة) "
        "لتوافق بنية ملفات الترجمة عند مطابقة لفظ الجلالة والرحمن.",
    ]
    return "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--json-out",
        type=Path,
        default=ROOT / "stats.json",
        help="output path for JSON stats (default: stats.json)",
    )
    parser.add_argument(
        "--md-out",
        type=Path,
        default=ROOT / "stats.md",
        help="output path for Markdown summary (default: stats.md)",
    )
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")

    try:
        quran_path = ROOT / "tafsirs" / "quran.json"
        quran = json.loads(quran_path.read_text(encoding="utf-8"))
        raw_translations = {
            name: load_translation(ROOT / filename)
            for name, filename in TRANSLATIONS.items()
        }
    except (FileNotFoundError, OSError) as error:
        print(f"Error loading input files: {error}", file=sys.stderr)
        return 1

    keys = list(quran.keys())
    norm_quran = prepare_quran(quran)

    all_bodies = {}
    all_footnotes = {}
    for name, verses in raw_translations.items():
        bodies = {}
        notes = {}
        for key in keys:
            body, note = split_body_and_footnote(verses[key])
            bodies[key] = body
            notes[key] = note
        all_bodies[name] = bodies
        all_footnotes[name] = notes

    translation_stats = {
        name: analyze_translation(all_bodies[name], all_footnotes[name], keys)
        for name in TRANSLATIONS
    }
    similarity_stats = compute_similarity(all_bodies, keys)
    terminology_stats = compute_terminology(norm_quran, all_bodies, keys)

    stats = {
        "metadata": {
            "ayah_count": len(keys),
            "translations": dict(TRANSLATIONS),
            "notes": [
                "استُبعدت الحواشي وعلامات إحالتها [1] من حساب كلمات المتن والتشابه.",
                "حُذفت البسملة الملحقة بمطلع السور في tafsirs/quran.json (عدا 1:1) "
                "عند اختيار آيات المصطلحات لموافقة بنية الترجمات.",
                "حُسب التشابه بـ difflib.SequenceMatcher(None, a, b, autojunk=False) "
                "بعد تحويل الحروف إلى صغيرة وتحويل ß إلى ss.",
            ],
        },
        "translations": translation_stats,
        "similarity": similarity_stats,
        "terminology": terminology_stats,
    }

    args.json_out.write_text(
        json.dumps(stats, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    summary_md = render_summary_md(stats)
    args.md_out.write_text(summary_md, encoding="utf-8")

    md_words = len(summary_md.split())
    print(f"Wrote {args.json_out.name} and {args.md_out.name} ({md_words} words).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
