"""Census of the three editions of the Essais in the ARTFL Montaigne Project (PhiloLogic5 on artflsrv04).

Usage: python3 montaigne-project-census.py OUT.json CACHE_DIR [--stage]
--stage (cache only, no network) also writes one hlib.Harvest record per counted text, raw = the counted text;
run it with RQ_HARVEST_TAG set (e.g. renascor_2026-11d). Bordeaux filenames, years, sources and urls are those of
montaigne-project.py; the 1580 and 1588 records are prefixed 1580_ / 1588_ and carry the edition year.

Same method as montaigne-project.py (which harvested only the Bordeaux copy): for each database, the table
of contents plus one navigation call per book-level div1; one text per chapter (div2), plus "Au lecteur"
(a div1 of its own in the 1580 and 1588 databases, the text before chapter 1 of Livre 1 in the Bordeaux
copy); page numbers, facsimile links, running heads and notes are removed, and so are the Bordeaux headwords
("Chapitre 01", added by PhiloLogic), while the printed chapter headings of 1580 and 1588 are kept (heading_words
gives their share). Words are whitespace-separated tokens, as in rqfootprint.textstats. Book headings ("LIVRE
PREMIER.") belong to no chapter and are not counted. The Bordeaux figures reproduce montaigne-project.py
(409,262 words, chapter by chapter). Spelling: none of the three databases states its spelling policy (web
config, TEI header and bibliography carry none), so the script reports token counts of old and regularised
forms. Standard library only; artflsrv04 serves no robots.txt (404); one request per second; responses cached.
"""
import html, json, re, sys, time, urllib.parse, urllib.request
from pathlib import Path

ROOT = "https://artflsrv04.uchicago.edu/philologic5/"
# (database, year, printed headings kept): the Bordeaux headwords ("Chapitre 01") are PhiloLogic labels, while the
# 1580 and 1588 headwords are the headings of the prints ("CHAPITRE QVATRIESME.", "AV LECTEVR.") and are period text
DBS = {"1580": ("montaigne1580", 1580, True), "1588": ("montaigne1588", 1588, True),
       "bordeaux": ("montessaisvilley", 1588, False)}
# What the texts show (no database states a policy; see spelling_evidence): spelling as read in November 2026
SPELLING = {
    "1580": "original: u/v and i/j as in the print ('vn liure', 'ie', 'auoir'); no '&' anywhere, so ampersands seem expanded to 'et'",
    "1588": "original, but u/v and i/j regularised ('un livre', 'je', 'avoir'; 'esté', 'beautez' kept); no '&'",
    "bordeaux": "editorial (Villey-Saulnier): old spelling kept, u/v and i/j regularised, accents added ('dès l'entrée')"}
UA = "Renascor-harvest/0.1 (+https://pantagrueliste.github.io/renascor/)"
STAGE = "--stage" in sys.argv
OUT, CACHE = [Path(a) for a in sys.argv[1:] if a != "--stage"]
NAMES = {"1580": "Millanges 1580", "1588": "L'Angelier 1588", "bordeaux": "Villey-Saulnier, Bordeaux copy"}
CACHE.mkdir(parents=True, exist_ok=True)
last = [0.0]


def get_json(db, script, **params):
    f = CACHE / f"{db}_{script.split('/')[-1][:-3]}_{params.get('philo_id', '').replace(' ', '_')}.json"
    if f.exists():
        return json.loads(f.read_text("utf-8"))
    assert not STAGE, f"--stage uses the cache only: {f} missing"
    time.sleep(max(0, 1.0 - (time.time() - last[0])))
    url = ROOT + db + "/" + script + "?" + urllib.parse.urlencode(params)
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=120) as r:
        s = r.read().decode("utf-8")
    last[0] = time.time()
    f.write_text(s, "utf-8")
    return json.loads(s)


DROP = re.compile(r'class="(?:[^"]*\s)?(xml-pb-image|external-img|xml-milestone|xml-note|note)[\s"]')
HEAD = re.compile(r'class="(?:[^"]*\s)?headword[\s"]')
TAG = re.compile(r"<(/?)([a-zA-Z0-9]+)([^>]*?)(/?)>")


def elements(s, cond):
    """(start, end) spans of the elements whose start tag matches cond, outermost only, by tag-depth matching."""
    out, i = [], 0
    while (m := next((m for m in TAG.finditer(s, i) if not m.group(1) and cond(m)), None)):
        name, depth, end = m.group(2).lower(), 0, len(s)
        if m.group(4) or name in ("br", "img"):
            out.append((m.start(), m.end())); i = m.end(); continue
        for t in TAG.finditer(s, m.start()):
            if t.group(2).lower() == name and not t.group(4):
                depth += -1 if t.group(1) else 1
                if depth == 0:
                    end = t.end(); break
        out.append((m.start(), end)); i = end
    return out


def cut(s, spans):
    for a, b in reversed(spans):
        s = s[:a] + s[b:]
    return s


def clean(s, heads=False):
    s = cut(s, elements(s, lambda m: DROP.search(m.group(3)) or (not heads and HEAD.search(m.group(3)))))
    s = re.sub(r"(?i)<br\s*/?>", "\n", s)
    s = re.sub(r"(?i)</?(p|div)\b[^>]*>", "\n", s)
    tx = html.unescape(re.sub(r"<[^>]+>", "", s)).replace("\xa0", " ")
    tx = re.sub(r"[ \t]+", " ", tx)
    return re.sub(r"\n{2,}", "\n", re.sub(r" ?\n ?", "\n", tx)).strip()


result = {"date": time.strftime("%Y-%m-%d"), "method": __doc__.strip(), "editions": {}}
for key, (db, year, heads) in DBS.items():
    toc = get_json(db, "scripts/get_table_of_contents.py", philo_id="1")["toc"]
    cfg = get_json(db, "scripts/get_web_config.py")
    div1 = [x for x in toc if x["philo_type"] == "div1" and x["label"].lower() != "front matter"]
    texts, alltx, recs = [], [], []
    pre_name = "1580_" * (key == "1580") + "1588_" * (key == "1588")
    bn = 0
    for b in div1:
        s = get_json(db, "reports/navigation.py", report="navigation", philo_id=b["philo_id"], format="json")["text"]
        # flat split at each div2 start tag (the Bordeaux rendering leaves its div2s unclosed, so they nest):
        # a chapter runs to the next div2 or to the end of the book
        bn += bool(re.search(r'<div[^>]*class="xml-div2"', s))
        st = [m.start() for m in re.finditer(r'<div[^>]*class="xml-div2"', s)] + [len(s)]
        want = [x for x in toc if x["philo_type"] == "div2" and x["philo_id"].startswith(b["philo_id"] + " ")]
        assert len(st) - 1 == len(want), (db, b["label"], len(st) - 1, len(want))
        pre = re.sub(r"^Livre \d+\s*", "", clean(s[:st[0]], heads)).strip()
        if len(pre.split()) > 20:
            texts.append({"id": b["philo_id"], "label": b["label"] if len(st) == 1 else "preliminary (Au lecteur)",
                          "words": len(pre.split()),
                          "heading_words": len(pre.split()) - len(clean(s[:st[0]]).split()), "begins": pre[:60]})
            recs.append((f"{pre_name}Essais_Au_Lecteur.txt", pre, f"Montaigne, Essais ({NAMES[key]}), ARTFL Montaigne Project",
                         ROOT + db + "/navigate/" + b["philo_id"].replace(" ", "/"), {"book": str(bn) if bn else None}))
        for i, (a, z, w) in enumerate(zip(st, st[1:], want), 1):
            tx = clean(s[a:z], heads)
            lines = tx.split("\n")
            hd = html.unescape(re.sub(r"<[^>]+>", "", re.search(r'class="headword"[^>]*>(.*?)</b>', s[a:z], re.S).group(1))).strip()
            src = (f"Montaigne, Essais, livre {bn}, {hd}: {lines[0][:80]}" if key == "bordeaux" else
                   f"Montaigne, Essais ({NAMES[key]}), livre {bn}, {hd} {lines[min(1, len(lines) - 1)][:80]}")
            recs.append((f"{pre_name}Essais_L{bn}_ch{i:02d}.txt", tx, src, ROOT + db + "/navigate/" +
                         (b if key == "bordeaux" else w)["philo_id"].replace(" ", "/"), {"book": str(bn), "chapter": i}))
            alltx.append(tx)
            texts.append({"id": w["philo_id"], "label": f"{b['label']} {w['label']}", "words": len(tx.split()),
                          "heading_words": len(tx.split()) - len(clean(s[a:z]).split()), "begins": tx[:60]})
    result["editions"][key] = {"database": ROOT + db + "/", "dbname": cfg.get("dbname"), "year": year, "spelling": SPELLING[key],
                               "books": [b["label"] for b in div1 if any(x["philo_id"].startswith(b["philo_id"] + " ") for x in toc)],
                               "printed_headings_counted": heads, "texts": len(texts), "words": sum(t["words"] for t in texts),
                               "heading_words": sum(t["heading_words"] for t in texts),
                               "spelling_evidence": {f: len(re.findall(rf"(?<!\w){f}(?!\w)", " ".join(alltx)))
                                                     for f in ("vn", "un", "ie", "je", "auoir", "avoir", "&")},
                               "items": texts}
    print(key, len(texts), result["editions"][key]["words"], flush=True)
    assert [len(r[1].split()) for r in recs] == [t["words"] for t in texts]
    result["editions"][key]["records"] = recs
ed = result["editions"].values()
result["totals"] = {"texts": sum(e["texts"] for e in ed), "words": sum(e["words"] for e in ed),
                    "words_without_printed_headings": sum(e["words"] - e["heading_words"] for e in ed)}
if STAGE:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from hlib import Harvest
    h = Harvest("montaigne-project")
    for key, e in result["editions"].items():
        for fn, raw, src, url, extra in e["records"]:
            h.add(fn, raw, language="French", year=e["year"], source=src, url=url, edition=key, **extra)
    print(h.finish(method="ARTFL PhiloLogic5 JSON API, three databases (montaigne1580, montaigne1588, montessaisvilley): "
                          "table of contents + one navigation report per book (div1); one text per chapter (div2) plus "
                          "'Au lecteur'; page numbers, facsimile links, running heads, notes and the Bordeaux PhiloLogic "
                          "headwords removed; the printed chapter headings of 1580 and 1588 kept",
                   coverage="Complete: the three editions of the Montaigne Project, all chapters plus 'Au lecteur' in each: "
                            "1580 (books I-II, 95 texts), 1588 (books I-III, 108), Bordeaux copy (Villey-Saulnier text, 108). "
                            "The editions overlap by design (same work, three states of the text).",
                   problems=["artflsrv04.uchicago.edu serves no robots.txt (404)",
                             "Bordeaux copy: year=1588 for every chapter (1588 edition + autograph additions to 1592), "
                             "A/B/C layers kept together; records identical to the renascor_2026-11c staging",
                             "No database states its spelling policy; read from the texts: " +
                             "; ".join(f"{k}: {v}" for k, v in SPELLING.items()),
                             "1580: about 291 unexplained '*' markers, mostly attached to words, kept as printed",
                             "Book headings ('LIVRE PREMIER.') belong to no chapter and are not included"]))
for e in result["editions"].values():
    del e["records"]
OUT.write_text(json.dumps(result, ensure_ascii=False, indent=1), "utf-8")
print(result["totals"])
