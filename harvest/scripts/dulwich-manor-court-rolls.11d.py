"""Stage the Dulwich census (dulwich-manor-court-rolls-census.py) as harvest batch renascor_2026-11d.

Run: RQ_HARVEST_TAG=renascor_2026-11d RQ_ROOT=<RQ> python3 dulwich-manor-court-rolls.11d.py
Reads the 2026-11c staging (text, filenames, year, source, url); no network.
"""
import importlib.util, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from hlib import Harvest, RQ
spec = importlib.util.spec_from_file_location("census", os.path.join(HERE, "dulwich-manor-court-rolls-census.py"))
census = importlib.util.module_from_spec(spec); spec.loader.exec_module(census)

OLD = RQ / "data" / "raw" / "renascor_2026-11c" / "dulwich-manor-court-rolls"
h = Harvest("dulwich-manor-court-rolls")
for r, text, lw, _ in census.rolls(OLD / "staging.jsonl", window=False):
    h.add(r["filename"], text, language=max(lw, key=lw.get), year=r["year"], source=r["source"], url=r["origin"])
print(h.finish(
    method="Plain text of each transcript (all years; only 1450-1700 count), cleaned as counted by harvest/scripts/dulwich-manor-court-rolls-census.py "
           "from the renascor_2026-11c staging (pdftotext of the transcript PDFs): the editor's modern-English summaries of "
           "lost rolls removed (whole texts 1454-11, 1465-11, 1471-07, 1596-12, and out of window 1403-05, 1718-12; "
           "summary paragraphs and Warner's Catalogue lead-ins in 1453-06, 1458-11, 1471-10, 1472-10, 1576-10, 1595-10 and "
           "in the pre-1450 lost rolls), and the editorial headings, date headings, cross-references and "
           "tails of bracketed notes left by the 2026-11c extraction removed.",
    coverage="191 of the 197 transcripts (1333-1903): all that carry period text; 6 lost-roll transcripts are the editor's "
             "summary or note only (4 of them dated 1450-1700). 115 transcripts fall within 1450-1700. Translations not harvested.",
    problems=["Language = majority of words by a line-level Latin/English function-word count (many rolls mix Latin "
              "formulae with English presentments); 1458-11 is now Latin.",
              "About 50 words of editor's notes interleaved line by line with the Latin (1519-12-f1, 1572-10-j1, 1622-04-l4, "
              "1626-04-l6) could not be separated and remain.",
              "The editorial cleaning was audited closely for 1450-1700 only; some editor's footnotes may remain in the "
              "post-1700 transcripts (e.g. 1756-05-s1, 1766-09-t1), which are out of window.",
              "Year = first year in the PDF filename (as in renascor_2026-11c)."]))
