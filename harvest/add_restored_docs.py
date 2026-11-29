"""Add the restored texts of unresolved corpus rows to an existing fingerprint index (incremental pass).

    RQ_ROOT=... python3 harvest/add_restored_docs.py INDEX.sqlite NEW_DOCS.json RESTORED.jsonl [RESTORED2.jsonl ...]

RESTORED*.jsonl are staging records {collection, filename, raw} written from the corpus backup or the Atlas
archives (see harvest/README.md); rows already in the index are skipped. The doc ids added are written to
NEW_DOCS.json for cross_dedup.py (RQ_ONLY_DOCS), which then looks only for duplicates involving them.
"""
import json
import os
import sqlite3
import sys
from multiprocessing import Pool

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fingerprint import fingerprint  # noqa: E402


def _work(rec):
    n, ex, hs = fingerprint(rec[2])
    return rec[0], rec[1], n, ex, hs


def records(paths, have):
    for p in paths:
        for line in open(p, encoding="utf-8"):
            r = json.loads(line)
            key = (r["collection"], r["filename"])
            if key not in have:
                have.add(key)
                yield (r["collection"], r["filename"], r["raw"])


def main(index, out, *paths):
    con = sqlite3.connect(index)
    have = set(con.execute("SELECT collection, filename FROM docs"))
    start = con.execute("SELECT COALESCE(MAX(doc), 0) + 1 FROM docs").fetchone()[0]
    new = []
    with Pool(int(os.environ.get("RQ_WORKERS", "8"))) as pool:
        for k, (c, f, n, ex, hs) in enumerate(pool.imap(_work, records(paths, have), chunksize=16)):
            doc = start + k
            con.execute("INSERT INTO docs VALUES (?,?,?,?,?,?,?,?)", (doc, "rq", c, f, "restored", n, ex, len(hs)))
            con.executemany("INSERT INTO sh VALUES (?,?)", [(h, doc) for h in hs])
            new.append(doc)
            if k % 2000 == 0:
                con.commit()
                print(k, flush=True)
    con.commit()
    json.dump(new, open(out, "w"))
    print("added", len(new), flush=True)


if __name__ == "__main__":
    main(*sys.argv[1:])
