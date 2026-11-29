"""Mary Wroth's Poetry: An Electronic Edition (La Trobe). robots.txt disallows all paths for all agents,
so nothing beyond robots.txt is requested."""
import os as _os
HARVEST_DIR = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
import sys, re
sys.path.insert(0, HARVEST_DIR)
from hlib import Harvest

h = Harvest("mary-wroth-poetry", delay=1.0)
robots = h.get("https://wroth.latrobe.edu.au/robots.txt", "files/robots.txt")
blocked = bool(re.search(r"User-agent:\s*\*\s*\nDisallow:\s*/\s*$", robots, re.M | re.I))
assert blocked, robots
rep = h.finish(
    method="Fetched robots.txt only (http://wroth.latrobe.edu.au/robots.txt -> https).",
    coverage="Nothing harvested: robots.txt has 'User-agent: * / Disallow: /', so no page of the edition may be crawled.",
    problems=["robots.txt disallows the whole site (User-agent: *, Disallow: /); not crawled. The edition's "
              "poems would need permission from the site owners or another source. Wroth's Urania-manuscript "
              "poems and Love's Victory are partly covered by material-cultures-womens-writing (Newcastle)."])
print(rep)
