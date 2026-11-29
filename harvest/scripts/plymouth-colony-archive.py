"""Plymouth Colony Archive Project (University of Illinois). Page crawl of transcribed documents only.

Kept: wills and probate inventories (one record per page), the Mayflower Compact, Laws of the Colony
1623-1636 (laws1), General Fundamentals, land patents and land/cattle divisions, and the two student
appendices that transcribe laws and court records (Galle, Lauria). Skipped: modern essays, seminar
papers, biographies, maps, glossary, and the modernised-spelling narratives (Mourt's Relation, Good
Newes, Bradford excerpts from the Morison/Modern Library edition).
robots.txt: none (HTTP 404), so no restrictions.
"""
import os as _os
HARVEST_DIR = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
import sys, re
sys.path.insert(0, HARVEST_DIR)
from hlib import Harvest, slug, first_year
from bs4 import BeautifulSoup, Comment
from urllib.parse import urljoin

h = Harvest("plymouth-colony-archive", delay=1.0)
B = "http://www.histarch.illinois.edu/plymouth/"
SRC = "Plymouth Colony Archive Project (histarch.illinois.edu)"
try:
    h.get("http://www.histarch.illinois.edu/robots.txt", "files/robots.txt")
    robots_note = "robots.txt present"
except Exception as e:  # 404: no robots.txt
    robots_note = f"no robots.txt ({e.__class__.__name__})"


def page(n):
    u = B + n
    return h.get(u, "files/pages/" + slug(u.split("//", 1)[1]) + ".html")


idx = BeautifulSoup(page("index3.html"), "lxml")
names, linktext = [], {}
for a in idx.find_all("a", href=True):
    u = urljoin(B + "index3.html", a["href"]).split("#")[0]
    if u.startswith(B) and u[len(B):] not in names:
        names.append(u[len(B):])
        linktext[u[len(B):]] = a.get_text(" ", strip=True)
i0, i1, i2 = names.index("willsindex00.html"), names.index("wills.html"), names.index("new.html")
probates, wills = names[i0 + 1:i1], names[i1 + 1:i2]

BLOCK = ("p", "div", "br", "tr", "li", "h1", "h2", "h3", "h4", "h5", "table", "center", "blockquote", "pre")


def lines_of(node):
    for c in node.find_all(string=lambda s: isinstance(s, Comment)):
        c.extract()
    for e in node.find_all(["script", "style", "img"]):
        e.decompose()
    for e in node.find_all(BLOCK):
        e.insert_after("\n")
    t = node.get_text("").replace(" ", " ")
    out = []
    for l in t.split("\n"):
        l = re.sub(r"[ \t\r\f\v]+", " ", l).strip()
        if l:
            out.append(l)
    return out


HEAD = re.compile(r"^(\[?(\d{1,2} )?[A-Z][a-z]+\.? (\d{1,2},? )?\d{4}(/\d+)?\]?|\[?\d{1,2} [A-Z][a-z]+ \d{4}.*\]?|"
                  r"Plymouth (Colony|County) (Wills|Probate|Deeds).*|Mayflower Descendant.*|#P\d+.*|"
                  r"(The )?(Probate )?Inventory (of|for) .{0,80}|(The )?Last Will .{0,80}|Captain .{0,60}Last Will.*|"
                  r"and Related Testimony|L s d|[A-Z ,.']*(INVENTORY|WILL|LIEUTENANT|LIETENANT)[A-Z ,.']*)$")
# citation / apparatus lines that may also occur inside a page (multi-document pages)
CITEL = re.compile(r"^(Plymouth (Colony|County) (Wills|Probate).{0,40}|\[From Vol\..*\]|\[Plymouth Colony Wills.*\]|#P\d+.*|\d+ of \d+|"
                   r"\d+\. Cited in .*|From the Federal and State Constitutions.*|The Inventory of .{0,60}\(\d\))$")
NOTE_START = re.compile(r"^(Caleb Johnson(,| of) .*(provides|member)|Caleb Johnson of the General Society)")
FOOT = re.compile(r"^(Go to the Mayflower History|Go to Caleb Johnson|page of Caleb Johnson|Our thanks to|"
                  r"Plymouth Colony Wills,? ?(Vol|vol)|Seventeenth Century Texts|Plymouth Colony Archive|Project Home Page|"
                  r"Last Modified|© ?\d{4}|Patricia Scott Deetz|and$|Christopher Fennell|Research and Seminar Papers)")


START_AT = {"Pring.html": "An Inventory of the goods of Mary Ring"}  # editor's note precedes the document


def doc_text(n):
    soup = BeautifulSoup(page(n), "lxml")
    body = soup.body
    for e in body.find_all(["h1", "h2"]):
        e.decompose()
    for c in body.find_all("center"):
        if "Go to" in c.get_text() and c.find("a"):
            c.decompose()
            break
    # contributor notes placed before the document (Mary Ring): note sentence + following blockquote
    for st in body.find_all(string=re.compile(r"Caleb Johnson, a member .* provides the following notes")):
        bq = st.find_next("blockquote")
        if bq is not None and len(bq.find_all_next(string=re.compile(r"\w{3}"))) > 20:
            bq.decompose()
            st.extract()
    ls = lines_of(body)
    # drop nav residue
    while ls and (ls[0] in ("[Go to", "•", "]") or ls[0] in ("Biographical Profiles", "Wills", "Probates", "Search", "Archive")):
        ls.pop(0)
    header = []
    while ls and HEAD.match(ls[0]):
        header.append(ls.pop(0))
    while ls and FOOT.match(ls[-1]):
        ls.pop()
    for k, l in enumerate(ls):
        if NOTE_START.match(l):
            ls = ls[:k]
            break
    ls = [l for l in ls if not CITEL.match(l)]
    t = "\n".join(ls)
    # contributor notes
    t = re.sub(r"\[\s*Editor'?s\s*note\s*:.*?\]\s*(\n|$)", "", t, flags=re.S | re.I)
    if n in START_AT:
        t = t[t.index(START_AT[n]):]
    ls = t.split("\n")
    while ls and HEAD.match(ls[0]):
        ls.pop(0)
    t = "\n".join(ls)
    return t, header


problems = []
seen_people = {}
for group, lst in (("will", wills), ("probate", probates)):
    for n in lst:
        txt, header = doc_text(n)
        title = BeautifulSoup(page(n), "lxml").title
        title = title.get_text(" ", strip=True) if title else n
        y = None
        for s in [l for l in header if not re.match(r"(Mayflower Descendant|Plymouth County)", l)] + [title, linktext.get(n, "")]:
            y = first_year(s)
            if y:
                break
        if not y:
            y = first_year(txt[:600])
        if not y:
            problems.append(f"{n}: no year found")
        if len(txt.split()) < 20:
            problems.append(f"{n}: almost empty ({len(txt.split())} words)")
        h.add(slug(n.rsplit(".", 1)[0]) + ".txt", txt, language="English", year=y,
              source=f"{SRC}: {group} – {title}", url=B + n, doc_type=group)

# ---- laws, patents, divisions -------------------------------------------------------------


def between(t, start, end=None, occ=1):
    i = -1
    for _ in range(occ):
        i = t.find(start, i + 1)
    assert i >= 0, start
    j = t.find(end, i) if end else len(t)
    assert j > i, end
    return t[i:j].strip()


def plain(n):
    soup = BeautifulSoup(page(n), "lxml")
    return "\n".join(lines_of(soup.body))


TEXTS = [  # file, start marker, end marker, year, title
    ("compact.html", "IN THE NAME OF GOD, AMEN", "Source:", 1620, "Mayflower Compact, 1620 (text from Thorpe, Federal and State Constitutions, 1909)"),
    ("piercepat.html", "This Indenture made the First Day of June 1621", "Go to Caleb Johnson", 1621, "Pierce Patent, 1621"),
    ("landdiv.html", "The meersteads & garden plotes", "Go to Caleb Johnson", 1623, "Division of Land, 1623"),
    ("cattlediv.html", "At a publique court", "Go to Caleb Johnson", 1627, "Division of Cattle, 1627"),
    ("patent1629.html", "To all to whom these presents shall come", "Source:", 1629, "Bradford Patent (Charter of New Plymouth), 1629"),
    ("patent1640.html", "Whereas divers and sundry Treaties", "Source:", 1640, "Surrender of the Patent to the Freemen, 1640"),
]
for n, a, b, y, title in TEXTS:
    t = plain(n)
    try:
        x = between(t, a, b)
    except AssertionError:
        x = between(t, a, "Our thanks")
    x = "\n".join(l for l in x.split("\n") if not FOOT.match(l) and not CITEL.match(l) and not l.startswith(("Go to Yale", "Go to Caleb")))
    h.add(slug(n.rsplit(".", 1)[0]) + ".txt", x, language="English", year=y, source=f"{SRC}: {title}", url=B + n,
          doc_type="law/patent")

# General Fundamentals (printed 1685 Book of General Laws; 1636, revised 1671)
t = plain("fund.html")
i = t.find("The General Fundamentals\nAnno. 1636")
x = t[i:t.rfind("inviolably preserved.") + len("inviolably preserved.")]
h.add("fund.txt", x, language="English", year=1685,
      source=f"{SRC}: The General Fundamentals of New Plimouth (1636, rev. 1671; text of the 1685 Book of General Laws)",
      url=B + "fund.html", doc_type="law/patent")

# Laws 1623-1636 (Records of the Colony, vol. 11): right-hand column of the table, editor notes dropped
soup = BeautifulSoup(page("laws1.html"), "lxml")
parts = []
for tr in soup.find_all("tr"):
    tds = tr.find_all("td", recursive=False)
    if len(tds) != 2 or not re.match(r"\s*1861:", tds[0].get_text()):
        continue
    if "Note of" in tds[0].get_text():
        continue
    x = "\n".join(lines_of(tds[1]))
    x = re.sub(r"(^|\s)\*\s*", r"\1", x)
    if x:
        parts.append(x)
h.add("laws1.txt", "\n".join(parts), language="English", year=1623,
      source=f"{SRC}: Laws of the Colony of New Plymouth 1623-1636 (Records of the Colony, ed. Pulsifer 1861, vol. 11)",
      url=B + "laws1.html", doc_type="law/patent")

# Student appendices transcribing laws and court records
CITE = re.compile(r"^(\(?PCR[\s\d:,\-–]*\)?:?|.*\d{4}[;.,]? ?\(?(PCR|CM|GC|CA|Bradford)\b.*\)?:?|"
                  r"[A-Z][a-z]+ \d{1,2}, \d{4}(/\d+)?\.?:?|PCR Volume.*|Appendix.*)$")
for n, a, b, title in (("Galleapp.html", "Appendix 1: Plymouth Colony Laws", "Appendix 3 : Descriptive", "Galle, Servants and Masters, Appendices I-II (laws and court records)"),
                       ("Lauria2.html", "Appendix I: The Laws", "References", "Lauria, Sexual Misconduct, Appendices I-II (laws and court records)")):
    t = plain(n)
    x = between(t, a, b, occ=2 if n == "Lauria2.html" else 1)
    keep = []
    for l in x.split("\n"):
        l2 = re.sub(r"\(PCR[^)]*\)", "", l)
        l2 = re.sub(r"^(\w+ \d{1,2}, \d{4}(/\d+)?;? ?)?PCR \d+ ?: ?[\d\-–, ]+:\s*", "", l2).strip()
        if not l2 or CITE.match(l2):
            continue
        if l2.startswith("[") and l2.endswith("]"):
            continue  # bracketed modern summaries
        if l2.startswith(("The following references", "The following descriptions")):
            continue
        if len(l2.split()) < 4 and not l2.endswith((".", ";", ":")):
            continue  # topical headings such as 'Sodomy'
        keep.append(l2)
    h.add(slug(n.rsplit(".", 1)[0]) + ".txt", "\n".join(keep), language="English", year=None,
          dateless_in_window=True, source=f"{SRC}: {title}", url=B + n, doc_type="court records")

rep = h.finish(
    method=f"Page crawl (Harvest.get, 1 s delay, cached; {robots_note}). Wills and probate lists taken from the "
           "text-only site menu (index3.html); each will/inventory page parsed, site header, citation lines "
           "(date, 'Plymouth Colony Wills x:y', '#Pnnn') and Mayflower-History footers removed. Laws, patents and "
           "divisions cut between the document's first and last words; laws1 keeps the right-hand text column only; "
           "the Galle and Lauria appendices keep the transcribed law/court-record paragraphs (citations, bracketed "
           "summaries and topic headings dropped).",
    coverage=f"All {len(wills)} wills and {len(probates)} probate inventories listed on the site, plus 9 law/patent/"
             "court-record pages. Not harvested: modern essays, seminar papers, biographical profiles (their 'primary "
             "references' pages are commentaries quoting records), maps, glossary, Mayflower passenger lists; "
             "Mourt's Relation, Good Newes from New England and Bradford's Of Plymouth Plantation because the site "
             "only gives modernised-spelling versions (Johnson's modernisation; Morison 1952 / Modern Library excerpts).",
    problems=problems + [
        "Peregrine White's will (1704) is out of window and staged with its year; John Cooke's will is 1694.",
        "Galle and Lauria appendices are student compilations of Plymouth Colony Records extracts (1623-1691); "
        "staged undated with dateless_in_window=True (all extracts fall within the colony's 1620-1691 span). "
        "Their law extracts overlap laws1.",
        "General Fundamentals dated 1685 (the printed text used); Mayflower Compact and 1629/1640 patents follow "
        "Thorpe's 1909 printing (capitalisation partly modernised).",
        "Inventory pages keep the money columns (L s d figures) as in the transcription.",
    ])
print(rep["texts_total"], rep["texts_in_window"], rep["words_in_window"], rep["undated"], rep["problems"][:5])
