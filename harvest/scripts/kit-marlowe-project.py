import os as _os
HARVEST_DIR = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
import sys, io, re, tarfile
sys.path.insert(0, HARVEST_DIR)
from lxml import etree
from hlib import Harvest
# The Kit Marlowe Project (dir. Kristen Abbott Bennett, Framingham State University). Only the project's own
# Mini-Archive of student-made TEI transcriptions is harvested:
#   kmabennett/KitMarloweProject                 one TEI file per text or excerpt
#   kmabennett/Theatrum-Orbis-Terrarum-Master    data/TheatrumOrbisTerrarum.xml, the opening pages of the English
#                                                Ortelius of 1606 (two states of the same transcription: the encoded
#                                                one, <text xml:id="TEI">, is kept; the first pass is dropped)
# The ten plays offered for text analysis are NOT harvested: the site says they come from the Folger's Digital
# Anthology of Early Modern English Drama and from Internet Shakespeare Editions.
# Years: date of the printed source, from the file headers or the text itself (proclamations).
YEARS = {
    "1664_historyJohnFaustus.xml": 1664,
    "1696_historyJohnFaustus.xml": 1696,
    "chillesterYouthesWitte.xml": 1581,
    "daviesEpigrammes.xml": 1599,
    "discouerieWitchcraftChapters1_3.xml": 1584,
    "discouerieWitchcraftPrefatoryEpistles.xml": 1584,
    "discouerieWitchcraft_ReginaldScot_ExcerptsWitchcraftEarlyModernLit.xml": 1584,
    "marloweOvidElegy1.xml": 1603,
    "marloweOvidElegy2.xml": 1603,
    "marloweOvidElegy3.xml": 1603,
    "marloweOvidElegy4.xml": 1603,
    "marloweOvidElegy5.xml": 1603,
    "meresWitsTreasuryPoets.xml": 1598,
    "nasheNewman_Epistles_AstrophelAndStella.xml": 1591,
    "petoweHeroAndLeanderSecondPart.xml": 1598,
    "proclamationFamilyOfLove.xml": 1580,
    "proclamationPirates.xml": 1591,
    "proclamationSeditiousBooksAndLibels.xml": 1584,
}
# marloweDaviesEpigrammes.xml has the same text as daviesEpigrammes.xml; personography.xml is a modern index of names.
LEFT_OUT = {"marloweDaviesEpigrammes.xml", "personography.xml"}
SKIP = {"teiHeader", "figure", "figDesc", "fw", "reg", "expan", "corr", "supplied"}
LB = "\x02"


def local(tag):
    return tag.split("}")[-1] if isinstance(tag, str) else ""


def plain(data, skip=SKIP):
    root = etree.fromstring(data, etree.XMLParser(recover=True, huge_tree=True))
    out = []

    def walk(el):
        t = local(el.tag)
        if not t or t in skip:  # comments; headers, ornaments, catchwords, editorial readings
            return
        if t == "lb":
            out.append(LB)
        if el.text:
            out.append(el.text)
        for c in el:
            walk(c)
            if c.tail:
                out.append(c.tail)

    texts = [e for e in root.iter() if local(e.tag) == "text"] or [root]
    walk(texts[0])
    s = "".join(out)
    s = re.sub(r"(?<=[a-zſ])-\s*" + LB + r"\s*(?=[a-zſ])", "", s)  # word broken at the end of a printed line
    s = s.replace(LB, "\n")
    s = re.sub(r"(?i)\*printer's ornament\*", " ", s)
    s = re.sub(r"(?m)^\s*-*\s*(?:TEI )?Transcription for Seq\.\s*\d+\s*$", "", s)  # pages not yet transcribed
    s = re.sub(r"[ \t]+", " ", s)
    return "\n".join(l.strip() for l in s.splitlines() if l.strip())


h = Harvest("kit-marlowe-project")
SRC = "The Kit Marlowe Project, Mini-Archive"
tb = h.get("https://codeload.github.com/kmabennett/KitMarloweProject/tar.gz/main", "files/KitMarloweProject-main.tar.gz", binary=True)
tf = tarfile.open(fileobj=io.BytesIO(tb))
n = 0
unknown = []
for m in sorted(tf.getmembers(), key=lambda m: m.name):
    if not m.name.endswith(".xml"):
        continue
    fn = m.name.rsplit("/", 1)[1]
    if fn in LEFT_OUT:
        continue
    if fn not in YEARS:
        unknown.append(fn)
    h.add(fn, plain(tf.extractfile(m).read()), language="English", year=YEARS.get(fn), source=SRC,
          url=f"https://github.com/kmabennett/KitMarloweProject/blob/main/{fn}")
    n += 1
h._last = 0.0
tb = h.get("https://codeload.github.com/kmabennett/Theatrum-Orbis-Terrarum-Master/tar.gz/main", "files/Theatrum-Orbis-Terrarum-Master-main.tar.gz", binary=True)
tf = tarfile.open(fileobj=io.BytesIO(tb))
m = next(m for m in tf.getmembers() if m.name.endswith("/data/TheatrumOrbisTerrarum.xml"))
x = tf.extractfile(m).read().decode("utf-8", "replace")
block = re.search(r'<text xml:id="TEI">.*?</text>', x, re.S).group(0)
# in this file the engraved title page and the epitaph are transcribed inside <figure>/<figDesc>: keep them
h.add("TheatrumOrbisTerrarum.xml", plain(block.encode("utf-8"), SKIP - {"figure", "figDesc"}), language="English", year=1606, source=SRC,
      url="https://github.com/kmabennett/Theatrum-Orbis-Terrarum-Master/blob/main/data/TheatrumOrbisTerrarum.xml")
n += 1
print(h.finish(
    method="GitHub tarballs (codeload) of the project's two repositories. TEI body text with the original spelling; headers, "
           "catchwords, ornaments, editorial additions and comments dropped; words broken at line ends rejoined. Year = date of the printed source.",
    coverage=f"{n} texts: every transcription of the Mini-Archive (18 files, mostly excerpts) and the opening pages of Ortelius's Theatre of the Whole World (1606).",
    problems=["The ten plays offered for text analysis are left out: the site says they come from the Folger's Digital Anthology and from Internet Shakespeare Editions.",
              "One file repeats the Davies Epigrammes word for word and is left out; the index of persons is modern and left out.",
              "The Ortelius file holds two states of the same pages; the encoded one is kept. Only about 30 of its first 50 pages are transcribed.",
              "Several transcriptions are marked as drafts by the project. The Ovid elegies are dated 1603 after the catalogue date of the undated edition used."]
             + ([f"No year for: {', '.join(unknown)}."] if unknown else [])))
