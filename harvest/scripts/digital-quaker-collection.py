import os as _os
HARVEST_DIR = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
import sys, re, gzip, shutil, html
sys.path.insert(0, HARVEST_DIR)
from hlib import Harvest, first_year
from tei_util import xml_text
# Digital Quaker Collection (Earlham): esr.earlham.edu/dqc -> dqc.esr.earlham.edu -> dqc.cs.earlham.edu (eXist REST).
# No robots.txt on dqc.cs.earlham.edu (404). Works are TEI.2 files in /db/earlham (*.proc.xml); *.corpus.xml are
# header-only wrappers of multi-work volumes whose parts are the -NNN.proc.xml files.
REST = "https://dqc.cs.earlham.edu/exist/rest/db/earlham"
h = Harvest("digital-quaker-collection")
CAP = 300 * 1024 * 1024
Q = ('for $d in collection("/db/earlham") let $r := $d/* return <r n="{util:document-name($d)}" root="{local-name($r)}" '
     'date="{string-join(($r/*[local-name()="teiHeader"]//*[local-name()="sourceDesc"]//*[local-name()="date"])/normalize-space(.), " | ")}" '
     'title="{normalize-space(($r/*[local-name()="teiHeader"]//*[local-name()="title"])[1])}"/>')
meta = h.get(REST, "files/meta.xml", params={"_query": Q, "_howmany": "2000"})
rows = re.findall(r'<r n="([^"]+)" root="([^"]*)" date="([^"]*)" title="([^"]*)"', meta)
works = [r for r in rows if r[1] == "TEI.2"]

def dir_size(p):
    return sum(f.stat().st_size for f in p.rglob("*") if f.is_file())

n = undated = 0; stopped = None; texts_chars = 0
for name, root, date, title in works:
    if shutil.disk_usage(str(h.dir)).free < 2 * 1024**3:
        stopped = f"stopped before {name}: under 2 GB free on disk"; break
    if dir_size(h.dir) + texts_chars > CAP:
        stopped = f"stopped before {name}: 300 MB per-resource cap reached"; break
    gz = h.dir / "files" / (name + ".gz")
    if gz.exists():
        data = gzip.decompress(gz.read_bytes())
    else:
        data = h.get(f"{REST}/{name}", binary=True)
        gz.write_bytes(gzip.compress(data))
    txt = xml_text(data)
    if not txt.split():
        continue
    year = first_year(date)
    if year is None:
        undated += 1
    texts_chars += len(txt.encode("utf-8"))
    h.add(name.replace(".proc.xml", ""), txt, language="English", year=year,
          source="Digital Quaker Collection (Earlham School of Religion)", url=f"{REST}/{name}",
          title=html.unescape(title))
    n += 1
print(h.finish(method=f"eXist-db REST at {REST}: one XQuery (_query) listed the {len(rows)} resources with header date/title; each TEI.2 work file (*.proc.xml, {len(works)}) fetched whole via REST GET, stored gzipped, text = TEI <text> body minus <front>/<back>/<note>. Header-only *.corpus.xml wrappers of multi-work volumes skipped (their works are the -NNN.proc.xml parts). Year = sourceDesc date (date of the printed edition transcribed).",
  coverage=(f"{n} of {len(works)} works" + (f"; {stopped}" if stopped else " (all)") + ". Works dated after 1700 are staged with their year and fall out of the window."),
  problems=[x for x in [
      "Year is the date of the printed edition that was digitised, not of composition: 17th-century Quaker texts known only from 18th/19th-century collected editions (e.g. Penn, Fox, Barclay reprints) are dated after 1700 and counted out of the window.",
      "Parts of multi-work volumes (e.g. E10598176-000..010, collected works of 1679) carry the volume's date.",
      f"{undated} work(s) without a header date: year=None, not counted in the window." if undated else "",
      "esr.earlham.edu/dqc 'Enter' link (/xmlmm/login.html) is dead; the restored instance is dqc.cs.earlham.edu (eXist REST). /db/earlham/view.xq source is 403 (not needed, not attempted further).",
      stopped or "",
  ] if x]))
