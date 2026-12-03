import os as _os
HARVEST_DIR = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
import sys
sys.path.insert(0, HARVEST_DIR)
from hlib import Harvest
# Teatro Clásico Español, portal of the Biblioteca Virtual Miguel de Cervantes
# (https://www.cervantesvirtual.com/portales/teatro_clasico_espanol/).
# NOT harvested. The pages of the works (and the title catalogue of the portal) answer automated requests with a
# Cloudflare challenge (HTTP 403, "Just a moment..."); no attempt is made to get past it. robots.txt does not
# forbid the portal paths. Two listing pages do load and were read on 2026-12-03 to describe the portal:
#   /canon_60_titulos/    60 records (plays edited by the TC/12 project)
#   /ediciones_criticas/  96 records (50 of them plays by Luis Vélez de Guevara)
# This script only records that fact: it makes no request.
h = Harvest("teatro-clasico-espanol-bvmc")
print(h.finish(
    method="No harvest. Listing pages of the portal read by hand to describe it.",
    coverage="Nothing harvested.",
    problems=["The pages of the works are behind a Cloudflare challenge (HTTP 403 to scripts); the texts could not be "
              "fetched or counted.",
              "The portal belongs to a library that is already in the catalogue as a whole; some of its plays are "
              "also present in other collections."]))
