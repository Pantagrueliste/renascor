"""Restore the raw text of corpus rows that fingerprint.py could not resolve, from archives copied from Hypatia.

    RQ_ROOT=... python3 harvest/restore_raw_staging.py UNRESOLVED.json SNAPSHOT.sqlite RESTORED_DIR

UNRESOLVED.json is the list written by fingerprint.py index-rq; RESTORED_DIR holds the extracted archives of
renascor-atlas-data/ner/layer_v1/archive_in (checksums in its SHA256SUMS). A file is matched to a row when its
name equals the row's file name (any folder or stacked extension aside), or the row's file name without a
collection prefix (WS_pl_, dracor_eng_, ...), or shares its Wikisource page id or NOSCEMUS id,
AND its word count (RQ's own counter) is within TOL of the row's word count in the snapshot; a row with no file
or more than one passing file is left unresolved. The matched texts are written as staging records
(RESTORED_DIR/_staging/restored.jsonl), which fingerprint.py reads by exact (collection, filename).
"""
import collections
import json
import os
import re
import sqlite3
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from hlib import stats  # noqa: E402

TOL = 0.03
EXTS = (".txt", ".xml", ".html", ".htm", ".tei", ".md")


def variants(name, path=""):
    """Keys under which a row name or a file is looked up (lower case)."""
    b = re.split(r"[\\/]", name)[-1]
    while True:  # strip stacked extensions (10235.xml.txt)
        low = b.lower()
        e = next((e for e in EXTS if low.endswith(e)), None)
        if not e:
            break
        b = b[: -len(e)]
    out = [b.lower()]
    m = re.match(r"^(?:WS_[a-z]{2,3}_|dracor_[a-z]{2,4}_|nakala_|latinlib_|gutenberg_[a-z]{2}_|[A-Za-z]+_)(.+)$", b)
    if m:
        out.append(m.group(1).lower())
    pid = re.search(r"pid_?(\d+)", b)
    if pid:  # Wikisource page id (Bibles: WS_pl_Bible_pid8491_... and pid_8491.txt)
        out.append("pid:" + pid.group(1))
    nos = re.match(r"noscemus_(\d+)_", b)
    if nos:
        out.append("noscemus:" + nos.group(1))
    if path and re.fullmatch(r"\d+", os.path.basename(os.path.dirname(path))) and "noscemus" in path.lower():
        out.append("noscemus:" + os.path.basename(os.path.dirname(path)))
    return out


def main(unresolved, snapshot, root):
    rows = json.load(open(unresolved))
    sn = sqlite3.connect(f"file:{snapshot}?mode=ro", uri=True)
    wc = {}
    for c, f, w in sn.execute("SELECT collection, filename, wordcount FROM texts WHERE in_core = 1"):
        wc[(c, f)] = w
    files = collections.defaultdict(list)
    for dirpath, _, fs in os.walk(root):
        if "/_staging" in dirpath:
            continue
        for f in fs:
            if f.lower().endswith(EXTS) and not f.startswith("."):
                full = os.path.join(dirpath, f)
                vs = variants(f, full)
                for v in [vs[0]] + [x for x in vs if ":" in x]:
                    files[v].append(full)
    out_dir = os.path.join(root, "_staging")
    os.makedirs(out_dir, exist_ok=True)
    done, why = 0, collections.Counter()
    cache = {}
    with open(os.path.join(out_dir, "restored.jsonl"), "w", encoding="utf-8") as fh:
        for c, f in rows:
            target = wc.get((c, f))
            cands = []
            for v in variants(f):
                cands += files.get(v, [])
            if not cands or not target:
                why["no file" if target else "no word count"] += 1
                continue
            ok = []
            for p in set(cands):
                if p not in cache:
                    raw = open(p, encoding="utf-8", errors="replace").read()
                    cache[p] = (raw, stats(raw)["words"])
                if abs(cache[p][1] - target) <= TOL * target:
                    ok.append(p)
            if len(ok) != 1:
                why["ambiguous" if ok else "word count differs"] += 1
                continue
            fh.write(json.dumps({"collection": c, "filename": f, "raw": cache[ok[0]][0],
                                 "source_file": os.path.relpath(ok[0], root)}, ensure_ascii=False) + "\n")
            done += 1
    print(json.dumps({"rows": len(rows), "restored": done, "not_restored": dict(why)}))


if __name__ == "__main__":
    main(*sys.argv[1:4])
