import os as _os
HARVEST_DIR = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
import sys, re
sys.path.insert(0, HARVEST_DIR)
from hlib import Harvest
# Shakespeare Quartos Archive (Bodleian Library, Folger Shakespeare Library, MITH and partners). The site
# quartos.org was withdrawn on 15 April 2020 and is now a holding page. Its TEI transcriptions of 32 copies
# of the Hamlet quartos were captured by the Internet Archive in 2009. The index of captures gives the list
# (one request); each file is then fetched in its raw form ("id_" after the timestamp). The Archive-It copy
# named on the holding page is not used: that host's robots.txt does not allow it.
CDX = ("https://web.archive.org/cdx/search/cdx?url=quartos.org/XML_Orig/*&output=txt"
       "&collapse=urlkey&filter=statuscode:200&limit=500")
SOURCE = "Shakespeare Quartos Archive (Bodleian Library, Folger Shakespeare Library, MITH and partners), copy kept by the Internet Archive"
h = Harvest("shakespeare-quartos-archive", delay=2.0)
index = h.get(CDX, "files/index.txt")
n, missing = 0, []
for line in index.splitlines():
    f = line.split()
    if len(f) < 3:
        continue
    ts, orig = f[1], f[2]
    m = re.search(r"/(ham-(\d{4})-[^/]+_orig\.xml)$", orig)
    if not m:
        continue
    name, year = m.group(1), int(m.group(2))
    url = f"https://web.archive.org/web/{ts}id_/{orig}"
    try:
        xml = h.get(url, f"files/{name}")
    except Exception as e:  # noqa: BLE001
        missing.append(f"{name}: {e}")
        continue
    if "<TEI" not in xml and "<text" not in xml:
        missing.append(f"{name}: not a TEI file")
        continue
    h.add(name, xml, language="English", year=year, source=SOURCE,
          url=f"https://web.archive.org/web/{ts}/{orig}")
    n += 1
print(h.finish(
    method="List of the archived files from the Internet Archive's index of quartos.org/XML_Orig/, then each TEI file "
           "in its raw archived form. One record per copy; year = year of the edition, from the file name.",
    coverage=f"{n} TEI files, one per copy of a Hamlet quarto: all the transcriptions the project published." +
             (f" Not retrieved: {'; '.join(missing)}." if missing else ""),
    problems=["These are 32 copies of five editions of one play (1603; 1604/1605; 1611; 1625; 1637): the same text is counted many times over.",
              "The live site is a holding page since April 2020; the files come from captures of November 2009.",
              "The holding page points to a copy at Archive-It, which was not used because that host's robots.txt does not allow it.",
              "Each file also carries marks for the features of the single copy (manuscript notes, damage, stamps); the counter keeps the text body."]))
