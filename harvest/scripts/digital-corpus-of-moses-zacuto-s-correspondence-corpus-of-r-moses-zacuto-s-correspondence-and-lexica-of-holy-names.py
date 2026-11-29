import os as _os
HARVEST_DIR = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
import sys, re, collections
sys.path.insert(0, HARVEST_DIR)
from hlib import Harvest, first_year
from lxml import etree
# TEI Publisher 'zacutos-letters-app' on eXist 6.2 (no robots.txt: 404). API: /api/collection/letters (browse list),
# /api/document/letters%2F<file> (raw TEI).
B = "https://zacuto.kabbalaheditions.org/exist/apps/zacutos-letters-app"
h = Harvest("digital-corpus-of-moses-zacuto-s-correspondence-corpus-of-r-moses-zacuto-s-correspondence-and-lexica-of-holy-names")
lst = h.get(B + "/api/collection/letters?per-page=500&start=1", "files/collection-letters.html")
total = re.search(r'data-pagination-total="(\d+)"', lst)
files = list(dict.fromkeys(re.findall(r'href="letters/([^"/]+\.xml)"', lst)))
NS = "{http://www.tei-c.org/ns/1.0}"
SKIP = {"teiHeader", "note", "bibl", "figure", "figDesc"}
LANG = {"he": "Hebrew", "heb": "Hebrew", "it": "Italian", "ita": "Italian", "es": "Spanish", "pt": "Portuguese", "la": "Latin", "lad": "Ladino", "arc": "Aramaic", "yi": "Yiddish"}

def text_of(el, out):
    t = el.tag.split("}")[-1] if isinstance(el.tag, str) else ""
    if t in SKIP or not t:
        if el.tail: out.append(el.tail)
        return
    if t == "app":  # parallel/variant readings: keep the lemma or first reading only
        for c in el:
            if c.tag in (NS + "lem", NS + "rdg"):
                text_of(c, out); break
        if el.tail: out.append(el.tail)
        return
    if el.text: out.append(el.text)
    for c in el:
        text_of(c, out)
    if el.tail: out.append(el.tail)

def year_of(root):
    for ca in root.iter(NS + "correspAction"):
        if ca.get("type") != "sent":
            continue
        dates = list(ca.iter(NS + "date"))
        for d in sorted(dates, key=lambda d: d.get("calendar") != "gregorian"):
            for a in ("when", "notBefore", "from", "notAfter", "to"):
                y = first_year(d.get(a))
                if y: return y
        for d in dates:
            if d.get("calendar") != "hebrew":
                y = first_year("".join(d.itertext()))
                if y: return y
    return None

n = undated = 0
langs = collections.Counter(); n_texts = collections.Counter(); failed = []
for f in files:
    try:
        raw = h.get(f"{B}/api/document/letters%2F{f}", f"files/letters/{f}", binary=True)
    except Exception as e:
        failed.append(f"{f}: {e}"); continue
    root = etree.fromstring(raw, etree.XMLParser(recover=True, huge_tree=True))
    texts = [t for t in root.iter(NS + "text")]
    n_texts[len(texts)] += 1
    out = []
    for t in texts:
        text_of(t, out)
    body = re.sub(r"[ \t]+", " ", "".join(out))
    body = re.sub(r"\s*\n\s*", "\n", body).strip()
    if not body.split():
        continue
    lg = texts[0].get("{http://www.w3.org/XML/1998/namespace}lang") if texts else None
    if not lg:
        li = root.find(f".//{NS}langUsage/{NS}language")
        lg = li.get("ident") if li is not None else "he"
    language = LANG.get((lg or "he").split("-")[0], lg)
    langs[language] += 1
    year = year_of(root)
    if year is None:
        undated += 1
    h.add(f"letters/{f}", body, language=language, year=year, source="The Correspondence of R. Moses Zacuto / Iggerot ha-Remez (Halle / Beer-Sheva)",
          url=f"{B}/letters/{f}", dateless_in_window=(year is None))
    n += 1
print("languages", dict(langs), "text-elements per doc", dict(n_texts))
print(h.finish(method=f"TEI Publisher REST API of {B}: /api/collection/letters listed {len(files)} letter files; /api/document/letters%2F<file> gave the raw TEI of each. Text = <text> body minus <note> and <bibl> (editorial source references inside <cit>); <app> reduced to its first reading. Year from the Gregorian date of correspAction[@type='sent'].",
  coverage=f"{n} of {len(files)} letters published in the TEI Publisher instance (browse total {total.group(1) if total else '?'}); the catalogue's 'about 400 letters' is the project's planned corpus, only {len(files)} are online in version 1.0.1. Lexica of holy names not separately exposed as documents.",
  problems=[x for x in [
      f"{undated} letters without a Gregorian or other parseable sending date: year=None, counted in-window via dateless_in_window (the corpus is the correspondence of Moses Zacuto, c. 1610-1697, so every letter falls within 1450-1700)." if undated else "",
      f"{len(failed)} downloads failed: {failed[:5]}" if failed else "",
      "Catalogue count (400) is the project's estimate of the whole correspondence; the edition currently publishes fewer letters.",
      f"Languages by letter (from <text xml:lang>): {dict(langs)}.",
  ] if x]))
