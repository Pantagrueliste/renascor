import os as _os; HARVEST_DIR = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
import sys
sys.path.insert(0, HARVEST_DIR)
from hlib import Harvest, first_year, slug
import re, json, shutil
from bs4 import BeautifulSoup

# Civil War Petitions (WordPress). No bulk export and the petition post type is not exposed in the
# WP REST API, so: list petitions through the site's own search (post_type facet = petition,
# 100 per page), then fetch each petition page. Only the "Original" (original-spelling) transcript
# is kept; the "Modernised" version, key facts, people/place lists etc. are dropped.
# robots.txt (fetched first): only /wp-admin/ is disallowed.

h = Harvest("civil-war-petitions", delay=1.0)
BASE = "https://www.civilwarpetitions.ac.uk"
problems = []


def free_gb():
    st = shutil.disk_usage(str(h.dir))
    return st.free / 1e9


def du_mb():
    return sum(p.stat().st_size for p in h.dir.rglob("*") if p.is_file()) / 1e6


robots = h.get(BASE + "/robots.txt", "files/robots.txt")
assert "Disallow: /search" not in robots and "Disallow: /petition" not in robots

LIST = BASE + "/search/list/?page={p}&s&wls%5Bpost_type%5D%5B0%5D=petition&per_page=100&order={o}"
ORDERS = ["override:cwp_name_sort_surname,cwp_name_sort_firstname:asc",
          "override:cwp_date_sort_year,cwp_date_sort_month:asc", "rel"]

links, total = [], None
seen = set()
for oi, order in enumerate(ORDERS):
    page = 1
    while True:
        html = h.get(LIST.format(p=page, o=order), f"files/list/o{oi}_p{page:03d}.html")
        if total is None:
            m = re.search(r'search-facets__count"><span[^>]*>([\d,]+)</span>', html)
            total = int(m.group(1).replace(",", "")) if m else None
        new = re.findall(r'href="(https://www\.civilwarpetitions\.ac\.uk/petition/[^"#?]+/)"', html)
        if not new:
            break
        for u in new:
            if u not in seen:
                seen.add(u); links.append(u)
        page += 1
        if page > 60:
            break
    print("order", oi, "links", len(links), "of", total, flush=True)
    if total and len(links) >= total:
        break

if total and len(links) < total:
    problems.append(f"search listing yielded {len(links)} distinct petition URLs of {total} reported")


def fragment(url, rel):
    """Fetch a petition page and cache only the parts used (title, transcripts, date of petition)."""
    p = h.dir / rel
    if p.exists():
        return p.read_text(encoding="utf-8")
    html = h.get(url)
    s = BeautifulSoup(html, "lxml")
    keep = []
    t = s.select_one("h3.item-title__title") or s.find("h1")
    keep.append(f"<h1>{t.get_text(' ', strip=True) if t else ''}</h1>")
    for d in s.select("div.document__transcript"):
        keep.append(str(d))
    for dt in s.find_all("dt"):
        if "Date of" in dt.get_text():
            dd = dt.find_next_sibling("dd")
            keep.append(f"<div class='date'>{dt.get_text(' ', strip=True)}: {dd.get_text(' ', strip=True) if dd else ''}</div>")
            break
    frag = "\n".join(keep)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(frag, encoding="utf-8")
    return frag


def clean_text(div):
    for br in div.find_all("br"):
        br.replace_with("\n")
    for blk in div.find_all(["p", "div", "li"]):
        blk.insert_after("\n")
    txt = div.get_text("")
    txt = re.sub(r"[ \t\r\f\v\xa0]+", " ", txt)
    txt = re.sub(r" ?\n ?", "\n", txt)
    return re.sub(r"\n{2,}", "\n", txt).strip()


no_text, failed, undated = [], [], 0
stopped = None
for i, u in enumerate(links):
    if i % 200 == 0:
        print(i, len(h.records), f"{free_gb():.2f} GB free", f"{du_mb():.1f} MB", flush=True)
        if free_gb() < 2.0:
            stopped = f"stopped after {i} of {len(links)} petitions: under 2 GB free disk"
            break
        if du_mb() > 290:
            stopped = f"stopped after {i} of {len(links)} petitions: 300 MB resource cap"
            break
    sl = u.rstrip("/").rsplit("/", 1)[-1]
    try:
        frag = fragment(u, f"files/petition/{sl[:150]}.html")
    except Exception as e:
        msg = str(e)
        if any(c in msg for c in ("401", "403")):
            stopped = f"HTTP 401/403 at {u}; crawl stopped"
            break
        failed.append(u)
        continue
    s = BeautifulSoup(frag, "lxml")
    orig = s.select_one("div.js--original") or s.select_one("div.document__transcript")
    txt = clean_text(orig) if orig else ""
    if len(txt.split()) < 3:
        no_text.append(u)
        continue
    dm = s.select_one("div.date")
    dstr = dm.get_text() if dm else ""
    year = first_year(dstr.split(":", 1)[-1])
    if year is None:
        title = s.find("h1").get_text() if s.find("h1") else ""
        year = first_year(title)
    undated += year is None
    title = s.find("h1").get_text(" ", strip=True) if s.find("h1") else sl
    h.add(sl[:150] + ".txt", txt, language="English", year=year, source="Civil War Petitions",
          url=u, title=title)

if stopped:
    problems.append(stopped)
if failed:
    problems.append(f"{len(failed)} petition pages failed to download: " + ", ".join(failed[:5]))
if no_text:
    problems.append(f"{len(no_text)} petition pages have no transcript (image/metadata only); skipped")
if undated:
    problems.append(f"{undated} petitions undated on the site ('Date Unknown'); year=None and not assumed in window (site covers 1642-1710)")
problems.append("certificates, payment records and people/place records on the site are not harvested (petitions only)")
cov = (f"{len(h.records)} petitions with a transcript out of {len(links)} petition pages listed by the site search "
       f"({total} petitions reported); original-spelling transcript only (the parallel modernised transcript is dropped)")
if stopped:
    cov = "PARTIAL: " + cov
rep = h.finish(method="page crawl: site search listing (post_type=petition, 100/page) then one request per petition page; "
                      "text = div.js--original transcript", coverage=cov, problems=problems)
print(json.dumps({k: rep[k] for k in ("texts_total", "texts_in_window", "words_in_window", "undated")}))
