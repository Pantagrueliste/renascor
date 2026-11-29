import os as _os; HARVEST_DIR = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
import sys
sys.path.insert(0, HARVEST_DIR)
from hlib import Harvest, first_year, slug
import re, json, shutil
from bs4 import BeautifulSoup

# Records of an English Village: Earls Colne 1375-1854 (Macfarlane et al., Cambridge). Static HTML,
# one page per document (about 47,000 documents in 25 series). Per the site's conventions page,
# ALL documents are given with spelling standardised to modern spelling, punctuation largely
# removed, and documents written in Latin (manorial court rolls, rentals/surveys, church court act
# books, quarter sessions indictments, much of the parish registers) are given in modern English
# TRANSLATION. Modern translations are not period text, so only the series whose originals are in
# English are harvested:
#   diary (Ralph Josselin's diary 1641-83), sermon (Josselin's funeral sermon 1651), petition
#   (county petition 1642), probate (wills), quaker (Quaker meeting minutes and registers),
#   poor (overseers' accounts, settlement certificates, removal orders, apprenticeship indentures).
# Not harvested: office/instance act books, sessions, finance, government, manorial court rolls,
# freehold, surveys, rentals, licences, tithe, parish registers (baptism/marriage/burial/outreg),
# 1841/1851 censuses: Latin originals in translation, out of period, or bare register entries,
# and in any case beyond the ~20,000-request budget.
# Kept per document: the body column of the transcription table (the margin column holds folio
# references); the page's headings (series, date, document number) are dropped.
# robots.txt: 404 (none).

h = Harvest("earls-colne-records", delay=1.0)

# The server accepts only TLS 1.3, which the system python's LibreSSL 2.8.3 cannot negotiate; route
# Harvest.get's HTTP calls through the system curl (same UA, same 1 s delay and caching logic).
import subprocess


class _CurlResp:
    def __init__(self, url, code, content):
        self.url, self.status_code, self.content = url, code, content
        self.encoding = None
        self.apparent_encoding = "windows-1252"

    @property
    def text(self):
        enc = self.encoding or "windows-1252"
        try:
            return self.content.decode("utf-8")
        except UnicodeDecodeError:
            return self.content.decode(enc, errors="replace")

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(f"{self.status_code} Error for url: {self.url}")


def _curl_get(url, timeout=60, **kw):
    r = subprocess.run(["curl", "-sS", "-L", "--max-time", str(timeout), "-A", h.s.headers["User-Agent"],
                        "-w", "\n%{http_code}", url], capture_output=True)
    if r.returncode != 0:
        raise RuntimeError(f"curl error {r.returncode}: {r.stderr.decode(errors='replace')[:100]}")
    body, _, code = r.stdout.rpartition(b"\n")
    return _CurlResp(url, int(code or 0), body)


h.s.get = _curl_get
BASE = "https://wwwe.lib.cam.ac.uk/earls_colne/"
problems = []
try:
    h.get("https://wwwe.lib.cam.ac.uk/robots.txt", "files/robots.txt")
except Exception:
    pass

SERIES = ["diary", "sermon", "petition", "probate", "quaker", "poor"]


def free_gb():
    return shutil.disk_usage(str(h.dir)).free / 1e9


def du_mb():
    return sum(p.stat().st_size for p in h.dir.rglob("*") if p.is_file()) / 1e6


def fragment(url, rel):
    p = h.dir / rel
    if p.exists():
        return p.read_text(encoding="utf-8")
    html = h.get(url)
    s = BeautifulSoup(html, "lxml")
    keep = []
    for sel in ["h1", "h2", "h3"]:
        t = s.find(sel)
        keep.append(f"<{sel}>{t.get_text(' ', strip=True) if t else ''}</{sel}>")
    # the document = everything between the identifier heading and the bottom navigation bar
    h3 = s.find("h3")
    body = []
    if h3 is not None:
        for sib in h3.find_next_siblings():
            if sib.name == "div" and "navigation" in (sib.get("class") or []):
                break
            body.append(str(sib))
    keep.append("<div class='doc'>" + "\n".join(body) + "</div>")
    frag = "\n".join(keep)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(frag, encoding="utf-8")
    return frag


def _txt(node):
    for br in node.find_all("br"):
        br.replace_with("\u2028")
    for blk in node.find_all(["p", "div", "li", "tr"]):
        blk.insert_after("\u2028")
    t = node.get_text("")
    t = re.sub(r"\s+", " ", t.replace("\u2028", "\x00")).replace("\x00", "\n")
    return re.sub(r" ?\n ?", "\n", t).strip()


def body_text(frag):
    s = BeautifulSoup(frag, "lxml")
    doc = s.find("div", class_="doc") or s
    for c in doc.select("span.comment"):  # editor's notes
        c.decompose()
    lines = []
    tables = doc.find_all("table")
    if tables:
        for tb in tables:
            for tr in tb.find_all("tr"):
                tds = tr.find_all("td", recursive=False)
                if not tds:
                    continue
                cell = tds[-1] if len(tds) > 1 else tds[0]  # first column = margin (folio refs)
                t = _txt(cell)
                if t:
                    lines.append(t)
            tb.decompose()
    rest = _txt(doc)
    if rest:
        lines.append(rest)
    return re.sub(r"\n{2,}", "\n", "\n".join(lines)).strip()


stopped = None
stats_ = {}
nreq = 0
for ser in SERIES:
    idx = h.get(BASE + f"{ser}/index.htm", f"files/{ser}/index.htm")
    ids = []
    for d in re.findall(r'href="(\d+)\.htm"', idx):
        if d not in ids:
            ids.append(d)
    stats_[ser] = [0, len(ids)]
    print(ser, len(ids), flush=True)
    for i, d in enumerate(ids):
        if i % 250 == 0:
            if free_gb() < 2.0:
                stopped = f"stopped in series {ser} at {i}/{len(ids)}: under 2 GB free disk"
                break
            if du_mb() > 290:
                stopped = f"stopped in series {ser} at {i}/{len(ids)}: 300 MB resource cap"
                break
            print(" ", ser, i, len(h.records), f"{free_gb():.2f} GB", flush=True)
        url = BASE + f"{ser}/{d}.htm"
        try:
            frag = fragment(url, f"files/{ser}/{d}.htm")
        except Exception as e:
            msg = str(e)
            if "401" in msg or "403" in msg:
                stopped = f"HTTP 401/403 at {url}; crawl stopped"
                break
            problems.append(f"failed {ser}/{d}: {msg[:50]}")
            continue
        txt = body_text(frag)
        if len(txt.split()) < 3:
            continue
        s = BeautifulSoup(frag, "lxml")
        h1 = s.find("h1").get_text(" ", strip=True) if s.find("h1") else ""
        h2 = s.find("h2").get_text(" ", strip=True) if s.find("h2") else ""
        m = re.search(r"(?<!\d)(1[3-8]\d\d)(?!\d)", h2)
        year = int(m.group(1)) if m else first_year(h1)
        stats_[ser][0] += 1
        h.add(f"{ser}_{d}.txt", txt, language="English", year=year, source="Records of Earls Colne",
              url=url, title=f"{h1} {h2}"[:300])
    if stopped:
        break

if stopped:
    problems.append(stopped)
fails = [p for p in problems if p.startswith("failed")]
if len(fails) > 20:
    problems = [p for p in problems if not p.startswith("failed")] + [f"{len(fails)} document pages failed, e.g. " + "; ".join(fails[:5])]
problems.append("the per-series shortfalls in coverage (e.g. probate 1107/1120) are document pages with fewer than 3 words "
                "of text (header-only or empty entries), not download failures")
problems.append("the edition standardises ALL spelling to modern spelling and drops most punctuation (site conventions page); "
                "texts are period English but not original spelling")
problems.append("Latin-original series (court rolls, surveys, act books, quarter sessions, registers) are modern English "
                "translations on the site and were not harvested; censuses 1841/1851 and tithe 1838 out of period")
cov = ("English-original series only: " + "; ".join(f"{k} {a}/{b}" for k, (a, b) in stats_.items()) +
       " documents; about 39,000 documents in the Latin-translated/register/census series not harvested (see problems)")
if stopped:
    cov = "PARTIAL: " + cov
rep = h.finish(method="page crawl: series index pages, then one request per document page; body column of the transcription",
               coverage=cov, problems=problems)
print(json.dumps({k: rep[k] for k in ("texts_total", "texts_in_window", "words_in_window", "undated")}))
