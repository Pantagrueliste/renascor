#!/usr/bin/env python3
"""Word census of MPESE transcriptions (https://github.com/mpese/data, CC BY 4.0).

Usage: python3 mpese-census.py <clone of mpese/data> [out.json]

Counts the transcribed period text in texts/*.xml, following the project's
own display stylesheet (mpese/app, modules/xsl/corpus-text-html.xsl):
- only <text> is read; teiHeader and facsimile are ignored;
- kept: all manuscript text, including manuscript headings (<head>, <title>,
  <trailer>...), scribal additions <add> of every place (interlinear,
  marginal, page header), <unclear>, <ex> expansions (letters only, they
  never split a word), cross-references <ref> and inline <note> (the only
  five are a period annotator's commentary, transcribed with <ex> and <lb>);
- dropped: <del> (struck out), <fw> catchwords (repeat the next word),
  <supplied> (editorial restoration), <figDesc>, and in <choice> the
  editorial member: <sic> and <abbr> are kept (what the site shows),
  <corr> and <expan> are dropped;
- <lb break="no"/> joins the word halves and drops the = or - at the break.
A file is a text if this leaves at least one word; X.xml is skipped when
Xv1.xml exists (a stale duplicate of the same witness). Date: creation/date/@when
(not type="claimed"); kept if 1450-1700. Words: [^\\W\\d_]+(?:['’][^\\W\\d_]+)*
"""
import collections, glob, json, os, re, subprocess, sys
import xml.etree.ElementTree as ET

T = '{http://www.tei-c.org/ns/1.0}'
XL = '{http://www.w3.org/XML/1998/namespace}lang'
WORD = re.compile(r"[^\W\d_]+(?:['’][^\W\d_]+)*")
DROP = {'del', 'fw', 'supplied', 'figDesc', 'corr'}
BLOCK = {'p', 'head', 'l', 'lg', 'item', 'list', 'opener', 'closer', 'trailer',
         'salute', 'signed', 'div', 'body', 'note', 'title', 'figure', 'cb',
         'milestone', 'gap', 'space', 'pb'}
JOIN = '\x01'


def flat(e, parent, out, lang, foreign):
    """Append the kept text of e to out; tally words of xml:lang-tagged spans."""
    tag = e.tag.replace(T, '')
    if tag in DROP or (tag == 'expan' and parent == 'choice'):
        return
    if tag == 'lb':
        out.append(JOIN if e.get('break') == 'no' else ' ')
        return
    lang = e.get(XL, lang)
    start = len(out)
    if tag in BLOCK:
        out.append(' ')
    out.append(e.text or '')
    for c in e:
        flat(c, tag, out, lang, foreign)
        out.append(c.tail or '')
    if tag in BLOCK:
        out.append(' ')
    if tag == 'foreign' and e.get(XL) and parent != 'foreign':
        foreign[e.get(XL).lower()] += count(''.join(out[start:]))


def joined(s):
    """Close words broken at <lb break="no"/>, dropping the = or - at the break."""
    return re.sub(r'[=\-_~]?\s*' + JOIN + r'\s*[=\-]?', '', s)


def count(s):
    return len(WORD.findall(joined(s)))


def transcription(root):
    """(counted text of a parsed TEI file, words per xml:lang of <foreign> spans)."""
    out, foreign = [], collections.Counter()
    for tx in root.findall(T + 'text'):
        flat(tx, 'TEI', out, None, foreign)
    return joined(''.join(out)), foreign


def main(repo, out_path=None):
    texts, skipped, stale = [], [], []
    for f in sorted(glob.glob(os.path.join(repo, 'texts', '*.xml'))):
        if os.path.exists(f[:-4] + 'v1.xml'):  # superseded copy of Xv1.xml,
            stale.append(os.path.basename(f))   # same witness, not on the site
            continue
        root = ET.parse(f).getroot()
        text, foreign = transcription(root)
        words = len(WORD.findall(text))
        h = root.find(T + 'teiHeader')
        when = next((d.get('when') for c in h.iter(T + 'creation')
                     for d in c.iter(T + 'date')
                     if d.get('when') and d.get('type') != 'claimed'), None)
        rec = {'file': os.path.basename(f), 'words': words,
               'year': int(when[:4]) if when else None,
               'langs': [l.get('ident') for l in h.iter(T + 'language')],
               'foreign': dict(foreign),
               'status': sorted({c.get('status') for c in h.iter(T + 'change')} - {None})}
        (texts if words else skipped).append(rec)
    inr = [t for t in texts if t['year'] and 1450 <= t['year'] <= 1700]
    bylang = collections.Counter()
    for t in inr:
        bylang['+'.join(t['langs']) or 'none'] += t['words']
    fw = collections.Counter()
    for t in inr:
        fw.update(t['foreign'])
    git = lambda *a: subprocess.run(['git', '-C', repo, *a], capture_output=True,
                                    text=True).stdout.strip()
    res = {
        'resource': 'mpese', 'source': 'https://github.com/mpese/data',
        'commit': git('log', '-1', '--format=%H'),
        'commit_date': git('log', '-1', '--format=%cI'),
        'files': len(texts) + len(skipped) + len(stale), 'stale_duplicates': stale,
        'files_without_transcription': len(skipped),
        'texts_with_transcription': len(texts),
        'texts': len(inr), 'words': sum(t['words'] for t in inr),
        'date_range': [min(t['year'] for t in inr), max(t['year'] for t in inr)],
        'undated': [(t['file'], t['words']) for t in texts if not t['year']],
        'outside_1450_1700': [(t['file'], t['year'], t['words']) for t in texts
                              if t['year'] and not 1450 <= t['year'] <= 1700],
        'texts_by_header_langUsage': dict(collections.Counter(
            '+'.join(t['langs']) or 'none' for t in inr)),
        'words_by_header_langUsage': dict(bylang),
        'words_in_foreign_by_xml_lang': dict(fw),
        'method': __doc__.split('\n', 3)[3].strip(),
        'per_text': inr,
    }
    s = json.dumps(res, ensure_ascii=False, indent=1)
    open(out_path, 'w', encoding='utf-8').write(s) if out_path else print(s)
    print(res['texts'], 'texts,', res['words'], 'words', res['date_range'], file=sys.stderr)


if __name__ == '__main__':
    main(*sys.argv[1:3])
