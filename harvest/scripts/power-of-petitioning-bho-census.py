"""Census of the Power of Petitioning transcriptions on British History Online.

One request per second, robots.txt respected (/search/ is never requested).
For each of the seven volumes: list the sub-pages from the volume index, fetch each,
split it at the petition headings (<h2 id="h2-s...">), date each petition from the
last parenthesised year of its heading (falling back to the page's year), and count
the words of the transcription without footnotes or note markers.
Output: JSON with per-volume and total counts, in-window (<= 1700) and overall.
"""
import html, json, re, sys, time, urllib.request
from pathlib import Path

OUT = Path(sys.argv[1])
CACHE = OUT.parent / "bho_cache"; CACHE.mkdir(exist_ok=True)
BASE = "https://www.british-history.ac.uk"
VOLS = ["house-of-lords", "state-papers", "cheshire", "derbyshire", "staffordshire",
        "westminster", "worcs-quarter-sessions"]
UA = "Mozilla/5.0 (research catalogue census; Renascor)"
WORD = re.compile(r"[^\W\d_]+(?:['’][^\W\d_]+)*")
last = [0.0]

def get(path):
    f = CACHE / (path.strip("/").replace("/", "__") + ".html")
    if f.exists():
        return f.read_text("utf-8", "replace")
    wait = 1.0 - (time.time() - last[0])
    if wait > 0: time.sleep(wait)
    req = urllib.request.Request(BASE + path, headers={"User-Agent": UA})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                s = r.read().decode("utf-8", "replace"); break
        except Exception as e:
            if attempt == 2: raise
            time.sleep(5)
    last[0] = time.time()
    f.write_text(s, "utf-8")
    return s

def content(s):
    i = s.find('<div class="xsl-formatter">')
    if i < 0: return ""
    s = s[i:]
    # drop footnote blocks and note markers
    s = re.sub(r'(?is)<div[^>]*class="[^"]*footnote[^"]*"[^>]*>.*?</div>', " ", s)
    s = re.sub(r'(?is)<(sup|a)[^>]*class="[^"]*(footnote|note)[^"]*"[^>]*>.*?</\1>', " ", s)
    s = re.sub(r'(?is)<sup[^>]*>.*?</sup>', " ", s)
    j = s.find("<footer")
    return s[:j] if j > 0 else s

def text(fragment):
    t = re.sub(r"(?s)<[^>]+>", " ", fragment)
    return re.sub(r"\s+", " ", html.unescape(t)).strip()

result = {"volumes": {}, "method": __doc__.strip(), "date": time.strftime("%Y-%m-%d")}
problems = []
seen = set(); dups = []
for v in VOLS:
    idx = get(f"/petitions/{v}")
    pages = sorted(set(re.findall(rf'href="(/petitions/{v}/[^"#?]+)"', idx)))
    pages = [p for p in pages if not p.endswith(("/introduction",))]
    vol = {"pages": len(pages), "petitions": 0, "words": 0, "in_window": 0,
           "words_in_window": 0, "undated": 0, "years": []}
    for p in pages:
        s = content(get(p))
        heads = list(re.finditer(r'(?is)<h2[^>]*id="h2-[^"]*"[^>]*>(.*?)</h2>', s))
        if not heads:
            problems.append(f"{p}: no petition headings"); continue
        m = re.search(r"/(\d{4})", p)
        page_year = int(m.group(1)) if m else None
        for k, h in enumerate(heads):
            end = heads[k + 1].start() if k + 1 < len(heads) else len(s)
            body = re.sub(r"\s*Previous Table of contents Next\s*$", "", text(s[h.end():end]))
            key = (text(h.group(1)), body)
            if key in seen:
                dups.append(f"{p}: {key[0]}"); continue
            seen.add(key)
            w = len(WORD.findall(body))
            ys = re.findall(r"\b(1[4-8]\d\d)\b", text(h.group(1)))
            y = int(ys[-1]) if ys else page_year
            vol["petitions"] += 1; vol["words"] += w
            if y is None: vol["undated"] += 1
            elif y <= 1700:
                vol["in_window"] += 1; vol["words_in_window"] += w; vol["years"].append(y)
    ys = vol.pop("years")
    vol["year_range_in_window"] = [min(ys), max(ys)] if ys else None
    result["volumes"][v] = vol
    print(v, vol, flush=True)
tot = {k: sum(x[k] for x in result["volumes"].values())
       for k in ("pages", "petitions", "words", "in_window", "words_in_window", "undated")}
result["totals"] = tot; result["problems"] = problems; result["duplicate_headings_skipped"] = dups
OUT.write_text(json.dumps(result, indent=1, ensure_ascii=False))
print("TOTAL", tot, "problems", len(problems), "dups", len(dups))
