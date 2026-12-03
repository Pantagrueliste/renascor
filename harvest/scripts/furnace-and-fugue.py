import os as _os
HARVEST_DIR = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
import sys, io, re, tarfile
sys.path.insert(0, HARVEST_DIR)
from lxml import etree
from hlib import Harvest
# Furnace and Fugue (ed. Tara Nummedal and Donna Bilak, Brown University / University of Virginia Press, 2020).
# TEI of Michael Maier's Atalanta fugiens in Brown-University-Library/atalanta-texts:
#   latin/   the Oppenheim print of 1618 (Latin, with a German epigram and motto for each emblem)
#   english/ the 17th-century English manuscript translation (Beinecke, Mellon MS 48)
# One TEI file per emblem or preliminary piece; one record per file. Diplomatic reading only: <orig> not <reg>,
# abbreviations as written (<ex> dropped), deletions, editorial corrections and supplied words dropped, running heads, page numbers and catchwords (<fw>) dropped,
# words broken at a line end (<lb break="no"/>) rejoined. The modern essays are not in this repository.
SKIP = {"teiHeader", "fw", "reg", "ex", "figDesc", "del", "corr", "supplied"}
JOIN = "\x01"


def local(tag):
    return tag.split("}")[-1] if isinstance(tag, str) else ""


def plain(data, german):
    root = etree.fromstring(data, etree.XMLParser(recover=True, huge_tree=True))
    out = []

    def walk(el, de):
        t = local(el.tag)
        if not t or t in SKIP:  # comments, normalised or editorial readings, deletions
            return
        if t == "note" and (el.get("type") == "editorial" or el.get("hand") in ("1", "pencil")):
            return  # editorial remark, or later owner's mark
        if t == "unclear" and el.get("reason") == "illegible":
            return  # holds only a count of unread characters
        lang = el.get("{http://www.w3.org/XML/1998/namespace}lang")
        if lang:
            de = lang == "de"
        if t == "lb" and el.get("break") == "no":
            out.append(JOIN)
        if el.text:
            out.append(el.text)
            german[0] += len(el.text.split()) if de else 0
        for c in el:
            walk(c, de)
            if c.tail:
                out.append(c.tail)
                german[0] += len(c.tail.split()) if de else 0

    for b in root.iter():
        if local(b.tag) == "text":
            walk(b, False)
            break
    s = re.sub(r"\s*" + JOIN + r"\s*", "", "".join(out))
    s = re.sub(r"[ \t]+", " ", s)
    return "\n".join(l.strip() for l in s.splitlines() if l.strip())


h = Harvest("furnace-and-fugue")
tb = h.get("https://codeload.github.com/Brown-University-Library/atalanta-texts/tar.gz/master", "files/atalanta-texts-master.tar.gz", binary=True)
tf = tarfile.open(fileobj=io.BytesIO(tb))
count = {"latin": 0, "english": 0}
german = [0]
for m in sorted(tf.getmembers(), key=lambda m: m.name):
    mm = re.search(r"/(latin|english)/([^/]+\.xml)$", m.name)
    if not mm:
        continue
    part, fn = mm.groups()
    txt = plain(tf.extractfile(m).read(), german)
    if len(txt.split()) < 5:
        continue
    h.add(f"{part}/{fn}", txt, language="Latin" if part == "latin" else "English", year=1618,
          source="Furnace and Fugue: A Digital Edition of Michael Maier's Atalanta fugiens (1618)",
          url=f"https://github.com/Brown-University-Library/atalanta-texts/blob/master/{part}/{fn}")
    count[part] += 1
print(h.finish(
    method="GitHub tarball (codeload) of Brown-University-Library/atalanta-texts, master branch: the TEI files of latin/ and english/. "
           "Original spelling kept (the normalised readings and the expansions of abbreviations are dropped), running heads and "
           "catchwords dropped, words split at line ends rejoined. Year 1618 for every file.",
    coverage=f"{count['latin']} files of the 1618 print (50 emblems and the preliminaries) and {count['english']} files of the English "
             f"manuscript translation (50 emblems, the preliminaries and the index). All of the edition's period text except the words set under the music.",
    problems=[f"The files of the 1618 print are counted as Latin; about {german[0]} of their words are the German mottoes and epigrams.",
              "The English manuscript is dated '[1618 or after]' by the edition; 1618 is used.",
              "The words printed under the music of each fugue are not transcribed in these files (the edition says they repeat the Latin epigram).",
              "The scholarly essays and the modern introduction of the site are not harvested."]))
