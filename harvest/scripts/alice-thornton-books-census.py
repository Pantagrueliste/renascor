"""Census of Alice Thornton's Books: words of the semi-diplomatic (SD) text.

Usage: python3 alice-thornton-books-census.py <alice-thornton-edition.tar.gz>
Reads texts/*/*.xml (the four books) and keeps what the edition's SD view shows
(text-viewer2.scss, .view-semidip): in <choice> the <abbr>/<sic>/<orig> member
(expan/corr/reg are hidden in SD); <supplied reason="mod"> (modernisation) is dropped,
and so is <supplied reason="omitted"> (editor's restoration of words Thornton left
out); <surplus>, <del>, <add>, and <w>/<pc> content (not @norm) are kept. Front and
back matter (Thornton's title pages, prefaces, prayers, indexes) are counted; XML
comments, <teiHeader> and <figure> (editorial image captions) are excluded. <note>
inside <text> are all Thornton's marginalia (@resp="#awt1", @place margin) and are
counted; --no-notes leaves them out. Words broken at <lb break="no"/> are rejoined.
"""
import json, re, sys, tarfile
import xml.etree.ElementTree as ET

NS = "{http://www.tei-c.org/ns/1.0}"
WORD = re.compile(r"[^\W\d_]+(?:['’][^\W\d_]+)*")
L = r"[^\W\d_]"
DROP = {"teiHeader", "figure", "expan", "corr", "reg"}


def walk(el, out, notes):
    tag = el.tag.replace(NS, "")
    if tag in DROP or (tag == "note" and not notes):
        return
    if tag == "supplied" and el.get("reason", "").strip() in ("mod", "omitted"):
        return
    if tag == "lb":
        out.append("\x01" if el.get("break") == "no" else "\n")
    out.append(el.text or "")
    for c in el:
        walk(c, out, notes)
        out.append(c.tail or "")


def sd_text(data, notes=True):
    """The counted semi-diplomatic text of one book, as plain text."""
    root = ET.fromstring(data)          # ElementTree drops XML comments
    out = []
    for t in root.iter(NS + "text"):
        walk(t, out, notes)
    s = "".join(out)
    s = re.sub(r"-?\s*\x01\s*-?", "", s)              # word broken over a line
    s = re.sub(rf"(?<={L})--(?={L})", "", s)          # doubled break hyphen
    s = "\n".join(re.sub(r"[ \t]+", " ", l).strip() for l in s.split("\n"))
    return re.sub(r"\n{3,}", "\n\n", s).strip()


def books(tar_path, notes=True):
    """Yield (tar member name, counted text) for the four books."""
    with tarfile.open(tar_path) as tf:
        for m in sorted(tf.getmembers(), key=lambda m: m.name):
            if "/texts/" in m.name and m.name.endswith(".xml"):
                yield m.name, sd_text(tf.extractfile(m).read(), notes)


def main(tar_path, notes=True):
    per_file = {name.split("/texts/")[1]: len(WORD.findall(s)) for name, s in books(tar_path, notes)}
    print(json.dumps({"texts": len(per_file), "words": sum(per_file.values()),
                      "marginal_notes_counted": notes, "per_file": per_file}, indent=1))


if __name__ == "__main__":
    main(sys.argv[1], "--no-notes" not in sys.argv[2:])
