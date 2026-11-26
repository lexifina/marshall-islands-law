"""Build the marshall-islands-caselaw history (one commit per decision) as a fast-import stream.
Usage: caselaw_build.py <scratch> <out.fi>
"""
import json
import os
import re
import sys
import urllib.parse
from datetime import datetime

import pymupdf

ROOT, OUT = sys.argv[1], sys.argv[2]
RETRIEVED = '2026-11-26'
COURTS = {'supreme-court': 'Supreme Court of the Republic of the Marshall Islands',
          'high-court': 'High Court of the Republic of the Marshall Islands',
          'traditional-rights-court': 'Traditional Rights Court of the Republic of the Marshall Islands'}
PROTECTED = re.compile(r'juvenile|\badoption\b|custody|guardianship|minor child|in the interest of|'
                       r'sexual (abuse|assault)|\brape\b|incest|mental (health|illness) commitment|domestic violence', re.I)
MONTHS = 'January|February|March|April|May|June|July|August|September|October|November|December'


def target(url):
    name = urllib.parse.unquote(url.rsplit('/', 1)[1])
    return os.path.join(ROOT, 'courts', re.sub(r'[^A-Za-z0-9._-]+', '_', name))


def pdf_text(p):
    d = pymupdf.open(p)
    paras = []
    for page in d:
        for b in page.get_text('blocks'):
            if b[6] != 0:
                continue
            t = re.sub(r'[ \t]*\n[ \t]*', ' ', b[4]).strip()
            t = re.sub(r'\s+', ' ', t)
            if t and not re.fullmatch(r'\d{1,3}|Page \d+( of \d+)?', t):
                paras.append(t)
    return paras, (d.metadata or {}).get('creationDate', '')


def date_from(rec, stem, paras, created):
    if rec.get('date'):
        return rec['date'], 'listing: the date the Judiciary\'s page gives the decision'
    m = re.match(r'(\d{2})(\d{2})(\d{2})-', stem)
    if m:
        try:
            return datetime(2000 + int(m.group(1)), int(m.group(2)), int(m.group(3))).date().isoformat(), 'file name: the yymmdd date the Judiciary puts on the file'
        except ValueError:
            pass
    tail = ' '.join(paras[-12:])
    ds = re.findall(r'(?:Dated|DATED|Entered|ENTERED|Date)[^A-Za-z0-9]{0,6}(?:this \d{1,2}\w{0,2} day of )?((?:' + MONTHS + r') \d{1,2}, \d{4})', tail)
    if ds:
        return datetime.strptime(ds[-1], '%B %d, %Y').date().isoformat(), 'text: the date at the end of the decision'
    m = re.match(r"D:(\d{4})(\d{2})(\d{2})", created or '')
    if m:
        return f'{m.group(1)}-{m.group(2)}-{m.group(3)}', 'pdf: the file\'s creation date (no decision date found)'
    return RETRIEVED, 'retrieved'


def main():
    recs = json.load(open(os.path.join(ROOT, 'courts.json'), encoding='utf-8'))
    held, commits = [], []
    used = set()
    for r in recs:
        p = target(r['url'])
        stem = os.path.splitext(os.path.basename(p))[0]
        if not os.path.exists(p):
            held.append({'url': r['url'], 'why': 'not fetched'})
            continue
        try:
            paras, created = pdf_text(p)
        except Exception as e:
            held.append({'url': r['url'], 'why': f'unreadable: {e!r}'})
            continue
        if sum(len(x) for x in paras) < 300:
            held.append({'url': r['url'], 'why': 'no text layer (image-only; OCR not used)'})
            continue
        probe = ' '.join([r.get('name') or '', stem.replace('-', ' ').replace('_', ' ')] + paras[:25])
        if PROTECTED.search(probe):
            held.append({'url': r['url'], 'why': 'protected (juvenile, adoption, custody, sexual offence or similar): excluded',
                         'match': PROTECTED.search(probe).group(0)})
            continue
        d, basis = date_from(r, stem, paras, created)
        report = stem.upper().startswith('MILR')
        folder = f"{r['court']}/{'reports' if report else d[:4]}"
        path = f'{folder}/{stem.lower()}.md'
        if path in used:
            continue
        used.add(path)
        title = r.get('name') or stem
        head = [f'# {title}', '']
        meta = [f"- Court: {COURTS[r['court']]}"]
        if r.get('number'):
            meta.append(f"- Case: {r['number']}")
        meta.append(f'- Date: {d}')
        meta.append(f"- Language: {'Marshallese' if r['lang'] == 'mh' else 'English'}")
        meta.append(f"- Source: {r['url']}")
        body = '\n'.join(head + meta) + '\n\n' + '\n\n'.join(paras) + '\n'
        commits.append({'path': path, 'body': body, 'date': d, 'basis': basis, 'rec': r, 'title': title, 'report': report})
    commits.sort(key=lambda c: (c['date'], c['path']))
    out = open(OUT, 'wb')
    n = 0
    for c in commits:
        r = c['rec']
        y = int(c['date'][:4])
        dd = c['date'] if y >= 1970 else '1970-01-01'
        when = int(datetime.fromisoformat(dd + 'T12:00:00+12:00').timestamp())
        court = COURTS[r['court']]
        email = f"{r['court']}@rmicourts-org.invalid"
        subj = f"{court.split(' of the')[0]}: {c['title']}" + (f", {r['number']}" if r.get('number') else '')
        subj = subj[:200]
        tr = ['Kind: decision' if not c['report'] else 'Kind: law-report', f'Decided: {c["date"]}', f'Date-basis: {c["basis"]}',
              f'Court: {court}']
        if r.get('number'):
            tr.append(f"Case: {r['number']}")
        tr += [f"Language: {'mh' if r['lang'] == 'mh' else 'en'}", f"Source: {r['url']}", f'Retrieved: {RETRIEVED}']
        msg = (subj + '\n\n' + '\n'.join(tr) + '\n').encode('utf-8')
        out.write(b'commit refs/heads/main\n')
        out.write(f'author {court} <{email}> {when} +1200\n'.encode())
        out.write(f'committer Lexifina <marshall-islands-caselaw@lexifina.com> {when} +1200\n'.encode())
        out.write(f'data {len(msg)}\n'.encode() + msg + b'\n')
        b = c['body'].encode('utf-8')
        out.write(f'M 100644 inline {c["path"]}\n'.encode() + f'data {len(b)}\n'.encode() + b + b'\n\n')
        n += 1
    out.close()
    json.dump(held, open(os.path.join(ROOT, 'caselaw-held.json'), 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
    from collections import Counter
    print(n, 'decisions', Counter(c['rec']['court'] for c in commits), len(held), 'held',
          Counter(h['why'][:30] for h in held))


if __name__ == '__main__':
    main()
