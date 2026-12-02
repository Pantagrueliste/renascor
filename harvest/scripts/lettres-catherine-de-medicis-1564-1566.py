import os as _os
HARVEST_DIR = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
import sys, re, html
sys.path.insert(0, HARVEST_DIR)
from hlib import Harvest
# Lettres de Catherine de Médicis, 1564-1566 (Beatrice Mundo, Université Gustave Eiffel). Static site on
# GitHub Pages; one page, lettres.html, holds every letter as an <article> with an id, the address line
# and a <discours> element whose 'date' attribute starts with the year. One request.
SITE = "https://beatricemundo.com/lettresmedicis6466"
h = Harvest("lettres-catherine-de-medicis-1564-1566", delay=1.0)
page = h.get(f"{SITE}/lettres.html", "files/lettres.html")
arts = re.findall(r"<article>(.*?)</article>", page, re.S)
n = undated = 0
for a in arts:
    anchor = re.search(r"<h2 id='([^']+)'", a).group(1)
    did = re.search(r'<discours[^>]*\bid="([^"]+)"', a)
    lid = did.group(1) if did else anchor
    if lid in h.seen:  # two letters of the same day and place share an id
        lid = f"{lid}-{n}"
    d = re.search(r'<discours[^>]*\bdate="([^"]*)"', a)
    ym = re.search(r"1[45-7]\d\d", d.group(1)) if d else None
    year = int(ym.group(0)) if ym else None
    undated += year is None
    body = re.sub(r"<h2\b.*?</h2>", "", a, flags=re.S)
    body = re.sub(r"</(p|strong)>", "\n", body)
    body = html.unescape(re.sub(r"<[^>]+>", "", body))
    body = "\n".join(l.strip() for l in body.splitlines() if l.strip())
    h.add(lid, body, language="French", year=year,
          source="Lettres de Catherine de Médicis, 1564-1566 (Beatrice Mundo, Université Gustave Eiffel)",
          url=f"{SITE}/#{anchor}", dateless_in_window=True)
    n += 1
print(h.finish(
    method="One page of the site, lettres.html: each <article> is a letter. The address line and the paragraphs are kept; "
           "markup is removed. Year from the 'date' attribute of the letter.",
    coverage=f"{n} letters, all those on the page.",
    problems=["The text is that of the printed edition of 1885-1909 (La Ferrière, Baguenault de Puchesse), which keeps the old spelling.",
              f"{undated} letters have no year in their date attribute; they belong to the 1564-1566 journey and are counted in the window."]))
