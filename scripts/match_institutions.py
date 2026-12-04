#!/usr/bin/env python3
"""Match the 'institution' of each entry to organisations in ROR (Research Organization Registry).

The institution field is free text ("Huygens Institute (KNAW)", "University of X, with Y;
hosted by Z"). For the library exports (MARC 710, MODS name) we want the standard names of the
organisations behind it, with their ROR identifier. This script splits each text into parts,
asks the ROR affiliation-matching service for each part, keeps only the matches ROR itself marks
as certain ('chosen'), and writes them to data/institutions_ror.json:

  {"<entry id>": {"institution": "<text matched>", "organisations": [{"name": ..., "ror": ...}]}}

The file is meant to be reviewed: remove a wrong match by hand, add a missing one in the same
form. Entries already in the file are kept as they are unless their institution text changed
(or --all is given). build_site.py ignores a mapping whose text no longer matches the entry.

Usage:
    python scripts/match_institutions.py [--all] [--entries-dir DIR] [--out FILE]
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
OUT = REPO_ROOT / "data" / "institutions_ror.json"
API = "https://api.ror.org/v2/organizations?affiliation="
USER_AGENT = "renascor-catalogue (https://github.com/Pantagrueliste/renascor)"

SPLIT = re.compile(r"\s*(?:;|\s/\s|,|\bwith\b|\bin partnership with\b|\bin collaboration with\b|"
                   r"\bhosted (?:by|at|on)\b|\bpublished by\b|\bowner\b|\bsupported by\b)\s*")
NOT_RESPONSIBLE = re.compile(r"\b(?:funded|funding|grant|project\s+\S*\d|FWF|SNSF|AHRC|ERC|NEH)\b", re.I)


def parts(text: str) -> list[str]:
    """Candidate organisation names: the text without its parentheticals, its pieces, and the
    parentheticals that are not grants or funders."""
    out = []
    parens = re.findall(r"\(([^()]*)\)", text)
    bare = re.sub(r"\s*\([^()]*\)", "", text)
    for piece in [bare] + SPLIT.split(bare) + parens:
        piece = re.sub(r"^(?:the|and)\s+", "", piece.strip(" ,.;:"), flags=re.I)
        if len(piece) < 3 or NOT_RESPONSIBLE.search(piece):
            continue
        out.append(piece)
    return list(dict.fromkeys(out))


def ror_match(query: str) -> list[dict]:
    req = urllib.request.Request(API + urllib.parse.quote(query), headers={"User-Agent": USER_AGENT})
    for attempt in range(4):
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                items = json.load(resp).get("items", [])
            break
        except Exception as e:  # noqa: BLE001  (network: retry, then give up on this query)
            if attempt == 3:
                print(f"  ROR query failed for {query!r}: {e}", file=sys.stderr)
                return []
            time.sleep(2 ** attempt)
    found = []
    for it in items:
        if not it.get("chosen"):
            continue
        org = it["organization"]
        name = next((n["value"] for n in org["names"] if "ror_display" in n["types"]), org["names"][0]["value"])
        found.append({"name": name, "ror": org["id"]})
    return found


def match(text: str) -> list[dict]:
    orgs = {}
    for p in parts(text):
        for o in ror_match(p):
            orgs.setdefault(o["ror"], o)
        time.sleep(0.2)                          # stay well under ROR's rate limit
    return list(orgs.values())


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--entries-dir", type=Path, default=REPO_ROOT / "data" / "entries")
    ap.add_argument("--out", type=Path, default=OUT)
    ap.add_argument("--all", action="store_true", help="match every entry again")
    args = ap.parse_args(argv)
    current = json.loads(args.out.read_text(encoding="utf-8")) if args.out.exists() else {}
    result = {}
    for path in sorted(args.entries_dir.glob("*.json")):
        eid = path.stem
        text = json.loads(path.read_text(encoding="utf-8")).get("institution")
        if not text:
            continue
        old = current.get(eid)
        if old and old.get("institution") == text and not args.all:
            result[eid] = old
            continue
        result[eid] = {"institution": text, "organisations": match(text)}
        print(f"{eid}: {', '.join(o['name'] for o in result[eid]['organisations']) or '(no match)'}")
    args.out.write_text(json.dumps(result, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    matched = sum(1 for v in result.values() if v["organisations"])
    print(f"{matched} of {len(result)} institutions matched to ROR -> {args.out.name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
