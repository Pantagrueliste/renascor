import os as _os
HARVEST_DIR = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
import sys, io, tarfile
sys.path.insert(0, HARVEST_DIR)
from hlib import Harvest, tei_doc_year
from tei_util import xml_text
h = Harvest("pulter-project")
tb = h.get("https://codeload.github.com/MADStudioNU/the-pulter-project/tar.gz/master", "files/pulter-master.tar.gz", binary=True)
tf = tarfile.open(fileobj=io.BytesIO(tb))
n = undated = matched = 0
for m in sorted(tf.getmembers(), key=lambda m: m.name):
    if not (m.name.lower().endswith(".xml") and "/pulter-poems/" in m.name):
        continue
    matched += 1
    data = tf.extractfile(m).read()
    txt = xml_text(data)
    if len(txt.split()) < 20:
        continue
    year = tei_doc_year(data.decode("utf-8", "replace"))
    if year is None:
        undated += 1
    h.add(m.name, txt, language="English", year=year, source="The Pulter Project",
          url="https://github.com/MADStudioNU/the-pulter-project/blob/master/" + m.name,
          dateless_in_window=(year is None))
    n += 1
print(h.finish(method=f"GitHub tarball (codeload, master) of MADStudioNU/the-pulter-project; pulter-poems/*.xml ({matched} files) TEI, generic <text> extractor; year from TEI header.",
  coverage=f"{n} TEI poems of Hester Pulter (c. 1620s-1650s).",
  problems=[f"{undated} poems undated in the header: counted in-window via dateless_in_window, per the documented project scope (c. 1620s-1650s).", "Variant apparatus (<app>): only the first reading (lem/rdg) was kept."]))