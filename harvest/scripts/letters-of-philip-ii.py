import os as _os
HARVEST_DIR = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
import sys, json
sys.path.insert(0, HARVEST_DIR)
from hlib import Harvest, first_year
BASE = "https://contentdm.lib.byu.edu/digital/api"
h = Harvest("letters-of-philip-ii", delay=0.6)
srch = json.loads(h.get(BASE + "/search/collection/Philip2Corr/field/title/mode/all/conn/and/maxRecords/500", "files/search.json"))
items = srch.get("items", [])
n = undated = 0
for it in items:
    iid = it.get("itemId") or it.get("id") or it.get("pointer")
    if iid is None:
        continue
    d = json.loads(h.get(f"{BASE}/singleitem/collection/Philip2Corr/id/{iid}", f"files/item-{iid}.json"))
    body = (d.get("text") or "").strip()
    if len(body.split()) < 20:
        continue
    year = None
    for f in d.get("fields", []):
        if "date" in (f.get("name") or "").lower():
            year = first_year(str(f.get("value")))
            if year:
                break
    if year is None:
        undated += 1
    h.add(f"Philip2Corr/{iid}", body, language="Spanish", year=year, source="Letters of Philip II, King of Spain, 1592-1597 (BYU)",
          url=d.get("url") or f"{BASE}/singleitem/collection/Philip2Corr/id/{iid}")
    n += 1
print(h.finish(method=f"CONTENTdm API of BYU Digital Collections, collection alias Philip2Corr: search API listed {len(items)} items, singleitem API gave the transcription ('text') and date fields of each.",
  coverage=f"{n} letters (1592-1597).",
  problems=[f"{undated} items without a parseable date field: year=None, excluded from window counts.", "Transcriptions are the typed 'text' field; facsimiles are IIIF images and were not harvested."]))
