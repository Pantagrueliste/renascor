"""Submission and discovery metadata must survive conversion into public records."""
import json
import tempfile
import unittest
from pathlib import Path

import jsonschema

from scripts import discover, issue_to_entry
from scripts.languages import catalogue_languages

SCHEMA = json.loads((Path(__file__).resolve().parents[1] / "schema/entry.schema.json").read_text())


class EntryIngestTests(unittest.TestCase):
    def test_form_doi_normalization_and_language_categories(self):
        body = """### Project name
Letters

### URL
https://example.org/letters

### Language(s)
Latin, Ancient Greek, Modern Greek, Multilingual, Romance (other)

### Document type(s)
Manuscripts (handwritten originals and archival documents and letters), Printed works (books and pamphlets and broadsides)

### Collection DOI
https://doi.org/10.5281/zenodo.14559525
"""
        entry = issue_to_entry.fields_to_entry(issue_to_entry.parse_issue_body(body))
        self.assertEqual(entry["doi"], "10.5281/zenodo.14559525")
        self.assertEqual(entry["languages"], ["Latin", "Greek"])
        self.assertEqual(entry["document_types"], ["manuscript", "print"])
        jsonschema.validate(entry, SCHEMA)
        for value in ["10.5281/zenodo.14559525", "DOI: 10.5281/zenodo.14559525",
                      "http://dx.doi.org/10.5281/zenodo.14559525"]:
            entry = issue_to_entry.fields_to_entry({"collection doi": value})
            self.assertEqual(entry["doi"], "10.5281/zenodo.14559525")

    def test_form_editors_and_publication_year(self):
        body = """### Project name
Letters

### URL
https://example.org/letters

### Language(s)
Latin

### Document type(s)
Inscriptions (monuments and gravestones and buildings and objects)

### Editors
Pamela H. Smith; Clément Godbarge;

### Year first published online
2020
"""
        entry = issue_to_entry.fields_to_entry(issue_to_entry.parse_issue_body(body))
        self.assertEqual(entry["editors"], ["Pamela H. Smith", "Clément Godbarge"])
        self.assertEqual(entry["published"], 2020)
        jsonschema.validate(entry, SCHEMA)
        self.assertNotIn("published", issue_to_entry.fields_to_entry({"year first published online": "c. 2020"}))

    def test_discovery_preserves_identifiers_rights_and_access_metadata(self):
        candidate = {"title": "Letters", "url": "https://example.org/letters", "languages": ["Modern Greek"],
                     "encoding": "tei", "doi": "10.5281/zenodo.14559525", "texts": 10,
                     "data_url": "https://example.org/data", "data_format": "tei", "data_formats": ["tei", "plain-text"],
                     "api_url": "https://example.org/api", "license": "CC-BY-4.0",
                     "license_url": "https://example.org/terms", "license_note": "Texts only.",
                     "document_types": ["manuscript"]}
        entry = discover.candidate_to_entry(candidate)
        for key in ["doi", "texts", "data_formats", "api_url", "license", "license_url", "license_note", "document_types"]:
            self.assertEqual(entry[key], candidate[key])
        self.assertEqual(entry["languages"], ["Greek"])
        jsonschema.validate(entry, SCHEMA)

    def test_an_entry_without_document_types_is_invalid(self):
        # "Type not recorded" must not appear on the site: every record says what its documents are
        entry = discover.candidate_to_entry({"title": "Letters", "url": "https://example.org", "languages": ["Latin"]})
        with self.assertRaises(jsonschema.ValidationError):
            jsonschema.validate(entry, SCHEMA)
        self.assertNotIn("document_types", issue_to_entry.fields_to_entry({"project name": "Letters"}))

    def test_invalid_doi_and_retired_language_labels_are_rejected(self):
        entry = discover.candidate_to_entry({"title": "Letters", "url": "https://example.org", "languages": ["Latin"],
                                             "document_types": ["print"]})
        for value in ["https://doi.org/10.5281/zenodo.1", "10.5281/contains spaces", "not-a-doi"]:
            with self.assertRaises(jsonschema.ValidationError):
                jsonschema.validate(dict(entry, doi=value), SCHEMA)
        for label in ["Ancient Greek", "Modern Greek", "Multilingual", "Romance", "Romance (other)",
                      "Middle English", "Middle Low German", "Middle Dutch"]:
            with self.assertRaises(jsonschema.ValidationError):
                jsonschema.validate(dict(entry, languages=[label]), SCHEMA)
        self.assertEqual(catalogue_languages(["Greek", "Modern Greek", "Romance", "Latin"]), ["Greek", "Latin"])
        self.assertEqual(catalogue_languages(["German", "Middle Low German", "Low German", "Middle Dutch"]),
                         ["German", "Dutch"])

    def test_only_active_rejections_block_discovery(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "rejected.json"
            active = {"title": "Subscription collection", "url": "https://example.org", "reason": "Paid access."}
            path.write_text(json.dumps({"rejected": [active], "review_pending": [{"title": "Overlapping texts"}]}))
            self.assertEqual(discover.load_rejected(path), [active])
