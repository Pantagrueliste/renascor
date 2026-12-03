import os as _os
HARVEST_DIR = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
import sys, re, html
sys.path.insert(0, HARVEST_DIR)
import requests
from hlib import Harvest
# EpistolART (Université de Liège): new edition of the letters of Gaye's Carteggio inedito d'artisti.
# No download was found; the database gives each letter a record page (letter.aspx?ID=N: reference in Gaye,
# date, sender...) and a page with the semi-diplomatic transcription and the facsimile
# (letter-facsimile.aspx?id=N). IDs run from 2 to about 1300; a missing record answers with an error page.
# Letters without a transcription show "La transcription semi-diplomatique n'est pas disponible".
BASE = "https://epistolartdb.uliege.be/explore"
MAX_ID = 1400                          # IDs seen go up to about 1300; a margin is read beyond
h = Harvest("epistolart", delay=3.0)   # the server is slow and fragile: one request every three seconds


class ServerDown(Exception):
    pass


def page(kind: str, i: int) -> str:
    """Record or transcription page of letter i, '' when the record does not exist (cached either way).
    A missing record and a failing server both answer with an error page: on an error, a record known to
    exist (ID 2) is asked again; if that fails too the run stops and nothing is cached."""
    rel = f"files/{kind}/{i}.html"
    p = h.dir / rel
    if p.exists():
        return p.read_text(encoding="utf-8")
    url = f"{BASE}/letter.aspx?ID={i}" if kind == "record" else f"{BASE}/letter-facsimile.aspx?id={i}"
    try:
        return h.get(url, rel)
    except requests.RequestException as e:
        status = getattr(getattr(e, "response", None), "status_code", None)
        try:
            ok = "tblLetter_YearLabel" in h.get(f"{BASE}/letter.aspx?ID=2")
        except requests.RequestException:
            ok = False
        if not ok or status not in (404, 500):
            raise ServerDown(f"server not answering at ID {i} ({kind})")
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text("", encoding="utf-8")
        return ""


def field(t: str, name: str) -> str:
    m = re.search(rf'id="ContentPlaceHolder1_FormView_displayOneLetterDetails_{name}"[^>]*>(.*?)</span>', t, re.S)
    return html.unescape(re.sub(r"<[^>]+>", "", m.group(1))).strip() if m else ""


def transcription(t: str) -> str:
    m = re.search(r'id="ContentPlaceHolder1_lblVersionDiplomatique"[^>]*>(.*?)</span>', t, re.S)
    if not m or "n'est pas disponible" in m.group(1):
        return ""
    x = m.group(1)
    x = re.sub(r"<font color=#92044e>.*?</font>", "", x, flags=re.S)        # calls to the philological notes
    x = re.sub(r"<font color=white>\s*\d*\s*:\s*</font>", "", x)             # line numbers
    x = re.sub(r"(<br>|<font size=\"?3\"?>\s*|^\s*)\d+(?=\s)", r"\1", x)                            # numbers shown every fifth line
    x = re.sub(r"<br\s*/?>", "\n", x)
    x = html.unescape(re.sub(r"<[^>]+>", "", x)).replace("\xa0", " ")
    x = re.sub(r"<…>|<\.\.\.>|\[…\]|\[\.\.\.\]|\*\*\*", " ", x)                 # gaps, unread words, blanks
    x = re.sub(r"//", " ", x)                                                # page-break marks
    x = re.sub(r"\[\s*\d+\s*[rv]?\s*(?:bis)?\s*\]", " ", x)                  # folio numbers
    x = re.sub(r"(?<=\w)-\s*\n\s*(?=\w)", "", x)                             # words cut at a line end
    x = re.sub(r"[\[\]]", "", x)                                             # expanded abbreviations
    return "\n".join(re.sub(r"\s{2,}", " ", l).strip() for l in x.splitlines() if l.strip())


LAT = set("et in ad quod cum de ex per qui que non ut est sunt eius dicti dicte pro ac nec vel sive atque quibus eorum suis ipsius "
          "fuit esse item quam eidem dictum".split())
ITA = set("e il la di che per con non del della le lo li gli una uno si da al alla sono io ho ò è a mi vi ne più come questo "
          "quello suo sua et in".split())


def language(text: str) -> str:
    w = re.findall(r"[^\W\d_]+", text.lower())
    lat = sum(x in LAT and x not in ("et", "in", "per", "non", "de") for x in w)
    ita = sum(x in ITA and x not in ("et", "in", "per", "non") for x in w)
    return "Latin" if lat > ita else "Italian"


# The transcription page is read for every ID (it answers for any number); the record page, which gives the
# date and the reference, only for letters that have a transcription.
transcribed = undated = last = 0
stopped = ""


def healthy() -> bool:
    """A letter known to be transcribed (ID 520) is asked again, uncached: the server answers properly."""
    try:
        return bool(transcription(h.get(f"{BASE}/letter-facsimile.aspx?id=520")))
    except requests.RequestException:
        return False


BATCH = 25
OFFLINE = bool(_os.environ.get("EPISTOLART_CACHE_ONLY"))   # build the records from the pages already read
try:
    for start in range(1, MAX_ID + 1, BATCH) if not OFFLINE else ():
        ids = range(start, min(start + BATCH, MAX_ID + 1))
        fresh = [k for k in ids if not (h.dir / f"files/transcription/{k}.html").exists()]
        for i in ids:
            if transcription(page("transcription", i)):
                page("record", i)
        if fresh and not healthy():      # a failing server may show 'not available': forget this batch
            for k in fresh:
                for kind in ("transcription", "record"):
                    (h.dir / f"files/{kind}/{k}.html").unlink(missing_ok=True)
            raise ServerDown(f"server not answering properly after ID {start}")
except ServerDown as e:
    stopped = f"Harvest interrupted: {e}."
if OFFLINE:
    stopped = "Built from the pages already read, without asking the server."

read = 0
for i in range(1, MAX_ID + 1):
    if not (h.dir / f"files/transcription/{i}.html").exists():
        continue
    read += 1
    text = transcription(page("transcription", i))
    rp = h.dir / f"files/record/{i}.html"
    rec = rp.read_text(encoding="utf-8") if rp.exists() else ""
    if len(text.split()) < 3 or "tblLetter_YearLabel" not in rec:
        continue
    transcribed += 1
    last = i
    ym = re.search(r"\d{4}", field(rec, "tblLetter_YearLabel"))
    year = int(ym.group(0)) if ym else None
    undated += year is None
    ref = f"{field(rec, 'tblLetter_CorpusNameOrTypeLabel')} {field(rec, 'tblLetter_LetterIDWithinOwncorpusLabel')}".strip()
    h.add(f"{i}.txt", text, language=language(text), year=year,
          source=f"EpistolART (Université de Liège), {ref}", url=f"{BASE}/letter.aspx?ID={i}", reference=ref)
problems = ["No bulk download was found: the transcription page of every ID was read once, and the record page of each "
            "transcribed letter.",
            "The language of each letter (Italian or Latin) is guessed from its commonest words."]
if undated:
    problems.append(f"{undated} transcribed letters have no year in their record; they are kept out of the window.")
if stopped:
    problems.insert(0, stopped)
print(h.finish(
    method="Transcription page of every letter ID, and record page (date, reference in Gaye) of each letter that has a "
           "transcription. Only the semi-diplomatic transcription is kept: line numbers, folio numbers, calls to the "
           "philological notes and the notes themselves are left out; abbreviation brackets are removed so that the "
           "expanded words stay whole.",
    coverage=(f"IDs 1 to {MAX_ID} read; " if not stopped else f"Partial ({read} of {MAX_ID} IDs read): ") +
             f"{transcribed} letters have a transcription (highest ID {last}); the other letters of the database "
             f"(about 900 in all according to the site) show that the transcription is not available.",
    problems=problems))
