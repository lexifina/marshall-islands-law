"""Compact of Free Association, as amended (United States - Republic of the Marshall Islands), as a reference text.

    python -X utf8 tools/constitution/compact.py SRC_DIR OUT_DIR [--download]

--download fetches Public Law 108-188 (Compact of Free Association Amendments Act of 2003) as the Government
Publishing Office publishes it (govinfo.gov, HTML) into SRC_DIR/PLAW-108publ188.htm. Section 201(b) of that law
sets out the Compact, as amended, between the United States and the Marshall Islands. The script takes that text,
from its PREAMBLE to the closing "DONE at Majuro ..." paragraph (the signature block is left out), drops the
Statutes-at-Large page markers, and writes OUT_DIR/preamble.md and section-NNN.md (`# Section NNN`, its title where
the text gives one; Title and Article headings as `## ` lines at the head of the first section under them), one
line per paragraph. It then checks that the files hold exactly the words of the source text, in order (markup and
whitespace aside), and prints "N/N match".
"""
import html, os, re, sys, urllib.request

URL = 'https://www.govinfo.gov/content/pkg/PLAW-108publ188/html/PLAW-108publ188.htm'
START = 'Government of the Republic of the Marshall Islands is as \nfollows:'


def source(src):
    s = open(os.path.join(src, 'PLAW-108publ188.htm'), encoding='utf-8').read()
    t = html.unescape(re.sub(r'<[^>]+>', '', s)).replace('\r', '')
    i = t.index(START) + len(START)
    j = t.index('each text being equally authentic.', i) + len('each text being equally authentic.')
    t = t[i:j]
    return '\n'.join(l for l in t.split('\n') if not re.fullmatch(r'\s*\[\[Page [^\]]+\]\]\s*', l))


def paragraphs(lines):
    """A paragraph's first line is indented more than its continuation lines (4/0 in the text, 12/8 in quotations)."""
    out, start, cont = [], 0, None
    for l in lines:
        if not l.strip():
            continue
        ind = len(l) - len(l.lstrip())
        new = not out or (ind >= start if cont is None else ind > cont)
        if new:
            out.append(l.strip()); start, cont = ind, None
            continue
        cont = ind if cont is None else cont
        if out[-1].endswith('-') and not out[-1].endswith('--'):
            out[-1] += l.strip()
        else:
            out[-1] += ' ' + l.strip()
    return out


def build(src, dst):
    lines = source(src).split('\n')
    units, cur, pend, k = [], None, [], 0
    while k < len(lines):
        l = lines[k]; s = l.strip()
        m = re.fullmatch(r'Section (\d{3})(?: - (.+))?', s)
        if s == 'PREAMBLE':
            cur = dict(name='preamble', head=['# PREAMBLE'], lines=[]); units.append(cur)
        elif re.fullmatch(r'TITLE [A-Z]+|Article [IVX]+', s) and l.startswith('      '):
            nxt = next(x.strip() for x in lines[k + 1:] if x.strip())
            pend.append(f'## {s}: {nxt}')
            k = lines.index(next(x for x in lines[k + 1:] if x.strip()), k + 1)
        elif m:
            title = m.group(2)
            while title and k + 1 < len(lines) and lines[k + 1].strip() and not lines[k + 1].startswith(' '):
                k += 1; title += ' ' + lines[k].strip()       # a title wrapped onto the next line
            cur = dict(name=f'section-{m.group(1)}', head=[f'# Section {m.group(1)}' + (f' - {title}' if title else '')] + pend, lines=[])
            units.append(cur); pend = []
        elif cur is not None:
            cur['lines'].append(l)
        k += 1
    os.makedirs(dst, exist_ok=True)
    for u in units:
        with open(os.path.join(dst, u['name'] + '.md'), 'w', encoding='utf-8', newline='\n') as f:
            f.write('\n'.join(u['head']) + '\n\n' + '\n'.join(paragraphs(u['lines'])) + '\n')
    return units


def check(src, dst, units):
    keep = lambda s: re.sub(r'[\s\-]', '', s)   # whitespace and hyphens aside (line-end hyphens are joined)
    want = keep(source(src))
    got, ok = '', 0
    for u in units:
        t = open(os.path.join(dst, u['name'] + '.md'), encoding='utf-8').read()
        ls = t.split('\n')
        ls = [l for l in ls if l.startswith('## ')] + [l for l in ls if not l.startswith('## ')]   # headings come first in the source
        t = keep(re.sub(r'(?m)^## (TITLE [A-Z]+|Article [IVX]+): ', r'\1 ', '\n'.join(ls)).replace('## ', '').replace('# ', ''))
        ok += want.startswith(t, len(got)); got += t
    print(f'{ok}/{len(units)} match' + ('' if got == want else f'; NOT the whole text ({len(got)} of {len(want)} characters)'))
    return got == want


if __name__ == '__main__':
    src, dst = sys.argv[1], sys.argv[2]
    if '--download' in sys.argv:
        req = urllib.request.Request(URL, headers={'User-Agent': 'Mozilla/5.0'})
        open(os.path.join(src, 'PLAW-108publ188.htm'), 'wb').write(urllib.request.urlopen(req, timeout=60).read())
    u = build(src, dst)
    print(len([x for x in u if x['name'] != 'preamble']), 'sections')
    check(src, dst, u)
