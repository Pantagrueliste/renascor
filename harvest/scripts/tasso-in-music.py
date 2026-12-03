import os as _os
HARVEST_DIR = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
import sys, io, re, tarfile
sys.path.insert(0, HARVEST_DIR)
from hlib import Harvest, first_year
from tei_util import xml_text
# Tasso in Music Project (Emiliano Ricciardi, Craig Sapp). The literary side of the project is the
# repository TassoInMusicProject/variorum: data/<poem id>/ holds one TEI file per witness of the poem
# (literary manuscripts and prints, and, for each musical setting, one file per partbook) plus an empty
# collation.xml. One record per witness file, as published. Year: <date when> of the printed source;
# manuscripts only give a year or a century in <origDate>.
h = Harvest("tasso-in-music")
tb = h.get("https://codeload.github.com/TassoInMusicProject/variorum/tar.gz/master", "files/variorum-master.tar.gz", binary=True)
tf = tarfile.open(fileobj=io.BytesIO(tb))
n = 0
poems, settings = set(), set()
kinds = {"manuscript": 0, "print": 0, "music": 0}
century_only = unclear = 0
for m in sorted(tf.getmembers(), key=lambda m: m.name):
    mm = re.search(r"/data/([^/]+)/([^/]+\.xml)$", m.name)
    if not mm or mm.group(2) == "collation.xml":
        continue
    poem, fn = mm.groups()
    data = tf.extractfile(m).read()
    x = data.decode("utf-8", "replace")
    txt = xml_text(data)
    if len(txt.split()) < 3:
        continue
    sd = re.search(r"<sourceDesc\b.*?</sourceDesc>", x, re.S)
    sd = sd.group(0) if sd else ""
    year, dateless = None, False
    if "<msDesc" in sd:
        kind = "manuscript"
        od = re.search(r"<origDate[^>]*>(.*?)</origDate>", sd, re.S)
        od = od.group(1).replace("&#x2013;", "-") if od else ""
        year = first_year(od)
        if year is None:
            # Tasso lived 1544-1595: a copy dated to the 15th-17th centuries is within 1450-1700
            if re.search(r"1[5-7]th", od) and "18th" not in od:
                dateless = True
                century_only += 1
            else:
                unclear += 1
    else:
        kind = "music" if 'type="music"' in sd else "print"
        d = re.search(r'<date\b[^>]*when="(\d{4})', sd)
        year = int(d.group(1)) if d else first_year(re.sub(r"<[^>]+>", " ", sd))
        if year is None:
            unclear += 1
        if kind == "music":
            settings.add(re.search(r'<idno type="local">([^<]*)', x).group(1))
    kinds[kind] += 1
    poems.add(poem)
    h.add(f"{poem}/{fn}", data.decode("utf-8", "replace"), language="Italian", year=year,
          source="Tasso in Music Project", dateless_in_window=dateless,
          url=f"https://github.com/TassoInMusicProject/variorum/blob/master/data/{poem}/{fn}")
    n += 1
print(h.finish(
    method="GitHub tarball (codeload) of TassoInMusicProject/variorum, master branch: every TEI witness file under data/<poem>/, "
           "collation files left out. Year from the date of the printed source, or from the manuscript's date of origin.",
    coverage=f"{n} witness files for {len(poems)} poems: {kinds['manuscript']} from literary manuscripts, {kinds['print']} from literary prints, "
             f"{kinds['music']} partbook texts from {len(settings)} musical settings.",
    problems=["The same poem is transcribed from each of its sources, and each partbook of a musical setting is a separate file: the texts repeat one another heavily.",
              f"{century_only} manuscript witnesses are dated by century only (15th to 17th); counted in the window.",
              f"{unclear} witnesses have no usable date (e.g. '16th-18th centuries'); year=None, counted out."]))
