import os as _os
HARVEST_DIR = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
import sys, re, html, io, json, tarfile
sys.path.insert(0, HARVEST_DIR)
from hlib import Harvest
# French Renaissance Paleography (Newberry Library, University of Toronto Libraries, Saint Louis University).
# The site is built from a public repository: _transcriptions/NNNN.md holds the page shown at
# /transcription/NNNN (Title, Description, Partial Transcription, Related Links), and
# iiif-cache/manuscripts.json gives the date of each item. One download.
SITE = "https://french.newberry.t-pen.org"
REPO = "https://codeload.github.com/CenterForDigitalHumanities/Newberry-French-paleography/tar.gz/main"
h = Harvest("french-renaissance-paleography", delay=1.0)
tar = tarfile.open(fileobj=io.BytesIO(h.get(REPO, "files/Newberry-French-paleography-main.tar.gz", binary=True)))
files = {}
for m in tar.getmembers():
    if m.isfile() and ("/_transcriptions/" in m.name or m.name.endswith("iiif-cache/manuscripts.json")):
        files[m.name.split("/", 1)[1]] = tar.extractfile(m).read().decode("utf-8", "replace")
man = json.loads(files["iiif-cache/manuscripts.json"])["manifests"]


def clean(t: str) -> str:
    m = re.search(r"### Partial Transcription(.*?)(?:### Related Links|\Z)", t, re.S)
    t = m.group(1) if m else ""
    t = re.split(r"<hr\b", t)[0]                                              # notes
    # one letter is given twice: keep the original spelling, drop the modernised version
    t = t.split("[Transcription with correct and modernized spelling]")[0]
    # notes keyed by letters (a. addition: ...), and references to a printed edition
    app = re.findall(r"<p>(?:(?:<em>)?a(?:</em>)?\. [^<]{0,40}<em>|Printed (?:text|edition)).*?</p>", t, flags=re.S)
    for a in app:
        t = t.replace(a, "")
    keys = set(re.findall(r"(?:<p>|– )(?:<em>)?([a-z])(?:</em>)?\. ", " ".join(app)))
    if keys:
        t = re.sub(r"(?<![IVXLCDM\d])<sup>([a-z])</sup>", lambda k: "" if k.group(1) in keys else k.group(0), t)
    t = re.sub(r"<a\b[^>]*_ftn[^>]*>.*?</a>", "", t, flags=re.S)             # note calls
    t = re.sub(r"<(br|/p|/td|/tr|/div)\b[^>]*>", "\n", t)
    t = html.unescape(re.sub(r"<[^>]+>", "", t)).replace("\xa0", " ")
    t = re.sub(r"\[\s*(?:Fol|P|Paragraph|Image|Diplomatic|Expenditure|sic|blank|\?)\b[^\]]*\]|\[\?\]", "", t)  # editor's labels
    t = re.sub(r"\[\s*(?:…|\.\.\.)\s*\]", "", t)
    t = re.sub(r"-\s*\|+\s*", "", t)                                          # word cut at a line end
    t = re.sub(r"\s*\|+\s*", " ", t)                                          # line-break marks
    t = re.sub(r"\\\s*([^/\\\n]{1,120}?)\s*/", r"\1", t)                       # \added/ between the lines
    t = re.sub(r"[\[\]{}]", "", t)                                            # restored or expanded letters
    return "\n".join(re.sub(r" {2,}", " ", l).strip() for l in t.splitlines() if l.strip())


n = empty = 0
for m in man:
    mid = re.search(r":(\w+)/manifest", m["@id"]).group(1)
    src = files.get(f"_transcriptions/{mid}.md", "")
    body = clean(src)
    if len(body.split()) < 5 or re.search(r"no transcription available", body, re.I):
        empty += 1
        continue
    y = m.get("date")
    h.add(f"{mid}.txt", body, language="French", year=y if isinstance(y, int) else None,
          source=f"French Renaissance Paleography (Newberry Library): {m['label']}", url=f"{SITE}/transcription/{mid}",
          title=m["label"])
    n += 1
print(h.finish(
    method="One download of the public repository the site is built from. For each item the 'Partial Transcription' "
           "section is kept without notes, folio labels, markup and the '|' line-break marks. Year from the site's list "
           "of manuscripts.",
    coverage=f"{n} of the {len(man)} items have a transcription; {empty} say that none is available.",
    problems=["Every transcription is headed 'Partial Transcription': a page or a passage of each item, not the whole document.",
              "The year is the single date the site's list gives each item; some are approximate."]))
