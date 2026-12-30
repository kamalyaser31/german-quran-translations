"""Collect everything needed to judge the sample ayahs into one Markdown file."""

import argparse
import json
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent
TRANSLATIONS = {
    "بوبنهايم": "german_bubenheim_v1.1.6.xml",
    "رواد": "german_rwwad_v1.0.16.xml",
    "ابن رسول": "de.aburida.xml",
    "زيدان": "de.zaidan.xml",
    "خوري": "de.khoury.xml",
}
TAFSIRS = {
    "muyassar": "الميسر",
    "saadi": "السعدي",
    "ibn_kathir": "ابن كثير",
    "tabari": "الطبري",
}
SHORT_TAFSIRS = ("muyassar", "saadi")


def load_translation(path):
    verses = {}
    for surah in ET.parse(path).getroot().iter("sura"):
        surah_number = surah.get("index") or surah.get("number")
        for ayah in surah.findall("aya"):
            key = f"{surah_number}:{ayah.get('index') or ayah.get('number')}"
            text = ayah.get("text") or ayah.findtext("translation") or ""
            notes = (ayah.findtext("footnotes") or "").strip()
            verses[key] = text.strip() + (f" [حاشية: {notes}]" if notes else "")
    return verses


def load_json(name):
    return json.loads((ROOT / f"{name}.json").read_text(encoding="utf-8"))


def clean(text):
    text = re.sub(r"\[\[.*?\]\]", "", text, flags=re.S)
    return re.sub(r"\s+", " ", text).strip()


def find_tafsir(verses, key):
    """Return the ayah's text, or the nearest earlier one that covers it."""
    surah, ayah = map(int, key.split(":"))
    for number in range(ayah, 0, -1):
        text = clean(verses.get(f"{surah}:{number}", ""))
        if text:
            return f"{surah}:{number}", text
    return key, "لا نص لهذه الآية في الملف."


def ayah_block(key, sources, tafsir_names):
    quran, translations, tafsirs = sources
    lines = [f"### {key}", "", quran[key], ""]
    lines += [f"- {name}: {verses[key]}" for name, verses in translations.items()]
    for name in tafsir_names:
        found, text = find_tafsir(tafsirs[name], key)
        source = TAFSIRS[name] + (f" (تحت {found})" if found != key else "")
        lines += ["", f"{source}: {text}"]
    return "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--show", nargs="+", metavar="S:A", help="print these ayahs, not the sample"
    )
    parser.add_argument(
        "--tafsir",
        nargs="+",
        choices=TAFSIRS,
        default=SHORT_TAFSIRS,
        help="tafsirs to include (default: muyassar saadi)",
    )
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")

    try:
        sources = (
            load_json("tafsirs/quran"),
            {n: load_translation(ROOT / f) for n, f in TRANSLATIONS.items()},
            {name: load_json(f"tafsirs/{name}") for name in args.tafsir},
        )
    except FileNotFoundError as error:
        print(
            f"{error}\nRun fetch_translations.py and fetch_tafsirs.py first.",
            file=sys.stderr,
        )
        return 1

    if args.show:
        for key in args.show:
            if key not in sources[0]:
                print(f"No such ayah: {key}", file=sys.stderr)
                continue
            print(ayah_block(key, sources, args.tafsir))
        return 0

    sample = load_json("sample")
    groups = {f"خلاف: {name}": keys for name, keys in sample["disputed"].items()}
    groups["ما يكثر في الدروس"] = sample["teaching"]
    groups["عشوائية"] = sample["random"]
    parts = ["# عينة المقارنة\n"]
    for title, keys in groups.items():
        parts.append(f"## {title} ({len(keys)})\n")
        parts += [ayah_block(key, sources, args.tafsir) for key in keys]
    output = ROOT / "sample.md"
    output.write_text("\n".join(parts), encoding="utf-8")
    print(f"{sum(map(len, groups.values()))} ayahs written to {output.name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
