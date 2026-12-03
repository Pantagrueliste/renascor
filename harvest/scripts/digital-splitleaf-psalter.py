import os as _os
HARVEST_DIR = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
import sys, io, re, tarfile
sys.path.insert(0, HARVEST_DIR)
from lxml import etree
from hlib import Harvest
# Digital Splitleaf Psalter (Timothy Duguid). Texts in Digital-Splitleaf/splitleaf-data: texts/1564 (Scottish
# psalter of 1564, The forme of prayers) and texts/1650 (Scottish metrical psalter of 1650), one TEI file per
# psalm or psalm version. Each line is cut into syllables (<seg type="syl">, a trailing hyphen marks a syllable
# that continues) for setting under music: the syllables are joined back into words here. Verse numbers are
# dropped. The psalters of 2003 and 2004 and the tunes (music only) are out of scope.
NS = "{http://www.tei-c.org/ns/1.0}"
YEARS = {"1564": 1564, "1650": 1650}


def plain(data):
    root = etree.fromstring(data, etree.XMLParser(recover=True))
    body = root.find(f".//{NS}body")
    out = []
    for el in body.iter():
        if el.tag == NS + "lg":
            out.append("")
        elif el.tag == NS + "l":
            segs = [" ".join("".join(s.itertext()).split()) for s in el.iter(NS + "seg")]
            if not segs:
                segs = [" ".join("".join(el.itertext()).split())]
            line = ""
            for s in segs:
                if not s:
                    continue
                line = line[:-1] + s if line.endswith("-") else (line + " " + s).strip()
            line = re.sub(r"^\d+\.\s*", "", line.rstrip("-"))
            if line:
                out.append(line)
        elif el.tag == NS + "head":
            out.append(" ".join("".join(el.itertext()).split()))
    return "\n".join(out).strip()


h = Harvest("digital-splitleaf-psalter")
tb = h.get("https://codeload.github.com/Digital-Splitleaf/splitleaf-data/tar.gz/main", "files/splitleaf-data-main.tar.gz", binary=True)
tf = tarfile.open(fileobj=io.BytesIO(tb))
count = {"1564": 0, "1650": 0}
empty = []
for m in sorted(tf.getmembers(), key=lambda m: m.name):
    mm = re.search(r"/texts/(1564|1650)/([^/]+\.xml)$", m.name)
    if not mm:
        continue
    ed, fn = mm.groups()
    txt = plain(tf.extractfile(m).read())
    if len(txt.split()) < 5:
        empty.append(f"{ed}/{fn}")
        continue
    h.add(f"{ed}/{fn}", txt, language="English", year=YEARS[ed], source="Digital Splitleaf Psalter",
          url=f"https://github.com/Digital-Splitleaf/splitleaf-data/blob/main/texts/{ed}/{fn}")
    count[ed] += 1
print(h.finish(
    method="GitHub tarball (codeload) of Digital-Splitleaf/splitleaf-data, main branch: the TEI files of texts/1564 and texts/1650. "
           "The lines are stored syllable by syllable; syllables are joined back into words and verse numbers dropped. Year = date of the psalter.",
    coverage=f"{count['1564']} psalm texts of the 1564 psalter and {count['1650']} of the 1650 psalter (some psalms have two versions). "
             "The psalters of 2003 and 2004 and the tunes are left out.",
    problems=[f"{len(empty)} file(s) hold no text and are skipped: {', '.join(empty)}.",
              "The project modernises the spelling and punctuation for singers; the wording is kept. Some psalms of 1564 still have the old spelling.",
              "The syllable cuts were made automatically by the project; a word written with a real hyphen is joined into one word here."]))
