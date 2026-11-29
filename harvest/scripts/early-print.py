import os as _os
HARVEST_DIR = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
import sys
sys.path.insert(0, HARVEST_DIR)
from hlib import Harvest
h = Harvest("early-print")
rep = h.finish(method="Recorded only; not harvested.",
  coverage="Nothing harvested (texts=0).",
  problems=["Not harvested: the EarlyPrint/EEBO-TCP git repositories are tens of GB and the disk is full; their texts are already in the Renascor Corpus as the EEBO-TCP collections"])
print(rep)
