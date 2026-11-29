import os as _os
HARVEST_DIR = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
import sys, re, struct, zipfile, io, html.entities
sys.path.insert(0, HARVEST_DIR)
from hlib import Harvest, first_year
from tei_util import xml_text

RID = "tei-xml-transcriptions-of-318-early-modern-play-editions-hugh-craig-set-apex-de-montfort-university"
h = Harvest(RID, delay=10.0)  # zenodo robots.txt: Crawl-delay 10; only /api/records/*/files is allowed
URL = "https://zenodo.org/api/records/14289452/files/OneDrive_2024-12-06_Craig.zip/content"
b = h.get(URL, "files/OneDrive_2024-12-06_Craig.zip", binary=True)


def local_entries(b):
    """The deposited zip has no central directory (truncated OneDrive export): walk the local headers."""
    pos = 0
    while b[pos:pos + 4] == b"PK\x03\x04":
        ver, flag, meth, t, d, crc, cs, us, nl, el = struct.unpack("<HHHHHIIIHH", b[pos + 4:pos + 30])
        name = b[pos + 30:pos + 30 + nl].decode("utf-8", "replace")
        start = pos + 30 + nl + el
        if flag & 8:
            i = start
            while True:
                j = b.find(b"PK\x07\x08", i)
                if j < 0:
                    return
                c2, s2, u2 = struct.unpack("<III", b[j + 4:j + 16])
                if s2 == j - start:
                    break
                i = j + 1
            cs, end = s2, j + 16
        else:
            end = start + cs
        if meth != 0:
            raise RuntimeError(f"unexpected compression {meth} for {name}")
        yield name, b[start:start + cs]
        pos = end


files = dict(local_entries(b))

# metadata spreadsheet shipped in the archive: Filename -> Date_of_publication
meta = {}
x = next((v for k, v in files.items() if k.endswith(".xlsx")), None)
if x:
    z = zipfile.ZipFile(io.BytesIO(x))
    ss = [re.sub(r"<[^>]+>", "", m) for m in re.findall(r"<si>(.*?)</si>", z.read("xl/sharedStrings.xml").decode(), re.S)]
    rows = re.findall(r"<row[^>]*>(.*?)</row>", z.read("xl/worksheets/sheet1.xml").decode(), re.S)
    def cells(r):
        out = {}
        for m in re.finditer(r'<c r="([A-Z]+)\d+"([^>]*)>(?:<f>.*?</f>)?<v>(.*?)</v>', r):
            v = m.group(3)
            out[m.group(1)] = ss[int(v)] if 't="s"' in m.group(2) else v
        return out
    for r in rows[1:]:
        c = cells(r)
        if c.get("K") and c.get("K") != "null":
            ypub = re.match(r"\s*(\d{4})", c.get("I") or "")
            meta[c["K"].strip().lower()] = (int(ypub.group(1)) if ypub else None, first_year(c.get("E")), c.get("R", ""))

ENT = re.compile(r"&([A-Za-z][A-Za-z0-9]*);")
KEEP = {"amp", "lt", "gt", "quot", "apos"}
def fix_entities(s):
    def rep(m):
        n = m.group(1)
        if n in KEEP:
            return m.group(0)
        c = html.entities.html5.get(n + ";")
        return c if c else m.group(0)
    return ENT.sub(rep, s)

n = 0
src = {"metadata": 0, "ms_play": 0, "header": 0, "filename": 0, "none": 0}
ms_plays = []
SKIP = {"Conspiracy_and_Tragedy_of_Byron"}  # concatenation of ByronsConspiracy_1608 + ByronsTragedy_1608
for name in sorted(files):
    if not name.lower().endswith(".xml"):
        continue
    s = files[name].decode("utf-8", "replace")
    s = re.sub(r"<!DOCTYPE[^>]*>", "", s, count=1)
    s = fix_entities(s)
    txt = xml_text(s)
    if len(txt.split()) < 20:
        continue
    stem = name.rsplit("/", 1)[-1].rsplit(".", 1)[0]
    if stem in SKIP:
        continue
    year = None
    key = stem.strip().lower()
    if key not in meta:
        key = re.sub(r"_v\d+$", "", key)
    mrow = meta.get(key)
    if mrow and mrow[0] and mrow[0] <= 1700:
        year = mrow[0]; src["metadata"] += 1
    elif mrow and mrow[0] and mrow[0] > 1700 and mrow[1]:
        # manuscript play transcribed from a modern edition (Malone Society etc.): use the play's date
        year = mrow[1]; src["ms_play"] += 1; ms_plays.append(f"{stem}={year}")
    else:
        m = re.search(r"<publicationStmt\b.*?</publicationStmt>", s, re.S)
        if m:
            d = re.search(r"<date\b[^>]*>(.*?)</date>", m.group(0), re.S)
            year = first_year(re.sub(r"<[^>]+>", "", d.group(1))) if d else None
        if year:
            src["header"] += 1
        else:
            year = first_year(re.findall(r"(1[5-7]\d\d)", stem)[-1]) if re.findall(r"(1[5-7]\d\d)", stem) else None
            src["filename" if year else "none"] += 1
    h.add(name.split("/", 1)[-1], txt, language="English", year=year,
          source="Hugh Craig TEI play transcriptions (Zenodo 10.5281/zenodo.14289452)", url="https://zenodo.org/records/14289452")
    n += 1

print(h.finish(
    method="Zenodo files API (robots-allowed /api/records/*/files): OneDrive_2024-12-06_Craig.zip (110 MB); TEI Lite P4 (TEI.2) files, generic <text> extractor without <front>/<back>; named entities from teilite.dtd resolved to Unicode.",
    coverage=f"{n} of the 318 editions announced: the deposited zip is a truncated OneDrive export with no central directory, and its local entries hold only 290 play XML files (plus a metadata .xlsx listing 318), one of them a concatenated duplicate. Missing editions are absent from the deposit, not skipped.",
    problems=[f"Skipped Conspiracy_and_Tragedy_of_Byron.XML: a concatenation of the separate ByronsConspiracy_1608 and ByronsTragedy_1608 files.",
              f"Manuscript plays transcribed from modern editions (publication date >1700 in the metadata) dated by the metadata 'Date' column instead: {', '.join(ms_plays)}.",
              "Undated (year=None, counted out): Dick of Devonshire (MS play, no metadata row) and Game at Chess Q3 (metadata row null; header gives only STC 17884) unless dated otherwise above.",
              f"Deposited zip lacks its central directory (standard unzip fails); read by walking local file headers. Only 290/318 play files present.",
              f"Year = Date_of_publication of the edition from the bundled metadata sheet ({src['metadata']}), the play's 'Date' for manuscript plays ({src['ms_play']}), else the TEI publicationStmt date ({src['header']}), else the year in the filename ({src['filename']}); undated: {src['none']}.",
              "Dedications, epistles and other <front> paratext excluded by the generic extractor; these are EEBO-TCP-derived transcriptions, likely duplicating EEBO-TCP."]))
