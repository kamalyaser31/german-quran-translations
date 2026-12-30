"""Download the five German translations from their publishers, as XML files."""

import argparse
import re
import sys
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent
QURANENC = "https://quranenc.com/en/home/d/xml/"
TANZIL = "https://tanzil.net/trans/?type=xml&transID="
# File name -> (URL, version or date used in the report)
SOURCES = {
    "german_bubenheim_v1.1.6.xml": (QURANENC + "german_bubenheim", "v1.1.6"),
    "german_rwwad_v1.0.16.xml": (QURANENC + "german_rwwad", "v1.0.16"),
    "de.aburida.xml": (TANZIL + "de.aburida", "August 19, 2011"),
    "de.zaidan.xml": (TANZIL + "de.zaidan", "June 4, 2010"),
    "de.khoury.xml": (TANZIL + "de.khoury", "August 16, 2010"),
}


def fetch(name, url, expected):
    request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(request, timeout=120) as response:
        data = response.read()
    # Tanzil draws rules of hyphens inside an XML comment, which XML forbids.
    data = re.sub(rb"(?m)^# -{3,}", lambda rule: rule[0].replace(b"-", b"="), data)
    ayahs = sum(1 for _ in ET.fromstring(data).iter("aya"))
    if ayahs != 6236:
        raise ValueError(f"expected 6236 ayahs, got {ayahs}")
    (ROOT / name).write_bytes(data)
    print(f"{name}: {ayahs} ayahs")
    header = data[:3000].decode("utf-8", errors="replace")
    if not re.search(re.escape(expected) + r"(?!\d)", header):
        print(
            f"{name}: the source is no longer at {expected}; "
            "results may differ from the report",
            file=sys.stderr,
        )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--force", action="store_true", help="download again")
    args = parser.parse_args()
    failed = False
    for name, (url, expected) in SOURCES.items():
        if (ROOT / name).exists() and not args.force:
            print(f"{name}: already downloaded")
            continue
        try:
            fetch(name, url, expected)
        except (OSError, ValueError, ET.ParseError) as error:
            failed = True
            print(f"{name}: {error}", file=sys.stderr)
    return int(failed)


if __name__ == "__main__":
    sys.exit(main())
