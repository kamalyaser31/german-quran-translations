"""Validate verdicts.jsonl: coverage, allowed values, and verbatim quotes."""

import argparse
import json
import sys

from build_sample import ROOT, TAFSIRS, TRANSLATIONS, clean, find_tafsir
from build_sample import load_json, load_translation

IDS = dict(zip(("bubenheim", "rowwad", "rassoul", "zaidan", "khoury"), TRANSLATIONS))
RATINGS = {"sound", "deficient", "salaf_view", "rejected"}


def sample_keys():
    sample = load_json("sample")
    disputed = [key for keys in sample["disputed"].values() for key in keys]
    return disputed + sample["teaching"] + sample["random"]


def check_entry(entry, translations, tafsirs):
    key = entry["key"]
    if not entry["point"].strip():
        yield "empty point"
    if not isinstance(entry["needs_explanation"], bool):
        yield "needs_explanation must be true or false"
    if entry["confidence"] not in {"high", "low"}:
        yield "confidence must be high or low"
    if not entry["evidence"]:
        yield "no tafsir evidence"
    for item in entry["evidence"]:
        name, quote = item["tafsir"], clean(item["quote"])
        if name not in TAFSIRS:
            yield f"unknown tafsir {name}"
        elif not quote or quote not in find_tafsir(tafsirs[name], key)[1]:
            yield f"quote is not in {name}: {quote[:60]}"
    ratings = entry["translations"]
    if set(ratings) != set(IDS):
        yield f"translations must be exactly {', '.join(IDS)}"
        return
    for name, item in ratings.items():
        if item["rating"] not in RATINGS:
            yield f"{name}: unknown rating {item['rating']}"
        quote = clean(item["quote"])
        if not quote or quote not in clean(translations[name][key]):
            yield f"{name}: quote is not in the translation: {quote[:60]}"
        if not item["reason"].strip():
            yield f"{name}: empty reason"
    for field in ("best", "clearest"):
        for name in entry[field]:
            if name not in ratings:
                yield f"{field}: unknown translation {name}"
            elif ratings[name]["rating"] == "rejected":
                yield f"{field}: {name} is rated rejected"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--partial", action="store_true", help="allow missing ayahs and list the next"
    )
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")

    path = ROOT / "verdicts.jsonl"
    lines = path.read_text(encoding="utf-8").splitlines() if path.exists() else []
    translations = {
        name: load_translation(ROOT / TRANSLATIONS[label])
        for name, label in IDS.items()
    }
    tafsirs = {name: load_json(f"tafsirs/{name}") for name in TAFSIRS}
    wanted, seen, errors = sample_keys(), set(), 0

    for number, line in enumerate(lines, 1):
        if not line.strip():
            continue
        try:
            entry = json.loads(line)
            key = entry["key"]
            problems = list(check_entry(entry, translations, tafsirs))
            if key not in wanted:
                problems.append("not in the sample")
            if key in seen:
                problems.append("duplicate")
            seen.add(key)
        except (KeyError, TypeError, AttributeError, ValueError) as error:
            key, problems = "?", [f"bad entry: {error!r}"]
        for problem in problems:
            errors += 1
            print(f"line {number} ({key}): {problem}", file=sys.stderr)

    missing = [key for key in wanted if key not in seen]
    print(f"{len(seen)} of {len(wanted)} ayahs judged, {errors} errors")
    if missing:
        print("next:", " ".join(missing[:10]))
    return int(bool(errors) or (bool(missing) and not args.partial))


if __name__ == "__main__":
    sys.exit(main())
