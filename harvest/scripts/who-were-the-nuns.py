import os as _os
HARVEST_DIR = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
import sys, re, subprocess, urllib.parse
sys.path.insert(0, HARVEST_DIR)
from hlib import Harvest, slug
# Who Were the Nuns? (Queen Mary University of London). The Publications page offers eleven "Texts" as PDF:
# annals, registers of professions and obituaries of English convents in exile, re-edited from Catholic
# Record Society volumes. Many run past 1700, so each PDF is cut into dated blocks:
#   - text is taken with pdftotext -layout; the edition note, running footers and page numbers are removed;
#   - a paragraph starts at an indented line, at a line that opens like a new entry, or at a line holding only a year;
#   - a paragraph is dated by the LATEST year it mentions (it cannot be older than that); a paragraph without
#     any year takes the year of the paragraph before it;
#   - neighbouring paragraphs with the same year make one record.
# The Brussels register is the exception: each entry stands under a line giving the year of profession,
# and that year is used (the short "Died ..." notes added later stay in).
SITE = "https://wwtn.history.qmul.ac.uk"
SOURCE = "Who Were the Nuns? A Prosopographical Study of the English Convents in Exile 1600-1800 (Queen Mary University of London)"
START = {  # where the period text begins, when an editor's introduction comes first
    "Annalsof5communitiesJan09": "Jesus Maria, Joseph;",
    "ObituaryGhentBenedictinesFiinal": "A Commemoration of the Deceas",
}
HEADING_YEAR = {"Registers_of_the_English_Benedictine_Nuns_Brussels_1598-1856"}
# registers of professions, where every entry opens with a name and gives its dates further on
REGISTERS = {"SepulchrinesLiegeChapter", "Bluenuns", "GravelinesPoorClares"}
OPEN = re.compile(r"(Mris|Mrs|Mistress|Dame|Sister|Anno|In the [Yy]ear|I Sister|\(\d+\)|PART [IVX]+|Jesus|J\. ?M\. ?J)\b")
YEAR = re.compile(r"(?<!\d)(1[5-8]\d\d)(?!\d)")
ONLY_YEAR = re.compile(r"\[?(1[5-8]\d\d)\]?\.?")
HEAD = re.compile(r"1[5-8]\d\d(\s{3,}\S.*)?$")

h = Harvest("who-were-the-nuns", delay=1.5)
page = h.get(f"{SITE}/publications/", "files/publications.html")
pdfs = [p for p in re.findall(r'href="(/publications-static/pdfs/[^"]+\.pdf)"', page) if "ArchiveCalendar" not in p]
problems, n_pdf = [], 0
for p in pdfs:
    name = slug(urllib.parse.unquote(p.rsplit("/", 1)[1]))
    key = name[:-4]
    h.get(SITE + p, f"files/{name}", binary=True)
    txt = subprocess.run(["pdftotext", "-layout", str(h.dir / "files" / name), "-"],
                         capture_output=True, check=True).stdout.decode("utf-8", errors="replace")
    lines = [l for l in txt.replace("\f", "\n").splitlines()
             if l.strip() and "WHO WERE THE NUNS? PROJECT" not in l]
    # beginning of the period text
    if key in START:
        i0 = next(i for i, l in enumerate(lines) if l.strip().startswith(START[key]))
    else:
        i0 = next(i for i, l in enumerate(lines) if re.fullmatch(r"\d{1,3}", l.strip())) + 1
    lines = [l for l in lines[i0:] if not re.fullmatch(r"\d{1,3}", l.strip())]
    # paragraphs
    paras, cur, prev = [], [], ""
    for l in lines:
        s = l.strip()
        indent = len(l) - len(l.lstrip())
        new = (indent >= 5 or ONLY_YEAR.fullmatch(s) or ONLY_YEAR.fullmatch(prev)
               or (key in HEADING_YEAR and (HEAD.match(s) or HEAD.match(prev)))
               or (OPEN.match(s) and prev[-1:] in ".]:"))
        if new and cur:
            paras.append(" ".join(cur))
            cur = []
        cur.append(re.sub(r"(?<=[a-z])\d{2,3}$", "", s))
        prev = s
    if cur:
        paras.append(" ".join(cur))
    # dated blocks
    blocks, year = [], None
    for para in paras:
        if key in HEADING_YEAR:
            m = re.match(r"(1[5-8]\d\d)(?:\s{3,}(.*))?$", para)
            if m:
                year = int(m.group(1))
                blocks.append([year, [m.group(2)] if m.group(2) else []])
                continue
            if not blocks:
                blocks.append([year, []])
            blocks[-1][1].append(para)
            continue
        ys = [int(y) for y in YEAR.findall(para)]
        fresh = bool(YEAR.search(para[:150])) or (key in REGISTERS and OPEN.match(para))
        if ys:
            year = max(ys) if fresh or year is None else max(year, max(ys))
        if not blocks or blocks[-1][0] != year:
            blocks.append([year, []])
        if not ONLY_YEAR.fullmatch(para):
            blocks[-1][1].append(para)
    k = 0
    for year, ps in blocks:
        if not ps:
            continue
        k += 1
        h.add(f"{key}-{k:04d}", "\n".join(ps), language="English", year=year, source=SOURCE,
              url=SITE + p, dateless_in_window=False)
    n_pdf += 1
print(h.finish(
    method="The eleven PDFs listed under 'Texts' on the Publications page, converted to text. Edition notes, running footers and "
           "page numbers are removed, and the editors' introductions of two files are cut. Each file is cut into dated blocks: "
           "a paragraph takes the latest year it mentions, a paragraph without a year takes the year of the one before, and "
           "neighbouring paragraphs of the same year make one record. In the Brussels register each entry takes the year of "
           "profession printed above it.",
    coverage=f"All {n_pdf} PDFs; every block is kept with its year, and only blocks dated 1450-1700 count. The database of nuns "
             "and the calendar of archives are not texts and are left out.",
    problems=["The dating is approximate. A paragraph is counted only when the latest year it mentions is 1700 or earlier, so "
              "seventeenth-century entries that carry a later note (for example a date of death after 1700) are left out, except "
              "in the Brussels register.",
              "A paragraph without any year follows the paragraph before it; where an undated later piece follows an early one it is counted by mistake.",
              "Short notes added by the modern editors in square brackets could not be separated from the text.",
              "Records are dated blocks, not the documents themselves: the number of texts says little; the word count is the useful figure.",
              "Several pieces are Latin or French formulas inside English registers; everything is labelled English.",
              "The texts are re-edited from Catholic Record Society volumes of 1909-1925: spelling kept, punctuation modernised, abbreviations expanded.",
              "Rights: CC BY-NC-SA 3.0 Unported is shown on the Database page only; the PDFs carry no statement."]))
