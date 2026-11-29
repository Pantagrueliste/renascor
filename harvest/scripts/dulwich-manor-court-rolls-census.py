"""Census of the Dulwich Manor Court Rolls transcripts, 1450-1700, by language.

Usage: python3 dulwich-manor-court-rolls-census.py <staging.jsonl> [--show-removed]
Input: the harvest's staging.jsonl (pdftotext of each transcript PDF, colour key and
short bracketed notes already removed). This script further removes
1. the editor's modern-English summaries of lost rolls (whole texts in SUMMARY_TEXTS;
   summary paragraphs and lead-ins inside other lost-roll texts, by their wording);
2. editorial furniture left by the harvest: roll/side/part/page headings, the editor's
   date headings ('[Thursday] 16 Apr 1579 (continued)'), cross-references ('cf Roll ...',
   'N.B. ...') and the tails of long bracketed notes whose opening '[' was stripped.
Language is assigned line by line (Latin vs English function words; a line without
either inherits the previous line's language); a text's language is its majority.
"""
import json, re, sys
from collections import Counter

WORD = re.compile(r"[^\W\d_]+(?:['’][^\W\d_]+)*")
LAT = set("et ad de cum per quod est sunt ibidem anno regni domini domino domine curia curiam curie tenta "
          "venit venerunt dicunt presentant suis suum sua suo inde ideo misericordia fine terre acras acris "
          "manerii manerij huius eius ipse qui que quam sibi ut sub pena pro super predictus predicti predicta "
          "predicte predictum predictam heredibus assignatis assignatibus tenens tenet tenuit dat dant fecit "
          "visus franci plegii vel ac atque quia iam non scilicet videlicet ex hoc".split())
ENG = set("the and of that which said to this is was they ye for his her hath have with wee we shall be "
          "or from at upon uppon theire their them it are he him all an being been doe do did".split())
# lost rolls whose whole transcript is the editor's summary (calendar) in modern English
SUMMARY_TEXTS = {"1454-11.txt", "1465-11.txt", "1471-07.txt", "1596-12.txt",
                 "1403-05.txt", "1718-12.txt"}   # last two: out of window, editor's note only
# summary paragraphs / lead-ins inside lost-roll texts that also carry period text
SUMMARY_PARAS = [
    r"The following (?:extract )?is [^:]*?:",                       # 'The following extract is Muniment 270 in Warner's Catalogue :'
    r"(?:The|This)\b[^:\n]{0,80}\n?[^:\n]{0,80}Warner’s Catalogue[^:]{0,60}:",   # 'This extract is Muniment 224 in ...', etc.
    r"Surrender by Rogerus Underwode[^.]*\.",                       # 1458-11, Warner's calendar entry
    r"Hugo Alstone and his wife Matilda surrendered",               # 1472-10, English paraphrase in a Latin extract
    r"No Roll between March 1576[^…]*…",                            # 1576-10
    r"Muniment 365 is stated[^.]*\.",                                # 1576-10
    r"This Roll, or a later one in early 1596.*?carried out\.",     # 1595-10, editor's note
]
MONTH = r"(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\.?"
FURNITURE = [
    r"(?m)^[ \t]*(?:‘Roll’|Roll)\b[^\n]{0,60}$",                         # 'Roll E1 (recto)', 'Roll N11'
    r"(?m)^[ \t]*Roll [A-Z]\d+ \((?:front|back)[^\n]{0,80}$",             # 'Roll V5 (front, not back. Continued ...'
    r"(?m)^[ \t]*\. ?(?:Chronologically )?Continued on Roll [^\n\]]*$",           # post-1700 rolls
    r"Note : Otherwise illegible text[^\n]*\n[^\n]*in yellow\.",
    r"(?m)^[ \t]*[A-Z]\d+[ \t]+\((?:recto|verso|front|back)\)[ \t]*$",     # 'J12 (verso)'
    r"(?m)^[ \t]*(?:Part|Page) \d+(?: \(continued\))?[ \t]*$",
    rf"(?:\[\w+day\][ \t]*)?(?:c\. )?\b\d{{1,2}}(?:st|nd|rd|th)? {MONTH},? \d{{4}}\.?(?:[ \t]*\(continued\))?\.?",
    r"\[\w+day\]", r"\(continued\)", r"\(Final entry continued on Roll [^\n]*",
    r"(?m)^[ \t]*cf Roll[^\n]*$", r"(?m)^[ \t]*N\.? ?B\.? ?:?[^\n]*$", r"(?m)^[ \t]*End of [^\n]*$",
    r"In a (?:later|different) hand :", r"\(supposedly [^)]*\)", r"(?m)^[ \t]*† probably [^\n]*$",
    r"On the right-hand side of the triangular flap[^:]*:", r"\[Otherwise [^\n]*", r"\(recto\)\. Nothing on [A-Z]\d+",
    r"(?m)^[ \t]*\* a ‘man of straw’[^\n]*", r"and, written along the right-hand side[^\n]*",
    r"\(The match to Roll[^)]*\)", r"over-written in black|ink\. Although|illegible, traces of the",
]


STARTER = re.compile(r"\((?:recto|verso|front|back)\)|End of |, (?:apart|which|part)\b|N\.B\.|Note :|"
                     r"\. (?:This|The) |Blank, |\bblank\b|‘Roll’|The back |A draft |(?<=\s)\.(?=\s*$)")


def strip_orphan_notes(s, removed):
    """Remove the tails of bracketed notes whose '[' the harvest stripped: from the
    first editorial opening ('(recto).', ', apart from', 'N.B.', ...) within the paragraph
    to the unmatched ']' (only the ']' if no such opening is found)."""
    out, depth, start = [], 0, 0
    for i, ch in enumerate(s):
        if ch == "\n" and s.startswith("\n\n", i):
            depth = 0                      # a stray '[' does not run past its paragraph
        elif ch == "[":
            depth += 1
        elif ch == "]":
            if depth:
                depth -= 1
                continue
            p = max(s.rfind("\n\n", start, i), start)
            m = STARTER.search(s, max(p, i - 400), i)
            p = m.start() if m else i
            removed.append(s[p:i + 1]); out.append(s[start:p]); start = i + 1
    out.append(s[start:])
    return "".join(out)


NOTE = re.compile(r"\d|\?|\b(?:the|of|is|in this|and|blank|page|roll|words?|entries|mention|written|hand|see)\b", re.I)


def clean(name, s, removed):
    s = s.replace("\f", "\n")
    for pat in SUMMARY_PARAS + FURNITURE:
        s = re.sub(pat, lambda m: removed.append(m.group(0)) or " ", s, flags=re.S)
    # complete bracketed notes the harvest left (multi-line or nested); keep short
    # restorations of the Latin such as [regni], [sive tenementi]
    s = re.sub(r"\[([^\[\]]{0,400})\]", lambda m: removed.append(m.group(0)) or " "
               if NOTE.search(m.group(1)) else m.group(0), s)
    return strip_orphan_notes(s, removed)


def languages(s):
    words, lang = Counter(), None
    for line in s.split("\n"):
        toks = WORD.findall(line)
        low = [t.lower() for t in toks]
        lat, eng = sum(t in LAT for t in low), sum(t in ENG for t in low)
        if lat != eng:
            lang = "Latin" if lat > eng else "English"
        words[lang] += len(toks)
    if None in words:   # leading lines before any marker: give them to the majority
        n = words.pop(None)
        words[max(words, key=words.get) if words else "Latin"] += n
    return words


def rolls(path, window=True):
    """Yield (staging record, counted text, words by language, removed spans) for every
    counted transcript (1450-1700 unless window=False; editor's summaries excluded)."""
    for line in open(path, encoding="utf-8"):
        r = json.loads(line)
        inside = bool(r.get("year") and 1450 <= r["year"] <= 1700)
        if (window and not inside) or r["filename"] in SUMMARY_TEXTS:
            continue
        removed = []
        s = clean(r["filename"], r["raw"], removed)
        s = "\n".join(re.sub(r"[ \t]+", " ", l).strip() for l in s.split("\n"))
        s = re.sub(r"\n{3,}", "\n\n", s).strip()
        yield r, s, languages(s), removed


def main(path, show):
    texts, words, per_lang_words, per_lang_texts, excluded, per_text = 0, 0, Counter(), Counter(), [], {}
    for line in open(path, encoding="utf-8"):
        r = json.loads(line)
        if r.get("year") and 1450 <= r["year"] <= 1700 and r["filename"] in SUMMARY_TEXTS:
            excluded.append({"text": r["filename"], "words_removed": len(WORD.findall(r["raw"])),
                             "reason": "editor's modern-English summary of a lost roll"})
    for r, s, lw, removed in rolls(path):
        n = sum(lw.values())
        major = max(lw, key=lw.get)
        texts += 1; words += n; per_lang_words.update(lw); per_lang_texts[major] += 1
        per_text[r["filename"]] = {"words": n, "language": major, "harvest_language": r["language"],
                                   "by_language": dict(lw), "editorial_words_removed":
                                   sum(len(WORD.findall(x)) for x in removed)}
        if show and removed:
            print("##", r["filename"], [re.sub(r"\s+", " ", x)[:120] for x in removed], file=sys.stderr)
    print(json.dumps({"texts": texts, "words": words, "excluded": excluded,
                      "per_language": {k: {"texts": per_lang_texts[k], "words": per_lang_words[k]}
                                       for k in sorted(per_lang_words)},
                      "per_text": per_text}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main(sys.argv[1], "--show-removed" in sys.argv[2:])
