import os as _os
HARVEST_DIR = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
import sys, re, subprocess, html, shutil
sys.path.insert(0, HARVEST_DIR)
from hlib import Harvest, first_year
h = Harvest("dulwich-manor-court-rolls", delay=1.0)
BASE = "https://www.dulwichsociety.com"
# robots.txt: /pdf/ and /courtrolls are not disallowed for generic user agents
page = h.get(BASE + "/courtrolls", "files/courtrolls.html")
items = re.findall(r"<li>(.*?)</li>", page, re.S)
links = []
for it in items:
    m = re.search(r'href="(/pdf/courtrolls/([^"]+)-transcript\.pdf)"', it)
    if not m:
        continue
    label = html.unescape(re.sub(r"<[^>]+>", "", re.search(r"<strong>(.*?)</strong>", it, re.S).group(1))).strip() if "<strong>" in it else ""
    links.append((m.group(1), m.group(2), label))
print(len(links), "transcripts;", len(re.findall(r"-translation\.pdf", page)), "translations (skipped)")
PDFTOTEXT = shutil.which("pdftotext") or "/opt/homebrew/bin/pdftotext"
NOTE = re.compile(r"\[(?:i\.e\.|in a |in another|previously|this |see |sic\b|continued|n\.b|probably|possibly|presumably|illegible|blank|torn|damaged|written|later|margin|space|now |rest of|remainder|end of|top of|bottom of|the |a |an |on |text |word|line|entry|deleted|crossed|interlined|struck|unclear|\?)[^\]]*\]", re.I)
NOTEWORD = re.compile(r"\d|=|\?|!|:|blank|erasure|illegible|\bsic\b|delet|torn|missing|damage|\b(the|of|to|on|this|is|at|from|by|with|appear\w*|hand|sheet|piece|corner|page|roll|written)\b", re.I)
LAT = re.compile(r"\b(et|ad|de|pro|quod|est|dicunt|curia|domini|predict\w*|ibidem|anno|regni|cum|per|in misericordia)\b", re.I)
ENG = re.compile(r"\b(the|and|of|that|which|said|to|this|is|was|they)\b", re.I)
problems = []
for url, stem, label in links:
    try:
        pdf = h.get(BASE + url, f"files/{stem}-transcript.pdf", binary=True)
    except Exception as e:
        problems.append(f"{stem}: {e}"); continue
    p = h.dir / "files" / f"{stem}-transcript.pdf"
    txt = subprocess.run([PDFTOTEXT, "-enc", "UTF-8", str(p), "-"], capture_output=True, text=True).stdout
    # drop the project boilerplate header (ends with the colour-key paragraph)
    k = txt.find("brown or blue.")
    if k >= 0:
        txt = txt[k + len("brown or blue."):]
    txt = NOTE.sub("", txt)
    txt = re.sub(r"\[([^\[\]]{0,300})\]", lambda m: "" if (NOTEWORD.search(m.group(1)) or len(m.group(1).split()) > 4) else m.group(0), txt)
    txt = re.sub(r"(?m)^\s*N\.B\..*?(?:\n\s*\n)", "", txt, flags=re.S)
    txt = re.sub(r"\(continued (?:from|on|in)[^)]*\)", "", txt)
    txt = re.sub(r"\n{3,}", "\n\n", txt).strip()
    if len(txt.split()) < 5:
        problems.append(f"{stem}: no extractable text (scanned image?)"); continue
    y = first_year(stem)
    lat, eng = len(LAT.findall(txt)), len(ENG.findall(txt))
    lang = "Latin" if lat > eng else "English"
    h.add(f"{stem}.txt", txt, language=lang, year=y,
          source=f"Dulwich Manor Court Rolls, roll {stem} ({label}), transcript", url=BASE + url)
langs = {}
for r in h.records:
    langs[r["language"]] = langs.get(r["language"], 0) + 1
print(langs)
rep = h.finish(
  method="Parsed the /courtrolls page (Joomla), downloaded every '-transcript.pdf' (1 s delay), text via pdftotext. Translations "
         "('-translation.pdf'), the introductory essay and the JPEG images were not downloaded. Removed the per-PDF project boilerplate "
         "(colour key), transcriber's bracketed notes ([i.e. ...], [in a later hand], [previously ...]), N.B. paragraphs and "
         "'(continued from Roll ...)' cross-references.",
  coverage="All %d transcripts listed on the page (the 363 PDFs = %d transcripts + %d modern translations + 1 essay); rolls 1333-1908, "
           "so only those dated 1450-1700 count. One record per transcript PDF (one roll, sometimes several courts)." % (
               len(h.records), len(links), len(re.findall(r"-translation\.pdf", page))),
  problems=problems + [
      "Year = first year in the PDF filename (date of the court/roll as given by the site); 'c. 1345' style dates ('1345-ish') taken at face value.",
      "Language assigned per text by a Latin/English function-word count (Latin up to the 1730s, English after); %s." % langs,
      "Marginal headings (misericordia, finis...) and interlinear additions are extracted inline by pdftotext; colour-coded editorial "
      "restorations (red/green) cannot be distinguished in plain text and are kept; bracketed transcriber notes (English notes, dates, glosses with '=', ?/!, blank/illegible/erasure markers, brackets over 4 words) removed by pattern; short bracketed restorations of the original text ([Curiam], [Agnes]) kept."])
print(rep["texts_total"], rep["texts_in_window"], rep["words_in_window"])
