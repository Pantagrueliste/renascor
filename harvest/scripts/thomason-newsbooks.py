import os as _os
HARVEST_DIR = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
import sys, re, io, zipfile, collections
sys.path.insert(0, HARVEST_DIR)
from hlib import Harvest
# George Thomason's Newsbooks (Digital Humanities Institute, University of Sheffield). One zip from the
# institute's data service holds the re-keyed texts twice: plain TXT (one file per issue) and a
# word-by-word lemmatised XML. Only the TXT files are used. The server refuses requests without
# browser-like Accept headers. One request.
ZIP = "https://www.dhi.ac.uk/san/data/newsbooks/newsbooks.zip"
HEADERS = {"Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
           "Accept-Language": "en-GB,en;q=0.9"}
SOURCE = "George Thomason's Newsbooks: 1649 and Mercurius Politicus (Digital Humanities Institute, University of Sheffield, 2020)"
h = Harvest("thomason-newsbooks", delay=2.0)
z = zipfile.ZipFile(io.BytesIO(h.get(ZIP, "files/newsbooks.zip", binary=True, headers=HEADERS)))
RANGE = {"texts1649": (1648, 1650), "textsmercuriuspoliticus": (1650, 1660)}
n = fallback = undated = lists = pages = 0
titles = set()
for name in sorted(z.namelist()):
    parts = name.split("/")
    if parts[0] != "txt" or not name.endswith(".txt"):
        continue
    if len(parts) != 3:      # page-by-page copies of 15 issues that also exist as whole files
        pages += 1
        continue
    if "Foreign" in parts[2]:  # working lists of file names, not texts
        lists += 1
        continue
    b = z.read(name)
    try:
        t = b.decode("utf-8")
    except UnicodeDecodeError:
        t = b.decode("cp1252", errors="replace")
    t = re.sub(r"<!--.*?-->", "", t, flags=re.S)
    t = re.sub(r"<pb\b[^>\n]*>", "", t)
    t = re.sub(r"\[(unc|unr)\]", "", t).replace("[nl]", " ")
    t = "\n".join(l.rstrip() for l in t.replace("\r", "").splitlines()).strip()
    lo, hi = RANGE[parts[1]]
    ys = [int(y) for y in re.findall(r"(?<!\d)(16[456]\d)(?!\d)", t[:3000]) if lo <= int(y) <= hi]
    year = collections.Counter(ys).most_common(1)[0][0] if ys else None
    if year is None and parts[1] == "texts1649":
        year = 1649
        fallback += 1
    undated += year is None
    titles.add(re.sub(r"-Nelson.*", "", parts[2]))
    h.add(parts[2], t, language="French" if "mercure_Anglois" in parts[2] else "English", year=year, source=SOURCE,
          url="https://www.dhi.ac.uk/data/newsbooks", dateless_in_window=True)
    n += 1
print(h.finish(
    method="One zip from the institute's data service. The plain TXT files are used, one per issue; page marks, "
           "volume comments and the marks for unclear or unreadable letters are removed. Year = the year printed most often "
           "in the heading of the issue (1648-1650 for the newsbooks of 1649, 1650-1660 for Mercurius Politicus).",
    coverage=f"All {n} issue files of the download ({len(titles)} file-name prefixes). Left out: the lemmatised XML (same texts), "
             f"{pages} page-by-page files that repeat 15 issues of The Perfect Weekly Account, and {lists} lists of file names.",
    problems=["The site's own browse list counts 1,179 issues of 46 titles; the download has a few more files (Thomason's duplicate copies are kept as separate files).",
              "The project says the texts were re-keyed from low-quality images and that accuracy is not guaranteed.",
              f"{fallback} issues of the 1649 set have no readable year in their heading and are given 1649; "
              f"{undated} issues of Mercurius Politicus have none and are counted in the window (the run is 1650-1660).",
              "Issues of January-March 1649 are often dated 1648 in the old style; the year printed is kept.",
              "The site page gives the licence as CC BY-NC-SA 4.0; the data-service record says Attribution-NonCommercial 4.0."]))
