"""The Power of Petitioning in Seventeenth-Century England: the petition transcriptions on British History Online.

Batch renascor_2026-11d (29 Nov 2026) replaces the 11b harvest, which took the abstracts and catalogue
descriptions of the project's Zenodo metadata dataset (modern English, not the petitions). The transcriptions
are published in seven BHO volumes, one page per year or decade, one petition per heading. Same rules as
power-of-petitioning-bho-census.py: footnotes and site navigation removed, year from the heading.
BHO's robots.txt disallows /search/ only; one request per second.
"""
import os as _os
HARVEST_DIR = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
import html, re, sys
sys.path.insert(0, HARVEST_DIR)
from hlib import Harvest, slug

BASE = "https://www.british-history.ac.uk"
VOLS = {"house-of-lords": "Petitions to the House of Lords", "state-papers": "Petitions in the State Papers",
        "cheshire": "Cheshire Quarter Sessions Petitions", "derbyshire": "Derbyshire Quarter Sessions Petitions",
        "staffordshire": "Staffordshire Quarter Sessions Petitions", "westminster": "Westminster Quarter Sessions Petitions",
        "worcs-quarter-sessions": "Worcestershire Quarter Sessions Petitions"}
h = Harvest("power-of-petitioning")


def page(path):
    return h.get(BASE + path, "files/bho/" + path.strip("/").replace("/", "__") + ".html")


def content(s):
    i = s.find('<div class="xsl-formatter">')
    s = s[i:] if i >= 0 else ""
    s = re.sub(r'(?is)<div[^>]*class="[^"]*footnote[^"]*"[^>]*>.*?</div>', " ", s)
    s = re.sub(r'(?is)<(sup|a)[^>]*class="[^"]*(footnote|note)[^"]*"[^>]*>.*?</\1>', " ", s)
    s = re.sub(r"(?is)<sup[^>]*>.*?</sup>", " ", s)
    j = s.find("<footer")
    return s[:j] if j > 0 else s


def text(fragment):
    t = re.sub(r"(?s)<[^>]+>", " ", fragment)
    return re.sub(r"\s+", " ", html.unescape(t)).strip()


seen = set()
skipped = 0
for v, title in VOLS.items():
    pages = sorted(set(re.findall(rf'href="(/petitions/{v}/[^"#?]+)"', page(f"/petitions/{v}"))))
    for p in [p for p in pages if not p.endswith("/introduction")]:
        s = content(page(p))
        heads = list(re.finditer(r'(?is)<h2[^>]*id="h2-[^"]*"[^>]*>(.*?)</h2>', s))
        m = re.search(r"/(\d{4})", p)
        page_year = int(m.group(1)) if m else None
        for k, hd in enumerate(heads):
            end = heads[k + 1].start() if k + 1 < len(heads) else len(s)
            body = re.sub(r"\s*Previous Table of contents Next\s*$", "", text(s[hd.end():end]))
            head = text(hd.group(1))
            if (head, body) in seen:  # the same petition printed twice on a page
                skipped += 1
                continue
            seen.add((head, body))
            ys = re.findall(r"\b(1[4-8]\d\d)\b", head)
            year = int(ys[-1]) if ys else page_year
            name = f"{v}_{slug(head)[:90]}_{len(seen)}"
            h.add(name, body, language="English", year=year, source=f"{title} (British History Online)", url=BASE + p)
print(h.finish(
    method="Seven BHO volumes of the Power of Petitioning project; one text per petition heading, the transcription without "
           "footnotes or navigation; year from the heading (else the page). Editors' bracketed readings are kept.",
    coverage=f"All {len(seen)} petitions of the seven volumes (dated 1573-1799); {skipped} repeated petitions skipped.",
    problems=["Petitions are labelled English; a few contain Latin.",
              "Cheshire petitions known only from abstracts in the project dataset are not on BHO and are not included."]))
