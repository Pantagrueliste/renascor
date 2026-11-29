import os as _os
HARVEST_DIR = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
import sys, re, html, collections
sys.path.insert(0, HARVEST_DIR)
from hlib import Harvest, first_year
from lxml import etree
# robots.txt disallows /fiche/*, /rubrique/*, /alphab*, /odt-*, /projetGordes/modif*, /vertig*; /consult and /displayLettres allowed.
# No bulk TEI/XML export or API: each letter page (displayLettres[<index>]) embeds the letter's full project XML
# in <details class="xml-source"><pre>…</pre>, which is parsed here.
B = "https://www.projetgordes.fr"
h = Harvest("projet-gordes-digital-edition-of-the-correspondence-received-by-bertrand-de-simiane-baron-de-gordes-1565-1576")
ids, page = [], 1
while True:
    pg = h.get(f"{B}/consult%5BlettresGordes%5D?lang=fr&page={page}", f"files/consult/page-{page:03d}.html")
    new = [i for i in re.findall(r'/displayLettres%5B(\d+)%5D%5BlettresGordes%5D', pg) if i not in ids]
    ids += new
    if not new or f"page={page + 1}" not in pg or page > 300:
        break
    page += 1
ptypes = collections.Counter(); n = undated = noxml = notext = 0; failed = []
for i in ids:
    try:
        pg = h.get(f"{B}/displayLettres%5B{i}%5D%5BlettresGordes%5D?lang=fr", f"files/letters/{int(i):05d}.html")
    except Exception as e:
        failed.append(f"{i}: {e}"); continue
    m = re.search(r'<details class="xml-source">.*?<pre>(.*?)</pre>', pg, re.S)
    if not m:
        noxml += 1; continue
    xml = html.unescape(m.group(1))
    root = etree.fromstring(xml.encode("utf-8"), etree.XMLParser(recover=True))
    if root is None:
        noxml += 1; continue
    lines = []
    for p in root.iter("p"):
        ptypes[p.get("type")] += 1
        if p.get("type") != "texte":
            continue
        t = re.sub(r"\s+", " ", "".join(x for x in p.itertext())).strip()
        if t and t != "-":
            lines.append(t)
    body = "\n".join(lines)
    if not body.split():
        notext += 1
        continue
    year = None
    for typ, cat in (("expedition", "reelle"), ("expedition", "affiche"), ("reception", "reelle")):
        for d in root.iter("date"):
            if d.get("type") == typ and d.get("cat") == cat:
                year = first_year("".join(d.itertext()))
                if year: break
        if year: break
    if year is None:
        undated += 1
    desc = root.find("desc")
    tome = desc.findtext("tome") if desc is not None else ""
    fol = ",".join(f.text or "" for f in desc.iter("f")) if desc is not None else ""
    h.add(f"lettre-{i}", body, language="French", year=year, dateless_in_window=(year is None),
          source="Projet Gordes (Chantilly, Archives du domaine, série K)", url=f"{B}/displayLettres%5B{i}%5D%5BlettresGordes%5D",
          tome=tome, folios=fol)
    n += 1
print("p types:", dict(ptypes))
print(h.finish(method=f"Crawl of the public consultation pages: {page} /consult[lettresGordes] result pages listed {len(ids)} letter indexes; each /displayLettres[<index>] page embeds the project's XML of the letter (desc + numbered transcription lines); kept the transcription lines (p[@type='texte']), dropped the archival heading line (p[@type='titre']) and metadata. Year from the real dispatch date (else displayed dispatch date, else reception date).",
  coverage=f"{n} of {len(ids)} letters/documents online (homepage: 1,771 letters in 9 volumes).",
  problems=[x for x in [
      "No TEI/XML export or API: HTML pages crawled (one request per letter, 1 s delay); robots.txt respected.",
      f"{undated} letters without a parseable date: year=None, counted in-window via dateless_in_window (the fonds covers 1565-1576)." if undated else "",
      f"{noxml} pages without embedded XML skipped." if noxml else "",
      f"{notext} letters have no transcription yet (only metadata/heading): skipped." if notext else "",
      f"{len(failed)} pages failed: {failed[:5]}" if failed else "",
      "Transcription keeps the edition's original spellings ('graphies conservées'); some documents are lists/memoranda rather than letters.",
  ] if x]))
