import os as _os
HARVEST_DIR = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
import sys, re
sys.path.insert(0, HARVEST_DIR)
from bs4 import BeautifulSoup
from hlib import Harvest

# The Art of Travel, 1500-1850 (University of Galway). robots.txt: "Disallow:" (everything allowed).
# Check whether the database serves texts: sample the title browse, one text record and one edition record.
B = "https://artoftravel.universityofgalway.ie/"
h = Harvest("art-of-travel")
h.get(B + "robots.txt", "files/robots.txt")
h.get(B + "texts?page=A", "files/texts_A.html")
txt = h.get(B + "texts/aa_text_1309189404", "files/text_aa_text_1309189404.html")
ed = h.get(B + "editions/aa_edition_1309188787", "files/edition_aa_edition_1309188787.html")
fields = []
for html in (txt, ed):
    s = BeautifulSoup(html, "lxml")
    fields += [t.get_text(" ", strip=True) for t in s.find_all(["dt", "th", "h4", "strong", "label"])]
print(sorted(set(f for f in fields if f))[:60])
print(h.finish(method="Inspection of the title browse (texts?page=A), one apodemic-text record (Dallington, A Method for Travell, 1605) and its edition record",
               coverage="Nothing harvested: the database serves only bibliographic records (author, year, language, text type, themes, authorship notes written by the project, edition description: place, printer, format, master copy) with outbound links to page images on EEBO, Google Books, BSB etc. No transcribed period text is served.",
               problems=["Bibliographic database only (records describing books, with modern descriptive notes); no full texts: texts=0"]))
