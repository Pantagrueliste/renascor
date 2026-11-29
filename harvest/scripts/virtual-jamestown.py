"""Virtual Jamestown (Virginia Center for Digital History / Virginia Tech). Page crawl of transcribed documents.

Harvested:
  * First-hand accounts and letters (eXist pages /exist/cocoon/jamestown/fha/Jnnnn), one record per document
  * Laws (/exist/cocoon/jamestown/laws/Jnnnn) and the statute-excerpt pages (laws1, servlaws, rlaws, rlaws1, practise),
    one record per act/excerpt (modern bracketed commentary removed)
  * State papers 1676 (virtjam2-9), the Buckland indenture (1755)
  * York County court records (freedom suits, indentures, labor complaints, runaways, trade in servants), one record per entry
  * Records of the Virginia Company of London (Kingsbury ed., 4 vols): Court Book one record per court session,
    vols III-IV one record per document; Kingsbury's introductions, lists of records and footnotes dropped
  * Complete Works of Captain John Smith (Barbour ed.) vols 1-2: one record per work; Barbour's introductions,
    textual annotation, chronologies, schedules and footnote markers dropped
Not harvested: maps, images, essays, databases (indentured-servant registers, adventurers, Christ's Hospital, censuses),
newspapers (external, 18th c.), PDFs, Word files.
robots.txt: none (HTTP 404).
"""
import os as _os
HARVEST_DIR = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
import sys, re
sys.path.insert(0, HARVEST_DIR)
from hlib import Harvest, slug, first_year
from bs4 import BeautifulSoup, NavigableString, Comment
from urllib.parse import urljoin, quote

h = Harvest("virtual-jamestown", delay=1.0)
B = "http://www.virtualjamestown.org/"
SRC = "Virtual Jamestown"
try:
    h.get(B + "robots.txt", "files/robots.txt")
    robots_note = "robots.txt present"
except Exception as e:
    robots_note = f"no robots.txt ({e.__class__.__name__})"


def page(u):
    return h.get(quote(u, safe=":/?=&#%"), "files/pages/" + slug(u.split("//", 1)[1]) + ".html")


def soup(u):
    return BeautifulSoup(page(u), "html.parser")


def links(u, pat):
    out = []
    for a in soup(u).find_all("a", href=True):
        x = urljoin(u, a["href"]).split("#")[0]
        if re.search(pat, x) and x not in [o[0] for o in out]:
            out.append((x, re.sub(r"\s+", " ", a.get_text(" ", strip=True))))
    return out


def norm(t):
    return re.sub(r"\s+", " ", t).strip()


problems = []
counts = {}


def add(fn, txt, year, src, url, lang="English", kind=""):
    txt = txt.strip()
    if len(txt.split()) < 5:
        return
    h.add(fn, txt, language=lang, year=year, source=f"{SRC}: {src}", url=url, doc_type=kind)
    counts[kind] = counts.get(kind, 0) + 1


# ------------------------------------------------------------------ eXist (TEI-derived) pages

def is_head(e):
    return e.name == "div" and "head" in (e.get("class") or [])


def clean_tree(node):
    for c in node.find_all(string=lambda s: isinstance(s, Comment)):
        c.extract()
    for t in node.find_all("table", class_="imgWrap"):
        t.decompose()
    for e in node.find_all(["img", "script", "style"]):
        e.decompose()
    # footnotes are <p> nested inside the paragraph, preceded by a marker span
    for p in node.find_all("p"):
        if p.find_parent("p") is not None or p.find_parent("div", class_="head") is not None:
            prev = p.find_previous_sibling()
            if prev is not None and prev.name == "span" and len(prev.get_text(strip=True)) <= 3:
                prev.decompose()
            p.decompose()
    for sp in node.find_all("span", style=re.compile(r"vertical-align:\s*top")):
        if re.fullmatch(r"[\d*†a-z]{1,3}", sp.get_text(strip=True)):
            sp.decompose()


def blocks(s):
    """Top-level reading-order blocks: heads, paragraphs, tables, lists (not nested)."""
    body = s.body
    clean_tree(body)
    out = []
    for e in body.find_all(["div", "p", "table", "ul", "ol"]):
        if e.find_parent(["p", "table", "ul", "ol"]) is not None:
            continue
        if e.name == "div" and not is_head(e):
            continue
        if e.find_parent("div", class_="head") is not None:
            continue
        t = norm(e.get_text(" "))
        out.append(("H" if is_head(e) else "P", t))
    return out


MODERN_PARA = re.compile(
    r"^(\[.*\]|ORIGINAL EDITOR'?S NOTE.*|EDITOR'?S NOTE.*|.*PRIVATELY PRINTED\.?\s*18\d\d.*|"
    r"(Washington|Boston|New York)\s*:?\s*(Printed|Published).{0,40}1[89]\d\d\.?|Chrles Scribner.*|Charles Scribner.*|"
    r"Published for The Virginia Historical Society.*|Published from the original manuscript.*|"
    r"Reprinted from .*|Source:.*)$")
MODERN_HEAD = re.compile(r"^(Narratives of Early Virginia|Illustrative Documents|The Spanish Jesuit Mission|chapter\d+$)")
SKIP_HEAD = re.compile(r"^(FOREWARD|FOREWORD|INTRODUCTION|Introduction)\.?$")
STOP_HEAD = re.compile(r"^(Notes|NOTES|Footnotes?|Footnote Section)\b")
FNUM = re.compile(r"(?<=[A-Za-z.,;:)\]'])\d{1,3}(?=[\s,.;:)]|$)")
START = {"J1003": ("P", "Before I enter into"), "J1040": ("P", "BEinge in displeasuer"),
         "J1054": ("H", "The Indians Proseedings")}
STOP_EXTRA = {"J1037": re.compile(r"^Letter\s*\d* of"), "J1038": re.compile(r"^Letter\s*\d* of")}
EXCLUDE = {"J1022": "modern English translation (Dutch account of Anthony Chester's voyage and the 1622 massacre)",
           "J1044": "modern English translation of Father Biard's letter (French/Latin original not given)",
           "J1045": "modern English translation of Don Diego de Molina's letter (Spanish original not given)"}
LANG = {"J1037": "Spanish", "J1038": "Spanish"}


def exist_doc(jid, url):
    s = soup(url)
    bl = blocks(s)
    had_notes = any(k == "H" and STOP_HEAD.match(t) for k, t in bl)
    if jid in START:
        kind, marker = START[jid]
        for i, (k, t) in enumerate(bl):
            if k == kind and t.startswith(marker):
                bl = bl[i:]
                break
        else:
            problems.append(f"{jid}: start marker not found")
    out, skipping, seen = [], False, set()
    for k, t in bl:
        if k == "H":
            if STOP_HEAD.match(t) or (jid in STOP_EXTRA and STOP_EXTRA[jid].match(t)):
                break
            skipping = bool(SKIP_HEAD.match(t))
            if skipping or MODERN_HEAD.match(t) or not t:
                continue
        if skipping or not t or MODERN_PARA.match(t):
            continue
        if t in seen and len(t) > 40:
            continue  # some pages repeat the whole act
        seen.add(t)
        out.append(t)
    txt = "\n".join(out)
    if had_notes:
        txt = FNUM.sub("", txt)
    return txt


fha = links(B + "fhaccounts_date.html", r"/exist/cocoon/jamestown/(fha|laws)/J\d+$")
lawdocs = links(B + "laws.html", r"/exist/cocoon/jamestown/laws/J\d+$")
for url, label in fha + [l for l in lawdocs if l[0] not in [f[0] for f in fha]]:
    jid = url.rsplit("/", 1)[1]
    if jid in EXCLUDE:
        continue
    kind = "law" if "/laws/" in url else "first-hand account"
    txt = exist_doc(jid, url)
    ys = re.findall(r"(?<!\d)1[5-7]\d\d(?!\d)", label)
    y = int(ys[-1]) if ys else first_year(txt[:300])  # the date closes the label ('..., 1609.')
    add(jid + ".txt", txt, y, f"{kind}: {label}", url, lang=LANG.get(jid, "English"), kind=kind)
for jid, why in EXCLUDE.items():
    problems.append(f"{jid} not harvested: {why}")

# ------------------------------------------------------------------ statute-excerpt pages


def fix_broken_words(node):
    for s in list(node.find_all(string=True)):
        if isinstance(s, Comment):
            s.extract()
            continue
        if "\n" in s:  # the site's HTML splits words with blank lines ('num\n\nber')
            s.replace_with(NavigableString(re.sub(r"(?<=\w)[ \t]*\n(?:[ \t]*\n)+[ \t]*(?=\w)", "", str(s))))


CITE_END = re.compile(r"\s*(Source:.*|(Hening|Tyler|McIlwaine|Nugent|Kingsbury)\b[^.]{0,80}?[\d\-–]+\.?|"
                      r"[A-Z][\w .]+ County (Deeds|Orders|Records)[^.]*?[\d\-–]+\.?)\s*$")
for idxpg, pg in [("slavelink.html", "laws1.html"), ("indlink.html", "servlaws.html"), ("lawlink.html", "rlaws.html"),
                  ("lawlink2.html", "rlaws1.html"), ("praclink.html", "practise.html")]:
    labels = {}
    for a in soup(B + idxpg).find_all("a", href=True):
        m = re.match(re.escape(pg) + r"#(\w+)$", a["href"])
        if m:
            labels[m.group(1)] = norm(a.get_text(" ")) or norm(a.parent.get_text(" "))[:120]
    raw = page(B + pg)
    cuts = [(m.start(), m.group(1)) for m in re.finditer(r'<a\s+name="([^"]+)"', raw, re.I)]
    for (pos, name), nxt in zip(cuts, [c[0] for c in cuts[1:]] + [len(raw)]):
        chunk = BeautifulSoup(raw[pos:nxt], "html.parser")
        fix_broken_words(chunk)
        for e in chunk.find_all(["p", "br", "div", "tr", "h1", "h2", "h3", "h4", "li"]):
            e.insert_after("\n")
        t = chunk.get_text("")
        t = re.sub(r"\[[^\[\]]{60,}\]", "", t, flags=re.S)  # modern commentary in brackets
        lines = [norm(l) for l in t.split("\n")]
        lines = [CITE_END.sub("", l) for l in lines if l]
        lines = [l for l in lines if l and not re.match(r"^(Back to|Virtual Jamestown|©|&#169|All Rights Reserved)", l)]
        if lines and first_year(lines[0]) and len(lines[0]) < 120:
            lines = lines[1:]  # entry heading (date and modern title)
        label = labels.get(name, "")
        lw = set(re.findall(r"\w+", label.lower()))
        while lines and lw and set(re.findall(r"\w+", lines[0].lower())) <= lw:
            lines = lines[1:]  # rest of the modern heading
        lines = [l for l in lines if "<" not in l and "Rights Reserved" not in l]
        while lines and (re.fullmatch(r"[\d\-–.,:; ]+", lines[-1]) or re.search(r"(Virginia|Council|Court|Records|Statutes)[^.]*,? (p\.|pp\.)? ?[\d:,\- ]+\.?$", lines[-1]) and len(lines[-1]) < 120):
            lines = lines[:-1]  # trailing citation
        txt = "\n".join(lines)
        if len(txt.split()) < 12 or re.match(r"^[A-Z ]{4,}, [\d,]+ acs\.", txt) or txt.startswith("["):
            continue  # population estimates, bracketed summaries, modern land-patent abstracts (Nugent)
        y = first_year(label) or first_year(txt[:200])
        add(f"{pg.split('.')[0]}_{name}.txt", txt, y, f"statute/record excerpt ({pg}#{name}): {label}", B + pg + "#" + name,
            kind="law excerpt")

# ------------------------------------------------------------------ state papers and indenture
for url, label in links(B + "statepapers.html", r"virtjam\d\.html$"):
    s = soup(url)
    title = norm(s.title.get_text(" ")) if s.title else label
    title = re.sub(r"^Virtual Jamestown-*\s*", "", title)
    t = norm(s.body.get_text(" "))
    pre = norm(title.split(",")[0])[:30]
    i = t.find(pre)
    m = re.compile(r"1[67]\d\d").search(t, i + len(pre)) if i >= 0 else None
    j = t.find("Virginia Colonial Records Project")
    if j < 0:
        j = t.find("jamestown interactive")
    if i < 0 or not m or j < 0:
        problems.append(f"{url}: could not cut text")
        continue
    add(slug(url.rsplit("/", 1)[1].split(".")[0]) + ".txt", t[m.end():j].lstrip(" ,."), first_year(title) or 1670,
        f"state paper: {title}", url, kind="state paper")

s = soup(B + "wbind1.html")
t = norm(s.body.get_text(" "))
i, j = t.find("This Indenture"), t.find("jamestown interactive")
add("wbind1.txt", t[i:j if j > i else None], 1755, "Indenture of William Buckland, 4 Aug. 1755", B + "wbind1.html",
    kind="indenture")

# ------------------------------------------------------------------ York County court records
DATE = re.compile(r"^(\[?\d{1,2}(st|nd|rd|th)? \w+\.? \d{4}(/\d{1,2})?\]?|\w+ \d{4}(/\d{1,2})?|\d{4})\.?$")
york_pages = ["yorkfreedomsuits1685_1715.html", "yorkindentures.html", "yorklaborcomplaints.html",
              "yorkrunaways.html", "yorktradeinservants.html"]
york_sources = []
for pg in york_pages:
    tx = links(B + pg, r"\.txt$")
    york_sources += [(u, l) for u, l in tx]
    if not tx:
        york_sources.append((B + pg, "html"))
seen_york = set()
for url, label in york_sources:
    if url in seen_york:
        continue
    seen_york.add(url)
    raw = page(url)
    if url.endswith(".html"):
        sp = BeautifulSoup(raw, "html.parser")
        for e in sp.find_all(["p", "br", "div", "tr"]):
            e.insert_after("\n")
        raw = sp.get_text("")
        k = raw.find("Resources")
        raw = raw[k + len("Resources"):] if k >= 0 else raw
    lines = [l.rstrip() for l in raw.replace("\r", "").split("\n")]
    entries, cur = [], []
    for l in lines:
        ls = l.strip()
        if ls.startswith("Source:"):
            if cur:
                entries.append((cur, ls))
            cur = []
            continue
        if not ls:
            continue
        if re.match(r"^(York County Deeds|Runaway Indentured|York (Freedom|Indentures|Labor|Runaways|Trade))", ls) or ls.startswith("Copyright"):
            cur = []
            continue
        cur.append(ls)
    kind = re.search(r"york ?(freedom|indentures|labor|runaways|trade)", url.replace("%20", " "), re.I).group(1).lower()
    book = re.search(r"book ?(\d+)", url.replace("%20", " "))
    book = book.group(1) if book else "x"
    for n, (e, src) in enumerate(entries, 1):
        date = e[0] if (DATE.match(e[0]) or (len(e[0]) < 40 and len(e[0].split()) <= 5 and first_year(e[0]))) else ""
        txt = "\n".join(e[1:] if date else e)
        # join hyphenated line ends of the transcription
        txt = re.sub(r"-\n", "", txt)
        y = first_year(date) or first_year(re.sub(r"\(\d+\)", "", src[7:])) or None
        if y is None:
            problems.append(f"York {kind} book {book} #{n}: no date")
        add(f"york_{kind}_b{book}_{n:03d}.txt", txt, y, f"York County Deeds, Orders and Wills ({kind}), {date} – {src[7:].strip()}",
            url, kind="York court record")

# ------------------------------------------------------------------ Records of the Virginia Company (Kingsbury)
LAT = set("et in ad de ac est cum quod pro per non vel sive dicti dicte predict' predictus anno domini eius suis eorum quam".split())
ENG = set("the and of to that in for with his which be is by as this shall".split())


def lang_of(t):
    w = re.findall(r"[a-z]+", t.lower())
    return "Latin" if sum(x in LAT for x in w) > 1.5 * sum(x in ENG for x in w) else "English"


VC = links(B + "virgco.html", r"/virgco/b\d+$")
for vi, (url, label) in enumerate(VC, 1):
    s = soup(url)
    bl = blocks(s)
    # body starts at the first 'Records of the Virginia Company of London' running head after the front matter
    starts = [i for i, (k, t) in enumerate(bl) if k == "H" and re.match(r"Records of the\s+Virginia Company of London$", t)]
    if not starts:
        problems.append(f"Virginia Company vol {vi}: no start head")
        continue
    bl = bl[starts[0] + 1:]
    recs, cur = [], None
    for k, t in bl:
        if k == "H":
            if vi <= 2:  # Court Book: a new record at each dated court heading
                y = first_year(re.sub(r"\bi(\d{3})\b", r"1\1", t))
                if y and (cur is None or re.search(r"\b(Court|Courte|meetinge|Meetinge|Committee|Com̃ittee)\b", t, re.I)):
                    cur = {"head": t, "year": y, "parts": [t]}
                    recs.append(cur)
                    continue
            else:  # Documents: Roman-numbered heads
                if re.match(r"^[CLXVI]+\.\s", t):
                    cur = {"head": t, "year": first_year(t), "parts": []}
                    recs.append(cur)
                    continue
                if re.match(r"^[A-Z][\w .]+\. (Order|Letter|Petition)", t) and cur is not None and len(t) < 200:
                    cur = None  # placeholder entries pointing to printed calendars
                    continue
        if cur is None or not t:
            continue
        if re.fullmatch(r"\[[^\]]*\]", t) and re.search(r"printed|calendar|see |Acts of the Privy", t, re.I):
            continue
        cur["parts"].append(t)
    lasty = None
    for n, r in enumerate(recs, 1):
        if r["year"] is None:
            r["year"] = lasty  # undated document: year of the preceding (chronologically ordered) document
        lasty = r["year"]
        txt = "\n".join(r["parts"])
        txt = re.sub(r"\[\s*\d+\s*\]", "", txt)  # page numbers of the edition
        name = "courtbook" if vi <= 2 else "documents"
        add(f"vco_v{vi}_{name}_{n:03d}.txt", txt, r["year"],
            f"Records of the Virginia Company of London, ed. Kingsbury, vol. {vi}: {r['head'][:150]}", url,
            lang=lang_of(txt), kind="Virginia Company record")

# ------------------------------------------------------------------ Complete Works of John Smith (Barbour)
ED = re.compile(r"^(INTRODUCTION|Summary|Note on|Notes? |Recension|Chronology|TEXTUAL ANNOTATION|Hyphenation Record|"
                r"BIBLIOGRAPHICAL NOTE|Editions|Schedule [A-Z]|Specialized Bibliography|Printing History|Background|"
                r"Editorial Method|The Letter to Bacon|Entry in the Stationers|EDITORIAL METHOD|ABBREVIATIONS|SHORT TITLES|"
                r"WORKS BY|BIOGRAPHICAL|BRIEF BIOGRAPHY|Prologue|Early Life|Founding of Jamestown|Colonial Propagandist|"
                r"Smith in History|GENERAL INTRODUCTION|Smith as|Smith and His|The Legendary|Bibliographical Note|ADVISORY|"
                r"ASSISTANT EDITORS|FOREWORD|PREFACE AND|CONTENTS|VOLUME|MAPS AND|THE COMPLETE WORKS)", re.I)
WORKS = [  # (head regex, title, year)
    (r"^A TRUE RELATION of Such Occurrences", "A True Relation", 1608),
    (r"^A MAP OF VIRGINIA\. With a Description", "A Map of Virginia", 1612),
    (r"^THE PROCEEDINGS of the English Colonie in Virginia, \[", "The Proceedings of the English Colonie in Virginia", 1612),
    (r"^A DESCRIPTION of New England \.\.\.", "A Description of New England", 1616),
    (r"^Letter to Sir Francis Bacon", "Letter to Sir Francis Bacon", 1618),
    (r"^New Englands Trials$", "New Englands Trials", None),
    (r"^THE GENERALL HISTORY of Virginia, the Somer Iles", "The Generall History (broadside prospectus)", 1623),
    (r"^THE GENERALL HISTORIE of Virginia, New-England", "The Generall Historie of Virginia, New-England, and the Summer Isles", 1624),
]
SMITH_NOTE = re.compile(r"^\d{1,3}\. \S")
SMITH_ED = re.compile(r"(^\[[^\]]*(reproduc|edition|reprint|publish)|\bit (should|may|must) be (noted|suggested|pointed)|"
                      r"\b(orientation|ethnolog|shelf ?mark|engraved|engravings?|reproduction|reprinted|compass card|"
                      r"medallions|coats-of-arms|i\.e\.|e\.g\.|ibid|cf\.)|\b(present editor|Barbour|Biographical Directory|Pilgrimes, I[VX]|OED|Arber|sig\. [A-Z]\d|s\.v\.)|^(It is unfortunate|The upper third|The title is set|Two title pages|Relevant to the foregoing|For the Indian figures|This was reprinted|The dedication here))")
smith_vols = []
for v in (1, 2, 3):
    url = B + f"exist/cocoon/jamestown/fha-js/SmiWorks{v}"
    raw = page(url)
    if "An Error Occurred" in raw[:3000]:
        problems.append(f"Smith Complete Works vol. {v}: the site returns an eXist/Cocoon error page "
                        "('Failed to execute pipeline', DTD not well-formed); not harvested "
                        "(An Accidence, A Sea Grammar, True Travels, Advertisements, fragments missing).")
        continue
    smith_vols.append(v)
    ss = BeautifulSoup(raw, "html.parser")
    # Barbour's descriptions of reproduced title pages and maps: the paragraphs between an empty head and the
    # image table that follows them
    for tb in ss.find_all("table", class_="imgWrap"):
        run, prev = [], tb.find_previous_sibling()
        while prev is not None and prev.name == "p":
            run.append(prev)
            prev = prev.find_previous_sibling()
        if prev is not None and is_head(prev) and not prev.get_text(strip=True):
            for p in run:
                p.decompose()
    for p in ss.find_all("p"):
        if re.search(r"editor is grateful|permission to reproduce", p.get_text(" ")):
            p.decompose()
    bl = blocks(ss)
    work, mode, net = None, "skip", 0
    out = {}
    for k, t in bl:
        if k == "H" and t:
            for rx, title, y in WORKS:
                if re.match(rx, t):
                    if title == "New Englands Trials":
                        net += 1
                        title, y = f"New Englands Trials ({1620 if net == 1 else 1622})", (1620 if net == 1 else 1622)
                    work = (title, y)
                    out.setdefault(work, [])
                    break
            mode = "skip" if ED.match(t) else "text"
            if mode == "text" and work:
                out[work].append(t)
            continue
        if mode != "text" or work is None or not t:
            continue
        if re.fullmatch(r"\[.*\]", t) or t.startswith(("N.B. Page references", "[The editor")):
            continue
        if SMITH_NOTE.match(t) or SMITH_ED.search(t):
            continue  # Barbour's footnotes are plain paragraphs 'n. ...' after the text
        out[work].append(t)
    for (title, y), parts in out.items():
        add(slug("smith_" + title) + ".txt", "\n".join(parts), y,
            f"John Smith, {title} (Complete Works, ed. Barbour, vol. {v})", url, kind="John Smith works")

df = _os.statvfs(str(h.dir))
rep = h.finish(
    method=f"Page crawl with Harvest.get (1 s delay, cached; {robots_note}); ~{len(list((h.dir / 'files' / 'pages').iterdir()))} pages. "
           "eXist pages parsed with html.parser so that footnotes (nested <p>) can be removed; editorial heads "
           "(introductions, textual annotation, notes sections), modern edition imprints and bracketed editorial "
           "comments dropped. Records per document / court session / court-order entry; see doc_type.",
    coverage="Record counts by type: " + ", ".join(f"{k}: {v}" for k, v in sorted(counts.items())) +
             ". All first-hand accounts (except 3 modern translations), laws, statute excerpts, state papers, York County "
             "court records, the 4 volumes of the Virginia Company Records and Smith's Works vols 1-2. Not harvested: "
             "Smith vol. 3 (server error), maps/images, interpretive essays, search databases (indenture registers, "
             "adventurers, Christ's Hospital, censuses; metadata), 18th-c. newspapers (external site), PDFs "
             "(Catterall, Donnan) and the Word versions of A True Relation (duplicate of J1007/Smith vol. 1).",
    problems=problems + [
        "Overlaps: several first-hand accounts also occur in Smith's Works (A True Relation, Map of Virginia) and in the "
        "Virginia Company Records (e.g. Frethorne's letter); the FHA versions of Frethorne (J1012), Gosnold (J1005, J1006) "
        "and the 1606 Instructions (J1039) follow editions with modernised spelling.",
        "Documents dated after 1700 (York records to 1734, laws to 1705, Buckland indenture 1755) are staged with their year.",
        "Spanish Jesuit letters (J1037, J1038): only the Spanish originals kept; the English translations and notes dropped.",
        "Kingsbury vols: footnotes removed structurally; some marginal notes and editorial sigla (a, b, §...§, ∥...∥) remain "
        "inline as printed. Court Book sessions split on dated headings (year from heading; 'i622' read as 1622).",
        "Southwell's Inquiries to Berkeley (virtjam5) has no date on the site; dated 1670 (same enquiries as J1062, 1670/71). "
        "Undated Kingsbury documents take the year of the preceding document (the volumes are chronological).",
        "Smith vols: Barbour's footnotes are plain paragraphs; paragraphs opening 'n. ' or citing Barbour/OED/sig. are dropped, "
        "which may also drop a few of Smith's own numbered paragraphs. Barbour's descriptions of reproduced title pages "
        "and maps are removed by position and wording, but a few such paragraphs (est. under 1% of the Smith words) remain.",
        "Smith vols: per-work records keep Smith's prefaces, dedicatory verses and running chapter heads; Barbour's "
        "footnote numbers removed where superscript, but some plain inline numerals may remain.",
    ])
print(rep["texts_total"], rep["texts_in_window"], rep["words_in_window"], rep["undated"], counts)
