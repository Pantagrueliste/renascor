import os as _os
HARVEST_DIR = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
import sys, json, re, html
sys.path.insert(0, HARVEST_DIR)
from hlib import Harvest
h = Harvest("cavendish-poems-fancies")
B = "https://library2.utm.utoronto.ca/poemsandfancies/index.php?rest_route="
cats = {c["id"]: c for c in json.loads(h.get(B + "/wp/v2/categories&per_page=100", "files/categories.json"))}
posts = []
for pg in range(1, 10):
    try:
        batch = json.loads(h.get(B + f"/wp/v2/posts&per_page=100&page={pg}&orderby=id&order=asc", f"files/posts_{pg}.json"))
    except Exception as e:
        break
    if not batch:
        break
    posts += batch
    if len(batch) < 100:
        break
print(len(posts), "posts")

def catpath(cid):
    c = cats.get(cid); out = []
    while c:
        out.insert(0, c["name"]); c = cats.get(c["parent"])
    return " / ".join(x for x in out if x != "Section")

def clean(s):
    s = re.sub(r"<span id='easy-footnote-[^']*'[^>]*></span>", "", s)
    s = re.sub(r"<span class='easy-footnote'>.*?</span>", "", s, flags=re.S)
    s = re.sub(r'<ol class="easy-footnotes-wrapper".*?</ol>', "", s, flags=re.S)
    s = re.sub(r"<div class=\"easy-footnote-title\">.*?</div>", "", s, flags=re.S)
    s = re.sub(r"<sup>.*?</sup>", "", s, flags=re.S)
    s = re.sub(r"<br\s*/?>", "\n", s)
    s = re.sub(r"</p>|</h\d>|</div>", "\n\n", s)
    s = html.unescape(re.sub(r"<[^>]+>", "", s)).replace("\xa0", " ")
    s = re.sub(r"(?<=\S)[ \t]+(\d{1,4})[ \t]*$", lambda m: "" if int(m.group(1)) % 5 == 0 else m.group(0), s, flags=re.M)  # editorial line numbers
    s = re.sub(r"[ \t]+\n", "\n", s)
    return re.sub(r"\n{3,}", "\n\n", s).strip()

BONUS_YEAR = [("Nature", 1656), ("Phil. Fancies", 1653), ("Phil. Phys. Op", 1655), ("Philosophical Fancies", 1653),
              ("Orations", 1662), ("Plays", 1662), ("Sociable Letters", 1664), ("World's Olio", 1655), ("Blazing", 1666)]
bonus_years_unknown = []
for p in posts:
    title = html.unescape(re.sub(r"<[^>]+>", "", p["title"]["rendered"])).strip()
    sect = "; ".join(catpath(c) for c in p["categories"])
    txt = clean(p["content"]["rendered"])
    if not txt:
        continue
    year = 1653
    if 244 in p["categories"] or p["categories"] == [1]:
        year = None
        src = title[title.rfind("(from"):] if "(from" in title else title
        for k, y in BONUS_YEAR:
            if k in src:
                year = y; break
        if year is None:
            bonus_years_unknown.append(title)
    h.add(f"{p['id']}.txt", title + "\n\n" + txt, language="English", year=year,
          source=f"Margaret Cavendish, Poems and Fancies ({sect}): {title}", url=p["link"])
print("bonus without year:", bonus_years_unknown)
rep = h.finish(
  method="WordPress REST API (index.php?rest_route=/wp/v2/posts, all pages): one record per post (poem or prefatory epistle). "
         "Footnote markers and the textual-note apparatus (easy-footnotes), editorial line numbers and HTML removed. The 3 WP pages "
         "(About, Introduction, Editorial Introduction) are modern editorial essays and were excluded.",
  coverage="All %d posts: the poems and Cavendish's own prefatory epistles of Poems and Fancies in the order of the 1653 edition, plus the "
           "'Bonus Poems' mini-editions from her other volumes." % len(h.records),
  problems=["No original-spelling text exists on the site: the edition is an eclectic critical text collated across 1653/1664/1668 and "
            "modernised in spelling, punctuation and capitalisation (unmodernised readings occur only in the textual notes, which were "
            "excluded). Harvested as the modernised critical text (accepted, as for other modernised-only editions).",
            "Year = 1653 (first edition, whose order the site follows) for all Poems and Fancies posts; Bonus Poems dated by the source volume "
            "named in the title (Nature's Pictures 1656, Philosophical Fancies 1653, Philosophical and Physical Opinions 1655)."
            + (" Undated bonus posts: %s." % bonus_years_unknown if bonus_years_unknown else ""),
            "robots.txt absent (404) on library2.utm.utoronto.ca."])
print(rep["texts_total"], rep["texts_in_window"], rep["words_in_window"])
