"""Build the Renascor Corpus snapshot v2026.10 = frozen v2026.06 + the October 2026 catalogue harvest.

The frozen database is copied, never modified. Harvested texts are ingested with RQ's own ingest_texts
(same word counter, language normaliser, 1450-1700 window and junk filter). Duplicates follow the RQ
policy: exact normalised-text duplicates, and near-duplicates of the same upstream files (the same
resource, or a corpus collection that took its texts from that resource), get is_dup=1.

    python3 build_snapshot.py dedup_final.json OUT.sqlite
"""
import glob
import json
import os
import shutil
import sqlite3
import sys

import os as _os
RQ = _os.environ.get("RQ_ROOT", _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "..", "RQ"))
sys.path.insert(0, RQ + "/scripts/overnight")
from ingest_lib import ingest_texts  # noqa: E402

FROZEN = _os.environ.get("RQ_BASE_DB", RQ + "/data/backups/corpus_master.2026-06-26.FROZEN.sqlite")
HARVEST = RQ + "/data/raw/" + _os.environ.get("RQ_HARVEST_TAG", "renascor_2026-10")
# Corpus collections that hold the same upstream files as a harvested resource.
SAME_SOURCE = {
    "textgrid-repository": ("RQ:TextGrid_German",),
    "openedges": ("RQ:OpenEDGeS",),
    "poeti-d-italia-in-lingua-latina": ("RQ:CorpusCorp",),
}


# Frozen collections whose resource is now excluded from the catalogue (data/rejected.json): their rows stay in
# the copy but are taken out of scope (in_core=0), so the snapshot counts catalogued resources only.
EXCLUDED_FROZEN: dict[str, str] = {}  # {"Collection": "record-id"}
REJECTED = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "rejected.json")
# Undated frozen texts later dated outside 1450-1700: they get their year and leave the scope (in_core=0),
# as the frozen database already does for dated texts outside the window.
DATED_OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "dated_out_of_window.json")


def apply_dated_out(con):
    for t in json.load(open(DATED_OUT))["texts"]:
        assert not 1450 <= t["year"] <= 1700, t["filename"]
        cur = con.execute("UPDATE texts SET year = ?, century = ?, date_confidence = 'work_date', in_core = 0, "
                          "in_sens = 0 WHERE collection = ? AND filename = ? AND year IS NULL",
                          (t["year"], t["year"] // 100 + 1, t["collection"], t["filename"]))
        assert cur.rowcount == 1, t["filename"]


CORRECTIONS = _os.environ.get("RQ_CORRECTIONS")  # e.g. harvest/corrections_2026-11d.json


def apply_corrections(con, rejected):
    """Owner decisions on earlier harvests (see the comment of the corrections file)."""
    c = json.load(open(CORRECTIONS))
    done = {"renamed": {}, "marked_dup": {}, "out_of_scope": {}}
    for old, new in c.get("rename", {}).items():
        done["renamed"][old] = con.execute("UPDATE texts SET collection = ? WHERE collection = ?", (new, old)).rowcount
        assert done["renamed"][old], old
    if c.get("repeated_rows"):
        # the same (collection, filename) ingested twice: the first row stays, the others are duplicates
        done["repeated_rows"] = con.execute(
            "UPDATE texts SET is_dup = 1 WHERE in_core = 1 AND is_dup = 0 AND rowid NOT IN "
            "(SELECT MIN(rowid) FROM texts WHERE in_core = 1 GROUP BY collection, filename)").rowcount
    keep = set(c.get("rename", {}).values()) | {m["collection"] for m in c.get("mark_dup", [])}
    for m in c.get("mark_dup", []):
        if m.get("all"):
            n = con.execute("UPDATE texts SET is_dup = 1 WHERE collection = ?", (m["collection"],)).rowcount
        else:
            # one pass over the table (texts has no index on collection/filename); a text ingested twice has
            # two rows, both marked
            con.execute("CREATE TEMP TABLE IF NOT EXISTS mark(collection TEXT, filename TEXT)")
            con.execute("DELETE FROM mark")
            con.executemany("INSERT INTO mark VALUES (?, ?)", [(m["collection"], f) for f in m["filenames"]])
            found = con.execute("SELECT COUNT(DISTINCT t.filename) FROM texts t JOIN mark k ON "
                                "t.collection = k.collection AND t.filename = k.filename").fetchone()[0]
            assert found == len(set(m["filenames"])), (m["collection"], found, len(set(m["filenames"])))
            n = con.execute("UPDATE texts SET is_dup = 1 WHERE collection = ? AND filename IN "
                            "(SELECT filename FROM mark)", (m["collection"],)).rowcount
        done["marked_dup"][m["collection"]] = n
    for (coll,) in con.execute("SELECT DISTINCT collection FROM texts WHERE collection LIKE 'Renascor\\_%' ESCAPE '\\'").fetchall():
        if coll in keep or coll[len("Renascor_"):] not in rejected:
            continue
        n = con.execute("UPDATE texts SET in_core = 0, in_sens = 0 WHERE collection = ? AND in_core = 1", (coll,)).rowcount
        if n:
            done["out_of_scope"][coll] = n
    print("corrections", done, flush=True)
    return done


def is_policy_dup(rid, d):
    a = d["against"]
    return (d["kind"] == "exact" or a.split("/")[0] == rid
            or any(a.startswith(p) for p in SAME_SOURCE.get(rid, ())))


def main(dedup_path, out):
    if os.path.exists(out):
        raise SystemExit(f"{out} exists")
    dedup = json.load(open(dedup_path))
    shutil.copyfile(FROZEN, out)
    rejected = {r["id"] for r in json.load(open(REJECTED))["rejected"]}
    con = sqlite3.connect(out)
    for coll, rid in EXCLUDED_FROZEN.items():
        assert rid in rejected, rid
        con.execute("UPDATE texts SET in_core = 0, in_sens = 0 WHERE collection = ?", (coll,))
    if _os.path.abspath(FROZEN).endswith("FROZEN.sqlite"):
        apply_dated_out(con)  # already applied in snapshots built on top of the frozen corpus
    corrections = apply_corrections(con, rejected) if CORRECTIONS else {}
    con.commit()
    con.close()
    summary = {"corrections": corrections} if corrections else {}
    for p in sorted(glob.glob(HARVEST + "/*/staging.jsonl")):
        rid = os.path.basename(os.path.dirname(p))
        if rid in rejected:  # harvested before the resource was excluded
            continue
        # A resource staged again (a corrected harvest) replaces the rows of its earlier harvest.
        con = sqlite3.connect(out)
        replaced = con.execute("DELETE FROM texts WHERE collection = ?", (f"Renascor_{rid}",)).rowcount
        con.commit()
        con.close()
        dups = {d["filename"] for d in dedup.get(rid, {}).get("dups", []) if is_policy_dup(rid, d)}
        recs = []
        for line in open(p, encoding="utf-8"):
            if not line.strip():
                continue
            r = json.loads(line)
            r["collection"] = f"Renascor_{rid}"
            r["is_dup"] = 1 if r["filename"] in dups else 0
            r.setdefault("era", "renaissance")
            recs.append(r)
        rep = ingest_texts(recs, out, rebuild_viz=False)
        summary[rid] = {"replaced_rows": replaced, "inserted": rep["inserted_rows"], "in_core": rep["in_core_added"],
                        "in_core_words": rep["in_core_words_added"], "junk": len(rep["skipped_junk"]),
                        "skipped_dup": len(rep["skipped_dup"]), "policy_dups": len(dups)}
        print(rid, summary[rid], flush=True)
    json.dump(summary, open(out + ".ingest.json", "w"), indent=1)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
