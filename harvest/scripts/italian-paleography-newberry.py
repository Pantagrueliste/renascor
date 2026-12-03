import os as _os
HARVEST_DIR = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
import sys, re, html, io, json, tarfile
sys.path.insert(0, HARVEST_DIR)
from hlib import Harvest
# Italian Paleography (Newberry Library, University of Toronto Libraries, Saint Louis University).
# The site is built from a public repository: _transcriptions/NNN.md holds the transcription shown at
# /transcription/NNN, and iiif-cache/manuscripts.json gives the date of each document. One download.
SITE = "https://italian.newberry.t-pen.org"
REPO = "https://codeload.github.com/CenterForDigitalHumanities/Newberry-Italian-paleography/tar.gz/main"
h = Harvest("italian-paleography-newberry", delay=1.0)
tar = tarfile.open(fileobj=io.BytesIO(h.get(REPO, "files/Newberry-Italian-paleography-main.tar.gz", binary=True)))
files = {}
for m in tar.getmembers():
    if m.isfile() and ("/_transcriptions/" in m.name or m.name.endswith("iiif-cache/manuscripts.json")):
        files[m.name.split("/", 1)[1]] = tar.extractfile(m).read().decode("utf-8", "replace")
man = json.loads(files["iiif-cache/manuscripts.json"])["manifests"]


def clean(t: str) -> str:
    t = re.sub(r"\A﻿?---.*?\n---", "", t, flags=re.S)
    # description (shelfmark, title, date) and the links box come first
    if "Manuscript</a> page" in t:
        t = t.split("Manuscript</a> page", 1)[1]
        t = re.sub(r"\A\s*</td>\s*</tr>\s*</tbody>\s*</table>", "", t)
    t = re.sub(r"<style\b.*?</style>", "", t, flags=re.S)
    t = re.sub(r"<table\b(?:(?!</table>).)*?Go to transcription of.*?</table>", "", t, flags=re.S)
    t = re.sub(r"^.*Go to transcription of.*$", "", t, flags=re.M)
    t = re.sub(r"<div id=\"ftn\d+\">.*?</div>", "", t, flags=re.S)          # philological notes
    t = re.sub(r"<a\b[^>]*_ftn[^>]*>.*?</a>", "", t, flags=re.S)             # note calls
    t = re.sub(r"<h[1-6]\b.*?</h[1-6]>", "", t, flags=re.S)                  # folio labels
    t = re.sub(r"^#+ .*$", "", t, flags=re.M)                                # headings (folio labels)
    t = re.sub(r'^",,?".*$|^"\s*,?\s*$', "", t, flags=re.M)                  # left-overs of a table export
    t = re.sub(r"<(br|/p|/td|/tr|/div|hr)\b[^>]*>", "\n", t)
    t = html.unescape(re.sub(r"<[^>]+>", "", t)).replace("\xa0", " ")
    t = re.sub(r"\*+\[\d+\]\*+|\[\d+\]", "", t)
    t = re.sub(r"[*_]{1,3}", "", t)                                          # markdown emphasis
    t = re.sub(r"[()\[\]]", "", t)                                           # expanded abbreviations, restored letters
    t = re.sub(r"\b(?:Inside the images|Top left corner|Top|Bottom|Right margin|Left margin):", "", t)  # editor's labels
    t = re.sub(r"(?<=\w)[-=]\s*\n\s*(?=\w)", "", t)                             # words cut at a line end
    return "\n".join(l.strip() for l in t.splitlines() if l.strip())


n = empty = 0
for m in man:
    mid = re.search(r":IP_(\w+)/manifest", m["@id"]).group(1)
    src = files.get(f"_transcriptions/{mid}.md")
    body = clean(src) if src else ""
    if len(body.split()) < 5:
        empty += 1
        continue
    y = m.get("date")
    h.add(f"{mid}.txt", body, language="Italian", year=y if isinstance(y, int) else None,
          source=f"Italian Paleography (Newberry Library): {m['label']}", url=f"{SITE}/transcription/{mid}",
          title=m["label"])
    n += 1
print(h.finish(
    method="One download of the public repository the site is built from. Each document's transcription file is kept "
           "without its description, folio labels, notes and markup; abbreviation brackets are removed so that the "
           "expanded words stay whole. Year from the site's list of manuscripts.",
    coverage=f"{n} of the {len(man)} documents have a transcription; {empty} have none.",
    problems=["Transcriptions cover selected pages of each document, not whole books.",
              "The year is the single date the site's list gives each document; many are approximate (a range in the description)."]))
