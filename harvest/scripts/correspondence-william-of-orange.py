import os as _os
HARVEST_DIR = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
import sys
sys.path.insert(0, HARVEST_DIR)
from hlib import Harvest
h = Harvest("correspondence-william-of-orange")
status = {}
for u in ("https://resources.huygens.knaw.nl/wvo/app/brieven?query_reset=1", "https://resources.huygens.knaw.nl/wvo/downloads"):
    try:
        h.get(u)
        status[u] = 200
    except Exception as e:
        status[u] = getattr(getattr(e, "response", None), "status_code", str(e))
print(status)
rep = h.finish(
  method="Read robots.txt, then requested the letters app (/wvo/app/brieven) and the downloads page with the harvest User-Agent.",
  coverage="Nothing harvested (texts=0): the server answers HTTP 403 Forbidden to the harvest client for the letters application and "
           "the downloads page, so the resource was stopped as instructed (no bypass attempted).",
  problems=["HTTP 403 Forbidden on /wvo/app/brieven and /wvo/downloads for the Renascor-harvest User-Agent (%s); not bypassed." % status,
            "robots.txt disallows ClaudeBot, GPTBot and other AI crawlers from the whole host, and /*search* and /*zoek* for all agents.",
            "No API (textrepo/elaborate) for this edition was found; the edition is a 1990s-2000s database whose letter 'texts' appear to be "
            "scanned images/PDFs of the printed editions (/media/wvo/images/.../NNNNN.pdf), i.e. probably no transcriptions to count; "
            "the two small downloadable PDFs are the introduction and search help (modern), not letters."])
print(rep)
