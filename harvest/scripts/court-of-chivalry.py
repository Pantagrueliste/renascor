import os as _os; HARVEST_DIR = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
import sys
sys.path.insert(0, HARVEST_DIR)
from hlib import Harvest, first_year, slug
import re, json, shutil
from bs4 import BeautifulSoup

# The Court of Chivalry 1634-1640 (Cust & Hopper, British History Online). 738 case pages.
# Each case = modern abstract + calendar of case papers (one <h4> per document, grouped under
# h3 "Initial proceedings", "Plaintiff's case", "Defendant's case", "Sentence", "Submission"...)
# + modern summary, notes, document list, indexes. The calendar is mostly modern summary; the
# editors transcribe passages "where the precise wording might be considered important"
# (petitions, libels, depositions, submissions), always inside single quotation marks.
# So: for each calendared document (h4) keep only the quoted transcription passages; the
# abstract, summaries, notes and indexes are dropped. A document with no quoted passage
# (pure calendar entry) is not period text and is not recorded.
# robots.txt fetched first: /search/ etc. disallowed; case and table-of-contents pages allowed.

h = Harvest("court-of-chivalry", delay=1.0)
BASE = "https://www.british-history.ac.uk"
TOC = BASE + "/no-series/court-of-chivalry"
problems = []

robots = h.get(BASE + "/robots.txt", "files/robots.txt")
assert "Disallow: /no-series" not in robots

cases = []
for page in range(0, 30):
    html = h.get(TOC + (f"?page={page}" if page else ""), f"files/toc/page{page:02d}.html")
    if "challenges.cloudflare.com/turnstile" in html or "Just a moment" in html[:3000]:
        problems.append("Cloudflare challenge on table of contents; stopped")
        break
    new = re.findall(r'href="(/no-series/court-of-chivalry/(\d+)-[a-z0-9-]+)"', html)
    added = 0
    for u, n in new:
        if u not in [c[0] for c in cases]:
            cases.append((u, int(n))); added += 1
    if not added:
        break
print("cases", len(cases), flush=True)

NON_CAL = re.compile(r"^(abstract|summary of proceedings|notes?|documents|people mentioned|places mentioned|topics)", re.I)
OPEN = re.compile(r"(?:(?<=^)|(?<=[\s(\[—–-]))['‘](?=\S)")
CLOSE = re.compile(r"(?<=\S)['’](?=$|[\s.,;:)\]!?—–-])")


def quotes(text):
    """Return passages enclosed in single quotation marks (apostrophes inside words are ignored)."""
    out, i = [], 0
    while True:
        m = OPEN.search(text, i)
        if not m:
            break
        c = CLOSE.search(text, m.end())
        end = c.start() if c else len(text)
        seg = text[m.end():end].strip()
        if seg:
            out.append(seg)
        i = (c.end() if c else len(text))
    return out


def free_gb():
    return shutil.disk_usage(str(h.dir)).free / 1e9


def fragment(url, rel):
    p = h.dir / rel
    if p.exists():
        return p.read_text(encoding="utf-8")
    html = h.get(url)
    if "challenges.cloudflare.com/turnstile" in html or "<title>Just a moment" in html:
        raise RuntimeError("bot-check")
    s = BeautifulSoup(html, "lxml")
    h2 = s.find("h2", id=re.compile(r"^h2-"))
    cont = h2.parent if h2 else s.body
    frag = str(cont)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(frag, encoding="utf-8")
    return frag


def norm(t):
    return re.sub(r"\s+", " ", t).strip()


n_docs = n_docs_q = 0
stopped = None
cases_with = 0
for ci, (u, num) in enumerate(cases):
    if ci % 100 == 0:
        print(ci, len(h.records), f"{free_gb():.2f} GB free", flush=True)
        if free_gb() < 2.0:
            stopped = f"stopped after {ci} of {len(cases)} cases: under 2 GB free disk"
            break
    sl = u.rsplit("/", 1)[-1]
    try:
        frag = fragment(BASE + u, f"files/case/{sl}.html")
    except Exception as e:
        msg = str(e)
        if "bot-check" in msg or "401" in msg or "403" in msg:
            stopped = f"bot check / HTTP 401/403 at {u}; crawl stopped"
            break
        problems.append(f"failed {u}: {msg[:60]}")
        continue
    s = BeautifulSoup(frag, "lxml")
    # case date line (third element of the heading block: 'July 1637 - February 1639')
    head_txt = norm(s.get_text(" ")[:600])
    case_year = None
    for y in re.findall(r"(?<!\d)(16[0-4]\d)(?!\d)", head_txt):
        case_year = int(y); break
    section, doc, docs = None, None, []
    for el in s.find_all(["h3", "h4", "p"]):
        if el.name == "h3":
            section = norm(el.get_text(" "))
            doc = None
            continue
        if section is None or NON_CAL.match(section):
            continue
        if el.name == "h4":
            doc = {"section": section, "head": norm(el.get_text(" ")), "paras": []}
            docs.append(doc)
            continue
        if doc is None:
            doc = {"section": section, "head": section, "paras": []}
            docs.append(doc)
        doc["paras"].append(norm(el.get_text(" ")))
    got = 0
    for k, d in enumerate(docs, 1):
        n_docs += 1
        text = "\n".join(d["paras"])
        segs = [q for q in quotes(text) if len(q.split()) >= 3]
        words = sum(len(q.split()) for q in segs)
        if words < 10:
            continue
        n_docs_q += 1
        got += 1
        y = None
        for m in re.finditer(r"(?<!\d)(1[56]\d\d)(?!\d)", d["head"] + " " + text):
            if 1600 <= int(m.group(1)) <= 1660:
                y = int(m.group(1)); break
        y = y or case_year
        h.add(f"{sl}__{k:02d}.txt", "\n".join(segs), language="English", year=y,
              source="The Court of Chivalry 1634-1640 (British History Online)", url=BASE + u,
              dateless_in_window=True,  # cases marked "No date": the resource covers the court's records 1634-1640
              title=f"{num} {sl.split('-', 1)[-1]}: {d['section']}: {d['head']}"[:300])
    cases_with += bool(got)

if stopped:
    problems.append(stopped)
problems.append("transcriptions are partial by design: the editors calendar (summarise) most case papers and transcribe only "
                "passages, which are recognised by their single quotation marks; short quotations (<3 words) and documents "
                "with <10 quoted words are dropped; quote detection is heuristic (a possessive plural apostrophe may cut a passage)")
problems.append("cases marked 'No date' on the site: year=None with dateless_in_window=True (the resource covers 1634-1640 cases)")
problems.append("year = first year 1600-1660 in the calendar entry (old-style dating as in the calendar), else the first year of the case")
cov = (f"all {len(cases)} cases crawled; {n_docs_q} calendared documents (of {n_docs}) in {cases_with} cases contain transcribed "
       "passages and are recorded (quoted passages only); abstracts, calendar summaries, notes and indexes excluded")
if stopped:
    cov = "PARTIAL: " + cov
rep = h.finish(method="page crawl: 12 table-of-contents pages + one request per case page; per calendared document (h4) the "
                      "single-quoted transcription passages are kept", coverage=cov, problems=problems)
print(json.dumps({k: rep[k] for k in ("texts_total", "texts_in_window", "words_in_window", "undated")}))
