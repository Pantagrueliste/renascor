import os as _os
HARVEST_DIR = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
import sys, re, collections
sys.path.insert(0, HARVEST_DIR)
from hlib import Harvest
from lxml import etree
# The edition data live in cu-mkp/m-k-manuscript-data (repo ~0.9 GB with images/derivatives, so no tarball).
# allFolios/xml/tc/all_tc.xml = the whole diplomatic transcription (tc) of BnF Ms. Fr. 640 in one file
# (the repository's entries/xml/tc/ holds the same text split into 928 entry files; one request instead of 928).
REPO = "https://raw.githubusercontent.com/cu-mkp/m-k-manuscript-data/master/"
h = Harvest("making-and-knowing-project")
data = h.get(REPO + "allFolios/xml/tc/all_tc.xml", "files/all_tc.xml", binary=True)
root = etree.fromstring(data, etree.XMLParser(recover=True, huge_tree=True))
SKIP = {"comment", "figure"}

def text(el, out):
    if el.tag in SKIP:
        if el.tail: out.append(el.tail)
        return
    if el.tag == "lb":
        out.append("\n")
    elif el.text:
        out.append(el.text)
    for c in el:
        text(c, out)
    if el.tail:
        out.append(el.tail)

parts = collections.OrderedDict()
orphan = 0
for div in root:
    did = div.get("id")
    out = []
    for c in div:
        text(c, out)
    t = re.sub(r"[ \t]+", " ", (div.text or "") + "".join(out))
    t = re.sub(r"\s*\n\s*", "\n", t).strip()
    if not did:
        orphan += len(t.split())
        continue
    parts.setdefault(did, []).append(t)
n = short = 0
for did, ts in parts.items():
    body = "\n".join(x for x in ts if x)
    if not body.split():
        short += 1
        continue
    h.add(f"tc_{did}", body, language="French", year=None, dateless_in_window=True,
          source="Making and Knowing Project, BnF Ms. Fr. 640 (diplomatic transcription, tc)",
          url=f"https://github.com/cu-mkp/m-k-manuscript-data/blob/master/entries/xml/tc/tc_{did}.xml")
    n += 1
print(h.finish(method="Single file allFolios/xml/tc/all_tc.xml (diplomatic transcription 'tc') from GitHub cu-mkp/m-k-manuscript-data (raw.githubusercontent, master); split into manuscript entries by <div id>, joining the parts of entries that run over folio breaks (same id); editorial <comment> pointers and <figure> dropped; <exp> expansions, <del>/<add> kept as in the repository's own TXT derivatives.",
  coverage=f"All {n} entries of BnF Ms. Fr. 640 in the diplomatic transcription (the repository divides the text into {len(parts)} entry ids). Normalised (tcn) and English translation (tl) versions deliberately not harvested.",
  problems=["No per-entry dates: BnF Ms. Fr. 640 is an anonymous manuscript of the late 16th century (c. 1580s, per the edition); year=None with dateless_in_window=True.",
            f"{short} entry ids with no text (blank/figure-only) skipped; {orphan} words in id-less <div> fragments dropped.",
            "Entries contain some Latin, Italian and German passages; language recorded as French (main language).",
            "The previous script pointed at cu-mkp/making-knowing-edition (website code, not text); replaced by the manuscript-data repository."]))
