import os as _os
HARVEST_DIR = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
import sys, json, collections
sys.path.insert(0, HARVEST_DIR)
from hlib import Harvest, first_year
# ArtEmpire (ERC CoG 648535, Universidad Pablo de Olavide; hosted by CICA). The site is a single-page
# application with no robots.txt; it reads its records from the JSON service under /api, which the
# public pages call without a login. One request lists the historical documents, then one request per
# document gives its record. Delay 1.0 s.
BASE = "https://artempire.cica.es/api"
SITE = "https://artempire.cica.es/historic/documents"
LIMIT = int(_os.environ.get("ARTEMPIRE_LIMIT", "0"))  # for a trial run
h = Harvest("artempire", delay=1.0)
docs = json.loads(h.get(f"{BASE}/_/documento/list?q=&s=&t=", "files/list.json"))
if LIMIT:
    docs = docs[:LIMIT]
n = empty = confidential = failed = undated = 0
kinds = collections.Counter()
for it in docs:
    did = it["id_documento"]
    try:
        d = json.loads(h.get(f"{BASE}/documento/{did}", f"files/doc-{did}.json"))
    except Exception as e:  # noqa: BLE001
        failed += 1
        print("failed", did, e, file=sys.stderr)
        continue
    if isinstance(d, list):
        d = d[0] if d else {}
    if d.get("confidencial_datos"):
        confidential += 1
        continue
    body = (d.get("transcripcion") or "").strip()
    if not body:
        empty += 1
        continue
    kinds[d.get("transcripcion_tipo") or ""] += 1
    year = first_year(it.get("fecha_inicio"))
    if year is None:
        undated += 1
    h.add(f"documento/{did}", body, language="Spanish", year=year,
          source="ArtEmpire database (ERC CoG 648535, Universidad Pablo de Olavide)",
          url=f"{SITE}/{did}", title=d.get("titulo") or it.get("titulo"),
          shelfmark=it.get("css"), doc_type=it.get("tipo"), transcription_kind=d.get("transcripcion_tipo"))
    n += 1
print("transcription kinds:", dict(kinds))
print(h.finish(
    method=f"JSON service of the ArtEmpire web application: /api/_/documento/list listed {len(docs)} historical documents; "
           "/api/documento/<id> gave each record. Only the 'transcripcion' field is kept (the 'resumen' field is a modern "
           "summary). Year from the list's 'fecha_inicio' (date of issue).",
    coverage=f"{n} of {len(docs)} listed documents have text in the transcription field; {empty} have a summary only, "
             f"{confidential} are marked confidential and were left out, {failed} could not be fetched.",
    problems=[f"Transcriptions are mostly partial: kinds recorded by the database = {dict(kinds)}. Many are selected passages "
              "quoted from the document, with folio references and occasional editorial remarks in modern Spanish mixed in.",
              f"{undated} documents with text have no parseable date: year=None, excluded from window counts."
              if undated else "Every document with text has a date of issue.",
              "The date of a few records carries a precision flag (before / after / approximate) that is not applied here."]))
