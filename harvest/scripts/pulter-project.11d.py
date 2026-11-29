"""Stage the Pulter Project census (pulter-project-census.py) as harvest batch renascor_2026-11d.

Run: RQ_HARVEST_TAG=renascor_2026-11d RQ_ROOT=<RQ> python3 pulter-project.11d.py
Reads the 2026-11b tarball and staging (filenames, year, source, url); no network.
"""
import importlib.util, json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from hlib import Harvest, RQ
spec = importlib.util.spec_from_file_location("census", os.path.join(HERE, "pulter-project-census.py"))
census = importlib.util.module_from_spec(spec); spec.loader.exec_module(census)

OLD = RQ / "data" / "raw" / "renascor_2026-11b" / "pulter-project"
old = {r["filename"]: r for r in map(json.loads, open(OLD / "staging.jsonl", encoding="utf-8"))}
h = Harvest("pulter-project")
for name, text in census.poems(OLD / "files" / "pulter-master.tar.gz"):
    o = old[name]
    h.add(name, text, language=o["language"], year=o["year"], source=o["source"], url=o["origin"],
          dateless_in_window=o["dateless_in_window"])
print(h.finish(
    method="Plain text of the manuscript transcription (wit #ft) of each poem, as counted by "
           "harvest/scripts/pulter-project-census.py from the 2026-11b GitHub tarball (master) of "
           "MADStudioNU/the-pulter-project, pulter-poems/*.xml: only rdg[@wit='#ft'] of each <app>; notes, "
           "header, front/back, XML comments, the modernised readings and encoder placeholders (PG#, CATCHWORD) "
           "excluded; insertion carets removed.",
    coverage="All 120 poems of the edition (the live manifest lists 120); the encoding template _pulter_000.xml is not a text.",
    problems=["120 poems undated in the header: counted in-window via dateless_in_window, on the documented date of the "
              "manuscript (poems of the 1640s-1660s).",
              "Supersedes renascor_2026-11b/pulter-project, whose generic extractor took in XML comments (c. 8,700 words) "
              "and modern readings where an app has no #ft reading."]))
