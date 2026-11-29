import os as _os; HARVEST_DIR = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
import sys
sys.path.insert(0, HARVEST_DIR)
from hlib import Harvest, first_year, slug
import re, json
from bs4 import BeautifulSoup

# The Martin Marprelate Press: A Documentary History (UMass Amherst). 20 numbered documents listed on
# four section pages. Each document page = editorial headnote + source note + a "____" rule + the
# transcription + a PDF link. Only the transcription (after the rule) is kept.
# robots.txt answers HTTP 403 (no robots file served); treated as no restrictions, pages are public (200).

h = Harvest("marprelate-press", delay=1.0)
BASE = "http://people.umass.edu/marprelate/"
problems = ["robots.txt returns HTTP 403 (no robots file served); treated as no restrictions; all document pages are public (HTTP 200)"]
try:
    h.get(BASE.replace("/marprelate/", "/robots.txt"), "files/robots.txt")
except Exception as e:
    pass

SECTIONS = ["thesearchforthepress", "depositionsandexaminations", "summariesofevidence", "trialrecords"]
docs = []
for sec in SECTIONS:
    html = h.get(BASE + sec + ".html", f"files/{sec}.html")
    s = BeautifulSoup(html, "lxml")
    c = s.find(id="content") or s.body
    for a in c.find_all("a", href=True):
        if re.match(r"document\w+\.html$", a["href"]):
            # listing text: "5. | Deposition of N. Kydwell (14 Nov. 1588)"
            label = a.get_text(" ", strip=True)
            prev = a.previous_sibling
            num = re.search(r"(\d+)\.\s*$", str(prev or ""))
            docs.append((a["href"], (num.group(1) + ". " if num else "") + label))

LANG_LATIN_HINT = re.compile(r"\b(Anno|Regine|Elizabethe)\b")


def extract(html):
    # split the raw HTML at the first rule of underscores (malformed <p> nesting defeats a tree walk)
    m = re.search(r"_{10,}", html)
    if not m:
        return None
    rest = html[m.end():]
    k = re.search(r"PDF Version|id=\"writerimage\"|<div id=\"footer\"", rest)
    rest = rest[:k.start()] if k else rest
    rest = re.sub(r"<a [^>]*\.pdf\"[^>]*>.*?$", "", rest, flags=re.S | re.I)
    s = BeautifulSoup("<div>" + rest, "lxml")
    for br in s.find_all("br"):
        br.replace_with("\n")
    for blk in s.find_all(["p", "div", "li", "tr"]):
        blk.insert_after("\n")
    t = s.get_text("")
    # a second rule introduces notes, if any
    t = re.split(r"\n\s*_{10,}\s*\n", t)[0]
    t = re.sub(r"\s*\[i\.e\.,?[^\]]*\]", "", t)
    t = re.sub(r"[ \t\r\f\v\xa0]+", " ", t)
    t = re.sub(r" ?\n ?", "\n", t)
    t = re.sub(r"\n{2,}", "\n", t).strip()
    return t


seen = set()
for href, label in docs:
    if href in seen:
        continue
    seen.add(href)
    html = h.get(BASE + href, f"files/docs/{href}")
    txt = extract(html)
    if not txt:
        problems.append(f"{href}: no transcription block found")
        continue
    m = re.search(r"\(([^()]*\d{4}[^()]*)\)\s*$", label) or re.search(r"\(([^()]*\d{4}[^()]*)\)", label)
    year = first_year(m.group(1) if m else label)
    h.add(href.replace(".html", ".txt"), txt, language="English", year=year,
          source="The Martin Marprelate Press: A Documentary History", url=BASE + href, title=label)

rep = h.finish(method="page crawl of the 4 document-list pages and the 20 document pages; text = transcription after the "
                      "horizontal rule (headnote, source note and PDF link removed)",
               coverage=f"all {len(h.records)} documents of the documentary history (documents 1-20); project essays, "
                        "chronology, biographies and introductions not harvested",
               problems=problems)
print(json.dumps({k: rep[k] for k in ("texts_total", "texts_in_window", "words_in_window", "undated")}))
