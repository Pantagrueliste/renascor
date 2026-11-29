import os as _os
HARVEST_DIR = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
import sys, re, csv, io, json, collections
sys.path.insert(0, HARVEST_DIR)
from hlib import Harvest, first_year
from tei_util import xml_text

RID = "a-digital-anthology-of-early-modern-english-drama-emed-folger-shakespeare-library"
BASE = "https://emed.folger.edu"
h = Harvest(RID)
# robots.txt: "User-agent: * Allow: /" (content signal ai-train=no; this harvest only counts words, no training)
meta_csv = h.get(BASE + "/sites/default/files/folger-emed-metadata.csv", "files/folger-emed-metadata.csv")
meta = {r["PlayCode"].lower(): r for r in csv.DictReader(io.StringIO(meta_csv.lstrip("﻿")))}
cs = h.get(BASE + "/corpus-search", "files/corpus-search.html")
plays = re.findall(r'name="check-download" value="(\d+)">\s*</td>\s*<td[^>]*>\s*<a href="/([^"]+)">(.*?)</a>', cs, re.S)

# The bulk "Corpus Download" endpoint (POST folger/op/getCorpusDownload/) returns an empty answer, so
# the per-play XML links are read from each play page (cached as a small JSON map).
links_p = h.dir / "files" / "play-links.json"
links = json.loads(links_p.read_text()) if links_p.exists() else {}
for nid, code, title in plays:
    if code in links:
        continue
    page = h.get(f"{BASE}/{code}")
    links[code] = sorted(set(re.findall(r'href="(https://emed\.folger\.edu/sites/default/files/(?:tcpid|shc|folger_encodings/xml)/[^"]+\.xml)"', page)))
    links_p.write_text(json.dumps(links, indent=0))

tcp_count = collections.Counter(r["TCPID"] for r in meta.values() if r["TCPID"])


def tcp_lower(s):
    s = re.sub(r"<!DOCTYPE[^>]*>", "", s, count=1)
    return re.sub(r"<(/?)([A-Z][A-Z0-9]*)\b", lambda m: "<" + m.group(1) + m.group(2).lower(), s)


def keep_orig(s):
    # <choice>: keep orig/sic/abbr, drop the editorial reg/corr/expan readings
    s = re.sub(r"<!DOCTYPE[^>]*>", "", s, count=1)
    s = re.sub(r"<(reg|corr|expan)\b[^>]*?(?:/>|>.*?</\1>)", "", s, flags=re.S)
    # SHC/EMED are tokenised (<w>, <pc>, <c> </c>): drop layout whitespace, keep <c> spaces and block boundaries
    s = re.sub(r"(<c\b[^>]*>)\s+(</c>)", r"\1&#32;\2", s)
    s = re.sub(r">\s+<", "><", s)
    s = re.sub(r"(</(?:l|p|head|speaker|stage|ab|item|cell|label|sp|div|trailer|closer|salute|signed)>|<lb\b|<pb\b)", r"&#32;\1", s)
    return s


used = collections.Counter()
skipped = []
n = 0
for nid, code, title in plays:
    r = meta.get(code, {})
    L = links.get(code, [])
    tcp = [u for u in L if "/tcpid/" in u]
    shc = [u for u in L if "/shc/" in u]
    emed = [u for u in L if "/folger_encodings/" in u]
    choice = kind = None
    if tcp and tcp_count.get(r.get("TCPID"), 0) <= 1 and r.get("CollectionItem", "No") != "Yes":
        choice, kind = tcp[0], "tcp"
    elif shc:
        choice, kind = shc[0], "shc"
    elif emed:
        def ver(u):
            m = re.search(r"-(\d+)\.xml$", u)
            return int(m.group(1)) if m else 0
        choice, kind = max(emed, key=ver), "emed"
    elif tcp:
        skipped.append(f"{code} (only a collection-wide TCP file)")
        continue
    else:
        skipped.append(f"{code} (no XML on the play page)")
        continue
    fn = choice.rsplit("/", 1)[-1]
    raw = h.get(choice, f"files/{kind}/{fn}")
    s = tcp_lower(raw) if kind == "tcp" else keep_orig(raw)
    txt = xml_text(s)
    if len(txt.split()) < 50:
        skipped.append(f"{code} (empty text in {fn})")
        continue
    year = first_year(r.get("printingDate")) or first_year(r.get("TitlePagePrintingDate")) or first_year(r.get("performDate"))
    h.add(f"{code}__{fn}", txt, language="English", year=year,
          source="A Digital Anthology of Early Modern English Drama (EMED, Folger)", url=f"{BASE}/{code}",
          title=re.sub(r"<[^>]+>", "", title).strip(), xml_type=kind)
    used[kind] += 1
    n += 1

print(h.finish(
    method="EMED play pages (403 plays listed on /corpus-search) -> one XML per play from emed.folger.edu/sites/default/files: "
           "EEBO-TCP file (tcpid/) when it holds that play alone, else the Shakespeare His Contemporaries per-play file (shc/), "
           "else EMED's own encoding (folger_encodings/xml, latest version). Original spelling kept (<orig>/<sic>; <reg>/<corr>/<expan> dropped); "
           "generic <text> extractor without <front>/<back>/<note>. Year = printingDate from folger-emed-metadata.csv.",
    coverage=f"{n} of 403 plays ({dict(used)}). " + (f"Not harvested: {len(skipped)} plays, which EMED lists with metadata only (no transcription: EEBO-TCP 'Not Transcribed'/Phase 2) or only as part of a collection-wide TCP volume with no per-play file (taking that volume would add other works)." if skipped else "All plays harvested."),
    problems=[f"Bulk Corpus Download endpoint returns nothing; files fetched one per play from the links on each play page.",
              "Texts are EEBO-TCP / SHC derived (dedup against EEBO-TCP expected). For the ~30 fully encoded EMED featured plays the TCP/SHC file was preferred to the large EMED encoding (same text; space limits).",
              "Year = first-edition printing date (EMED metadata), not composition/performance date."]
             + ([f"Skipped: {'; '.join(skipped)}"] if skipped else [])))
