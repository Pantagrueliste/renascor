import os as _os; HARVEST_DIR = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
import sys
sys.path.insert(0, HARVEST_DIR)
from hlib import Harvest, first_year, slug
import re, json
from bs4 import BeautifulSoup

# Early Stuart Libels (ed. Bellany & McRae, EMLS Text Series I, 2005). Static HTML, one page per poem
# (sometimes a poem and its answer on one page, e.g. A3a/A3b). Poem list taken from the "Quick links"
# select box of each section's introduction page (X0.html). Kept: the poem text (including the
# manuscript heading/title); dropped: editorial notes box, source lists, line numbers, footnote
# markers, footnotes, navigation, section introductions.
# robots.txt: 404 (none).

h = Harvest("early-stuart-libels", delay=1.0)
BASE = "https://www.earlystuartlibels.net/htdocs/"
problems = []
try:
    h.get("https://www.earlystuartlibels.net/robots.txt", "files/robots.txt")
except Exception:
    pass

# section dir, letter, first year of the date range the edition gives for the section
SECTIONS = [
    ("essex_ralegh_section", "A", 1590), ("early_jacobean_section", "B", 1603),
    ("parliament_fart_section", "C", 1607), ("cecil_section", "D", 1612), ("scots_section", "E", 1603),
    ("essex_nullity_section", "F", 1613), ("addled_parliament_section", "G", 1614),
    ("overbury_murder_section", "H", 1615), ("ralegh_execution_section", "I", 1618),
    ("lake_roos_section", "J", 1617), ("fortune_section", "K", 1625), ("king_and_favorite_section", "L", 1617),
    ("monopolies_section", "M", 1621), ("spanish_match_section", "N", 1618),
    ("buckingham_at_war_section", "O", 1624), ("buckingham_assassination_section", "P", 1628),
    ("castlehaven_section", "Q", 1631), ("misc_section", "R", 1628),
]

pages = []
for d, L, y in SECTIONS:
    html = h.get(f"{BASE}{d}/{L}0.html", f"files/{d}/{L}0.html")
    s = BeautifulSoup(html, "lxml")
    opts = [o.get("value") for o in s.select("select option") if o.get("value")]
    if not opts:
        problems.append(f"section {L}: no poem list found on {L}0.html")
    for v in opts:
        if re.fullmatch(r"[A-Z]0\.html", v):
            continue
        pages.append((d, L, y, v))
# de-duplicate, keep order
seen = set(); pages = [p for p in pages if not (p[3] in seen or seen.add(p[3]))]
print("poem pages", len(pages), flush=True)

SKIP_P = re.compile(r"^(Source|Other known sources|Notes?|Compare|See also|Cf\.)\b", re.I)


def poem_text(html):
    s = BeautifulSoup(html, "lxml")
    c = s.select_one("div.content_inner")
    if c is None:
        return ""
    for sel in ["div.heading", "div.prevlink", "div.content_box2", "p.ABS", "span.sup", "span.line_no",
                "script", "form"]:
        for t in c.select(sel):
            t.decompose()
    # everything from the "quick links" <center> on (footnotes) is apparatus
    cen = c.find("center")
    if cen:
        for t in list(cen.find_all_next()):
            t.extract() if t.parent is not None else None
        cen.decompose()
    out = []
    for p in c.find_all("p"):
        txt = p.get_text(" ", strip=True)
        txt = re.sub(r"[ \t\r\f\v\xa0]+", " ", txt).strip()
        if not txt:
            continue
        if SKIP_P.match(txt):
            continue
        if p.find("a", attrs={"name": re.compile(r"^\d+$")}):
            continue
        if re.fullmatch(r"[A-Z][ivx]*\d+[a-z]?(\s*(and|,|-|&)\s*[A-Z]?[ivx]*\d*[a-z]?)*", txt):  # poem id footer
            continue
        out.append(txt)
    return "\n".join(out)


empty = []
for d, L, y, v in pages:
    url = f"{BASE}{d}/{v}"
    try:
        html = h.get(url, f"files/{d}/{v}")
    except Exception as e:
        if any(c in str(e) for c in ("401", "403")):
            problems.append(f"HTTP 401/403 at {url}; crawl stopped")
            break
        problems.append(f"failed {url}: {str(e)[:80]}")
        continue
    txt = poem_text(html)
    if len(txt.split()) < 5:
        empty.append(v)
        continue
    title = ""
    m = re.search(r"<h1>(.*?)</h1>", html, re.S)
    if m:
        title = re.sub(r"<[^>]+>|&nbsp;", " ", m.group(1)).strip()
    h.add(v.replace(".html", ".txt"), txt, language="English", year=y,
          source="Early Stuart Libels", url=url, title=title)

if empty:
    problems.append(f"{len(empty)} pages without poem text skipped: {', '.join(empty[:10])}")
problems.append("year = first year of the date range of the edition section the poem belongs to (A c.1590-1603 ... R 1628-1640); "
                "approximate, all within 1450-1700")
rep = h.finish(method="page crawl: section intro pages for the poem list, then one request per poem page; poem text only",
               coverage=f"{len(h.records)} poem pages of {len(pages)} listed in the 18 sections (A-R); section introductions, "
                        "notes, source lists and indexes not harvested",
               problems=problems)
print(json.dumps({k: rep[k] for k in ("texts_total", "texts_in_window", "words_in_window", "undated")}))
