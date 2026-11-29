import os as _os; HARVEST_DIR = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
import sys
sys.path.insert(0, HARVEST_DIR)
from hlib import Harvest, first_year, slug
import re, json
from bs4 import BeautifulSoup

# The Journeys of George Fox 1652-53 (Lancaster University). The 1652-53 sections of Fox's Journal
# are edited in three period versions, each divided by manuscript folio / printed page:
#   - Spence MS ("Long Journal"), dictated ?1675-8 (Friends House MS Vols 376-77): one page per folio
#   - "Short Journal", dictated 1664 (Friends House MS Vol. 305): one page per MS page
#   - 1694 printed edition (ed. Ellwood): one page per printed page
# All three are kept, in original spelling (one record per folio/page); the site's modern-spelling
# versions, notes, maps, biographies are not harvested. In the Spence MS the deletions by the
# correctors and the later printer's mark-up ("addc", possibly Ellwood) are dropped and the
# correctors' additions kept, i.e. the text as corrected by Lower. In the 1694 pages the marginal
# notes (dates, place names) are dropped.
# robots.txt fetched first: /quakers/ is not disallowed; Crawl-delay: 5 honoured.

h = Harvest("journeys-of-george-fox", delay=5.0)
BASE = "https://www.lancaster.ac.uk/quakers/"
problems = []
robots = h.get("https://www.lancaster.ac.uk/robots.txt", "files/robots.txt")
m = re.search(r"Crawl-delay:\s*(\d+)", robots)
if m:
    h.delay = max(h.delay, float(m.group(1)))
assert not re.search(r"Disallow:\s*/quakers", robots)

VERSIONS = [
    # key, index page, link regex, content prefix, year, label
    ("spence", "spence/spence_index.html", r'href="(frm_(\d+[ab])_[a-z]+\.html)"', "sp_", 1675,
     "Spence MS (Long Journal), dictated ?1675-8"),
    ("shortj", "shortj/sj_index2.html", r'href="(frm_sj_(\d+)_text\.html)"', "sj_", 1664,
     "Short Journal, dictated 1664"),
    ("1694", "1694/el_index.html", r'href="(frm_el_(\d+)_text\.html)"', "el_", 1694,
     "1694 printed edition (ed. Ellwood)"),
]


def content_page(d, frm):
    """Resolve the text frame of a frameset page; try the conventional name first."""
    guess = frm.replace("frm_", "", 1)
    if d == "spence":
        guess = "sp_" + guess
    for name in ([guess] if d != "spence" else [guess, guess.replace("_text", "_img")]):
        try:
            return name, h.get(BASE + f"{d}/{name}", f"files/{d}/{name}")
        except Exception as e:
            if "404" not in str(e):
                raise
    fs = h.get(BASE + f"{d}/{frm}", f"files/{d}/{frm}")
    srcs = re.findall(r'<frame\s+src="([^"]+)"', fs, re.I)
    srcs = [s for s in srcs if "title" not in s]
    if not srcs:
        raise RuntimeError("no text frame in " + frm)
    name = srcs[-1]
    return name, h.get(BASE + f"{d}/{name}", f"files/{d}/{name}")


def to_text(node):
    # source-code line breaks are not text: only <br> and block ends make lines
    for br in node.find_all("br"):
        br.replace_with("\u2028")
    for blk in node.find_all(["p", "div", "li"]):
        blk.insert_after("\u2028")
    t = node.get_text("")
    t = re.sub(r"\s+", " ", t.replace("\u2028", "\x00")).replace("\x00", "\n")
    t = re.sub(r" ?\n ?", "\n", t)
    return re.sub(r"\n{2,}", "\n", t).strip()


def extract(d, html):
    s = BeautifulSoup(html, "lxml")
    for t in s(["script", "style", "img"]):
        t.decompose()
    if d == "spence":
        for t in s.select("span.dela, span.delA, span.delb, span.delB, span.addc, span.addC, "
                          "span.careta, span.caretb, span.caretc, p.caption"):
            t.decompose()
        tds = s.find_all("td")  # text may sit in any column (some folios have an empty first column)
        return "\n".join(t for t in (to_text(td) for td in tds) if t).strip() if tds else to_text(s.body)
    if d == "shortj":
        for t in s.select("span.dela, span.delA, span.delb, span.careta, span.caretb, p.caption"):
            t.decompose()
        hdr = s.select("p.header")
        for t in hdr:  # running header / page number of the MS ("(The Common wealths dayes) 26"): keep
            pass
        td = s.find("td")
        return to_text(td) if td else to_text(s.body)
    # 1694: main column only, margins dropped
    cols = s.select("td.wide") or s.select("td")
    cols = [c for c in cols if "margin" not in " ".join(c.get("class", []))]
    return "\n".join(to_text(c) for c in cols).strip()


counts = {}
stopped = None
for d, idx, rx, pref, year, label in VERSIONS:
    try:
        ih = h.get(BASE + idx, f"files/{d}/index.html")
    except Exception as e:
        problems.append(f"{label}: index failed {str(e)[:60]}")
        continue
    links, seen = [], set()
    for frm, pid in re.findall(rx, ih):
        if pid in seen or frm.endswith("_imgx.html"):
            continue
        seen.add(pid); links.append((frm, pid))
    counts[d] = [0, len(links)]
    print(d, len(links), flush=True)
    for frm, pid in links:
        try:
            name, html = content_page(d, frm)
        except Exception as e:
            msg = str(e)
            if "401" in msg or "403" in msg:
                stopped = f"HTTP 401/403 at {d}/{frm}; crawl stopped"
                break
            problems.append(f"{d}/{frm}: {msg[:60]}")
            continue
        txt = extract(d, html)
        if len(txt.split()) < 5:
            problems.append(f"{d}/{name}: no text (page marked blank on the site)" if "blank" in html else f"{d}/{name}: no text")
            continue
        counts[d][0] += 1
        h.add(f"{d}_{pid}.txt", txt, language="English", year=year,
              source=f"The Journeys of George Fox 1652-53: {label}", url=BASE + f"{d}/{name}",
              title=f"{label}, {'fol.' if d == 'spence' else 'p.'} {pid}")
    if stopped:
        break

if stopped:
    problems.append(stopped)
problems.append("the three versions narrate the same 1652-53 journeys (the 1694 text derives from the Spence MS): "
                "overlapping but distinct period texts; year = date of each version (1675 Spence, 1664 Short Journal, 1694 print)")
cov = "; ".join(f"{d}: {a} of {b} pages" for d, (a, b) in counts.items())
rep = h.finish(method="page crawl (Crawl-delay 5 s): version index pages, then the text frame of each folio/page",
               coverage="all original-spelling pages of the three versions of the 1652-53 Journal sections (" + cov +
                        "); modern-spelling versions, notes and apparatus excluded" + (" PARTIAL" if stopped else ""),
               problems=problems)
print(json.dumps({k: rep[k] for k in ("texts_total", "texts_in_window", "words_in_window", "undated")}))
