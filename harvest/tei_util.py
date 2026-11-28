"""Shared helpers for harvest scripts: generic TEI/XML -> plain text."""
from __future__ import annotations

import re

from lxml import etree

_SKIP = {"note", "app", "teiHeader", "front", "back", "figDesc", "teiCorpus"}


def local(tag) -> str:
    return tag.split("}")[-1] if isinstance(tag, str) else ""


def xml_text(data: bytes | str) -> str:
    """Plain text of the <text> body of a TEI/XML document (fallback: whole doc, minus header)."""
    if isinstance(data, str):
        data = data.encode("utf-8")
    root = etree.fromstring(data, etree.XMLParser(recover=True, huge_tree=True))
    bodies = [el for el in root.iter() if local(el.tag) == "text"]
    if not bodies:
        bodies = [root]
    out: list[str] = []

    def walk(el):
        t = local(el.tag)
        if t == "app":
            # variant apparatus: keep only the first reading (lem, or first rdg)
            for c in el:
                if local(c.tag) in ("lem", "rdg"):
                    walk(c)
                    break
            return
        if t in _SKIP:
            return
        if el.text:
            out.append(el.text)
        for c in el:
            walk(c)
            if c.tail:
                out.append(c.tail)

    for b in bodies:
        walk(b)
    s = "".join(out)
    s = s.replace("\x00", " ")
    return re.sub(r"[ \t]+", " ", s).strip()


def xml_text_loose(data: bytes | str) -> str:
    """Whole-document text minus the TEI header (for non-TEI XML)."""
    if isinstance(data, str):
        data = data.encode("utf-8")
    root = etree.fromstring(data, etree.XMLParser(recover=True, huge_tree=True))
    out: list[str] = []

    def walk(el):
        if local(el.tag) in ("teiHeader", "note", "app"):
            return
        if el.text:
            out.append(el.text)
        for c in el:
            walk(c)
            if c.tail:
                out.append(c.tail)

    walk(root)
    return re.sub(r"\s+", " ", "".join(out)).strip()
