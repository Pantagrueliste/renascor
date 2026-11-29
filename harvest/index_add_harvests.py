"""Add the catalogue harvests already in a snapshot to a fingerprint index (for the deduplication of a later harvest).

`fingerprint.py index-rq` skips the staging files of the harvest tags in RQ_SKIP_TAGS, so an index built for one
harvest holds only the corpus texts, not the harvested Renascor_* texts. Before deduplicating the next harvest,
this script adds, for every harvest tag given, the staged texts that the snapshot kept (in_core=1, is_dup=0),
with the same fingerprint, so that the new harvest is also compared with the earlier ones.

    RQ_ROOT=... python3 index_add_harvests.py INDEX.sqlite SNAPSHOT.sqlite renascor_2026-10,renascor_2026-11,renascor_2026-11b
"""
import glob
import json
import os
import sqlite3
import sys
from multiprocessing import Pool

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fingerprint import RQ, fingerprint  # noqa: E402


def _work(task):
    doc, coll, fn, raw = task
    try:
        n, ex, hs = fingerprint(raw)
    except Exception:  # noqa: BLE001
        n, ex, hs = 0, 0, []
    return doc, coll, fn, n, ex, hs


def main(index, snapshot, tags):
    snap = sqlite3.connect(f"file:{snapshot}?mode=ro", uri=True)
    keep = {(c, f) for c, f in snap.execute(
        "SELECT collection, filename FROM texts WHERE collection LIKE 'Renascor_%' AND in_core=1 AND is_dup=0")}
    con = sqlite3.connect(index)
    have = {(c, f) for c, f in con.execute("SELECT collection, filename FROM docs WHERE collection LIKE 'Renascor_%'")}
    start = con.execute("SELECT COALESCE(MAX(doc), 0) + 1 FROM docs").fetchone()[0]
    tasks = []
    for tag in tags:
        for p in sorted(glob.glob(f"{RQ}/data/raw/{tag}/*/staging.jsonl")):
            coll = "Renascor_" + os.path.basename(os.path.dirname(p))
            for line in open(p, encoding="utf-8", errors="replace"):
                if not line.strip():
                    continue
                r = json.loads(line)
                key = (coll, r.get("filename"))
                if key in keep and key not in have and r.get("raw"):
                    have.add(key)
                    tasks.append((start + len(tasks), coll, r["filename"], r["raw"]))
    print("to add", len(tasks), "of", len(keep), "kept harvested texts", flush=True)
    with Pool(int(os.environ.get("RQ_WORKERS", "8"))) as pool:
        for k, (doc, c, f, n, ex, hs) in enumerate(pool.imap_unordered(_work, tasks, chunksize=16)):
            con.execute("INSERT INTO docs VALUES (?,?,?,?,?,?,?,?)", (doc, "rq", c, f, "stage", n, ex, len(hs)))
            con.executemany("INSERT INTO sh VALUES (?,?)", [(h, doc) for h in hs])
            if k % 5000 == 0:
                con.commit()
                print(k, flush=True)
    con.commit()
    print("done", con.execute("SELECT COUNT(*), SUM(nwords) FROM docs WHERE collection LIKE 'Renascor_%'").fetchone())


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], sys.argv[3].split(","))
