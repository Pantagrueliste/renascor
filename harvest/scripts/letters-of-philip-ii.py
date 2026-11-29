import os as _os
HARVEST_DIR = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
import sys, json, collections
sys.path.insert(0, HARVEST_DIR)
from hlib import Harvest, first_year
# robots.txt: /digital/api/ allowed, Crawl-Delay 1 -> delay 1.0
BASE = "https://contentdm.lib.byu.edu/digital/api"
COLL = "Philip2Corr"
h = Harvest("letters-of-philip-ii", delay=1.0)
items, page = [], 1
while True:
    srch = json.loads(h.get(f"{BASE}/search/collection/{COLL}/maxRecords/100/page/{page}", f"files/search-p{page}.json"))
    got = srch.get("items", [])
    items += got
    if not got or len(items) >= srch.get("totalResults", 0):
        break
    page += 1
total = srch.get("totalResults")
n = undated = empty = 0
titles = collections.Counter()
skipped_pages = collections.Counter()
datefix = []
for it in items:
    pid = it["itemId"]
    d = json.loads(h.get(f"{BASE}/collections/{COLL}/items/{pid}/false", f"files/item-{pid}.json"))
    par = d.get("parent") or {}
    fields = {f["key"]: f.get("value") for f in (par.get("fields") or d.get("fields") or [])}
    children = par.get("children") or []
    texts = []
    if children:
        for c in children:
            ct = (c.get("title") or "").strip()
            titles[ct.split()[0] if ct else ""] += 1
            if not ct.lower().startswith(("facsimile", "page", "transcri")):
                skipped_pages[ct] += 1
                continue
            cid = str(c["id"])
            if cid == str(d.get("id")):
                cd = d
            else:
                cd = json.loads(h.get(f"{BASE}/collections/{COLL}/items/{cid}/false", f"files/page-{cid}.json"))
            t = (cd.get("text") or "").strip()
            if t:
                texts.append(t)
    else:
        t = (d.get("text") or "").strip()
        if t:
            texts.append(t)
    body = "\n\n".join(texts)
    if len(body.split()) < 5:
        empty += 1
        continue
    year = first_year(str(fields.get("datb") or ""))
    ty = first_year(str(fields.get("title") or it.get("title")))
    if ty and year != ty and 1590 <= ty <= 1600 and not (year and 1590 <= year <= 1600):
        datefix.append(f"{pid}: datb {fields.get('datb')} -> {ty} (from title)")
        year = ty
    year = year or ty
    if year is None:
        undated += 1
    h.add(f"{COLL}/{pid}", body, language="Spanish", year=year,
          source="Letters of Philip II, King of Spain, 1592-1597 (BYU, L. Tom Perry Special Collections VMSS 504)",
          url=f"https://contentdm.lib.byu.edu/digital/collection/{COLL}/id/{pid}", title=fields.get("title") or it.get("title"))
    n += 1
print("child page title kinds:", dict(titles), "skipped:", dict(skipped_pages))
print(h.finish(method=f"CONTENTdm JSON API of BYU Digital Collections (collection {COLL}): /digital/api/search listed {len(items)} compound objects (totalResults {total}); /digital/api/collections/{COLL}/items/<id> gave each compound's metadata and child pages; the per-page 'text' field (Spanish diplomatic transcription of each facsimile page) was concatenated per letter. 'Printing version' PDF children skipped. Year from 'Date Original' (datb).",
  coverage=f"{n} of {len(items)} catalogue items (letters and a few supplements/documents, 1592-1597) with a transcription; {empty} items without page text skipped.",
  problems=[f"{undated} items without a parseable date: year=None, excluded from window counts." if undated else "All harvested items dated from the 'Date Original' field.",
            f"{empty} compound objects had no transcription text on their pages and were skipped." if empty else "Every item had transcription text.",
            (f"Date field corrected from the item title where they disagree: {datefix}" if datefix else "Date field and title agree everywhere."),
            "Catalogue says 174 letters; the collection holds 176 compound objects (includes supplements such as officials' responses attached to a letter).",
            "English descriptions/summaries (notes field) are not included; no English translations of the letters are in the page text fields."]))
