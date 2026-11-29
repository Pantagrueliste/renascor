import os as _os
HARVEST_DIR = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
import sys, re, importlib.util
import xml.etree.ElementTree as ET
sys.path.insert(0, HARVEST_DIR)
from hlib import Harvest

# Manuscript Pamphleteering in Early Stuart England (https://mpese.ac.uk/, CC BY 4.0).
# The live site serves each text's TEI at /t/<id>.xml. That copy is used here rather than the 2018 GitHub
# snapshot (github.com/mpese/data): the site has one text the snapshot lacks (WeldonLetterLeith1617v2) and does
# not serve the snapshot's 4 stale duplicates. The 27 listing pages give the ids marked "Transcript available".
# Requests: 27 listing pages + 198 XML files, all cached in files/.
# The text kept, the dates and the "is a text" rule are those of mpese-census.py (see its docstring).
_spec = importlib.util.spec_from_file_location("mpese_census", _os.path.join(HARVEST_DIR, "scripts", "mpese-census.py"))
census = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(census)
T = census.T
B = "https://mpese.ac.uk/"
h = Harvest("mpese")

# Main language: Latin if Latin function words outnumber English ones, else English
# (only DenmarkToJamesI1606 and GregoryXVPrinceCharlesLetters1623v2 come out Latin).
LA = {"et", "est", "in", "ad", "non", "quod", "cum", "ut", "sed", "qui", "quae", "nec", "ac", "enim", "vel",
      "esse", "sunt", "autem"}
EN = {"the", "and", "of", "to", "that", "is", "it", "his", "be", "with", "for", "not", "which", "this", "by"}

ids = {}
for p in range(1, 28):
    s = h.get(B + f"?page={p}&keyword-type=any&order-by=relevance", f"files/list/p{p}.html")
    for m in re.finditer(r'href="[^"]*/t/([^"/]+)\.html"(.*?)(?=href="[^"]*/t/|$)', s, re.S):
        ids[m.group(1)] = ids.get(m.group(1), False) or "Transcript available" in m.group(2)

problems, undated = [], []
for tid in sorted(t for t, has in ids.items() if has):
    root = ET.fromstring(h.get(B + f"t/{tid}.xml", f"files/t/{tid}.xml").encode("utf-8"))
    text, foreign = census.transcription(root)
    words = [w.lower() for w in census.WORD.findall(text)]
    if not words:
        problems.append(f"{tid}: marked 'Transcript available' but the whole text is struck through (<del>); not staged")
        continue
    hd = root.find(T + "teiHeader")
    when = next((d.get("when") for c in hd.iter(T + "creation") for d in c.iter(T + "date")
                 if d.get("when") and d.get("type") != "claimed"), None)
    year = int(when[:4]) if when else None
    if year is None:
        undated.append(tid)
    lang = "Latin" if sum(w in LA for w in words) > sum(w in EN for w in words) else "English"
    title = " ".join((hd.findtext(f"{T}fileDesc/{T}titleStmt/{T}title") or "").split())
    h.add(tid, " ".join(text.split()), language=lang, year=year, source=f"MPESE: {title}",
          url=B + f"t/{tid}.html", dateless_in_window=False, census_words=len(words),
          header_languages=[l.get("ident") for l in hd.iter(T + "language")],
          foreign_words=dict(foreign))

n_list = len(ids)
problems += [
    f"{len(undated)} transcribed texts have an empty <creation><date/> and are staged with year=None, "
    f"dateless_in_window=False (counted out, as in the catalogue): {', '.join(undated)}",
    "raw is plain text; the census counts letter tokens ([^\\W\\d_]+(?:['’][^\\W\\d_]+)*), RQ counts whitespace "
    "tokens, so RQ's figure also counts standalone '&', numerals and punctuation (census_words holds the census figure)",
    "Marginal and page-header scribal additions are kept in reading order (the site's plain-text export drops "
    "marginalia); deletions, catchwords, editorial <supplied> and <corr> are dropped",
    "Language from function-word counts (Latin vs English); the header <langUsage> lists languages without shares",
]
print(h.finish(
    method="mpese.ac.uk listing pages (27) for the ids marked 'Transcript available', then the site's TEI for each "
           "(/t/<id>.xml); counted text extracted with mpese-census.py: <text> only; kept: manuscript text, headings, "
           "scribal <add> (all places), <unclear>, <ex> expansions, <sic>/<abbr> in <choice>, manuscript <note>/<ref>; "
           "dropped: <del>, <fw> catchwords, <supplied>, <corr>, <expan> in <choice>, <figDesc>; words broken at "
           "<lb break='no'/> rejoined. Year = creation/date/@when (not type='claimed').",
    coverage=f"All transcriptions on the site: {len(h.records)} texts staged of {sum(ids.values())} marked "
             f"'Transcript available' among {n_list} listed (the other {n_list - sum(ids.values())} are catalogue "
             "records of witnesses without a transcription). One record per transcribed exemplar, as MPESE divides them.",
    problems=problems))
