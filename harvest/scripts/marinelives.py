import os as _os
HARVEST_DIR = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
import sys, json
sys.path.insert(0, HARVEST_DIR)
from hlib import Harvest
API = "https://marinelives.org/api.php"
h = Harvest("marinelives", delay=0.6)
pages = []
params = {"action": "query", "list": "allpages", "apnamespace": "0", "aplimit": "max", "format": "json"}
while True:
    d = json.loads(h.get(API + "?" + "&".join(f"{k}={v}" for k, v in params.items()), None))
    pages.extend(p["title"] for p in d["query"]["allpages"])
    if "continue" not in d:
        break
    params.update(d["continue"])
n = 0
for i in range(0, len(pages), 50):
    batch = pages[i:i + 50]
    q = {"action": "query", "titles": "|".join(batch), "prop": "revisions", "rvprop": "content", "rvslots": "main", "format": "json"}
    d = json.loads(h.get(API + "?" + "&".join(f"{k}={v}" for k, v in q.items()), None))
    for pg in d["query"]["pages"].values():
        title = pg.get("title", "")
        rev = (pg.get("revisions") or [{}])[0]
        raw = rev.get("*") or rev.get("slots", {}).get("main", {}).get("*", "")
        if len(raw.split()) < 20:
            continue
        h.add(title.replace("/", "_") + ".txt", raw, language="English", year=None,
              source="MarineLives", url="https://marinelives.org/wiki/" + title.replace(" ", "_"),
              dateless_in_window=True)
        n += 1
print(h.finish(method=f"MediaWiki API of marinelives.org: all {len(pages)} main-namespace articles fetched as wikitext (batch of 50); raw wikitext kept as the text.",
  coverage=f"{n} biographical articles (MarineLives covers 17th-century mariners; undated articles counted in-window per the project's documented scope).",
  problems=["Wikitext contains wiki markup; the RQ counter counts markup tokens as words (overcount possible).", "Articles are undated; dateless_in_window=True relies on the project's 17th-century scope."]))
