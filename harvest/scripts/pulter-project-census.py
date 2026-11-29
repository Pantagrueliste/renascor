"""Census of the Pulter Project: words of the manuscript transcription (wit #ft).

Usage: python3 pulter-project-census.py <pulter-master.tar.gz>
Reads pulter-poems/*.xml from the harvested tarball, skipping the encoding template
_pulter_000.xml. In each <app> only the reading with wit="#ft" is kept (apps without
an #ft reading, i.e. modernised-only lines and headnotes, are dropped). XML comments,
<note>, <teiHeader>, <front>, <back> are excluded. The caret '^' used as an insertion
mark inside words is removed so that 'be^avteous' counts as one word, and the
encoders' placeholders left in <fw> ('PG#' for an unread page number, 'CATCHWORD')
are dropped.
"""
import json, re, sys, tarfile
import xml.etree.ElementTree as ET

NS = "{http://www.tei-c.org/ns/1.0}"
WORD = re.compile(r"[^\W\d_]+(?:['’][^\W\d_]+)*")
SKIP = {"note", "teiHeader", "front", "back", "figDesc"}


def text_of(el, out):
    tag = el.tag.replace(NS, "") if isinstance(el.tag, str) else ""
    if tag in SKIP:
        return
    if tag == "app":
        for c in el:
            if c.get("wit", "").lstrip("#") == "ft":
                text_of(c, out)
        return
    out.append(el.text or "")
    for c in el:
        text_of(c, out)
        out.append(c.tail or "")


def main(tar_path):
    texts = words = 0
    per_file, excluded = {}, []
    with tarfile.open(tar_path) as tf:
        for m in sorted(tf.getmembers(), key=lambda m: m.name):
            if "/pulter-poems/" not in m.name or not m.name.endswith(".xml"):
                continue
            name = m.name.rsplit("/", 1)[1]
            if name.startswith("_"):          # _pulter_000.xml: encoding template
                excluded.append(name)
                continue
            root = ET.fromstring(tf.extractfile(m).read())  # ElementTree drops comments
            out = []
            for t in root.iter(NS + "text"):
                text_of(t, out)
            s = re.sub(r"PG#|\bCATCHWORD\b", " ", "".join(out)).replace("^", "")
            n = len(WORD.findall(s))
            per_file[name] = n
            texts += 1
            words += n
    print(json.dumps({"texts": texts, "words": words, "excluded": excluded,
                      "per_file": per_file}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main(sys.argv[1])
