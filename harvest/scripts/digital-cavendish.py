import os as _os
HARVEST_DIR = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
import sys, json, re, html
sys.path.insert(0, HARVEST_DIR)
from hlib import Harvest
h = Harvest("digital-cavendish")
# robots.txt allows /wp-json/ (only /wp-admin/ and calendar views are disallowed)
pages = json.loads(h.get("http://digitalcavendish.org/wp-json/wp/v2/pages?per_page=100", "files/pages.json"))
posts = json.loads(h.get("http://digitalcavendish.org/wp-json/wp/v2/posts?per_page=100", "files/posts.json"))
byid = {p["id"]: p for p in pages}
print(len(pages), "pages", len(posts), "posts")

# Margaret Cavendish's own period texts published as reading/scholarly editions (page id -> (year, work))
WORKS = {
    1549: (1653, "Philosophical Fancies (1653)"),
    1565: (1655, "The Philosophical and Physical Opinions (1655)"),
    1336: (1655, "The Worlds Olio (1655)"),
    1193: (1662, "Playes (1662): front matter"),
    1584: (1662, "Playes (1662): The Comedy Named the Several Wits"),
    1579: (1662, "Playes (1662): Loves Adventures"),
    1394: (1664, "CCXI Sociable Letters (1664)"),
    1149: (1668, "The Description of a New World, Called the Blazing World (1668)"),
    1577: (1668, "Plays, Never before Printed (1668): front matter"),
    814:  (1668, "Plays, Never before Printed (1668): The Convent of Pleasure (Acts I, to start of II)"),
}

def clean(c, pid):
    if pid == 814:   # drop the modern Introductory Note and its footnotes: the play starts at the <h1> title
        c = c[c.find("<h1"):]
        c = re.sub(r"\[page \d+\]", "", c)
    c = re.sub(r"<link[^>]*>", "", c)
    c = re.sub(r"<p[^>]*>\s*<span[^>]*>\s*Note: To access the collaborative.*?</p>", "", c, flags=re.S)
    c = re.sub(r"<p>\*_Editors note:.*?</p>", "", c, flags=re.S)
    c = re.sub(r'<div align="center">\s*\d+\s*</div>', "", c)       # page numbers (Blazing World)
    c = re.sub(r"<sup>.*?</sup>", "", c, flags=re.S)
    c = re.sub(r"<figcaption.*?</figcaption>|<div class=\"wp-caption[^\"]*\".*?</div>", "", c, flags=re.S)
    c = re.sub(r"<br\s*/?>", "\n", c)
    c = re.sub(r"</(p|h\d|div|li|pre)>", "\n\n", c)
    t = html.unescape(re.sub(r"<[^>]+>", "", c)).replace("\xa0", " ")
    t = re.sub(r"^\s*Frontispiece from [^\n]*\n", "", t)                 # modern image caption
    t = re.sub(r"[ \t]+\n", "\n", t)
    t = re.sub(r"\n\s*\d{1,3}\s*$", "", t)                           # trailing page number
    return re.sub(r"\n{3,}", "\n\n", t).strip()

for pid, (year, work) in WORKS.items():
    p = byid[pid]
    txt = clean(p["content"]["rendered"], pid)
    h.add(f"{pid}_{p['slug']}.txt", txt, language="English", year=year,
          source=f"Margaret Cavendish, {work}, Digital Cavendish reading edition", url=p["link"])
    print(pid, year, len(txt.split()), txt[:60].replace("\n", " "))

rep = h.finish(
  method="WordPress REST API (/wp-json/wp/v2/pages and /posts, 45 pages + 4 posts). Kept only the pages that publish Margaret "
         "Cavendish's own 17th-century texts (Complete Works reading editions, original spelling); one record per published work/page. "
         "HTML, page numbers, the Hypothesis note, an editors' note and the modern introduction/footnotes of The Convent of Pleasure removed.",
  coverage="All 10 pages carrying Cavendish's period text: Philosophical Fancies 1653, Philosophical and Physical Opinions 1655, The "
           "Worlds Olio 1655, Playes 1662 (front matter, The Several Wits, Loves Adventures), Sociable Letters 1664, Blazing World 1668, "
           "Plays Never Before Printed 1668 (front matter; Convent of Pleasure only to the start of Act II, as published). The other "
           "pages and posts (introductions, research essays, bibliography, study guide, performance pages, CFPs, link lists) are modern.",
  problems=["Excluded 'An Answer of the Right Honourable the Earle of New-Castle' (1642, text-archive page 1586): a period text but by "
            "William Cavendish, not Margaret, and the brief restricted the harvest to her own texts.",
            "Playes (1662) is only partially published (front matter + 2 of its plays); The Convent of Pleasure breaks off at Act II.",
            "Reading editions keep the original spelling; Philosophical and Physical Opinions and Sociable Letters end with the period errata lists (kept).",
            "Records are whole works (the site publishes one page per work), not individual letters/essays."])
print(rep["texts_total"], rep["texts_in_window"], rep["words_in_window"])
