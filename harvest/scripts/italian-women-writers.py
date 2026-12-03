import os as _os
HARVEST_DIR = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
import sys, re, json, urllib.parse
from html.parser import HTMLParser
sys.path.insert(0, HARVEST_DIR)
from hlib import Harvest
# Italian Women Writers (University of Chicago Library), release 3.0. The texts are served by PhiloLogic:
#   reports/bibliography.py            list of the 310 titles with a composition year ('year')
#   scripts/get_table_of_contents.py   sections of a title
#   reports/navigation.py?philo_id=D N text of top-level section N of title D (sub-sections included)
# No download of the files was found. Only the titles with a composition year in 1450-1700 are fetched
# (every title has a year), one top-level section per request.
B = "https://artflsrv04.uchicago.edu/philologic5/IWW"
SITE = "https://artflsrv04.uchicago.edu/philologic5/IWW/navigate"
h = Harvest("italian-women-writers", delay=1.0)

# Titles transcribed from a printing of the period: the whole book is period text.
PERIOD_PRINT = {"273", "265", "263", "264", "262", "261", "260", "259", "258", "257", "256", "254", "253"}
# Sections that are never text of the period
SKIP_ALWAYS = {"Table of Contents", "Index", "Errata", "Frontispiece", "List", "Cover", "Bibliography", "Endnotes",
               "Notes", "Verso of Title Page", "Half Title Page", "Collection Title Page"}
# Sections written by the later editor when the title comes from an edition of the 18th-20th century
SKIP_EDITOR = {"Title Page", "Preface", "Introduction", "Biography", "Testimonial", "Notice", "Review", "Imprint",
               "Colophon", "Appendix"}
# 18th-century poems printed with Gaspara Stampa's Rime in the edition of 1738
SKIP_NAMED = ("Di S. E. il Sig. Conte ANTONIO RAMBALDO", "DIS. E. IL SIG: ALOIGI QUIRINI")
# Titles in which the indented blocks are the modern editor's summaries or source references
SKIP_BLOCKS = {"298", "267"}
SKIP_CLASSES = {"note", "note-content", "xml-note", "xml-pb-image", "xml-pb", "xml-ln"}
VOID = {"br", "img", "link", "hr", "meta", "input"}
CITATION = re.compile(r",\s*eds?\.,|\(\s*[^()\d]{2,60}:[^()]{0,80}\d{4}\s*\)|^\s*\d*\s*\[[^\]]*\]\s*$", re.S)


class Extract(HTMLParser):
    """Text of a section, without notes, page numbers and the parts ruled out above."""

    def __init__(self, doc: str, period_print: bool, compilation: bool):
        super().__init__(convert_charrefs=True)
        self.doc, self.period, self.comp = doc, period_print, compilation
        self.stack = []          # (tag, state): state in/soft/out for <div>, 'skip' for dropped elements, None otherwise
        self.out = []
        self.pmark = []

    def state(self):
        for tag, st in reversed(self.stack):
            if st == "skip":
                return "out"
            if st in ("in", "soft", "out"):
                return st
        return "in"

    def handle_starttag(self, tag, attrs):
        if tag in VOID:
            if tag == "br":
                self.out.append("\n")
            return
        a = dict(attrs)
        cls = set((a.get("class") or "").split())
        st = None
        is_div = tag == "div" and any(c.startswith("xml-div") for c in cls)
        if is_div or cls & {"xml-l", "xml-lg", "xml-sp"}:
            # the source sometimes leaves a note or a paragraph open: a new section or verse line ends it
            for k, (t, s) in enumerate(self.stack):
                if s == "skip" or (is_div and t == "p"):
                    del self.stack[k:]
                    if t == "p":
                        self.end_p()
                    break
        if cls & SKIP_CLASSES or (self.doc in SKIP_BLOCKS and "xml-bl" in cls):
            st = "skip"
        elif is_div:
            # the source sometimes leaves a section open: a section of the same or a higher level ends it
            lev = min(int(c[7:]) for c in cls if c.startswith("xml-div") and c[7:].isdigit())
            for k, (t, s) in enumerate(self.stack):
                if t.startswith("div") and t[3:].isdigit() and int(t[3:]) >= lev:
                    del self.stack[k:]
                    break
            tag = f"div{lev}"
            typ, name, parent = a.get("type") or "", a.get("name") or "", self.state()
            if parent == "out" or typ in SKIP_ALWAYS or name.startswith(SKIP_NAMED):
                st = "out"
            elif self.period:
                st = "in"
            elif typ in SKIP_EDITOR:
                st = "out"
            elif typ in ("Frontmatter", "Backmatter") and "xml-div1" in cls:
                st = "soft"                      # only letters and poems inside are kept
            elif parent == "soft":
                st = "in" if typ in ("Letter", "Poem") else "soft"
            else:
                st = "in"
        elif tag == "p":
            self.pmark.append(len(self.out))
        self.stack.append((tag, st))

    def handle_endtag(self, tag):
        if tag in VOID:
            return
        if not any(t.rstrip("0123456789") == tag for t, _ in self.stack):
            return                               # stray end tag
        while self.stack:
            t, _ = self.stack.pop()
            if t.rstrip("0123456789") == tag:
                break
        if tag == "p":
            self.end_p()
        if tag in ("p", "div", "li", "tr") or tag == "span":
            self.out.append("\n" if tag != "span" else "")

    def end_p(self):
        if self.pmark:
            i = self.pmark.pop()
            if self.comp and CITATION.search("".join(self.out[i:])):
                del self.out[i:]                 # reference to the printed source of a poem

    def handle_data(self, data):
        if self.state() == "in":
            self.out.append(data)


def text_of(fragment: str, doc: str, period_print: bool, compilation: bool) -> str:
    fragment = re.sub(r'(<span[^>]*class="xml-(?:l|lg|speaker|stage|center)"[^>]*>)', r"\n\1", fragment)
    p = Extract(doc, period_print, compilation)
    p.feed(fragment)
    t = "".join(p.out).replace("\xa0", " ")
    lines = [re.sub(r"\s+", " ", l).strip() for l in t.splitlines() if l.strip()]
    if compilation:                              # source references left outside a paragraph
        lines = [l for l in lines if not re.search(r"\beds?\.|\b1[5-9]\d\d\)|\bpt\. \d|\bp\.? ?\d+", l)]
    return "\n".join(lines)


bib = json.loads(h.get(f"{B}/reports/bibliography.py?report=bibliography&results_per_page=1000&start=0&end=0",
                       "files/bibliography.json"))
allm = [r["metadata_fields"] for r in bib["results"]]
docs = [m for m in allm if isinstance(m.get("year"), int) and 1450 <= m["year"] <= 1700]
undated = [m for m in allm if not isinstance(m.get("year"), int)]
n = comp = later = 0
for m in sorted(docs, key=lambda m: (m["year"], int(m["philo_doc_id"]))):
    d = m["philo_doc_id"]
    toc = json.loads(h.get(f"{B}/scripts/get_table_of_contents.py?philo_id={d}", f"files/toc/{d}.json"))["toc"]
    compilation = m.get("publisher", "").startswith("Italian Women Writers Project")
    parts = []
    for x in toc:
        if x["philo_type"] != "div1":
            continue
        pid = x["philo_id"]
        j = json.loads(h.get(f"{B}/reports/navigation.py?report=navigation&philo_id={urllib.parse.quote(pid)}",
                             f"files/div/{pid.replace(' ', '_')}.json"))
        parts.append(text_of(j["text"], d, d in PERIOD_PRINT, compilation))
    body = "\n".join(p for p in parts if p)
    if len(body.split()) < 5:
        continue
    comp += compilation
    later += (d not in PERIOD_PRINT and not compilation)
    h.add(f"{m['ftext_code']}.txt", body, language="Italian", year=m["year"],
          source=f"Italian Women Writers (University of Chicago Library): {m['author']}, {m['title']}",
          url=f"{SITE}/{d}/table-of-contents", author=m["author"], title=m["title"],
          edition=f"{m.get('publisher', '')}, {m.get('pubplace', '')}".strip(", "))
    n += 1
print(h.finish(
    method="List of titles and, for each title with a composition year in 1450-1700, its top-level sections read from the "
           "text server. Notes, page numbers, tables, indexes and errata are left out. For titles taken from an edition "
           "of the 18th-20th century, the later editor's title page, preface, introduction, biography and other front "
           "and back matter are left out too (letters and poems printed there are kept). In the collections of poems "
           "assembled by the project, the reference to the printed source of each poem is removed.",
    coverage=f"{n} titles of the {len(allm)} in the collection: all those with a composition year in 1450-1700. The other "
             f"{len(allm) - len(docs)} titles are dated outside the window (mostly 18th-20th century) and were not fetched; "
             f"{len(undated)} titles have no year.",
    problems=[f"{later} titles are transcribed from printed editions of the 18th-20th century, {comp} are small collections "
              "of poems assembled by the project in 2006-2008 from printings of the period; the year is the composition "
              "year the site gives (often approximate, e.g. 'ca. 1540').",
              "Gaspara Stampa's Rime are present twice (edition of 1738 and edition of 1913).",
              "Vittoria Colonna's Carteggio contains letters written to her by others, some in Latin or Spanish.",
              "Out-of-window titles are not in staging."]))
