"""Download the Arabic tafsirs and the Quran text once, as local files."""

import argparse
import json
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "tafsirs"
BASE = "https://cdn.jsdelivr.net/gh/spa5k/tafsir_api@v1.4.1/tafsir"
EDITIONS = {
    "muyassar": "ar-tafsir-muyassar",
    "saadi": "ar-tafseer-al-saddi",
    "ibn_kathir": "ar-tafsir-ibn-kathir",
    "tabari": "ar-tafsir-al-tabari",
}
QURAN_URL = (
    "https://tanzil.net/pub/download/index.php"
    "?quranType=uthmani&outType=txt-2&agree=true"
)


def get(url, tries=3):
    request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    for attempt in range(tries):
        try:
            with urllib.request.urlopen(request, timeout=90) as response:
                return response.read().decode("utf-8-sig")
        except (urllib.error.URLError, TimeoutError):
            if attempt == tries - 1:
                raise
            time.sleep(2 * (attempt + 1))


def fetch_edition(name, slug):
    def surah(number):
        data = json.loads(get(f"{BASE}/{slug}/{number}.json"))
        ayahs = data["ayahs"] if isinstance(data, dict) else data
        return {f"{number}:{a['ayah']}": a["text"] for a in ayahs}

    merged = {}
    with ThreadPoolExecutor(8) as pool:
        for part in pool.map(surah, range(1, 115)):
            merged.update(part)
    text = json.dumps(merged, ensure_ascii=False, indent=0)
    (OUT / f"{name}.json").write_text(text, encoding="utf-8")
    print(f"{name}: {len(merged)} ayahs")


def fetch_quran():
    verses = {}
    for line in get(QURAN_URL).splitlines():
        parts = line.split("|", 2)
        if len(parts) == 3:
            verses[f"{parts[0]}:{parts[1]}"] = parts[2]
    if len(verses) != 6236:
        raise ValueError(f"expected 6236 ayahs, got {len(verses)}")
    text = json.dumps(verses, ensure_ascii=False, indent=0)
    (OUT / "quran.json").write_text(text, encoding="utf-8")
    print("quran: 6236 ayahs")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--force", action="store_true", help="download again")
    args = parser.parse_args()
    OUT.mkdir(exist_ok=True)
    jobs = {"quran": fetch_quran}
    for name, slug in EDITIONS.items():
        jobs[name] = lambda n=name, s=slug: fetch_edition(n, s)
    failed = False
    for name, job in jobs.items():
        if (OUT / f"{name}.json").exists() and not args.force:
            print(f"{name}: already downloaded")
            continue
        try:
            job()
        except Exception as error:
            failed = True
            print(f"{name}: {error}", file=sys.stderr)
    return int(failed)


if __name__ == "__main__":
    sys.exit(main())
