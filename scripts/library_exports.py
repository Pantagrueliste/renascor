"""Library formats of the catalogue: MARC 21 (ISO 2709), MARCXML and MODS 3.8.

Called by build_site.py, which writes the results next to the other exports:

  docs/renascor.mrc          MARC 21 bibliographic records, UTF-8 (leader/09 'a'), ISO 2709.
  docs/renascor-marcxml.xml  the same records as a MARCXML collection (MARC21slim schema).
  docs/renascor-mods.xml     one MODS 3.8 record per resource, in a modsCollection.

Each catalogue entry becomes one record describing the online resource (the digital edition
or text collection), not the original documents. Only values stored in the entry are used;
nothing is looked up or guessed. Standard library only, so the Pages build needs nothing new.

Main choices (see docs/DECISIONS.md):
  - Leader: language material (06 'a'), minimal level (17 '7'), integrating resource (07 'i',
    a website or database updated in place) or, for a data deposit (Zenodo, DOI, Handle), a
    monograph (07 'm'); 008 takes the matching layout,
    non-ISBD (18 ' '); 006 and 007 mark an online electronic resource; 336-338 give the
    RDA content, media and carrier types.
  - 008/15-17 is 'xx ' (place of publication unknown): the entries record where the original
    documents come from, not where the edition is published. Those countries go in 043 $c
    (ISO 3166 codes) and 651.
  - Languages: MARC/ISO 639-2/B codes (008/35-37, 041) from LANGUAGE_CODES; the names in 546.
  - The period of the documents in 045 (coded years) and 648 (as recorded).
  - The institution as recorded in 245 $c; the organisations behind it, matched to ROR and
    reviewed (data/institutions_ror.json, scripts/match_institutions.py), in 710 with $1;
    an institution without a match is an uncontrolled name (720).
  - The edition's address in 856 40, its data files in 856 41, the Renascor record in 856 42.
"""
from __future__ import annotations

import re
from urllib.parse import urlsplit
import xml.etree.ElementTree as ET

# MARC Code List for Languages (= ISO 639-2/B) for every language name used in the entries.
# A name missing here is coded 'und' (undetermined) and reported by build_site.py.
LANGUAGE_CODES = {
    "Albanian": "alb", "Arabic": "ara", "Aragonese": "arg", "Armenian": "arm", "Aymara": "aym",
    "Azerbaijani": "aze", "Basque": "baq", "Belarusian": "bel", "Breton": "bre", "Bulgarian": "bul",
    "Catalan": "cat", "Church Slavonic": "chu", "Cornish": "cor", "Croatian": "hrv", "Czech": "cze",
    "Danish": "dan", "Dutch": "dut", "English": "eng", "Estonian": "est", "Finnish": "fin",
    "French": "fre", "Frisian": "fry", "Galician": "glg", "Ge'ez": "gez", "Georgian": "geo",
    "German": "ger", "Greek": "gre", "Hebrew": "heb", "Hungarian": "hun", "Icelandic": "ice",
    "Irish": "gle", "Italian": "ita", "Japanese": "jpn", "Kikongo": "kon", "Ladino": "lad",
    "Latin": "lat", "Latvian": "lav", "Lithuanian": "lit", "Macedonian": "mac", "Maltese": "mlt",
    "Mapudungun": "arn", "Muisca": "sai", "Nahuatl": "nah", "Norwegian": "nor", "Occitan": "oci",
    "Old Prussian": "bat", "Otomí": "oto", "Ottoman Turkish": "ota", "Persian": "per",
    "Polish": "pol", "Portuguese": "por", "Quechua": "que", "Romanian": "rum", "Romansh": "roh",
    "Russian": "rus", "Sardinian": "srd", "Scots": "sco", "Slovak": "slo", "Slovenian": "slv",
    "Spanish": "spa", "Swedish": "swe", "Tagalog": "tgl", "Tupi": "tup", "Ukrainian": "ukr",
    "Venetian": "roa", "Vietnamese": "vie", "Welsh": "wel", "Yiddish": "yid", "Yucatec Maya": "myn",
    "Zapotec": "zap",
}

DOCUMENT_GENRES = {"manuscript": "Manuscripts", "print": "Printed works", "inscription": "Inscriptions"}
ENCODING_LABELS = {"tei": "TEI XML", "xml": "XML", "json": "JSON", "html": "HTML",
                   "plain-text": "plain text", "wikitext": "wikitext", "markdown": "Markdown",
                   "other": "another format"}
STATUS_NOTES = {
    "active": "online and maintained",
    "archived": "still online but no longer maintained",
    "discontinued": "no longer online; the texts can be recovered from an archived copy or a data deposit",
    "lost": "no longer online; the address given is the last known one",
}
ENGLISH_ARTICLES = re.compile(r"^(?:The|A|An) (?=\S)")

MARC_NS = "http://www.loc.gov/MARC21/slim"
MARC_XSD = "http://www.loc.gov/standards/marcxml/schema/MARC21slim.xsd"
MODS_NS = "http://www.loc.gov/mods/v3"
MODS_XSD = "http://www.loc.gov/standards/mods/v3/mods-3-8.xsd"
XSI_NS = "http://www.w3.org/2001/XMLSchema-instance"
XLINK_NS = "http://www.w3.org/1999/xlink"
XML_NS = "http://www.w3.org/XML/1998/namespace"

FT, SF, RT = b"\x1e", b"\x1f", b"\x1d"          # field, subfield and record terminators
CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


def clean(value) -> str:
    """One line of text: control characters removed (they would break MARC and XML), spaces collapsed."""
    return " ".join(CONTROL.sub(" ", str(value)).replace(" ", " ").split())


def language_code(name: str) -> str:
    return LANGUAGE_CODES.get(name, "und")


def unmapped_languages(entries) -> list[str]:
    return sorted({l for _, e in entries for l in e.get("languages", []) if l not in LANGUAGE_CODES})


def fmt_int(n: int) -> str:
    return f"{n:,}"


def size_note(entry: dict) -> str | None:
    texts, words = entry.get("texts"), entry.get("words")
    parts = []
    if isinstance(texts, int) and not isinstance(texts, bool):
        parts.append(f"{fmt_int(texts)} text{'' if texts == 1 else 's'}")
    if isinstance(words, int) and not isinstance(words, bool):
        parts.append(f"{fmt_int(words)} word{'' if words == 1 else 's'}")
    if not parts:
        return None
    return (f"Size recorded in Renascor: {' and '.join(parts)} dated 1450–1700 "
            "(counted before duplicates were removed).")


def years_active_note(entry: dict) -> str | None:
    ya = entry.get("years_active")
    if not ya:
        return None
    end = ya.get("end")
    if end == "ongoing":
        return f"Project active since {ya['start']}."
    if end:
        return f"Project active {ya['start']}–{end}."
    return f"Project started in {ya['start']}."


def format_note(entry: dict) -> str:
    text = f"Texts published as {ENCODING_LABELS.get(entry['encoding'], entry['encoding'])}"
    if entry.get("data_url"):
        formats = entry.get("data_formats") or [entry["data_format"]]
        text += "; files available for download as " + ", ".join(ENCODING_LABELS.get(f, f) for f in formats)
    return text + "."


def general_notes(entry: dict, notes_display: str) -> list[str]:
    """500 notes / MODS notes, in this order: the entry's notes, status, size, project dates, spelling."""
    notes = [clean(p) for p in re.split(r"\n\s*\n", notes_display or "") if clean(p)]
    notes.append(f"Status in Renascor: {entry['status']} ({STATUS_NOTES.get(entry['status'], '')}).")
    for extra in (size_note(entry), years_active_note(entry)):
        if extra:
            notes.append(extra)
    if entry.get("modernised"):
        notes.append("Texts given with regularised spelling.")
    return notes


def nonfiling(title: str) -> int:
    """Characters to skip when filing: an initial English article ('The ', 'A ', 'An '), as on the site."""
    m = ENGLISH_ARTICLES.match(title)
    return len(m.group(0)) if m else 0


# --- MARC 21 ------------------------------------------------------------------------------

# Hosts of fixed data deposits: a resource found there is a release published once (a
# monograph); anything else is a website or database updated in place (an integrating resource).
DEPOSIT_HOSTS = {"zenodo.org", "doi.org", "dx.doi.org", "hdl.handle.net", "figshare.com", "osf.io"}


def is_integrating(entry: dict) -> bool:
    host = (urlsplit(entry["url"]).hostname or "").lower()
    host = host[4:] if host.startswith("www.") else host
    return host not in DEPOSIT_HOSTS


def field_008(entry: dict, lang: str) -> str:
    entered = entry["date_added"].replace("-", "")[2:8]
    if is_integrating(entry):
        # Continuing resources: 'c' still updated / 'd' no longer updated, from the first year online
        # when known; 18 'k' continuously updated (active only); 21 'w' updating website;
        # 23 'o' online; 29 not a conference; 34 '2' integrated entry.
        active = entry["status"] == "active"
        start = f"{entry['published']:04d}" if entry.get("published") else "uuuu"
        dates = ("c" + start + "9999") if active else ("d" + start + "uuuu")
        value = (entered + dates + "xx " + ("k" if active else "|") + "|" + " " + "w" + " " + "o" + " "
                 + "   " + " " + "0" + "   " + "|" + "2" + lang + " " + "d")
        assert len(value) == 40, value
        return value
    if entry.get("published"):
        dates = f"s{entry['published']:04d}    "
    else:
        dates = "nuuuuuuuu"
    # 15-17 place unknown; 18-34 books: 23 'o' online, 29-31 not a conference, festschrift or index,
    # 33-34 literary form and biography not coded; 38 not modified; 39 'd' other cataloguing source.
    value = entered + dates + "xx " + "    " + " " + "o" + "    " + " " + "000" + " " + "||" + lang + " " + "d"
    assert len(value) == 40, value
    return value


def marc_record(eid: str, entry: dict, derived: dict, countries: dict | None, site_url: str,
                orgs: list[dict] | None = None) -> dict:
    """-> {'leader': str (record length and base address left at zero), 'fields': [...]}.

    A control field is (tag, value); a data field is (tag, ind1, ind2, [(code, value), ...]).
    """
    langs = [language_code(l) for l in entry["languages"]]
    title = clean(entry["title"])
    period = derived.get("period")
    f = [("001", eid),
         ("006", "m     o  d        "),
         ("007", "cr |||||||||||"),
         ("008", field_008(entry, langs[0]))]
    if entry.get("doi"):
        f.append(("024", "7", " ", [("a", entry["doi"]), ("2", "doi")]))
    if len(langs) > 1:
        f.append(("041", "0", " ", [("a", c) for c in dict.fromkeys(langs)]))
    if entry.get("countries"):
        f.append(("043", " ", " ", [("c", c.lower()) for c in entry["countries"]]))
    if period and period.get("start") is not None:
        if period["start"] == period["end"]:
            f.append(("045", "0", " ", [("b", f"d{period['start']:04d}")]))
        else:
            f.append(("045", "2", " ", [("b", f"d{period['start']:04d}"), ("b", f"d{period['end']:04d}")]))
    t245 = [("a", title)]
    if entry.get("institution"):
        t245.append(("c", clean(entry["institution"])))    # responsibility, as recorded
    f.append(("245", "0", str(nonfiling(title)), t245))
    if entry.get("published"):
        f.append(("264", " ", "1", [("c", str(entry["published"]))]))
    f.append(("300", " ", " ", [("a", "1 online resource")]))
    f.append(("336", " ", " ", [("a", "text"), ("b", "txt"), ("2", "rdacontent")]))
    f.append(("337", " ", " ", [("a", "computer"), ("b", "c"), ("2", "rdamedia")]))
    f.append(("338", " ", " ", [("a", "online resource"), ("b", "cr"), ("2", "rdacarrier")]))
    for note in general_notes(entry, derived.get("notes_display", "")):
        f.append(("500", " ", " ", [("a", note)]))
    f.append(("516", " ", " ", [("a", format_note(entry))]))
    if entry.get("region"):
        f.append(("522", " ", " ", [("a", clean(entry["region"]))]))
    if entry.get("author") or entry.get("date"):
        sub = [("p", "Original documents:")]
        if entry.get("author"):
            sub.append(("a", clean(entry["author"])))
        if entry.get("date"):
            sub.append(("c", clean(entry["date"])))
        f.append(("534", " ", " ", sub))
    f.append(("538", " ", " ", [("a", "Mode of access: World Wide Web.")]))
    if entry.get("license"):
        sub = [("a", clean(entry["license"]))]
        if entry.get("license_url"):
            sub.append(("u", entry["license_url"]))
        f.append(("540", " ", " ", sub))
    if entry.get("license_note"):
        f.append(("540", " ", " ", [("a", clean(entry["license_note"]))]))
    f.append(("546", " ", " ", [("a", "; ".join(entry["languages"]) + ".")]))
    if period:
        f.append(("648", " ", "4", [("a", clean(period["label"]))]))
    for code in entry.get("countries") or []:
        name = (countries or {}).get(code, {}).get("name", code)
        f.append(("651", " ", "4", [("a", name)]))
    for t in entry.get("document_types", []):
        f.append(("655", " ", "4", [("a", DOCUMENT_GENRES.get(t, t))]))
    for org in orgs or []:                                 # standard names, with ROR identifiers
        f.append(("710", "2", " ", [("a", org["name"]), ("1", org["ror"])]))
    if entry.get("institution") and not orgs:              # no match: the text, as an uncontrolled name
        f.append(("720", "2", " ", [("a", clean(entry["institution"]))]))
    for name in entry.get("editors") or []:
        f.append(("720", "1", " ", [("a", clean(name)), ("e", "editor"), ("4", "edt")]))
    sub = [("u", entry["url"])]
    if entry["status"] == "lost":
        sub.append(("z", "No longer online: last known address."))
    f.append(("856", "4", "0", sub))
    if entry.get("doi"):
        f.append(("856", "4", "0", [("u", "https://doi.org/" + entry["doi"]), ("z", "DOI")]))
    if entry.get("data_url"):
        f.append(("856", "4", "1", [("3", "Text files (" + ENCODING_LABELS.get(entry["data_format"], entry["data_format"]) + ")"),
                                    ("u", entry["data_url"])]))
    if entry.get("api_url"):
        f.append(("856", "4", "2", [("3", "API documentation"), ("u", entry["api_url"])]))
    f.append(("856", "4", "2", [("3", "Renascor catalogue record"), ("u", f"{site_url}#{eid}")]))
    # Leader: new, language material, integrating resource or monograph, UCS/Unicode, minimal, non-ISBD.
    level = "i" if is_integrating(entry) else "m"
    return {"leader": f"00000na{level} a22000007  4500", "fields": f}


def iso2709(record: dict) -> bytes:
    """One record in ISO 2709 (MARC 21 transmission format), UTF-8."""
    directory, data = b"", b""
    for field in record["fields"]:
        tag = field[0]
        if len(field) == 2:
            body = CONTROL.sub(" ", field[1]).encode("utf-8") + FT     # fixed positions: keep spaces
        else:
            _, i1, i2, subfields = field
            body = (i1 + i2).encode("ascii")
            body += b"".join(SF + code.encode("ascii") + clean(v).encode("utf-8") for code, v in subfields)
            body += FT
        if len(body) > 9999:
            raise ValueError(f"MARC field {tag} of record {record['fields'][0][1]} is over 9,999 bytes")
        directory += f"{tag}{len(body):04d}{len(data):05d}".encode("ascii")
        data += body
    base = 24 + len(directory) + 1
    length = base + len(data) + 1
    if length > 99999:
        raise ValueError(f"MARC record {record['fields'][0][1]} is over 99,999 bytes")
    leader = f"{length:05d}" + record["leader"][5:12] + f"{base:05d}" + record["leader"][17:]
    return leader.encode("ascii") + directory + FT + data + RT


def marc_text(records: list[dict]) -> bytes:
    return b"".join(iso2709(r) for r in records)


def xml_text(root: ET.Element) -> str:
    ET.indent(root, space=" ")
    return '<?xml version="1.0" encoding="UTF-8"?>\n' + ET.tostring(root, encoding="unicode") + "\n"


def marcxml_text(records: list[dict]) -> str:
    ET.register_namespace("marc", MARC_NS)
    ET.register_namespace("xsi", XSI_NS)
    q = lambda n: f"{{{MARC_NS}}}{n}"  # noqa: E731
    root = ET.Element(q("collection"), {f"{{{XSI_NS}}}schemaLocation": f"{MARC_NS} {MARC_XSD}"})
    for r in records:
        rec = ET.SubElement(root, q("record"))
        leader = iso2709(r)[:24].decode("ascii")
        ET.SubElement(rec, q("leader")).text = leader
        for field in r["fields"]:
            if len(field) == 2:
                ET.SubElement(rec, q("controlfield"), {"tag": field[0]}).text = CONTROL.sub(" ", field[1])
            else:
                tag, i1, i2, subfields = field
                df = ET.SubElement(rec, q("datafield"), {"tag": tag, "ind1": i1, "ind2": i2})
                for code, v in subfields:
                    ET.SubElement(df, q("subfield"), {"code": code}).text = clean(v)
    return xml_text(root)


# --- MODS 3.8 -----------------------------------------------------------------------------

def mods_record(parent: ET.Element, eid: str, entry: dict, derived: dict, countries: dict | None,
                site_url: str, orgs: list[dict] | None = None) -> None:
    q = lambda n: f"{{{MODS_NS}}}{n}"  # noqa: E731

    def sub(el, name, text=None, **attrs):
        node = ET.SubElement(el, q(name), attrs)
        if text is not None:
            node.text = clean(text)
        return node

    m = sub(parent, "mods", version="3.8")
    title = clean(entry["title"])
    ti = sub(m, "titleInfo")
    n = nonfiling(title)
    if n:
        ns = sub(ti, "nonSort", title[:n])
        ns.text = title[:n]                                # keep the trailing space
        ns.set(f"{{{XML_NS}}}space", "preserve")
    sub(ti, "title", title[n:])
    for org in orgs or []:
        nm = sub(m, "name", type="corporate")
        sub(nm, "namePart", org["name"])
        sub(nm, "nameIdentifier", org["ror"], type="ror")
    if entry.get("institution") and not orgs:
        sub(sub(m, "name", type="corporate"), "namePart", entry["institution"])
    for name in entry.get("editors") or []:
        nm = sub(m, "name", type="personal")
        sub(nm, "namePart", name)
        role = sub(nm, "role")
        sub(role, "roleTerm", "edt", type="code", authority="marcrelator")
        sub(role, "roleTerm", "editor", type="text", authority="marcrelator")
    sub(m, "typeOfResource", "text")
    for t in entry.get("document_types", []):
        sub(m, "genre", DOCUMENT_GENRES.get(t, t))
    oi = sub(m, "originInfo", eventType="publication")
    if entry.get("published"):
        sub(oi, "dateIssued", str(entry["published"]), encoding="w3cdtf", keyDate="yes")
    sub(oi, "issuance", "integrating resource" if is_integrating(entry) else "monographic")
    for name in entry["languages"]:
        lang = sub(m, "language")
        sub(lang, "languageTerm", language_code(name), type="code", authority="iso639-2b")
        sub(lang, "languageTerm", name, type="text")
    pd = sub(m, "physicalDescription")
    sub(pd, "form", "electronic", authority="marcform")
    sub(pd, "extent", "1 online resource")
    if entry.get("institution"):
        sub(m, "note", entry["institution"], type="statement of responsibility")
    for note in general_notes(entry, derived.get("notes_display", "")):
        sub(m, "note", note)
    sub(m, "note", format_note(entry), type="system details")
    if entry.get("region"):
        sub(m, "note", entry["region"], type="geographic coverage")
    sub(m, "note", "; ".join(entry["languages"]) + ".", type="language")
    period = derived.get("period")
    if period:
        s = sub(m, "subject")
        if period.get("start") is not None:
            if period["start"] == period["end"]:
                sub(s, "temporal", f"{period['start']:04d}", encoding="w3cdtf")
            else:
                sub(s, "temporal", f"{period['start']:04d}", encoding="w3cdtf", point="start")
                sub(s, "temporal", f"{period['end']:04d}", encoding="w3cdtf", point="end")
        sub(sub(m, "subject"), "temporal", period["label"])
    for code in entry.get("countries") or []:
        s = sub(m, "subject")
        sub(s, "geographic", (countries or {}).get(code, {}).get("name", code))
        sub(s, "geographicCode", code, authority="iso3166")
    if entry.get("author") or entry.get("date"):
        orig = sub(m, "relatedItem", type="original")
        if entry.get("author"):
            sub(sub(orig, "name"), "namePart", entry["author"])
        if entry.get("date"):
            sub(sub(orig, "originInfo"), "dateCreated", entry["date"])
    if entry.get("doi"):
        sub(m, "identifier", entry["doi"], type="doi")
    loc = sub(m, "location")
    url_note = {"note": "No longer online: last known address."} if entry["status"] == "lost" else {}
    sub(loc, "url", entry["url"], usage="primary", access="object in context", **url_note)
    if entry.get("data_url"):
        sub(loc, "url", entry["data_url"], access="raw object",
            displayLabel="Text files (" + ENCODING_LABELS.get(entry["data_format"], entry["data_format"]) + ")")
    if entry.get("api_url"):
        sub(loc, "url", entry["api_url"], displayLabel="API documentation")
    sub(loc, "url", f"{site_url}#{eid}", displayLabel="Renascor catalogue record")
    if entry.get("license"):
        text = clean(entry["license"])
        if entry.get("license_note"):
            text += ". " + clean(entry["license_note"])
        ac = sub(m, "accessCondition", text, type="use and reproduction")
        if entry.get("license_url"):
            ac.set(f"{{{XLINK_NS}}}href", entry["license_url"])
    ri = sub(m, "recordInfo")
    sub(ri, "recordContentSource", "Renascor")
    sub(ri, "recordCreationDate", entry["date_added"], encoding="w3cdtf")
    sub(ri, "recordIdentifier", eid, source="Renascor")
    sub(ri, "recordOrigin", "Generated from the Renascor catalogue entry.")
    loc_cat = sub(ri, "languageOfCataloging")
    sub(loc_cat, "languageTerm", "eng", type="code", authority="iso639-2b")


def mods_text(items, countries: dict | None, site_url: str, organisations: dict | None = None) -> str:
    """items: [(eid, entry, derived), ...] in the order wanted."""
    ET.register_namespace("mods", MODS_NS)
    ET.register_namespace("xsi", XSI_NS)
    ET.register_namespace("xlink", XLINK_NS)
    root = ET.Element(f"{{{MODS_NS}}}modsCollection", {f"{{{XSI_NS}}}schemaLocation": f"{MODS_NS} {MODS_XSD}"})
    for eid, entry, derived in items:
        mods_record(root, eid, entry, derived, countries, site_url, (organisations or {}).get(eid))
    return xml_text(root)


def library_files(items, countries: dict | None, site_url: str,
                  organisations: dict | None = None) -> dict[str, bytes]:
    """{file name: bytes} for the three library exports. items: [(eid, entry, derived), ...];
    organisations: {eid: [{'name', 'ror'}, ...]}, the reviewed ROR matches of the institution."""
    organisations = organisations or {}
    records = [marc_record(eid, e, d, countries, site_url, organisations.get(eid)) for eid, e, d in items]
    return {
        "renascor.mrc": marc_text(records),
        "renascor-marcxml.xml": marcxml_text(records).encode("utf-8"),
        "renascor-mods.xml": mods_text(items, countries, site_url, organisations).encode("utf-8"),
    }
