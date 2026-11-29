import os as _os
HARVEST_DIR = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
import sys, re
sys.path.insert(0, HARVEST_DIR)
from hlib import Harvest
# OAI-PMH only (the quod.lib.umich.edu HTML pages are behind a Cloudflare bot check).
B = "https://quod.lib.umich.edu/cgi/o/oai/oai"
h = Harvest("machyn-chronicle")
fmts = h.get(B + "?verb=ListMetadataFormats", "files/ListMetadataFormats.xml")
prefixes = re.findall(r"<metadataPrefix>([^<]+)</metadataPrefix>", fmts)
recs = h.get(B + "?verb=ListRecords&metadataPrefix=oai_dc&set=spotext:machyn", "files/ListRecords_spotext_machyn_oai_dc.xml")
ids = re.findall(r"<identifier>(oai:[^<]+)</identifier>", recs)
tei_prefixes = [p for p in prefixes if "tei" in p.lower()]
print(h.finish(
  method=f"OAI-PMH at {B}: ListMetadataFormats ({', '.join(prefixes)}) and ListRecords for set spotext:machyn ({len(ids)} records: {', '.join(ids)}).",
  coverage="0 texts: the OAI-PMH endpoint is open but serves only bibliographic metadata (oai_dc, marc21, mods) for the two Machyn records; it does not serve the TEI text. Per batch instructions only OAI-PMH was used (HTML pages are behind a bot check), so no text was harvested.",
  problems=[
    f"OAI-PMH offers no TEI/full-text metadata format (formats: {', '.join(prefixes)}); the two records (5076866.0001.001 Bailey/Miller/Moore edition; 5078429.0001.001 Nichols 1848 transcript) are Dublin Core descriptions only.",
    "quod.lib.umich.edu HTML/fulltext views are behind a Cloudflare bot check: not attempted.",
    "The same diary text (diplomatic transcription, 1389 dated entries, 75,230 words) was already harvested as resource machyn-provisioners-chronicle in renascor_2026-10 from Internet Archive captures; this entry is a duplicate of that resource and should not be counted twice.",
  ] + ([] if not tei_prefixes else [f"unexpected TEI prefixes found: {tei_prefixes}"])))
