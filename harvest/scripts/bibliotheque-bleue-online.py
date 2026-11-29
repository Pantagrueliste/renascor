import os as _os
HARVEST_DIR = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
import sys, re, json, shutil
sys.path.insert(0, HARVEST_DIR)
from bs4 import BeautifulSoup
from hlib import Harvest

# Bibliothèque bleue de Troyes, ARTFL PhiloLogic5 instance. robots.txt of artfl-project.uchicago.edu
# disallows only Drupal admin/search paths; artflsrv04.uchicago.edu has no robots.txt (404).
# Document-level text rendering is refused by the server, so each book is fetched div1 by div1
# (a div1 rendering includes its div2/div3 children) and the divisions are concatenated.
B = "https://artflsrv04.uchicago.edu/philologic5/bibbleue/"
h = Harvest("bibliotheque-bleue-online")
MIN_FREE_KB = 2 * 1024 * 1024


def free_kb():
    return shutil.disk_usage(str(h.dir)).free // 1024


def cached_json(url, rel):
    p = h.dir / rel
    if p.exists():
        return json.loads(p.read_text(encoding="utf-8"))
    j = json.loads(h.get(url))
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(j, ensure_ascii=False), encoding="utf-8")
    return j


def cached_div(doc, pid):
    """Cache only the rendered HTML fragment of one division (not the image lists)."""
    rel = f"files/{doc}/{pid.replace(' ', '_')}.html"
    p = h.dir / rel
    if p.exists():
        return p.read_text(encoding="utf-8")
    j = json.loads(h.get(B + "reports/navigation.py", params={"report": "navigation", "philo_id": pid, "format": "json"}))
    t = j.get("text", "")
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(t, encoding="utf-8")
    return t


BLOCK = ["p", "div", "l", "lg", "head", "br"]


def clean(html):
    s = BeautifulSoup(html, "lxml")
    for t in s.find_all(["script", "style"]):
        t.decompose()
    for t in s.find_all(class_=["xml-pb-image", "page-image-link", "xml-note", "note", "xml-gap", "xml-figure"]):
        t.decompose()
    for t in s.find_all(class_=["xml-lb"]):
        t.replace_with("\n")
    for t in s.find_all(["br"]):
        t.replace_with("\n")
    for t in s.find_all(["p", "div", "b"]) + s.find_all(class_=["xml-l", "xml-sp", "xml-speaker", "xml-stage", "xml-lg", "xml-row", "xml-center", "xml-right"]):
        t.insert_before("\n")
        t.insert_after("\n")
    for t in s.find_all(class_=["xml-cell"]):
        t.insert_before(" ")
        t.insert_after(" ")
    tx = s.get_text().replace("\xa0", " ")
    tx = re.sub(r"[ \t]+", " ", tx)
    tx = re.sub(r" ?\n ?", "\n", tx)
    tx = re.sub(r"\n{2,}", "\n", tx).strip()
    return tx


bib = cached_json(B + "reports/bibliography.py?report=bibliography&format=json&start=1&end=500&results_per_page=500",
                  "files/bibliography.json")
docs = bib["results"]
problems = ["artflsrv04.uchicago.edu serves no robots.txt (404); artfl-project.uchicago.edu robots.txt does not cover it",
            "Server refuses document-level rendering (HTTP 400), so books were fetched division by division (div1) and concatenated"]
done = 0
stopped = None
undated = []
for r in docs:
    m = r["metadata_fields"]
    doc = m["philo_doc_id"]
    if free_kb() < MIN_FREE_KB:
        stopped = f"stopped at doc {doc}: less than 2 GB free on disk"
        break
    toc = cached_json(B + f"scripts/get_table_of_contents.py?philo_id={doc}", f"files/{doc}/toc.json")["toc"]
    div1 = [x["philo_id"] for x in toc if x["philo_type"] == "div1"]
    parts = []
    for pid in div1:
        try:
            parts.append(clean(cached_div(doc, pid)))
        except Exception as e:  # noqa: BLE001
            problems.append(f"doc {doc} div {pid}: {e}")
    raw = "\n\n".join(p for p in parts if p)
    y = m.get("year")
    year = y if isinstance(y, int) else None
    if year is None:
        undated.append(doc)
    fn = (m.get("idno") or m.get("filename") or f"doc{doc}").replace(".xml", "")
    fn = f"{doc:0>3}_{fn}.txt"
    h.add(fn, raw, language="French", year=year, source=f"Bibliothèque bleue (ARTFL): {m['title']}",
          url=B + f"navigate/{doc}/table-of-contents", create_date=m.get("create_date", ""),
          publisher=m.get("publisher", ""), pub_place=m.get("pub_place", ""))
    done += 1
    print(doc, year, len(div1), len(raw.split()), m["title"][:50], flush=True)

if undated:
    problems.append(f"{len(undated)} books (philo doc ids {undated[0]}-{undated[-1]}, the Bancroft Library additions) carry no date in the PhiloLogic metadata: year=None, dateless_in_window=False (several are clearly 18th-19th c.: revolutionary, Algerian conquest, Sainte-Hélène)")
if stopped:
    problems.append(stopped)
cov = (f"All {len(docs)} books listed by the PhiloLogic bibliography report" if not stopped else f"{done} of {len(docs)} books") + \
      "; one record per book, all div1 divisions (front matter with title page/privilege included); page-image links, notes and gap markers removed. Books dated after 1700 staged with their year (counted out of window)."
print(h.finish(method="PhiloLogic5 JSON API: bibliography report for the book list and metadata year, get_table_of_contents per book, navigation report per div1 (rendered HTML fragment cached, converted to plain text)",
               coverage=cov, problems=problems))
