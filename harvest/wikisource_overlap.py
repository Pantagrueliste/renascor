"""How much of the Wikisource texts of the Renascor Corpus is also held by another corpus collection?

    python3 harvest/wikisource_overlap.py INDEX.sqlite SNAPSHOT.sqlite OUT.json

Uses the fingerprint index of dedup.py (sampled shingles per text) and its near-duplicate rule: a Wikisource
text is held elsewhere when at least THRESH of its sampled shingles occur in one single text of a collection
outside the Wikisource family (exact copies included). Texts sharing only part of their shingles with another
text are reported as partial overlaps, not counted as duplicates. Words are the snapshot's own word counts.
"""
import collections
import json
import re
import sqlite3
import sys

THRESH, PARTIAL, MIN_SH = 0.8, 0.3, 5  # MIN_SH as in dedup.py: fewer sampled shingles, exact copies only
FAMILY = re.compile(r"Wikisource|Wikimammenn|^ArmenianWS$|^Azerbaijani_WS$|^SpanishGoldenAgeProse_WS$")


def main(index, snapshot, out):
    ix = sqlite3.connect(f"file:{index}?mode=ro", uri=True)
    sn = sqlite3.connect(f"file:{snapshot}?mode=ro", uri=True)
    docs = {d: (c, f, n, ex) for d, c, f, n, ex in
            ix.execute("SELECT doc, collection, filename, nsh, exact FROM docs WHERE side = 'rq'")}
    ws = {d for d, (c, *_rest) in docs.items() if FAMILY.search(c)}
    words = {(c, f): (w, ic, dup, lang) for c, f, w, ic, dup, lang in sn.execute(
        "SELECT collection, filename, wordcount, in_core, is_dup, lang_display FROM texts")}
    shingles = collections.defaultdict(list)
    for h, d in ix.execute("SELECT h, doc FROM sh"):
        if d in ws:
            shingles[d].append(h)
    by_exact = collections.defaultdict(set)
    for d, (c, f, n, ex) in docs.items():
        by_exact[ex].add(d)
    rows = []
    for d in ws:
        c, f, n, ex = docs[d]
        w, ic, dup, lang = words.get((c, f), (0, 0, 0, ""))
        if not ic:
            continue
        other = {o for o in by_exact[ex] if o not in ws and o != d} if ex else set()
        best, best_doc = (1.0, min(other)) if other else (0.0, None)
        if not other and len(shingles[d]) >= MIN_SH:
            cnt = collections.Counter()
            for h in shingles[d]:
                for (o,) in ix.execute("SELECT doc FROM sh WHERE h = ?", (h,)):
                    if o not in ws:
                        cnt[o] += 1
            if cnt:
                best_doc, k = cnt.most_common(1)[0]
                best = k / len(shingles[d])
        rows.append({"collection": c, "filename": f, "language": lang, "words": w, "is_dup": dup,
                     "share": round(best, 3), "against": docs[best_doc][0] if best_doc else None})
    tot = lambda rs: {"texts": len(rs), "words": sum(r["words"] for r in rs)}
    held = [r for r in rows if r["share"] >= THRESH or r["is_dup"]]
    part = [r for r in rows if PARTIAL <= r["share"] < THRESH and not r["is_dup"]]
    uniq = [r for r in rows if r["share"] < THRESH and not r["is_dup"]]
    against = collections.Counter()
    for r in held:
        against[r["against"] or "(marked is_dup)"] += r["words"]
    by_lang = collections.defaultdict(lambda: [0, 0, 0, 0])
    for r in rows:
        b = by_lang[r["language"]]
        b[0] += 1; b[1] += r["words"]
        if r in held:
            b[2] += 1; b[3] += r["words"]
    res = {"method": __doc__.strip(), "threshold": THRESH, "in_scope": tot(rows), "held_elsewhere": tot(held),
           "partial_overlap": tot(part), "unique": tot(uniq),
           "held_against": dict(against.most_common()),
           "by_language": {k: {"texts": v[0], "words": v[1], "held_texts": v[2], "held_words": v[3]}
                           for k, v in sorted(by_lang.items(), key=lambda kv: -kv[1][1])},
           "texts": sorted(rows, key=lambda r: -r["share"])}
    json.dump(res, open(out, "w"), indent=1, ensure_ascii=False)
    print(json.dumps({k: res[k] for k in ("in_scope", "held_elsewhere", "partial_overlap", "unique")}))
    print(json.dumps(dict(list(res["held_against"].items())[:12]), ensure_ascii=False))


if __name__ == "__main__":
    main(*sys.argv[1:4])
