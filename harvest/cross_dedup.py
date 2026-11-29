"""Find duplicate texts across the whole Renascor Corpus (all collections), with the rule of dedup.py.

    python3 harvest/cross_dedup.py INDEX.sqlite SNAPSHOT.sqlite OUT.json

A text A of the corpus (in scope, not yet marked is_dup) duplicates a text B of another or the same collection
when A and B are exact copies (same normalised word sequence), or when A has at least MIN_SH sampled shingles
and at least THRESH of them occur in B alone. The pair is recorded with both shares: share_a (how much of A is
in B) and share_b (how much of B is in A); share_b >= THRESH too means the two are interchangeable copies.
B can be an index document that stands for a whole raw file of a collection (fingerprint.py index-dirs): it
cannot itself be marked, but it shows that A's text is held by that collection.
Which copy is kept is decided afterwards (resolve_dups.py); this script only measures.
"""
import collections
import json
import os
import sqlite3
import sys
from multiprocessing import Pool

THRESH, MIN_SH = 0.8, 5
G = {}


def init(index, nsh=None):
    G["ix"] = sqlite3.connect(f"file:{index}?mode=ro", uri=True)
    G["nsh"] = nsh


def work(task):
    doc, hs = task
    cnt = collections.Counter()
    for h in hs:
        for (o,) in G["ix"].execute("SELECT doc FROM sh WHERE h = ?", (h,)):
            if o != doc:
                cnt[o] += 1
    out = []
    if G.get("nsh") is None:
        for o, k in cnt.most_common(3):
            if k / len(hs) >= THRESH:
                out.append((o, k))
    else:  # incremental pass: also the older texts that lie inside this new one
        for o, k in cnt.items():
            n_o = G["nsh"].get(o, 0)
            if k / len(hs) >= THRESH or (n_o >= MIN_SH and k / n_o >= THRESH):
                out.append((o, k))
    return doc, len(hs), out


def main(index, snapshot, out):
    ix = sqlite3.connect(f"file:{index}?mode=ro", uri=True)
    sn = sqlite3.connect(f"file:{snapshot}?mode=ro", uri=True)
    rows = {(c, f): (ic, dup, w) for c, f, ic, dup, w in
            sn.execute("SELECT collection, filename, in_core, is_dup, wordcount FROM texts")}
    docs = {}
    for d, c, f, n, ex, nsh in ix.execute("SELECT doc, collection, filename, nwords, exact, nsh FROM docs"):
        r = rows.get((c, f))
        if r is None:
            docs[d] = {"c": c, "f": f, "mapped": False, "ref": True, "n": n, "ex": ex, "nsh": nsh, "w": n}
        else:
            ic, dup, w = r
            docs[d] = {"c": c, "f": f, "mapped": True, "ref": ic == 1 and dup == 0, "n": n, "ex": ex, "nsh": nsh, "w": w}
    cand = [d for d, v in docs.items() if v["mapped"] and v["ref"]]
    # Incremental pass (RQ_ONLY_DOCS = JSON list of doc ids added by add_restored_docs.py): only duplicates that
    # involve those texts, in both directions; the rest of the corpus was resolved by the previous pass.
    only = set(json.load(open(os.environ["RQ_ONLY_DOCS"]))) if os.environ.get("RQ_ONLY_DOCS") else None
    if only is not None:
        cand = [d for d in cand if d in only]
    print("candidates", len(cand), flush=True)
    pairs = []
    # exact copies
    by_ex = collections.defaultdict(list)
    for d, v in docs.items():
        if v["ref"] and v["n"] and v["ex"]:
            by_ex[v["ex"]].append(d)
    exact_done = set()
    for group in by_ex.values():
        if len(group) > 1 and (only is None or only & set(group)):
            for a in group:
                if docs[a]["mapped"]:
                    for b in group:
                        if b != a:
                            pairs.append({"a": a, "b": b, "kind": "exact", "share_a": 1.0, "share_b": 1.0})
                    exact_done.add(a)
    # near copies
    sh = collections.defaultdict(list)
    want = {d for d in cand if d not in exact_done and docs[d]["nsh"] >= MIN_SH}
    for h, d in ix.execute("SELECT h, doc FROM sh"):
        if d in want:
            sh[d].append(h)
    tasks = [(d, sh[d]) for d in want if sh[d]]
    print("near tasks", len(tasks), flush=True)
    nsh = {d: v["nsh"] for d, v in docs.items()} if only is not None else None
    with Pool(int(os.environ.get("RQ_WORKERS", "8")), initializer=init, initargs=(index, nsh)) as pool:
        for k, (a, n, hits) in enumerate(pool.imap_unordered(work, tasks, chunksize=64)):
            for b, kk in hits:
                if not docs[b]["ref"]:
                    continue
                nb = max(docs[b]["nsh"], 1)
                if kk / n >= THRESH:
                    pairs.append({"a": a, "b": b, "kind": "near", "share_a": round(kk / n, 3), "share_b": round(kk / nb, 3)})
                if only is not None and docs[b]["mapped"] and docs[b]["nsh"] >= MIN_SH and kk / nb >= THRESH:
                    pairs.append({"a": b, "b": a, "kind": "near", "share_a": round(kk / nb, 3), "share_b": round(kk / n, 3)})
            if k % 20000 == 0:
                print(k, len(pairs), flush=True)
    keep = {p["a"] for p in pairs} | {p["b"] for p in pairs}
    json.dump({"method": __doc__.strip(), "threshold": THRESH, "min_shingles": MIN_SH,
               "docs": {str(d): docs[d] for d in keep}, "pairs": pairs}, open(out, "w"))
    print("pairs", len(pairs), flush=True)


if __name__ == "__main__":
    main(*sys.argv[1:4])
