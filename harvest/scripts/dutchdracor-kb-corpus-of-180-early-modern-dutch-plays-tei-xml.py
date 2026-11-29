import os as _os
HARVEST_DIR = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
import sys, io, re, tarfile
sys.path.insert(0, HARVEST_DIR)
from hlib import Harvest, first_year, tei_year
from tei_util import xml_text

h = Harvest("dutchdracor-kb-corpus-of-180-early-modern-dutch-plays-tei-xml")
tb = h.get("https://codeload.github.com/dracor-org/dutchdracor/tar.gz/main", "files/dutchdracor-main.tar.gz", binary=True)
tf = tarfile.open(fileobj=io.BytesIO(tb))


def event_years(xml, types):
    ys = []
    for m in re.finditer(r"<event\b([^>]*)>", xml):
        attrs = m.group(1)
        t = re.search(r'\btype="([^"]+)"', attrs)
        if not t or t.group(1) not in types:
            continue
        for a in ("when", "notBefore", "from", "notAfter", "to"):
            am = re.search(rf'\b{a}="([^"]+)"', attrs)
            if am and first_year(am.group(1)):
                ys.append(first_year(am.group(1)))
                break
    return ys


n = undated = 0
src_years = {"written/print": 0, "premiere": 0, "header": 0}
for m in sorted(tf.getmembers(), key=lambda m: m.name):
    if not (m.isfile() and "/tei/" in m.name and m.name.endswith(".xml")):
        continue
    data = tf.extractfile(m).read()
    xml = data.decode("utf-8", "replace")
    txt = xml_text(data)
    if len(txt.split()) < 20:
        continue
    ys = event_years(xml, {"written", "print"})
    if ys:
        year = min(ys); src_years["written/print"] += 1
    else:
        ys = event_years(xml, {"premiere"})
        if ys:
            year = min(ys); src_years["premiere"] += 1
        else:
            year = tei_year(xml)
            if year:
                src_years["header"] += 1
    if year is None:
        undated += 1
    name = m.name.split("/", 1)[1]
    h.add(name, txt, language="Dutch", year=year, source="DutchDraCor (KB / DraCor)",
          url="https://github.com/dracor-org/dutchdracor/blob/main/" + name)
    n += 1

probs = [f"Year = earliest written/print event in standOff/listEvent ({src_years['written/print']} plays); premiere date used when neither exists ({src_years['premiere']}); TEI header fallback ({src_years['header']})."]
if undated:
    probs.append(f"{undated} plays have no date in the TEI: year=None, counted out (dateless_in_window=False).")
probs.append("Text from <text> minus <front>/<back>/<note> (generic extractor): cast lists and front-matter paratext excluded.")
print(h.finish(method="GitHub tarball (codeload, main) of dracor-org/dutchdracor, tei/*.xml; generic TEI <text> extractor; year from DraCor listEvent.",
               coverage=f"All {n} TEI plays in the dutchdracor repository (the announcement says 180; the repository holds {n}).",
               problems=probs))
