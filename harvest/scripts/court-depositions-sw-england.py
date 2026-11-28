import os as _os
HARVEST_DIR = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
import sys, io, zipfile, re
sys.path.insert(0, HARVEST_DIR)
from hlib import Harvest, first_year
from tei_util import xml_text_loose
h = Harvest("court-depositions-sw-england")
z = h.get("https://humanities-research.exeter.ac.uk/womenswork/courtdepositions/downloads/womensworktranscriptions.zip",
          "files/womensworktranscriptions.zip", binary=True)
zf = zipfile.ZipFile(io.BytesIO(z))
n = undated = 0
for m in sorted(zf.namelist()):
    low = m.lower()
    if low.endswith("/"):
        continue
    data = zf.read(m)
    if low.endswith((".xml", ".tei", ".html", ".htm")):
        txt = xml_text_loose(data)
    elif low.endswith((".txt", ".md", ".csv")):
        txt = data.decode("utf-8", "replace")
    else:
        continue
    if len(txt.split()) < 20:
        continue
    year = first_year(txt[:800]) or first_year(m)
    if year is None:
        undated += 1
    h.add(m, txt, language="English", year=year, source="Court Depositions of South West England, 1500-1700",
          url="https://humanities-research.exeter.ac.uk/womenswork/courtdepositions/")
    n += 1
print(h.finish(method="Verified bulk download womensworktranscriptions.zip linked from the project page; all txt/md/csv files as-is, xml/html via loose extractor; year from first year in the text or filename.",
  coverage=f"{n} deposition transcriptions (1500-1700).",
  problems=[f"{undated} files without a year in text or filename: year=None, excluded from window counts."]))
