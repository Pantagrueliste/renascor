import os as _os
HARVEST_DIR = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
import sys, io, tarfile
sys.path.insert(0, HARVEST_DIR)
from hlib import Harvest, tei_doc_year
from tei_util import xml_text
h = Harvest("making-and-knowing-project")
tb = None
for br in ("main", "master"):
    try:
        tb = h.get(f"https://codeload.github.com/cu-mkp/making-knowing-edition/tar.gz/{br}", f"files/mk-{br}.tar.gz", binary=True)
        break
    except Exception:
        continue
assert tb, "no tarball"
tf = tarfile.open(fileobj=io.BytesIO(tb))
n = undated = 0
for m in sorted(tf.getmembers(), key=lambda m: m.name):
    if not m.name.lower().endswith(".xml"):
        continue
    data = tf.extractfile(m).read()
    if b"<TEI" not in data and b"<text" not in data:
        continue
    txt = xml_text(data)
    if len(txt.split()) < 20:
        continue
    year = tei_doc_year(data.decode("utf-8", "replace"))
    if year is None:
        undated += 1
    h.add(m.name, txt, language="French", year=year, source="The Making and Knowing Project",
          url="https://github.com/cu-mkp/making-knowing-edition/blob/main/" + m.name)
    n += 1
print(h.finish(method="GitHub tarball (codeload) of cu-mkp/making-knowing-edition; TEI XML, generic <text> extractor; year from TEI header.",
  coverage=f"{n} TEI documents of the Making and Knowing edition (Bacon's New Atlantis and related texts, 16th-17th c.).",
  problems=[f"{undated} undated texts kept with year=None (excluded from window counts)."]))
