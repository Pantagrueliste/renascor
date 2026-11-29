"""The Material Cultures of Early Modern Women's Writing (Newcastle, C21Ch EMWRN digital archive).

Page crawl of the legacy PHP site: the seven author index pages, then each edition page
(da/index.php?content=<key>). Edition pages hold a table#general whose columns are
Images / Transcription / Translation / Modernisation / Annotation / Collation; only the
(first, diplomatic) Transcription column is kept. Glosses inside the transcription cell
(<p> opened by a <strong> lemma) are dropped. Pages that only show manuscript images
(Mary Jacob and Lucy Russell witnesses, Delaval memoirs) carry no transcription and are skipped.
"""
import os as _os
HARVEST_DIR = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
import sys, re
sys.path.insert(0, HARVEST_DIR)
from hlib import Harvest, slug
from bs4 import BeautifulSoup, Comment, NavigableString

h = Harvest("material-cultures-womens-writing", delay=1.0)
SRC = "The Material Cultures of Early Modern Women's Writing (EMWRN, Newcastle)"

robots = h.get("https://c21ch.newcastle.edu.au/robots.txt", "files/robots.txt")
assert "Disallow: /emwrn" not in robots and not re.search(r"Disallow:\s*/\s*$", robots, re.M)

AUTHORS = ["bradstreet", "elizabethdelaval", "maryjacob", "elizabethmelville",
           "lucyrussell", "marystuart", "marywroth"]
DA = "https://c21ch.newcastle.edu.au/emwrn/da/index.php?content="


def page(url):
    return h.get(url, "files/pages/" + slug(url.split("//", 1)[1]) + ".html")


# discover edition pages from the author index pages
keys = []
for a in AUTHORS:
    soup = BeautifulSoup(page("https://c21ch.newcastle.edu.au/emwrn/" + a), "lxml")
    for l in soup.find_all("a", href=True):
        m = re.search(r"/emwrn/da/index\.php\?content=(\w+)$", l["href"])
        if m and m.group(1) not in keys:
            keys.append(m.group(1))
skipped_intro = [k for k in keys if k.endswith(("bio", "history"))]
keys = [k for k in keys if k not in skipped_intro]

# (columns of table#general to keep, year, language, title, note)
CONF = {
    "brucelyrics": ([1], 1591, "Scots", "Elizabeth Melville, Bruce manuscript lyrics (Edinburgh, New College, MS Bru 2)"),
    "sonnetjohnwelsh": ([1], 1605, "Scots", "Elizabeth Melville, Sonnet to John Welsh (1605/6; Wodrow copy)"),
    "sonnetsandrewmelville": ([1], 1607, "Scots", "Elizabeth Melville, Two sonnets to Andrew Melville (NLS Acc. 9769)"),
    "calltocometochrist": ([1], 1710, "English", "Elizabeth Melville, A Call to Come to Christ (Boswell MS, early 18th c.)"),
    "loveslamentforchristsabsence": ([1], 1690, "Scots", "Elizabeth Melville, Love's Lament for Christ's Absence (NLS Wod. Qu. XXVII, late 17th-c. hand)"),
    "tombatcollessie": ([1], 1609, "Scots", "Elizabeth Melville, verses on the Melville tomb, Collessie"),
    "effectualcalling": ([1], 1710, "English", "Elizabeth Melville (attr.), Observations upon Effectual Calling (Boswell MS, early 18th c.)"),
    "casketsonnets": ([1], 1567, "French", "Mary Stuart, Casket Sonnets (CUL MS Oo.7.47)"),
    "diamond": ([1], 1579, "Latin", "Mary Stuart, Adamas loquitur (Chaloner, De Republica Anglorum Instauranda, 1579)"),
    "francis": ([1], 1665, "French", "Mary Stuart, Ode on the death of Francis II (Brantome, 1665)"),
    "horae": ([1], 1580, "French", "Mary Stuart, marginalia in her Book of Hours (Rylands Latin MS 21)"),
    "hours": ([1], 1559, "French", "Mary Stuart, quatrains in her Book of Hours (NLR MS Lat.Q.V.I.112)"),
    "lorrainequatrain": ([1], 1559, "French", "Mary Stuart, quatrain in Anne of Lorraine's Book of Hours"),
    "meditation": ([1, 4], 1574, "French", "Mary Stuart, Meditation, sonnet 'L'ire de Dieu', poem 'A l'Evesque de Rosse' (Leslie, 1574)"),
    "ronsard": ([1], 1581, "French", "Mary Stuart, Sonnets and verse to Ronsard (Bodl. MS Add. C. 92)"),
    "toqueenelizabeth": ([1, 3], 1568, "French", "Mary Stuart, Sonnet to Elizabeth I in Italian and French (BL Cotton Caligula B V)"),
    "fotheringay": ([1], 1587, "French", "Mary Stuart, Sonnet written at Fotheringay Castle (Bodl. MS Add. C. 92)"),
    "publicrecordoffice": ([1], 1582, "French", "Mary Stuart, quatrains (TNA SP 53/12)"),
    "lovesvictory": ([1], 1620, "English", "Mary Wroth, Love's Victory (Huntington MS HM 600)"),
    "uraniapoems": ([1], 1620, "English", "Mary Wroth, poems from the Urania manuscript (Newberry MS Case Y 1565.W95)"),
}

# image captions and placeholders that sit in transcription cells
CAPTION = re.compile(r"^(no page|Shelfmark reference|Frontispiece - .*|BL (Additional|Harley) MS [\w ]+, fols?\. ?\w+)$")
BLOCK = ("p", "div", "br", "tr", "li", "h1", "h2", "h3", "h4", "table")


def cell_text(node):
    for c in node.find_all(string=lambda s: isinstance(s, Comment)):
        c.extract()
    for e in node.find_all(["img", "script", "style"]):
        e.decompose()
    for e in node.find_all("a", class_="foot"):
        e.decompose()
    # glosses: paragraphs opened by a bold lemma
    for p in node.find_all("p"):
        first = next((c for c in p.children if not (isinstance(c, NavigableString) and not c.strip())), None)
        if getattr(first, "name", None) in ("strong", "b"):
            p.decompose()
    for e in node.find_all(BLOCK):
        e.insert_after("\n")
    t = node.get_text("")
    t = t.replace("â€ƒ", " ").replace(" ", " ")
    lines = [re.sub(r"[ \t\r\f\v]+", " ", l).strip() for l in t.split("\n")]
    t = "\n".join(l for l in lines if l and not CAPTION.match(l))
    return t.replace("*", "")


def table_columns(soup, cols):
    t = soup.find("table", id="general")
    rows = t.find_all("tr", recursive=False)
    out = []
    for ci in cols:
        parts = []
        for r in rows:
            tds = r.find_all("td", recursive=False)
            if len(tds) > ci:
                x = cell_text(tds[ci])
                if x:
                    parts.append(x)
        out.append("\n".join(parts))
    return "\n\n".join(out)


problems = []
images_only = []
for k in keys:
    url = DA + k
    soup = BeautifulSoup(page(url), "lxml")
    bt = soup.find("div", class_="BodyText")
    if k in CONF:
        cols, year, lang, title = CONF[k]
        txt = table_columns(soup, cols)
        h.add(k + ".txt", txt, language=lang, year=year, source=SRC + ": " + title, url=url)
    elif k == "tenthmuse":
        parts = []
        for seg in bt.select("div.bradstreetseg table"):
            for r in seg.find_all("tr", recursive=False):
                tds = r.find_all("td", recursive=False)
                if tds:
                    x = cell_text(tds[0])  # first column = The Tenth Muse (London, 1650)
                    if x:
                        parts.append(x)
        h.add("tenthmuse.txt", "\n".join(parts), language="English", year=1650,
              source=SRC + ": Anne Bradstreet, The Tenth Muse (London, 1650), selected pages", url=url)
    elif k == "delavalletters":
        years = [1665, 1666, 1671, 1671, 1671, 1671, 1671, 1671]
        divs = bt.select("div.delavalletter")
        assert len(divs) == len(years), len(divs)
        for i, (d, y) in enumerate(zip(divs, years), 1):
            frag = BeautifulSoup("<div></div>", "lxml").div
            for sib in list(d.next_siblings):
                if getattr(sib, "name", None) == "div":
                    break
                frag.append(sib.__copy__() if hasattr(sib, "__copy__") else sib)
            txt = cell_text(frag)
            hdr = d.get_text(" ", strip=True)
            h.add(f"delavalletters_{i:02d}.txt", txt, language="English", year=y,
                  source=SRC + ": " + re.sub(r"\s+", " ", hdr)[:200], url=url + f"#letter{i}")
    elif bt and not bt.find("table", id="general") and bt.find("img") and len(bt.get_text(" ", strip=True).split()) < 400:
        images_only.append(k)
    else:
        problems.append(f"unhandled page {k}")

# Delaval deposition (1713): linked from the Delaval author page outside da/
url = "http://c21ch.newcastle.edu.au/emwrn/DelavalRobinsDeposition"
soup = BeautifulSoup(page(url), "lxml")
full = cell_text(soup.find("div", class_="BodyText"))
a = full[:full.find("maketh oath")].rfind("Richard Robins of S")
b = full.find("Ja: [Medgiott]")
assert a > 0 and b > a
h.add("DelavalRobinsDeposition.txt", full[a:b + len("Ja: [Medgiott]")], language="English", year=1713,
      source=SRC + ": Deposition of Richard Robins, 6 Oct 1713 (SP Domestic, Anne)", url=url)

df = _os.statvfs(str(h.dir))
rep = h.finish(
    method="Page crawl (robots.txt allows /emwrn/) of the 7 author index pages and every linked edition page "
           "(da/index.php?content=...), 1 s delay, cached. From each edition's parallel table only the diplomatic "
           "Transcription column was kept (translations, modernisations, annotations and collations dropped; "
           "inline glosses and footnote markers removed). Delaval letters split into 8 letters; the Tenth Muse page "
           "keeps the 1650 column only.",
    coverage=f"All {len(CONF) + 2} edition pages that carry transcriptions ({len(h.records)} records). "
             f"Skipped: author biographies/textual histories ({len(skipped_intro)} pages, modern), and "
             f"{len(images_only)} image-only witness pages with no transcription ({', '.join(images_only)}).",
    problems=problems + [
        "Tenth Muse: the page is a parallel selection (prefatory matter and some poems) of the 1650 London and 1678 Boston editions; only the 1650 column is kept, not the whole book.",
        "Casket Sonnets, Book of Hours quatrains and Anne of Lorraine quatrain: only the first witness (MS or 1840 facsimile) is kept; Buchanan 1571 French/Scots and Labanoff 1844 / Silvestre 1849 columns dropped as duplicate witnesses or translations.",
        "Years are editorial approximations where the site gives none: Bruce lyrics 1591 (MS of 1590-91 sermons), Andrew Melville sonnets 1607, Collessie tomb 1609, Book-of-Hours marginalia 1580 ('late 16th c.'), Love's Victory and Urania poems 1620. Melville's 'A Call to Come to Christ' and 'Observations upon Effectual Calling' are dated 1710 (early-18th-c. Boswell MS witness, outside window); 'Love's Lament' 1690 (late-17th-c. witness).",
        "Sonnet to John Welsh record includes the short covering note of the 1715 Wodrow copy, transcribed in the same cell.",
        "Delaval deposition of Richard Robins dated 1713 (out of window, staged with its year).",
        "Mary Stuart's Italian/French sonnet to Elizabeth and the French/Latin Leslie pieces are each one record with language French.",
        "Melville gloss asterisks removed; deletions (strike) and insertions are kept as transcribed.",
    ])
print(rep["texts_total"], rep["texts_in_window"], rep["words_in_window"], rep["coverage"])
