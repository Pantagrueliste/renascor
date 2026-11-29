"""Decide which copy of each duplicate text the Renascor Corpus keeps (owner rules of 29 Nov 2026).

    python3 harvest/resolve_dups.py CROSS_DEDUP.json POLICY.json OUT.json

Input: the pairs measured by cross_dedup.py. Rules:
- Interchangeable copies (exact, or each holding at least 80% of the other's sampled shingles) form groups; one
  text per group is kept: the editor's version before an aggregator's (POLICY "aggregators", by catalogue
  record), then the richest encoding of the record (TEI > XML > JSON > HTML > wikitext > plain text > other),
  then the most complete text (more words). The others are marked is_dup.
- A text whose content lies inside a larger text (80% of its shingles in it, not the reverse) is marked is_dup,
  whatever its source: its words are already counted in the larger text, which cannot be dropped without
  losing the rest. Cases where an editor's text is marked inside an aggregator's are listed for review.
- A document that stands for a whole raw file of a collection is never compared with rows of its own
  collection (it is the same text), and cannot be marked itself.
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

    contained = []
    for p in d["pairs"]:
        a, b = p["a"], p["b"]
        if same_text(a, b):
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
    review = []
    for a, b, share in contained:
        if a in marked or not docs[a]["mapped"]:
            continue
        marked[a] = ("inside", b)
        if rank(a)[0] > rank(b)[0]:
            review.append({"text": [docs[a]["c"], docs[a]["f"], docs[a]["w"]],
                           "inside": [docs[b]["c"], docs[b]["f"]], "share": share})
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
           "review_editor_inside_aggregator": review,
           "mark_dup": [{"collection": c, "filenames": sorted(set(fs)), "reason": "corpus-wide duplicate pass, 29 Nov 2026"}
                        for c, fs in sorted(by_coll.items())]}
    json.dump(res, open(out, "w"), indent=1, ensure_ascii=False)
    print(json.dumps({k: res[k] for k in ("marked_texts", "marked_words")}))


if __name__ == "__main__":
    main(*sys.argv[1:4])
