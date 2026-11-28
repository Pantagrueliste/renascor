import os as _os
HARVEST_DIR = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
import sys, io, tarfile, re
sys.path.insert(0, HARVEST_DIR)
from hlib import Harvest, tei_doc_year
from tei_util import xml_text
h = Harvest("camenae-latin-texts")
tb = None
for br in ("main", "master"):
    try:
        tb = h.get(f"https://codeload.github.com/nevenjovanovic/camena-neolatinlit/tar.gz/{br}", f"files/camena-{br}.tar.gz", binary=True)
        break
    except Exception:
        continue
assert tb, "no tarball"
tf = tarfile.open(fileobj=io.BytesIO(tb))
n = undated = 0
for m in sorted(tf.getmembers(), key=lambda m: m.name):
    if not m.name.lower().endswith(".xml") or "/test" in m.name.lower():
        continue
    data = tf.extractfile(m).read()
    if b"<TEI" not in data and b"<text" not in data:
        continue
    txt = xml_text(data)
    if len(txt.split()) < 20:
        continue
    xml_s = data.decode("utf-8", "replace")
    year = tei_doc_year(xml_s)
    if year is None:
        hd = re.search(r"<teiHeader.*?</teiHeader>", xml_s, re.S)
        if hd:
            dm = re.search(r"<date[^>]*\b(?:when|notBefore|from)=\"(\d{4})", hd.group(0))
            if dm:
                year = int(dm.group(1))
    if year is None:
        undated += 1
    h.add(m.name, txt, language="Latin", year=year, source="Camenae — Latin Texts of Early Modern Europe",
          url="https://github.com/nevenjovanovic/camena-neolatinlit/blob/main/" + m.name)
    n += 1
print(h.finish(method="GitHub tarball (codeload) of nevenjovanovic/camena-neolatinlit (official CAMENA archive); TEI XML per author/work, generic <text> extractor; year from TEI header.",
  coverage=f"{n} TEI texts of the CAMENA neo-Latin corpus (15th-17th c.).",
  problems=[f"{undated} texts undated in the header: kept with year=None, excluded from window counts.", "Corpus spans late antiquity to early 18th c.; only header-dated in-window texts count."]))
