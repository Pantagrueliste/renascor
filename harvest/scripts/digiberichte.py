import os as _os
HARVEST_DIR = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
import sys, json, urllib.parse
sys.path.insert(0, HARVEST_DIR)
from hlib import Harvest
h = Harvest("digiberichte")
B = "https://digiberichte.adw-goe.de/api/"
api = json.loads(h.get(B + "openapi.json", "files/openapi.json"))
recs = json.loads(h.get(B + "filter", "files/filter.json"))
print(len(recs), "bibliographic travelogue records from /api/filter")
# The full-text index (get_content_search_result) covers digitised PDFs, filtered by their publication year.
# Probe which documents dated 1400-1720 are in it.
period = {}
for q in ("und", "der", "die", "Hierusalem", "Gott"):
    url = B + "get_content_search_result?" + urllib.parse.urlencode(dict(
        query=q, time_start=1400, time_end=1720, page=1, hl_size=50, hl_tag_pre="<b>", hl_tag_post="</b>",
        rights_free=-1, rank="total", rows=100))
    try:
        d = json.loads(h.get(url, f"files/content_search_{q}.json"))
    except Exception as e:
        print(q, e); continue
    for x in d.get("documents", []):
        period[x["id"]] = (x.get("year"), x.get("filename_pdf") or str(x.get("Titel"))[2:40].replace("<b>","").replace("</b>",""), x.get("total_pages"))
print(period)
rep = h.finish(
  method="Read the FastAPI OpenAPI spec (/api/openapi.json). /api/filter and /api/get_traveller_details return bibliographic "
         "repertory records (traveller, dates, itinerary, manuscripts, editions, literature); /api/get_content_search_result is a "
         "keyword search over digitised PDFs that returns only the matching pages (uncorrected OCR) of each hit document.",
  coverage="Nothing harvested (texts=0): the API serves bibliographic records (%d travelogue records), not the texts of the accounts. "
           "The full-text index is mostly modern secondary literature; only about %d period prints are in it (%s), retrievable only "
           "page-by-page as search hits, not as whole texts, and their Fraktur OCR is unreadable garbage." % (
               len(recs), len(period), "; ".join(sorted(f"{v[1]} ({v[0][0] if v[0] else '?'})" for v in period.values()))),
  problems=["API serves bibliographic records only (texts=0); metadata not counted as text.",
            "Content search returns only hit pages of a few digitised early prints (Mergenthal 1584, Weller 1586, Gassot 1550, "
            "Feyerabend 1609, Schmidt 1684), with unusable uncorrected Fraktur OCR; reconstructing them by crawling the search was not attempted.",
            "No robots.txt (the SPA returns index.html for /robots.txt)."])
print(rep["texts_total"], rep["coverage"])
