import os as _os
HARVEST_DIR = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
import sys
sys.path.insert(0, HARVEST_DIR)
from hlib import Harvest

RID = "konde-kontextualisierung-von-reiseberichten-digital-corpus-of-early-modern-travel-accounts"
h = Harvest(RID)
robots = h.get("https://www.digitale-edition.at/robots.txt", "files/robots.txt")
blocked = "User-agent: *\nDisallow: /" in robots.replace("\r", "")
print(h.finish(
    method="Checked https://www.digitale-edition.at/robots.txt (GAMS host of o:konde.*) before any other request; searched GitHub and ARCHE (arche.acdh.oeaw.ac.at) for an alternative KONDE/travel-account TEI export.",
    coverage="Nothing harvested: the only host of the corpus forbids all crawling, and no alternative bulk export was found.",
    problems=["www.digitale-edition.at robots.txt: 'User-agent: * / Disallow: /' (whole site disallowed for every agent), so neither the object pages nor the "
              "/archive/objects/<pid>/datastreams/TEI_SOURCE/content datastreams may be requested." if blocked else "robots.txt changed: re-check before harvesting.",
              "No KONDE repository on GitHub and no KONDE / Reisebericht collection in ACDH ARCHE (title search, 0 hits).",
              "Catalogue description unverified: o:konde.* on GAMS may be the KONDE network (Kompetenznetzwerk Digitale Edition) context rather than a travel-account corpus; text and word counts unknown."]))
