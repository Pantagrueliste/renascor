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


def tidy(s):
    """Plain-text layout for staging: trim lines, collapse blank runs (token-neutral)."""
    s = "\n".join(re.sub(r"[ \t]+", " ", l).strip() for l in s.split("\n"))
    return re.sub(r"\n{3,}", "\n\n", s).strip()


def poems(tar_path):
    """Yield (tar member name, counted text) for each poem; the template is skipped."""
    with tarfile.open(tar_path) as tf:
        for m in sorted(tf.getmembers(), key=lambda m: m.name):
            if "/pulter-poems/" not in m.name or not m.name.endswith(".xml"):
                continue
            if m.name.rsplit("/", 1)[1].startswith("_"):   # _pulter_000.xml: encoding template
                continue
            root = ET.fromstring(tf.extractfile(m).read())  # ElementTree drops comments
            out = []
            for t in root.iter(NS + "text"):
                text_of(t, out)
            yield m.name, tidy(re.sub(r"PG#|\bCATCHWORD\b", " ", "".join(out)).replace("^", ""))


def main(tar_path):
    per_file = {name.rsplit("/", 1)[1]: len(WORD.findall(s)) for name, s in poems(tar_path)}
    print(json.dumps({"texts": len(per_file), "words": sum(per_file.values()),
                      "excluded": ["_pulter_000.xml"], "per_file": per_file},
                     ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main(sys.argv[1])
