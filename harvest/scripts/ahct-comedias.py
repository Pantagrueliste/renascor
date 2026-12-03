import os as _os
HARVEST_DIR = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
import sys, re, html, json
sys.path.insert(0, HARVEST_DIR)
from hlib import Harvest
# Association for Hispanic Classical Theater, Digital Play Texts (https://www.comedias.org/digital-play-texts/).
# WordPress site. Its public JSON interface lists the plays ("obras") and their acts ("jornada"); a play page
# names its acts in a data-jornadas attribute and loads them from the same interface. Ten listing requests
# (100 records per page) bring everything. One record per play: its acts joined in the order the page gives.
# Left out: the nine modern English translations (the plays with no author term, listed at /english-translations/),
# the title, the author's name, the modern note on the source of each text, the glosses of one play and the
# line numbers. Kept: cast lists, act headings, speakers, stage directions and the text.
#
# Dates. The site gives no date of composition; the notes at the head of the plays name the edition or manuscript
# followed, in free prose. Plays are therefore undated (year=None) and counted in the window when the author's
# whole life lies within 1450-1700:
AUTHORS = {  # taxonomy slug: (name, life dates)
    "alarcon-juan-ruiz-de": ("Juan Ruiz de Alarcón", "c. 1581-1639"),
    "belmonte-bermudez-luis-de": ("Luis de Belmonte Bermúdez", "c. 1587-c. 1650"),
    "calderon-de-la-barca-pedro": ("Pedro Calderón de la Barca", "1600-1681"),
    "caro-de-mallen-ana": ("Ana Caro de Mallén", "1590-1646"),
    "castro-guillen-de": ("Guillén de Castro", "1569-1631"),
    "cervantes-miguel-de": ("Miguel de Cervantes", "1547-1616"),
    "enriquez-gomez-antonio": ("Antonio Enríquez Gómez", "c. 1600-1663"),
    "gonzalez-de-bustos-don-francisco": ("Francisco González de Bustos", "active c. 1660-1680"),
    "hurtado-de-mendoza-antonio": ("Antonio Hurtado de Mendoza", "1586-1644"),
    "juana-ines-de-la-cruz-sor": ("Sor Juana Inés de la Cruz", "1648-1695"),
    "lope-de-vega": ("Lope de Vega", "1562-1635"),
    "lopez-de-yanguas-hernando": ("Hernando López de Yanguas", "c. 1487-c. 1550"),
    "mira-de-amescua-antonio": ("Antonio Mira de Amescua", "c. 1577-1644"),
    "moreto-agustin": ("Agustín Moreto", "1618-1669"),
    "perez-de-montalban-juan": ("Juan Pérez de Montalbán", "1602-1638"),
    "quinones-de-benavente-luis": ("Luis Quiñones de Benavente", "1581-1651"),
    "rojas-zorrilla-francisco": ("Francisco de Rojas Zorrilla", "1607-1648"),
    "sanchez-miguel": ("Miguel Sánchez", "died after 1615"),
    "tirso-de-molina": ("Tirso de Molina", "1579-1648"),
    "velez-de-guevara-luis": ("Luis Vélez de Guevara", "1579-1644"),
    "virues-cristobal-de": ("Cristóbal de Virués", "1550-c. 1614"),
    "zayas-maria-de": ("María de Zayas", "1590-after 1647"),
}
# The two anonymous plays are settled one by one.
ANON = {
    "la-estrella-de-sevilla": (None, True),    # printed as a suelta about 1630; no later than the 1630s
    "auto-de-los-reyes-magos": (1200, False),  # twelfth-century fragment (Toledo): outside the window
}
API = "https://www.comedias.org/wp-json/wp/v2"
h = Harvest("ahct-comedias", delay=1.5)


def listing(kind, fields):
    out, page = [], 1
    while True:
        try:
            txt = h.get(f"{API}/{kind}?per_page=100&page={page}&orderby=id&order=asc&_fields={fields}",
                        f"files/{kind}_{page}.json")
        except Exception:
            break  # one page past the end
        rows = json.loads(txt)
        out += rows
        if len(rows) < 100:
            break
        page += 1
    return out


terms = {t["id"]: t["slug"] for t in json.loads(
    h.get(f"{API}/autor?per_page=100&_fields=id,name,slug,count", "files/autor.json"))}
plays = listing("obras", "id,slug,link,title,content,autor")
acts = {a["slug"]: a for a in listing("jornada", "id,slug,title,content")}

EDITORIAL = re.compile(r"^\W*(El texto|Este texto|Esta edición|Edición electrónica|Texto (basado|presentado|preparado|"
                       r"electrónico|en la edición)|This (text|translation)|Note from|All passages)")
AUTHOR_LINE = re.compile(r"^\(?(de |Atribuido a )?(" + "|".join(
    ["Tirso de Molina", "Antonio Mira de Amescua", "Pedro Calderón de la Barca", "Juan Ruiz de Alarcón", "Lope de Vega",
     "Miguel de Cervantes", "Hernando López de Yanguas", "Agustín Moreto", "Guillén de Castro", "Antonio Hurtado de Mendoza",
     "Juan Pérez de Montalbán", "Sor Juana Inés de la Cruz", "Luis de Belmonte Bermúdez", "Don Francisco González de Bustos",
     "Fernando de Zárate", "Luis Quiñones de Benavente", "María de Zayas", "Ana Caro", "Francisco de Rojas", "Miguel Sánchez",
     "Luis Vélez de Guevara", "Cristóbal de Virués", r"\(La verdad sospechosa\)"]) + r")\b.{0,45}$")


def plain(x):
    return re.sub(r"[ \t\r\f\v]+", " ", html.unescape(re.sub(r"<[^>]+>", "", x)))


def act_text(src):
    src = re.sub(r"<h1\b.*?</h1>", "", src, flags=re.S)                       # title of the play
    src = re.sub(r'<div class="g".*?</div>', "", src, flags=re.S)             # modern glosses
    src = re.sub(r"<i>\s*\d+\s*</i>", "", src)                                # line numbers

    def block(m):
        t = " ".join(plain(m.group(2)).split())
        if EDITORIAL.match(t) or AUTHOR_LINE.match(t):
            return "\n"
        return m.group(0)
    src = re.sub(r"<(h2|p)\b[^>]*>(.*?)</\1>", block, src, flags=re.S)
    src = re.sub(r"<br\s*/?>|</(div|p|li|h2|pre|ul)>|<hr\b[^>]*>", "\n", src)
    return "\n".join(l.strip() for l in plain(src).splitlines() if l.strip())


n = english = 0
dateless_out = []
for p in plays:
    slugs = [terms[i] for i in p["autor"]]
    if not slugs:      # the English translations carry no author term
        english += 1
        continue
    m = re.search(r"data-jornadas='([^']*)'", p["content"]["rendered"])
    parts = [act_text(acts[j["s"]]["content"]["rendered"]) for j in json.loads(html.unescape(m.group(1)))]
    title = html.unescape(p["title"]["rendered"])
    if slugs == ["anonimo"]:
        author, (year, inwin) = "Anónimo", ANON[p["slug"]]
    else:
        author, year, inwin = "; ".join(AUTHORS[s][0] for s in slugs), None, True
    if year is None and not inwin:
        dateless_out.append(p["slug"])
    h.add(p["slug"], "\n\n".join(parts), language="Spanish", year=year,
          source=f"{author}, {title} (Association for Hispanic Classical Theater, Digital Play Texts)",
          url=p["link"], dateless_in_window=inwin, author=author, title=title)
    n += 1
print(h.finish(
    method="Public WordPress JSON interface of the site: the list of plays and the list of acts, 100 records per page. "
           "One record per play, its acts joined in the order given on the play page. Title, author's name, the modern "
           "note on the source, glosses and line numbers are removed; cast lists, act headings, speakers and stage "
           "directions are kept.",
    coverage=f"All {n} Spanish plays of the Digital Play Texts section ({len(acts)} act records on the site in all). "
             f"The {english} modern English translations are left out.",
    problems=["The site gives no date of composition: all plays but one are undated and counted in the window because "
              "their authors lived wholly within 1450-1700 (list in the script). The Auto de los Reyes Magos "
              "(twelfth century) is given the year 1200 and falls outside the window.",
              "Spelling is regularised in all plays except the five by Hernando López de Yanguas, which keep the "
              "spelling of the 16th-century prints; the wording is not rewritten.",
              "Part of these texts is also present in other collections that drew on this site."]))
