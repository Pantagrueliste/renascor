"""Shingle fingerprints for near-duplicate detection between harvested texts and the frozen RQ corpus.

Text -> RQ primary text (extract_primary_text) -> normalised words (lowercase, no diacritics,
letters only, u/v and i/j merged) -> 5-word shingles -> crc32 -> keep hashes with h % MOD == 0.
Also an exact hash of the whole normalised word sequence.

    python3 fingerprint.py index-rq OUT.sqlite     # index the frozen corpus (resolvable texts)
"""
from __future__ import annotations

import collections
import glob
import json
import os
import re
import sqlite3
import sys
import unicodedata
import zlib
from multiprocessing import Pool

import os as _os
RQ = _os.environ.get("RQ_ROOT", _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "RQ"))
sys.path.insert(0, RQ + "/src")
from rqfootprint.textstats import extract_primary_text  # noqa: E402

FROZEN = _os.environ.get("RQ_INDEX_DB", RQ + "/data/backups/corpus_master.2026-06-26.FROZEN.sqlite")
SKIP_TAGS = tuple(_os.environ.get("RQ_SKIP_TAGS", "renascor_2026-10").split(","))
MOD = 32
K = 5
# Letters of every script (29 Nov 2026: the former [^a-z] kept only Latin letters, so Arabic, Hebrew, Greek or
# Cyrillic texts were fingerprinted on the Latin words of their metadata alone).
_NONLET = re.compile(r"[\W\d_]+")


def words(raw: str) -> list[str]:
    text, _ = extract_primary_text(raw)
    t = unicodedata.normalize("NFKD", text.lower())
    t = "".join(c for c in t if not unicodedata.combining(c))
    t = t.replace("v", "u").replace("j", "i").replace("ſ", "s")
    return [w for w in _NONLET.sub(" ", t).split() if w]


def fingerprint(raw: str) -> tuple[int, int, list[int]]:
    """(number of words, exact hash of the word sequence, sampled shingle hashes)."""
    ws = words(raw)
    exact = zlib.crc32(" ".join(ws).encode()) if ws else 0
    hs = set()
    for i in range(len(ws) - K + 1):
        h = zlib.crc32(" ".join(ws[i:i + K]).encode())
        if h % MOD == 0:
            hs.add(h)
    return len(ws), exact, sorted(hs)


def _work(task):
    doc, coll, fn, src = task
    try:
        if src[0] == "file":
            raw = open(src[1], encoding="utf-8", errors="replace").read()
        else:
            raw = src[1]
        n, ex, hs = fingerprint(raw)
        return doc, coll, fn, src[0] == "file" and src[1] or "stage", n, ex, hs
    except Exception as e:  # noqa: BLE001
        return doc, coll, fn, f"error {e}", 0, 0, []


UNRESOLVED: list = []  # (collection, filename) of corpus texts whose raw file was not found: left out of the index


def rebuild_paths() -> dict:
    """Raw-file paths recorded by RQ's rebuild databases, for corpus rows whose own path is empty."""
    out = {}
    for db in sorted(glob.glob(RQ + "/data/processed/rebuild_*.sqlite")):
        try:
            con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
            for c, f, p in con.execute("SELECT collection, filename, path FROM texts WHERE path IS NOT NULL AND path <> ''"):
                out.setdefault((c, f), p)
        except sqlite3.Error:
            continue
    return out


TEXT_EXTS = (".txt", ".xml", ".html", ".htm", ".tei", ".md", ".vrt", ".lem", ".conllu", ".json", ".psd")
SKIP_EXTS = (".jpg", ".gif", ".png", ".pdf", ".zip", ".gz", ".jsonl", ".tsv", ".sqlite", ".log")


def _stem(f: str) -> str:
    """The whole file name, lower-cased, without a known text extension (never cut at an inner dot)."""
    b = os.path.basename(f or "").lower()
    for e in TEXT_EXTS:
        if b.endswith(e):
            return b[: -len(e)]
    return b


def _norm(x: str) -> str:
    return re.sub(r"[^a-z0-9]", "", (x or "").lower())


def tasks():
    """Raw text of every in-scope corpus row, resolved without guessing (rules of 29 Nov 2026).

    1. Harvested rows (Renascor_*) are skipped: index_add_harvests.py adds them from their own staging files.
    2. A staging record is used only for its own (collection, filename).
    3. A path recorded in the snapshot or in RQ's rebuild databases is used as is.
    4. Otherwise a raw file with the same whole name (known text extension aside); when several files share
       it, the one whose path ends with the recorded path, else the row is left unresolved (UNRESOLVED).
    The previous rule (first dot, first candidate, any collection's staging record of the same file name)
    fingerprinted thousands of rows with another text.
    """
    con = sqlite3.connect(f"file:{FROZEN}?mode=ro", uri=True)
    rows = [r for r in con.execute("SELECT collection, filename, path FROM texts WHERE in_core=1 AND is_dup=0")
            if not r[0].startswith("Renascor_")]
    want = {(c, f) for c, f, _ in rows}
    by_name = collections.defaultdict(set)
    for c, f, _ in rows:
        by_name[f].add(c)
    done = set()
    for p in glob.glob(RQ + "/data/raw/**/*.jsonl", recursive=True):
        if any(t in p for t in SKIP_TAGS):
            continue
        for line in open(p, encoding="utf-8", errors="replace"):
            try:
                r = json.loads(line)
            except Exception:  # noqa: BLE001
                continue
            if not isinstance(r, dict) or not r.get("raw") or "filename" not in r:
                continue
            key = (r.get("collection"), r["filename"])
            if key not in want:
                # a staging file of the collection's own raw folder, under a sub-collection name
                folder = _norm(os.path.basename(os.path.dirname(p)))
                owners = [c for c in by_name.get(r["filename"], ()) if _norm(c) == folder]
                if len(owners) == 1:
                    key = (owners[0], r["filename"])
            if key in want and key not in done:
                done.add(key)
                yield (key[0], key[1], ("stage", r["raw"]))
    files = collections.defaultdict(list)
    for root, _, fs in os.walk(RQ + "/data/raw"):
        if any(t in root for t in SKIP_TAGS):
            continue
        for f in fs:
            if f.startswith(".") or f.lower().endswith(SKIP_EXTS):
                continue
            files[_stem(f)].append(os.path.join(root, f))
    paths = rebuild_paths()
    for c, f, p in rows:
        if (c, f) in done:
            continue
        p = p or paths.get((c, f), "")
        tries = [p] if os.path.isabs(p) else [os.path.join(RQ, p), os.path.join(RQ, "data", "raw", p)] if p else []
        exact = next((x for x in tries if os.path.isfile(x) and not os.path.basename(x).startswith(".")), "")
        if exact:
            done.add((c, f))
            yield (c, f, ("file", exact))
            continue
        cands = (files.get(_stem(f), []) if _stem(f) else []) or (files.get(_stem(p), []) if _stem(p) else [])
        hint = {_norm(p.split("/")[0]) if "/" in p else "", _norm(c)} - {""}

        def in_folder(x):  # in the recorded folder, or in a folder named after the collection
            return (p and x.endswith(p)) or bool(hint & {_norm(d) for d in os.path.relpath(x, RQ + "/data/raw").split(os.sep)[:-1]})
        if len(cands) > 1:
            cands = [x for x in cands if in_folder(x)]
        if not cands:
            # last resort: the name shortened at its last dots (TCP 'A00001.P5' -> 'A00001'), in the collection's folder only
            stem = _stem(f)
            while "." in stem and not cands:
                stem = stem.rsplit(".", 1)[0]
                cands = [x for x in files.get(stem, []) if in_folder(x)]
        if len(cands) != 1:
            UNRESOLVED.append((c, f))
            continue
        done.add((c, f))
        yield (c, f, ("file", cands[0]))


def schema(con):
    con.executescript("""
    CREATE TABLE IF NOT EXISTS docs(doc INTEGER PRIMARY KEY, side TEXT, collection TEXT, filename TEXT,
        src TEXT, nwords INTEGER, exact INTEGER, nsh INTEGER);
    CREATE TABLE IF NOT EXISTS sh(h INTEGER, doc INTEGER);
    """)


def index_rq(out):
    con = sqlite3.connect(out)
    schema(con)
    ts = [(i, c, f, s) for i, (c, f, s) in enumerate(tasks())]
    print("tasks", len(ts), flush=True)
    with Pool(int(os.environ.get("RQ_WORKERS", "8"))) as pool:
        for k, (doc, c, f, src, n, ex, hs) in enumerate(pool.imap_unordered(_work, ts, chunksize=16)):
            con.execute("INSERT INTO docs VALUES (?,?,?,?,?,?,?,?)", (doc, "rq", c, f, src, n, ex, len(hs)))
            con.executemany("INSERT INTO sh VALUES (?,?)", [(h, doc) for h in hs])
            if k % 5000 == 0:
                con.commit()
                print(k, flush=True)
    con.commit()
    if UNRESOLVED:
        json.dump(sorted(UNRESOLVED), open(out + ".unresolved.json", "w"), indent=0)
        print("unresolved (raw file not found, not indexed):", len(UNRESOLVED), "->", out + ".unresolved.json", flush=True)
    con.execute("CREATE INDEX IF NOT EXISTS sh_h ON sh(h)")
    con.execute("CREATE INDEX IF NOT EXISTS docs_exact ON docs(exact)")
    con.commit()
    print("done", con.execute("SELECT COUNT(*), SUM(nwords) FROM docs").fetchone())


if __name__ == "__main__":
    if sys.argv[1] == "index-rq":
        index_rq(sys.argv[2])


DIRS = {
    "OpenEDGeS": ["openedges"], "CKCC_Epistolarium": ["ckcc"], "NOSCEMUS": ["noscemus"],
    "LiberLiber": ["liberliber"], "CorpusCorp": ["corpuscorp"], "OSTA": ["osta"],
    "Estilometria_SigloOro": ["estilometria"], "SPXVI_Polish16c": ["spxvi"], "EMLAP": ["emlap"],
    "ReF_ENHG": ["ref", "ref_dl"], "DiBiLit_German": ["dibilit"], "IMPACTes_OriginalImprint": ["impactes"],
    "DTAE_16c": ["dtae", "dtae_dumps"], "CroALa": ["croala"],
}
TEXT_EXT = (".xml", ".txt", ".vrt", ".html", ".htm", ".tei", ".md")


def _work_file(task):
    doc, coll, path = task
    try:
        raw = open(path, encoding="utf-8", errors="replace").read()
        n, ex, hs = fingerprint(raw)
        return doc, coll, path, n, ex, hs
    except Exception as e:  # noqa: BLE001
        return doc, coll, f"error {e}", 0, 0, []


def index_dirs(out):
    con = sqlite3.connect(out)
    have = {r[0] for r in con.execute("SELECT src FROM docs")}
    start = con.execute("SELECT COALESCE(MAX(doc), 0) + 1 FROM docs").fetchone()[0]
    ts = []
    for coll, ds in DIRS.items():
        for d in ds:
            for root, _, fs in os.walk(f"{RQ}/data/raw/{d}"):
                for f in fs:
                    p = os.path.join(root, f)
                    if f.lower().endswith(TEXT_EXT) and p not in have and os.path.getsize(p) < 200_000_000:
                        ts.append((start + len(ts), coll, p))
    print("tasks", len(ts), flush=True)
    with Pool(int(os.environ.get("RQ_WORKERS", "8"))) as pool:
        for k, (doc, c, p, n, ex, hs) in enumerate(pool.imap_unordered(_work_file, ts, chunksize=8)):
            con.execute("INSERT INTO docs VALUES (?,?,?,?,?,?,?,?)", (doc, "rq", c, os.path.basename(p), p, n, ex, len(hs)))
            con.executemany("INSERT INTO sh VALUES (?,?)", [(h, doc) for h in hs])
            if k % 5000 == 0:
                con.commit()
                print(k, flush=True)
    con.commit()
    print("done", con.execute("SELECT COUNT(*), SUM(nwords) FROM docs").fetchone())


if __name__ == "__main__" and sys.argv[1] == "index-dirs":
    index_dirs(sys.argv[2])
