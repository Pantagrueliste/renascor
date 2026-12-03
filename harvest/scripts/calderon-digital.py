import os as _os
HARVEST_DIR = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
import sys, re, json
sys.path.insert(0, HARVEST_DIR)
from hlib import Harvest, first_year
# Calderón Digital (Grupo de Investigación Calderón, Universidade de Santiago de Compostela),
# https://www.calderondelabarca.org/ediciones_criticas . The page lists the plays offered as full critical
# editions (a small table "gon.documents" in the page: code -> title); the reader loads each play as one JSON
# file, /editions?document=<code>. robots.txt allows everything. Eight requests.
# Kept from each file: the opening lines, the cast, act headings, stage directions, speakers and verses of the
# edited text ("base"). Left out: variants, notes, bibliography, credits and the page tables of the witnesses.
# Year = first year of the date of composition given in the file.
# Not harvested: the larger corpus of plays that the site offers through concordance search only.
SITE = "https://www.calderondelabarca.org"
h = Harvest("calderon-digital", delay=1.5)
page = h.get(f"{SITE}/ediciones_criticas", "files/ediciones_criticas.html")
docs = json.loads(re.search(r"gon\.documents=(\{.*?\});", page, re.S).group(1))


def flat(t):
    """Text of a node: a string, or a list of strings and marked passages (which carry their own text)."""
    if t is None:
        return ""
    if isinstance(t, str):
        return t
    if isinstance(t, list):
        return "".join(flat(x) for x in t)
    return flat(t.get("text"))


def walk(node, out):
    if isinstance(node, list):
        for x in node:
            walk(x, out)
        return
    if not isinstance(node, dict):
        return
    for key in ("title", "name", "stage_direction"):
        if node.get(key):
            out.append(flat(node[key]))
    if node.get("class") != "Ref" and node.get("text"):
        out.append(flat(node["text"]))
    walk(node.get("verse"), out)
    walk(node.get("elements"), out)


n = 0
spans = []
for code, title in docs.items():
    raw = h.get(f"{SITE}/editions?document={code}", f"files/{code}.json")
    base = json.loads(raw)["base"]
    out = [flat(x) for x in (base.get("initial_paratext") or [])]
    names, roles = base.get("character_names") or [], base.get("character_texts") or []
    for i, nm in enumerate(names):
        out.append(f"{flat(nm)}, {flat(roles[i])}" if i < len(roles) and roles[i] else flat(nm))
    walk(base["elements"], out)
    text = "\n".join(" ".join(l.split()) for l in out if l and l.strip())
    y1, y2 = base.get("composition_year_from"), base.get("composition_year_to")
    spans.append(f"{title} {y1}" + (f"-{y2}" if y2 and y2 != y1 else ""))
    h.add(code, text, language="Spanish", year=first_year(y1),
          source=f"Pedro Calderón de la Barca, {title} (Calderón Digital, ed. {base.get('credits_edition') or 'Grupo de Investigación Calderón'})",
          url=f"{SITE}/ediciones_criticas", author="Pedro Calderón de la Barca", title=title)
    n += 1
print(h.finish(
    method="The page of critical editions lists the plays; each play is one JSON file loaded by the site's reader. "
           "The edited text is kept (opening lines, cast, act headings, stage directions, speakers, verses); variants, "
           "notes, bibliography and credits are left out. Year = first year of the date of composition in the file.",
    coverage=f"All {n} plays offered as full critical editions. The larger corpus of Calderón plays that the site "
             "opens to concordance search only is not harvested.",
    problems=["Critical editions in modern spelling.",
              "Dates of composition as given by the site: " + "; ".join(spans) + "."]))
