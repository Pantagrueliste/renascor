import os as _os
HARVEST_DIR = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
import sys, io, tarfile
sys.path.insert(0, HARVEST_DIR)
from hlib import Harvest, tei_doc_year
from tei_util import xml_text
h = Harvest("alice-thornton-books")
tb = h.get("https://codeload.github.com/kingsdigitallab/alice-thornton/tar.gz/edition", "files/alice-thornton-edition.tar.gz", binary=True)
tf = tarfile.open(fileobj=io.BytesIO(tb))
n = undated = 0
for m in sorted(tf.getmembers(), key=lambda m: m.name):
    if not (m.name.lower().endswith(".xml") and "/texts/" in m.name):
        continue
    data = tf.extractfile(m).read()
    txt = xml_text(data)
    if len(txt.split()) < 20:
        continue
    year = tei_doc_year(data.decode("utf-8", "replace"))
    if year is None:
        undated += 1
    h.add(m.name, txt, language="English", year=year, source="Alice Thornton's Books",
          url="https://github.com/kingsdigitallab/alice-thornton/blob/edition/" + m.name)
    n += 1
print(h.finish(method="GitHub tarball (codeload) of the 'edition' branch of kingsdigitallab/alice-thornton; texts/**/*.xml TEI, generic <text> extractor; year from TEI header.",
  coverage=f"{n} TEI documents (the four autobiographical books).",
  problems=[f"{undated} undated: year=None, excluded from window counts."]))
