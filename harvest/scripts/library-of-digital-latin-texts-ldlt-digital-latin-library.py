import os as _os
HARVEST_DIR = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
import sys, io, re, tarfile
sys.path.insert(0, HARVEST_DIR)
from hlib import Harvest, tei_year
from tei_util import xml_text

RID = "library-of-digital-latin-texts-ldlt-digital-latin-library"
h = Harvest(RID)
REPOS = {  # the editions listed on https://ldlt.digitallatin.org/editions.html
    "calpurnius": ("DigitalLatin/Calpurnius_Siculus", "master"),
    "balex": ("Library-of-Digital-Latin-Texts/balex", "main"),
    "gracilis": ("Library-of-Digital-Latin-Texts/MAA-gracilis-1-1-20", "main"),
    "hedon": ("Library-of-Digital-Latin-Texts/maa-hedon-d3c6-reviewed-repo", "master"),
}
tars = {}
for k, (repo, br) in REPOS.items():
    tb = h.get(f"https://codeload.github.com/{repo}/tar.gz/{br}", f"files/{repo.split('/')[1]}-{br}.tar.gz", binary=True)
    tars[k] = tarfile.open(fileobj=io.BytesIO(tb))


def member(k, pat):
    return sorted((m for m in tars[k].getmembers() if m.isfile() and re.search(pat, m.name)), key=lambda m: m.name)


if __name__ == "__main__" and "--list" in sys.argv:
    for k, t in tars.items():
        for m in t.getmembers():
            if m.name.endswith(".xml"):
                print(k, m.name, m.size)
    sys.exit()

# Composition dates are not in the TEI headers (only file dates); set from the editions' subject matter.
# All four LDLT editions are outside 1450-1700: staged with their year and counted out.
TEXTS = [
    ("calpurnius", r"/editio\.xml$", 60, "Calpurnius Siculus, Eclogae (LDLT/SCS sample edition, ed. Kaster et al.); Neronian, c. AD 60"),
    ("balex", r"/ldlt-balex\.xml$", -46, "Bellum Alexandrinum (LDLT/SCS sample edition, ed. Damon et al.); c. 46 BC"),
    ("gracilis", r"/pg-b1q\d+\.xml$", 1340, "Petrus Gracilis, Commentarius in libros Sententiarum I, lectiones 1-20 (LDLT/MAA, ed. Witt & Slotemaker); 14th c."),
    ("hedon", r"/da-3-d3c6\.xml$", 1340, "William of Hedon, Tractatus de anima d. 3 c. 6 (LDLT/MAA, ed. Witt); 14th c."),
]
n = 0
for k, pat, year, desc in TEXTS:
    repo, br = REPOS[k]
    for m in member(k, pat):
        txt = xml_text(tars[k].extractfile(m).read())
        if len(txt.split()) < 20:
            continue
        h.add(m.name, txt, language="Latin", year=year, source="Library of Digital Latin Texts (LDLT)",
              url=f"https://github.com/{repo}/blob/{br}/" + m.name.split("/", 1)[1], edition=desc)
        n += 1

print(h.finish(
    method="GitHub tarballs (codeload) of the four LDLT edition repositories linked from ldlt.digitallatin.org/editions.html "
           "(DigitalLatin/Calpurnius_Siculus, Library-of-Digital-Latin-Texts/balex, MAA-gracilis-1-1-20, maa-hedon-d3c6-reviewed-repo). "
           "Critical text only: <body> with apparatus reduced to the lemma; <front> preface/introduction, <back>, notes, translation.xml, "
           "Preface-*.xml, bibliographies, manuscript descriptions and the diplomatic lon_* transcriptions were not used.",
    coverage=f"All published/sample LDLT editions ({n} text files: Calpurnius Siculus, Bellum Alexandrinum, Petrus Gracilis I.1-20 as 20 lectiones, "
             "William of Hedon). None is a Renaissance (1450-1700) text: the RSA series announced in the catalogue notes has no published edition yet, "
             "so nothing falls in the window.",
    problems=["No LDLT edition composed 1450-1700 exists yet (site lists 2 SCS sample editions of classical texts and 3 MAA editions of 14th-century "
              "scholastic texts); all texts staged out of window with approximate composition years (60, -46, 1340, 1340) set by hand, as the TEI headers carry only file dates.",
              "MAA-Petrus-Gracilis-Liber-I-Quaestio-I repository skipped: an earlier edition of lectio 1, superseded by pg-b1q1.xml in MAA-gracilis-1-1-20."]))
