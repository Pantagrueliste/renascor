"""Unit tests for scripts/library_exports.py: MARC 21 (ISO 2709), MARCXML and MODS.

Standard library only. Run: python -m unittest discover -s tests -v
"""
from __future__ import annotations

import importlib.util
import json
import sys
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "scripts"))
_spec = importlib.util.spec_from_file_location("library_exports", REPO / "scripts" / "library_exports.py")
lx = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(lx)
_spec = importlib.util.spec_from_file_location("build_site", REPO / "scripts" / "build_site.py")
bs = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(bs)

MARC = "{http://www.loc.gov/MARC21/slim}"
MODS = "{http://www.loc.gov/mods/v3}"
SITE = "https://example.org/renascor/"
COUNTRIES = {"FR": {"name": "France"}, "GB-ENG": {"name": "England"}}


def entry(**fields) -> dict:
    base = {"title": "A Test Edition", "url": "https://example.org/edition/", "languages": ["Latin"],
            "encoding": "tei", "status": "active", "provenance": "submitted", "date_added": "2026-10-07",
            "document_types": ["print"]}
    base.update(fields)
    return base


def item(eid: str, e: dict):
    return eid, e, bs.derive_entry(eid, e)


def read_iso2709(data: bytes) -> list[dict]:
    """A small independent reader: [{'leader': str, 'fields': [(tag, value or (ind, [(code, v)]))]}]."""
    records = []
    for raw in data.split(lx.RT)[:-1]:
        leader = raw[:24].decode("ascii")
        assert int(leader[:5]) == len(raw) + 1, "record length"
        base = int(leader[12:17])
        directory = raw[24:base - 1]
        assert raw[base - 1:base] == lx.FT, "directory terminator"
        fields = []
        for i in range(0, len(directory), 12):
            tag = directory[i:i + 3].decode()
            length, start = int(directory[i + 3:i + 7]), int(directory[i + 7:i + 12])
            body = raw[base + start: base + start + length]
            assert body.endswith(lx.FT), tag
            body = body[:-1]
            if tag < "010":
                fields.append((tag, body.decode("utf-8")))
            else:
                ind, *subs = body.split(lx.SF)
                fields.append((tag, (ind.decode(), [(s[:1].decode(), s[1:].decode("utf-8")) for s in subs])))
        records.append({"leader": leader, "fields": fields})
    return records


def subfields(record: dict, tag: str) -> list[tuple[str, list]]:
    return [v for t, v in record["fields"] if t == tag]


class MarcTests(unittest.TestCase):
    def setUp(self):
        self.alpha = entry(title="The Alpha Letters", languages=["French", "Latin"], period="c. 1550-1600",
                           doi="10.5281/zenodo.14559525", published=2015, countries=["FR", "GB-ENG"],
                           institution="Example University", editors=["Pamela H. Smith"],
                           license="CC-BY-4.0", license_url="https://creativecommons.org/licenses/by/4.0/",
                           data_url="https://example.org/alpha.zip", data_format="tei",
                           words=1_500_000, texts=40, author="Jean Dupont", date="1550-1600",
                           document_types=["manuscript", "print"],
                           notes="Letters.\n\nSecond paragraph\x1f with a stray control character.")
        self.lost = entry(title="Lost Corpus", status="lost", period="early modern",
                          institution="Nowhere Project")
        self.deposit = entry(title="Deposit", url="https://zenodo.org/records/1", published=2020)
        self.orgs = {"alpha": [{"name": "Example University", "ror": "https://ror.org/000000000"}]}
        self.items = [item("alpha", self.alpha), item("lost", self.lost), item("deposit", self.deposit)]
        data = lx.library_files(self.items, COUNTRIES, SITE, self.orgs)
        self.files = data
        self.records = read_iso2709(data["renascor.mrc"])

    def test_two_well_formed_records(self):
        self.assertEqual(len(self.records), 3)
        for r in self.records:
            self.assertEqual(r["leader"][5:7], "na")          # new, text
            self.assertEqual(r["leader"][8:10], " a")         # Unicode
            self.assertEqual(r["leader"][20:], "4500")
            self.assertEqual(len(dict(r["fields"])["008"]), 40)

    def test_control_fields(self):
        f = dict(self.records[0]["fields"])
        self.assertEqual(f["001"], "alpha")
        self.assertEqual(f["006"][0], "m")
        self.assertEqual(f["007"][:2], "cr")
        self.assertEqual(f["008"][:6], "261007")                # date added
        self.assertEqual(f["008"][15:18], "xx ")               # place of publication not recorded
        self.assertEqual(f["008"][23], "o")                    # online
        self.assertEqual(f["008"][35:38], "fre")                # first language

    def test_website_is_an_integrating_resource(self):
        alpha, lost = self.records[0], self.records[1]
        self.assertEqual(alpha["leader"][7], "i")
        f = dict(alpha["fields"])["008"]
        self.assertEqual(f[6:15], "c20159999")                 # still updated, online since 2015
        self.assertEqual((f[18], f[21], f[34]), ("k", "w", "2"))  # continuously updated website
        self.assertEqual(dict(lost["fields"])["008"][6:15], "duuuuuuuu")

    def test_data_deposit_is_a_monograph(self):
        r = self.records[2]
        self.assertEqual(r["leader"][7], "m")
        self.assertEqual(dict(r["fields"])["008"][6:15], "s2020    ")

    def test_data_fields(self):
        r = self.records[0]
        self.assertEqual(subfields(r, "245"), [("04", [("a", "The Alpha Letters"), ("c", "Example University")])])
        self.assertEqual(subfields(r, "041"), [("0 ", [("a", "fre"), ("a", "lat")])])
        self.assertEqual(subfields(r, "043"), [("  ", [("c", "fr"), ("c", "gb-eng")])])
        self.assertEqual(subfields(r, "045"), [("2 ", [("b", "d1550"), ("b", "d1600")])])
        self.assertEqual(subfields(r, "024"), [("7 ", [("a", "10.5281/zenodo.14559525"), ("2", "doi")])])
        self.assertEqual([v[1][0][1] for v in subfields(r, "651")], ["France", "England"])
        self.assertEqual([v[1][0][1] for v in subfields(r, "655")], ["Manuscripts", "Printed works"])
        self.assertEqual(subfields(r, "710"), [("2 ", [("a", "Example University"), ("1", "https://ror.org/000000000")])])
        self.assertEqual([v for v in subfields(r, "720") if v[0] == "2 "], [])
        self.assertEqual(subfields(r, "720")[0][1][0], ("a", "Pamela H. Smith"))
        self.assertEqual(subfields(r, "534"), [("  ", [("p", "Original documents:"), ("a", "Jean Dupont"), ("c", "1550-1600")])])
        self.assertIn(("u", "https://creativecommons.org/licenses/by/4.0/"), subfields(r, "540")[0][1])
        links = {(ind, dict(s).get("u")) for ind, s in subfields(r, "856")}
        self.assertIn(("40", "https://example.org/edition/"), links)
        self.assertIn(("41", "https://example.org/alpha.zip"), links)
        self.assertIn(("42", SITE + "#alpha"), links)
        notes = [s[0][1] for _, s in subfields(r, "500")]
        self.assertEqual(notes[:2], ["Letters.", "Second paragraph with a stray control character."])
        self.assertTrue(any("1,500,000 words" in n for n in notes))

    def test_lost_resource_and_period_in_words(self):
        r = self.records[1]
        self.assertEqual(subfields(r, "245"), [("00", [("a", "Lost Corpus"), ("c", "Nowhere Project")])])
        self.assertEqual(subfields(r, "720"), [("2 ", [("a", "Nowhere Project")])])   # no ROR match
        self.assertEqual(subfields(r, "045"), [])
        self.assertEqual(subfields(r, "648"), [(" 4", [("a", "early modern")])])
        self.assertIn(("z", "No longer online: last known address."), subfields(r, "856")[0][1])

    def test_marcxml_matches_binary(self):
        root = ET.fromstring(self.files["renascor-marcxml.xml"])
        xml_records = root.findall(f"{MARC}record")
        self.assertEqual(len(xml_records), len(self.records))
        for x, b in zip(xml_records, self.records):
            self.assertEqual(x.findtext(f"{MARC}leader"), b["leader"])
            tags = [el.get("tag") for el in x if el.tag != f"{MARC}leader"]
            self.assertEqual(tags, [t for t, _ in b["fields"]])

    def test_mods(self):
        root = ET.fromstring(self.files["renascor-mods.xml"])
        self.assertEqual(root.tag, f"{MODS}modsCollection")
        mods = root.findall(f"{MODS}mods")
        self.assertEqual(len(mods), 3)
        self.assertEqual(mods[0].findtext(f"{MODS}originInfo/{MODS}issuance"), "integrating resource")
        self.assertEqual(mods[2].findtext(f"{MODS}originInfo/{MODS}issuance"), "monographic")
        self.assertEqual(mods[0].findtext(f"{MODS}name/{MODS}nameIdentifier[@type='ror']"), "https://ror.org/000000000")
        m = mods[0]
        self.assertEqual(m.findtext(f"{MODS}titleInfo/{MODS}nonSort"), "The ")
        self.assertEqual(m.findtext(f"{MODS}titleInfo/{MODS}title"), "Alpha Letters")
        self.assertEqual([t.text for t in m.iter(f"{MODS}languageTerm") if t.get("type") == "code"][:2],
                         ["fre", "lat"])
        self.assertEqual(m.find(f"{MODS}location/{MODS}url").text, "https://example.org/edition/")
        ac = m.find(f"{MODS}accessCondition")
        self.assertEqual(ac.get("{http://www.w3.org/1999/xlink}href"), "https://creativecommons.org/licenses/by/4.0/")
        self.assertEqual(m.findtext(f"{MODS}identifier[@type='doi']"), "10.5281/zenodo.14559525")
        self.assertEqual(m.findtext(f"{MODS}recordInfo/{MODS}recordIdentifier"), "alpha")

    def test_output_is_deterministic(self):
        again = lx.library_files(self.items, COUNTRIES, SITE, self.orgs)
        self.assertEqual(again, self.files)


class OrganisationTests(unittest.TestCase):
    def test_match_is_ignored_once_the_institution_text_changes(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            entries_dir = Path(tmp) / "entries"
            entries_dir.mkdir()
            org = [{"name": "Example University", "ror": "https://ror.org/000000000"}]
            (Path(tmp) / "institutions_ror.json").write_text(json.dumps({
                "same": {"institution": "Example Univ.", "organisations": org},
                "changed": {"institution": "Old text", "organisations": org}}), encoding="utf-8")
            entries = [("same.json", entry(institution="Example Univ.")),
                       ("changed.json", entry(institution="New text"))]
            self.assertEqual(bs.load_organisations(entries, entries_dir), {"same": org})

    def test_parts_drop_funders(self):
        sys.path.insert(0, str(REPO / "scripts"))
        import match_institutions as mi
        p = mi.parts("Trinity College Dublin, with the University of Aberdeen (funded by the AHRC)")
        self.assertIn("Trinity College Dublin", p)
        self.assertIn("University of Aberdeen", p)
        self.assertFalse(any("AHRC" in x for x in p))


class LanguageCodeTests(unittest.TestCase):
    def test_every_catalogue_language_has_a_code(self):
        entries = [(p.name, json.loads(p.read_text(encoding="utf-8")))
                   for p in sorted((REPO / "data" / "entries").glob("*.json"))]
        self.assertEqual(lx.unmapped_languages(entries), [])

    def test_codes_are_three_lowercase_letters(self):
        for name, code in lx.LANGUAGE_CODES.items():
            self.assertRegex(code, r"^[a-z]{3}$", name)

    def test_unknown_language_is_undetermined(self):
        self.assertEqual(lx.language_code("Klingon"), "und")


if __name__ == "__main__":
    unittest.main()
