import os as _os
HARVEST_DIR = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
import sys, io, zipfile
sys.path.insert(0, HARVEST_DIR)
from hlib import Harvest, tei_doc_year, first_year
from tei_util import xml_text, xml_text_loose
h = Harvest("cullen-project")
z = h.get("https://researchdata.gla.ac.uk/1225/1/Data_1225.zip", "files/Data_1225.zip", binary=True)
zf = zipfile.ZipFile(io.BytesIO(z))
names = zf.namelist()
n = undated = 0
for m in sorted(names):
    low = m.lower()
    data = zf.read(m)
    if low.endswith((".xml", ".tei")):
        txt = xml_text(data)
        year = tei_doc_year(data.decode("utf-8", "replace"))
    elif low.endswith((".txt", ".md")):
        txt = data.decode("utf-8", "replace")
        year = first_year(txt[:500])
    elif low.endswith((".html", ".htm")):
        txt = xml_text_loose(data)
        year = first_year(txt[:500])
    else:
        continue
    if len(txt.split()) < 20:
        continue
    if year is None:
        undated += 1
    h.add(m, txt, language="English", year=year, source="The Cullen Project",
          url="https://researchdata.gla.ac.uk/1225/")
    n += 1
print(h.finish(method=f"Bulk deposit Data_1225.zip from the University of Glasgow Enlighten research-data record 1225 (linked from cullenproject.ac.uk); XML/TEI parsed with the generic extractor, txt/md/html as-is, year from TEI header or leading text. {len(names)} files in the zip.",
  coverage=f"{n} texts of the Cullen Project deposit (17th-century correspondence).",
  problems=[f"{undated} files without a parseable year: year=None, excluded from window counts."]))
