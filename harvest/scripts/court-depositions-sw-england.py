"""Court Depositions of South West England, 1500-1700: the verbatim transcriptions only.

Batch renascor_2026-11d (29 Nov 2026) replaces the 11b harvest, which took all the text of each TEI file,
including the parallel modernised version (div type="case-modernized"), the notes and the header abstracts.
Each file is one case: the text kept is div type="case" without tei:note, as in the catalogue census.
"""
import os as _os
HARVEST_DIR = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
import io, re, sys, zipfile
import xml.etree.ElementTree as ET
sys.path.insert(0, HARVEST_DIR)
from hlib import Harvest, first_year

NS = "{http://www.tei-c.org/ns/1.0}"
URL = "https://humanities-research.exeter.ac.uk/womenswork/courtdepositions/"
h = Harvest("court-depositions-sw-england")
z = h.get(URL + "downloads/womensworktranscriptions.zip", "files/womensworktranscriptions.zip", binary=True)
zf = zipfile.ZipFile(io.BytesIO(z))


def text_without_notes(el):
    out = []

    def walk(e):
        if e.tag == NS + "note":
            if e.tail:
                out.append(e.tail)
            return
        if e.text:
            out.append(e.text)
        for c in e:
            walk(c)
        if e.tail:
            out.append(e.tail)
    walk(el)
    return re.sub(r"\s+", " ", " ".join(out)).strip()


n = 0
for m in sorted(zf.namelist()):
    if not m.lower().endswith(".xml"):
        continue
    root = ET.fromstring(zf.read(m))
    body = root.find(f".//{NS}body")
    case = [d for d in body.iter(NS + "div") if d.get("type") == "case"]
    assert len(case) == 1, m
    txt = text_without_notes(case[0])
    year = first_year(txt[:800]) or first_year(m)
    name = m.rsplit("/", 1)[-1]
    h.add(name, txt, language="English", year=year, source="Court Depositions of South West England, 1500-1700", url=URL)
    n += 1
print(h.finish(
    method="Official ZIP of the TEI transcriptions; per file the verbatim transcription (div type='case') without notes; "
           "the modernised version, notes and teiHeader left out. Year: first year in the text, else in the filename.",
    coverage=f"All {n} case files (80 depositions), 1556-1694.",
    problems=["Church-court depositions mix Latin formulae with English; all are labelled English, the main language."]))
