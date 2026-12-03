import os as _os
HARVEST_DIR = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
import sys, io, re, tarfile
sys.path.insert(0, HARVEST_DIR)
from hlib import Harvest
# Digging into Early Colonial Mexico (Lancaster University; Patricia Murrieta-Flores, Diego Jiménez-Badillo,
# Bruno Martins). DECM_Corpus/DECM_Machine_Ready_Corpus in patymurrieta/Digging-into-Early-Colonial-Mexico:
# 14 plain-text files, one per volume of the printed editions of the Relaciones Geográficas (Acuña, 10 volumes;
# De la Garza, 2 volumes), plus the Suma de Visitas de Pueblos (Del Paso y Troncoso, 1905) and the royal
# Instrucción of 1577. Each file starts with a block of catalogue data closed by a line '***'.
# The headings inside the volumes do not mark the individual relaciones in a uniform way and the metadata
# spreadsheet describes volumes only, so one record per file. The annotated JSON/TSV versions are not used.
REPO = "patymurrieta/Digging-into-Early-Colonial-Mexico"
DIR = "DECM_Corpus/DECM_Machine_Ready_Corpus"
h = Harvest("digging-into-early-colonial-mexico")
tb = h.get(f"https://codeload.github.com/{REPO}/tar.gz/master", "files/decm-master.tar.gz", binary=True)
tf = tarfile.open(fileobj=io.BytesIO(tb))
n = 0
for m in sorted(tf.getmembers(), key=lambda m: m.name):
    if f"/{DIR}/" not in m.name or not m.name.endswith(".txt"):
        continue
    fn = m.name.rsplit("/", 1)[1]
    t = tf.extractfile(m).read().decode("utf-8-sig").replace("\r", "").replace("﻿", "")
    head, sep, body = t.partition("***")
    if not sep or "dc." not in head:
        raise SystemExit(f"unexpected file start: {fn}")
    if fn.startswith("14_"):
        # Suma de Visitas: drop the 1905 title page, the editor's footnotes (between #### marks) and his index
        body = body[body.index("---------- page 1 ----------"):]
        body = body[:body.index("INDICE ALFABETICO DEL TOMO I.")]
        body = re.sub(r"####.*?####", " ", body, flags=re.S)
        year = 1548
    elif "Instrucc" in fn:
        year = 1577
    else:
        year = 1580
    body = re.sub(r"(?mi)^-{5,}(?: *page \d+ *-{5,})? *$", "", body)  # page marks of the printed edition
    body = re.sub(r"\n{3,}", "\n\n", body).strip()
    h.add(fn, body, language="Spanish", year=year, source="Digging into Early Colonial Mexico: DECM Machine Ready Corpus",
          url=f"https://github.com/{REPO}/tree/master/{DIR}")
    n += 1
print(h.finish(
    method="GitHub tarball (codeload) of the project's repository, master branch: the plain-text files of the machine-ready corpus. "
           "The catalogue block at the head of each file and the page marks are removed; in the Suma de Visitas the 1905 title page, "
           "the editor's footnotes and his index are removed too.",
    coverage=f"{n} files, all of the machine-ready corpus: 12 volumes of Relaciones Geográficas, the Suma de Visitas de Pueblos and the Instrucción.",
    problems=["One record per file (a whole printed volume): the individual relaciones are not marked in a uniform way and could not be split reliably.",
              "Years are nominal: 1580 for the volumes of Relaciones (answers written 1579-1585, with a few earlier pieces), 1577 for the Instrucción, 1548 for the Suma de Visitas (c. 1548-1550).",
              "The Relaciones follow the modern printed editions, with regularised spelling; the Suma de Visitas keeps the old spelling.",
              "Short headings and summaries supplied by the modern editors remain in the text."]))
