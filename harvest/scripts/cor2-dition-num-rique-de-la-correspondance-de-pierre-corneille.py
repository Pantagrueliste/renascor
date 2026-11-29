import os as _os
HARVEST_DIR = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
import sys, datetime
sys.path.insert(0, HARVEST_DIR)
from hlib import Harvest

RID = "cor2-dition-num-rique-de-la-correspondance-de-pierre-corneille"
h = Harvest(RID)
errors = []
for u in ("http://corneille-correspondance.huma-num.fr/robots.txt",
          "http://corneille-correspondance.huma-num.fr/cor2/accueil.html",
          "https://corneille-correspondance.huma-num.fr/cor2/accueil.html"):
    try:
        h.s.get(u, timeout=60)
        errors.append(f"{u}: reachable")
        break
    except Exception as e:
        errors.append(f"{u}: {type(e).__name__}")
reachable = any(e.endswith("reachable") for e in errors)
if reachable:
    raise SystemExit("site is reachable again: write the letter harvest (semi-diplomatic view) before finishing")
print(h.finish(
    method="Attempted the Huma-Num site corneille-correspondance.huma-num.fr (robots.txt, cor2/accueil.html over http and https) "
           f"on {datetime.date.today().isoformat()}, repeatedly over about an hour; looked for the TEI on GitHub and the Wayback Machine.",
    coverage="Nothing harvested: the edition's only host did not answer (connection timeouts), and no copy of the letters exists elsewhere.",
    problems=["corneille-correspondance.huma-num.fr (alias cchum-kvm-amboise.in2p3.fr, 134.158.38.125) unreachable: TCP connection timeouts on ports 80 and 443 "
              "(" + "; ".join(errors) + "). Re-run this script when the server is back up; the semi-diplomatic (not the modernised) text should then be taken.",
              "No GitHub repository of the COR2 TEI; Wayback Machine CDX shows only cor2/accueil.html archived (no letter pages).",
              "One request was made to api.nakala.fr/search before noticing its robots.txt disallows everything; no further Nakala requests, nothing used from it."]))
