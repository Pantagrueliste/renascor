import os as _os
HARVEST_DIR = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
import sys, re, json
sys.path.insert(0, HARVEST_DIR)
from bs4 import BeautifulSoup
from hlib import Harvest

# The Montaigne Project (ARTFL): the Essais in the Villey-Saulnier text of the Bordeaux copy ("montessaisvilley",
# one TEI document with layers A/B/C as <ab type="couche">). The project home page links to
# artflsrv04.uchicago.edu/philologic4.7/montessaisvilley/, which now redirects to the PhiloLogic5 instance used here.
# lib.uchicago.edu robots.txt does not disallow /efts/ for generic agents; artflsrv04 has no robots.txt (404).
# Requests: 1 table of contents + 1 navigation call per book (div1 = Livre 1/2/3, whose rendering contains all its
# chapters); chapters are then split locally on the div2 elements. Only one version of the text exists in this edition.
B = "https://artflsrv04.uchicago.edu/philologic5/montessaisvilley/"
h = Harvest("montaigne-project")
YEAR = 1588  # Bordeaux copy: 1588 edition with Montaigne's manuscript additions to 1592 (layers 1580 / 1588 / post-1588)


def cached_json(url, rel, **kw):
    p = h.dir / rel
    if p.exists():
        return json.loads(p.read_text(encoding="utf-8"))
    j = json.loads(h.get(url, **kw))
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(j, ensure_ascii=False), encoding="utf-8")
    return j


def div_html(pid):
    p = h.dir / f"files/div_{pid.replace(' ', '_')}.html"
    if p.exists():
        return p.read_text(encoding="utf-8")
    j = json.loads(h.get(B + "reports/navigation.py", params={"report": "navigation", "philo_id": pid, "format": "json"}))
    p.write_text(j.get("text", ""), encoding="utf-8")
    return j.get("text", "")


def clean(node):
    for t in node.find_all(class_=["xml-pb-image", "external-img", "xml-milestone", "headword", "xml-note", "note"]):
        t.decompose()
    for t in node.find_all("br"):
        t.replace_with("\n")
    for t in node.find_all(["p", "div"]):
        t.insert_before("\n")
        t.insert_after("\n")
    tx = node.get_text().replace("\xa0", " ")
    tx = re.sub(r"[ \t]+", " ", tx)
    tx = re.sub(r" ?\n ?", "\n", tx)
    return re.sub(r"\n{2,}", "\n", tx).strip()


toc = cached_json(B + "scripts/get_table_of_contents.py?philo_id=1", "files/toc.json")["toc"]
books = [x for x in toc if x["philo_type"] == "div1" and x["label"].startswith("Livre")]
problems = ["artflsrv04.uchicago.edu serves no robots.txt (404); www.lib.uchicago.edu robots.txt does not disallow /efts/ for generic agents",
            "Original PhiloLogic 4.7 URL redirects to the PhiloLogic5 instance; one TEI document, so chapters were split locally from the three book-level (div1) renderings",
            f"year={YEAR} for every chapter (Bordeaux copy: 1588 edition + autograph additions to 1592); the A/B/C layers (1580/1588/after 1588) are kept together as in the edition"]
for b in books:
    bn = b["label"].split()[-1]
    s = BeautifulSoup(div_html(b["philo_id"]), "lxml")
    chaps = s.find_all("div", class_="xml-div2")
    want = [x for x in toc if x["philo_type"] == "div2" and x["philo_id"].startswith(b["philo_id"] + " ")]
    if len(chaps) != len(want):
        problems.append(f"Livre {bn}: {len(chaps)} chapters in rendering vs {len(want)} in table of contents")
    heads = [c.find(class_="headword").get_text(" ", strip=True) if c.find(class_="headword") else "" for c in chaps]
    for c in chaps:
        c.extract()
    pre = clean(s.find("div", class_="philologic-fragment") or s)
    pre = re.sub(r"^Livre \d+\s*", "", pre).strip()
    if len(pre.split()) > 20:  # "Au Lecteur" stands before chapter 1 of Livre 1
        name = "Au_Lecteur" if "Au Lecteur" in pre[:200] else f"Livre{bn}_preliminaire"
        h.add(f"Essais_{name}.txt", pre, language="French", year=YEAR,
              source="Montaigne, Essais (Villey-Saulnier, Bordeaux copy), ARTFL Montaigne Project",
              url=B + f"navigate/{b['philo_id'].replace(' ', '/')}", book=bn)
    for i, (c, hd) in enumerate(zip(chaps, heads), 1):
        tx = clean(c)
        title = tx.split("\n", 1)[0][:80]
        h.add(f"Essais_L{bn}_ch{i:02d}.txt", tx, language="French", year=YEAR,
              source=f"Montaigne, Essais, livre {bn}, {hd}: {title}",
              url=B + f"navigate/{b['philo_id'].replace(' ', '/')}", book=bn, chapter=i)
        print(bn, i, len(tx.split()), title, flush=True)

print(h.finish(method="PhiloLogic5 JSON API: table of contents + navigation report for each of the three books (div1); chapters (div2) split locally; page numbers, facsimile links, running heads and editorial 'Chapitre NN' headwords removed",
               coverage=f"Complete: all {sum(1 for x in toc if x['philo_type'] == 'div2')} chapters of the three books plus 'Au lecteur'; one record per chapter. Single version (Villey-Saulnier text of the Bordeaux copy, original spelling); no other version fetched.",
               problems=problems))
