import os as _os
HARVEST_DIR = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
import sys, io, zipfile, csv, json
sys.path.insert(0, HARVEST_DIR)
from hlib import Harvest, first_year
h = Harvest("power-of-petitioning")
rec = json.loads(h.get("https://zenodo.org/api/records/7027693", "files/zenodo-7027693.json"))
link = next(f["links"]["self"] for f in rec["files"] if f["key"].endswith(".zip"))
z = h.get(link, "files/tpop-v1.0.0.zip", binary=True)

def walk_zip(zf, prefix, out):
    for m in zf.namelist():
        if m.endswith("/"):
            continue
        data = zf.read(m)
        if m.lower().endswith(".zip"):
            walk_zip(zipfile.ZipFile(io.BytesIO(data)), prefix + m + "!", out)
        else:
            out.append((prefix + m, data))

files = []
walk_zip(zipfile.ZipFile(io.BytesIO(z)), "", files)
n = undated = 0
for name, data in files:
    if not name.lower().endswith(".csv"):
        continue
    rows = list(csv.DictReader(io.StringIO(data.decode("utf-8", "replace"))))
    if not rows:
        continue
    cols = list(rows[0].keys())
    text_col = next((c for c in cols if c.lower() in ("petition", "petition_text", "text", "content", "summary", "transcription", "description", "abstract", "request")), None)
    date_col = next((c for c in cols if "date" in c.lower()), None)
    if not text_col:
        continue
    for i, r in enumerate(rows):
        body = (r.get(text_col) or "").strip()
        if len(body.split()) < 20:
            continue
        year = first_year(r.get(date_col, "")) if date_col else None
        if year is None:
            undated += 1
        h.add(f"{name}#{i}", body, language="English", year=year, source="The Power of Petitioning in 17th-Century England (TPOP)",
              url="https://doi.org/10.5281/zenodo.7027693")
        n += 1
print(h.finish(method="Zenodo deposit 10.5281/zenodo.7027693 (TPOP v1.0.0, CC BY-SA): outer zip contains a nested data zip; petition CSVs parsed row by row; year from the date column.",
  coverage=f"{n} petitions (c. 1570-1700 portion counted in window by year).",
  problems=[f"{undated} rows without a parseable date: year=None, excluded from window counts.", "Dataset covers petitions to 1800; only dated in-window rows count."]))
