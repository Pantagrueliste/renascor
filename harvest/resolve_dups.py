"""Decide which copy of each duplicate text the Renascor Corpus keeps (owner rules of 29 Nov 2026).

    python3 harvest/resolve_dups.py CROSS_DEDUP.json POLICY.json OUT.json [INDEX.sqlite]

Input: the pairs measured by cross_dedup.py. Rules:
- Interchangeable copies (exact, or each holding at least 80% of the other's sampled shingles) form groups; one
  text per group is kept: the editor's version before an aggregator's (POLICY "aggregators", by catalogue
  record), then the richest encoding of the record (TEI > XML > JSON > HTML > wikitext > plain text > other),
  then the most complete text (more words). The others are marked is_dup.
- A text whose content lies inside a larger text (80% of its shingles in it, not the reverse) is marked is_dup:
  its words are already counted in the larger text, which cannot be dropped without losing the rest.
  Exception, the editor's version always stays: when editor's texts lie inside an aggregator's text, the
  aggregator's text is marked if the editor's texts cover at least POLICY "cover_threshold" of it; otherwise
  both are kept and the overlap is listed as residual double counting ("review_editor_inside_aggregator").
- A document that stands for a whole raw file of a collection is never compared with rows of its own
  collection (it is the same text), and cannot be marked itself.
POLICY "within_resource" says what to do with duplicates inside one catalogue record: mark (as across records),
exact_only (only exact copies, so that near-identical reprints stay) or keep.
Catalogue sizes are not affected (they count each resource before deduplication).
"""
import collections
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from rq_statistics import project_collections  # noqa: E402

ENC = {"tei": 6, "xml": 5, "json": 4, "html": 3, "wikitext": 2, "plain-text": 1}


def main(cross, policy, out):
    d = json.load(open(cross))
    pol = json.load(open(policy))
    aggregators = set(pol["aggregators"])
    docs = {int(k): v for k, v in d["docs"].items()}
    families = json.loads((ROOT / "scripts/rq_families.json").read_text())
    record_of = {c: r for r, cs in project_collections({v["c"]: {} for v in docs.values()}, families).items() for c in cs}
    enc = {}
    for p in (ROOT / "data/entries").glob("*.json"):
        e = json.loads(p.read_text())
        enc[p.stem] = ENC.get(e.get("encoding"), 0)

    def rank(x):
        v = docs[x]
        r = record_of.get(v["c"])
        return (0 if (r is None or r in aggregators) else 1, enc.get(r, 0), v["w"] or 0, -x)

    def same_text(a, b):  # a whole-file document and a row of the same collection
        return (not docs[a]["mapped"] or not docs[b]["mapped"]) and docs[a]["c"] == docs[b]["c"]

    parent = {}

    def find(x):
        parent.setdefault(x, x)
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    within = pol.get("within_resource", "mark")  # mark | exact_only | keep: duplicates inside one catalogue record
    contained = []
    for p in d["pairs"]:
        a, b = p["a"], p["b"]
        if same_text(a, b):
            continue
        ra, rb = record_of.get(docs[a]["c"]), record_of.get(docs[b]["c"])
        if ra is not None and ra == rb and (within == "keep" or (within == "exact_only" and p["kind"] != "exact")):
            continue
        if p["kind"] == "exact" or p["share_b"] >= d["threshold"]:
            parent[find(a)] = find(b)
        else:
            contained.append((a, b, p["share_a"]))
    groups = collections.defaultdict(list)
    for x in list(parent):
        groups[find(x)].append(x)
    marked, keepers = {}, set()
    for g in groups.values():
        keep = max(g, key=rank)
        keepers.add(keep)
        for x in g:
            if x != keep and docs[x]["mapped"]:
                marked[x] = ("copy", keep)
    review, inside_agg = [], collections.defaultdict(list)
    for a, b, share in contained:
        if a in marked or not docs[a]["mapped"]:
            continue
        marked[a] = ("inside", b)
        if rank(a)[0] > rank(b)[0]:
            inside_agg[b].append(a)
    # An aggregator's larger text that the editor's texts inside it cover together (e.g. Gutenberg's whole Essais
    # and the ARTFL chapters): the aggregator's text is marked and the editor's texts are kept.
    reversed_ = 0
    if inside_agg and len(sys.argv) > 4:
        import sqlite3
        ix = sqlite3.connect(f"file:{sys.argv[4]}?mode=ro", uri=True)
        need = set(inside_agg) | {a for v in inside_agg.values() for a in v}
        ix.execute("CREATE TEMP TABLE need(doc INTEGER PRIMARY KEY)")
        ix.executemany("INSERT INTO need VALUES (?)", [(x,) for x in need])
        sh = collections.defaultdict(set)
        for h, x in ix.execute("SELECT h, doc FROM sh WHERE doc IN (SELECT doc FROM need)"):
            sh[x].add(h)
        cover = {}
        for b, as_ in inside_agg.items():
            union = set().union(*(sh[a] for a in as_))
            cover[b] = round(len(sh[b] & union) / len(sh[b]), 3) if sh[b] else 0.0
            if cover[b] >= pol.get("cover_threshold", d["threshold"]) and docs[b]["mapped"]:
                for a in as_:
                    marked.pop(a, None)
                marked[b] = ("covered by editor texts", as_[0])
                reversed_ += 1
    # Below the cover threshold the aggregator's text holds much more than the editor's: the editor's texts are never
    # dropped for it, both are kept and the overlap is reported as residual double counting.
    for b, as_ in inside_agg.items():
        if b not in marked:
            for a in as_:
                if marked.get(a) == ("inside", b):
                    del marked[a]
                review.append({"text": [docs[a]["c"], docs[a]["f"], docs[a]["w"]], "inside": [docs[b]["c"], docs[b]["f"], docs[b]["w"]],
                               "covered": cover.get(b) if inside_agg and len(sys.argv) > 4 else None})
    by_coll = collections.defaultdict(list)
    for x in marked:
        by_coll[docs[x]["c"]].append(docs[x]["f"])
    flow = collections.Counter()
    for x, (why, y) in marked.items():
        flow[(docs[x]["c"], docs[y]["c"], why)] += docs[x]["w"] or 0
    words = collections.Counter()
    for x in marked:
        words[docs[x]["c"]] += docs[x]["w"] or 0
    res = {"method": __doc__.strip(), "aggregators": sorted(aggregators),
           "marked_texts": len(marked), "marked_words": sum(words.values()),
           "by_collection": {c: {"texts": len(fs), "words": words[c]} for c, fs in
                             sorted(by_coll.items(), key=lambda kv: -words[kv[0]])},
           "flows": [{"marked": a, "kept": b, "why": w, "words": n} for (a, b, w), n in flow.most_common()],
           "aggregator_texts_covered_by_editor_texts": reversed_,
           "review_editor_inside_aggregator": review,
           "mark_dup": [{"collection": c, "filenames": sorted(set(fs)), "reason": "corpus-wide duplicate pass, 29 Nov 2026"}
                        for c, fs in sorted(by_coll.items())]}
    json.dump(res, open(out, "w"), indent=1, ensure_ascii=False)
    print(json.dumps({k: res[k] for k in ("marked_texts", "marked_words", "aggregator_texts_covered_by_editor_texts")}), len(review))


if __name__ == "__main__":
    main(*sys.argv[1:4])
