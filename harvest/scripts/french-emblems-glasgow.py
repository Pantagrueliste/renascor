import os as _os
HARVEST_DIR = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
import sys, re, shutil
sys.path.insert(0, HARVEST_DIR)
from bs4 import BeautifulSoup
from hlib import Harvest

# French Emblems at Glasgow. robots.txt disallows only /french/dual.php (and /alciato/dual.php): never requested.
# For each book: contents.php gives the emblem list; prefatory matter (othertext t=1), emblems, back matter (t=2).
# Kept: the period texts inside div.emblem (motto/T1, epigram/T2, other period texts in their original
# language spans). Removed: modern English translations (p.translation), editorial notes (div.notes, span.ref),
# pictura descriptions (div.pictura, span.en), page-image links (span.pb), navigation, related emblems, Iconclass.
B = "http://www.emblems.arts.gla.ac.uk/french/"
h = Harvest("french-emblems-glasgow")
MIN_FREE_KB = 2 * 1024 * 1024
LANGS = {"fr": "French", "la": "Latin", "it": "Italian", "es": "Spanish", "de": "German", "grc": "Greek",
         "en": "English", "nl": "Dutch", "gr": "Greek", "el": "Greek", "he": "Hebrew"}
_U8 = re.compile(rb"[\xc2-\xdf][\x80-\xbf]|[\xe0-\xef][\x80-\xbf]{2}|[\xf0-\xf4][\x80-\xbf]{3}")


def decode(b: bytes) -> str:
    """Pages mix UTF-8 content with ISO-8859-1/cp1252 bytes: decode UTF-8 sequences as UTF-8, other bytes as cp1252."""
    out, i = [], 0
    for m in _U8.finditer(b):
        out.append(b[i:m.start()].decode("cp1252", errors="replace"))
        out.append(m.group(0).decode("utf-8", errors="replace"))
        i = m.end()
    out.append(b[i:].decode("cp1252", errors="replace"))
    return "".join(out)


def page(url, rel):
    """Fetch a page and cache only its #mainpage block (decoded) to keep the footprint small."""
    p = h.dir / rel
    if p.exists():
        return p.read_text(encoding="utf-8")
    html = decode(h.get(B + url, binary=True))
    s = BeautifulSoup(html, "lxml")
    m = s.find(id="mainpage") or s.body
    t = str(m)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(t, encoding="utf-8")
    return t


def extract(html):
    """Return (period text of the page, words per language span)."""
    s = BeautifulSoup(html, "lxml")
    root = s.find("div", class_="emblem")
    if root is None:
        return "", {}
    for sel in [("span", "pb"), ("div", "pictura"), ("div", "notes"), ("span", "ref"), ("div", "enav"),
                ("span", "caption"), ("p", "translation"), ("div", "translation"), ("span", "translation")]:
        for t in root.find_all(sel[0], class_=sel[1]):
            t.decompose()
    for t in root.find_all(["img", "script", "style"]):
        t.decompose()
    for t in root.find_all("br"):
        t.replace_with("\n")
    for t in root.find_all("p"):
        t.insert_before("\n")
        t.insert_after("\n")
    lw = {}
    for sp in root.find_all("span", class_=lambda c: c in LANGS):
        if sp.find_parent("span", class_=lambda c: c in LANGS):
            continue  # nested language span: counted with its parent
        lang = sp["class"][0]
        if lang == "en":
            sp.decompose()  # English spans are modern editorial matter (picturae, headings)
            continue
        lw[lang] = lw.get(lang, 0) + len(sp.get_text().split())
    tx = root.get_text().replace("\xa0", " ")
    tx = re.sub(r"Link to an image of this page\s*\[[^\]\n]*\]", "", tx)  # page links with irregular markup
    tx = re.sub(r"\[Click on image to enlarge\]", "", tx)
    tx = re.sub(r"[ \t]+", " ", tx)
    tx = re.sub(r" ?\n ?", "\n", tx)
    tx = re.sub(r"\n{2,}", "\n", tx).strip()
    return tx, lw


_hp = h.dir / "files" / "index.html"
if _hp.exists():
    home = _hp.read_text(encoding="utf-8")
else:
    home = decode(h.get(B, binary=True))
    _hp.write_text(home, encoding="utf-8")
books = []
for a in BeautifulSoup(home, "lxml").find_all("a", href=re.compile(r"books\.php\?id=")):
    bid = a["href"].split("=")[1]
    lab = a.get_text()
    sib = str(a.next_sibling or "")
    books.append((bid, lab, sib.strip()))

problems = ["robots.txt disallows /french/dual.php (side-by-side view): not used",
            "Pages mix UTF-8 and ISO-8859-1 bytes; decoded sequence by sequence"]
stopped = None
for bid, lab, langlab in books:
    if shutil.disk_usage(str(h.dir)).free // 1024 < MIN_FREE_KB:
        stopped = f"stopped before {bid}: less than 2 GB free on disk"
        break
    year = int(re.search(r"\((1[45]\d\d|16\d\d)\)", lab).group(1))
    cont = page(f"contents.php?id={bid}", f"files/{bid}/contents.html")
    ems = []
    for a in BeautifulSoup(cont, "lxml").find_all("a", href=re.compile(r"^emblem\.php\?id=")):
        e = a["href"].split("=")[1]
        if e not in ems:
            ems.append(e)
    pages = [(f"othertext.php?id={bid}&t=1", f"files/{bid}/front.html")]
    pages += [(f"emblem.php?id={e}", f"files/{bid}/{e}.html") for e in ems]
    pages += [(f"othertext.php?id={bid}&t=2", f"files/{bid}/back.html")]
    parts, lw = [], {}
    for url, rel in pages:
        try:
            html = page(url, rel)
        except Exception as ex:  # noqa: BLE001
            problems.append(f"{bid} {url}: {ex}")
            continue
        tx, w = extract(html)
        for lang, n in w.items():
            lw[lang] = lw.get(lang, 0) + n
        if tx:
            parts.append(tx)
    raw = "\n\n".join(parts)
    # words outside language-tagged spans (monolingual books carry no spans) go to the site's label ([fr], [la], [fr / la])
    default = "la" if langlab.strip("[] ") == "la" else "fr"
    lw[default] = lw.get(default, 0) + max(0, len(raw.split()) - sum(lw.values()))
    main = max(lw, key=lw.get)
    h.add(f"{bid}.txt", raw, language=LANGS.get(main, main), year=year, source=f"French Emblems at Glasgow: {lab}",
          url=B + f"books.php?id={bid}", site_languages=langlab, language_words=lw, emblems=len(ems))
    print(bid, year, len(ems), lw, flush=True)

if stopped:
    problems.append(stopped)
print(h.finish(method="Page crawl: home page book list, contents.php per book, prefatory matter (othertext t=1), every emblem.php page, back matter (othertext t=2); only the #mainpage block cached; period text = div.emblem after removing translations, notes, note refs, picturae, English editorial spans and page-image links; language from word counts of the fr/la/... spans",
               coverage=(f"All {len(books)} books listed on the site" if not stopped else stopped) +
               "; one record per book (prefatory matter + all transcribed emblems + back matter). Modern English translations, notes, picturae descriptions, Iconclass keywords and the editorial introductions of books.php excluded. Language = the language with most words, counting language-tagged spans and assigning untagged words to the site's language label.",
               problems=problems))
