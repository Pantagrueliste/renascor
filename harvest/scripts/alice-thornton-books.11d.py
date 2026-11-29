"""Stage the Alice Thornton census (alice-thornton-books-census.py) as harvest batch renascor_2026-11d.

Run: RQ_HARVEST_TAG=renascor_2026-11d RQ_ROOT=<RQ> python3 alice-thornton-books.11d.py
Reads the 2026-11b tarball and staging (filenames, year, source, url); no network.
"""
import importlib.util, json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from hlib import Harvest, RQ
spec = importlib.util.spec_from_file_location("census", os.path.join(HERE, "alice-thornton-books-census.py"))
census = importlib.util.module_from_spec(spec); spec.loader.exec_module(census)

OLD = RQ / "data" / "raw" / "renascor_2026-11b" / "alice-thornton-books"
old = {r["filename"]: r for r in map(json.loads, open(OLD / "staging.jsonl", encoding="utf-8"))}
h = Harvest("alice-thornton-books")
for name, text in census.books(OLD / "files" / "alice-thornton-edition.tar.gz"):
    o = old[name]
    h.add(name, text, language=o["language"], year=o["year"], source=o["source"], url=o["origin"])
print(h.finish(
    method="Plain text of the semi-diplomatic version of each book, as counted by "
           "harvest/scripts/alice-thornton-books-census.py from the 2026-11b tarball of the 'edition' branch of "
           "kingsdigitallab/alice-thornton (texts/*/*.xml): <abbr>/<sic> kept, <expan>/<corr>, <supplied reason='mod'|"
           "'omitted'> dropped (as the edition's SD view does); XML comments, header, image captions and standOff "
           "endnotes excluded; front/back matter (title pages, prayers, Thornton's indexes, later additions) and "
           "Thornton's own marginal notes (@resp='#awt1') included; words broken at <lb break='no'/> rejoined.",
    coverage="All four books (Book of Remembrances, Books 1-3).",
    problems=["Year = first date in each TEI header (as in renascor_2026-11b).",
              "Supersedes renascor_2026-11b/alice-thornton-books, which took in XML comments and both members of the "
              "choice pairs and skipped front/back matter and Thornton's marginal notes."]))
