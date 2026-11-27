"""Correction (2026-11-27): Public Laws dated by the day the Nitijela uploaded the file.

The first build dated 68 Public Laws by the date the Nitijela's Public Laws page gives the file, which is its upload
day, not a day the law was certified or took effect. This removes them in one `Kind: correction` commit and adds back
each one that has a reliable date: the commencement in the Nitijela's acts-by-year list (title and year matching),
else the certification date printed with the law. The rest stay out (held).
Usage: fix_pl_dates.py <scratch> <repo.git> <out.fi>
"""
import json
import os
import re
import subprocess
import sys
from datetime import datetime

ROOT, GITDIR, OUT = sys.argv[1], sys.argv[2], sys.argv[3]


def git(*a):
    return subprocess.run(['git', '--git-dir', GITDIR] + list(a), capture_output=True, text=True, encoding='utf-8').stdout


MONTHS = 'January|February|March|April|May|June|July|August|September|October|November|December'
STOP = {'of', 'the', 'and', 'amended', 'as', 'rmi', 'marshall', 'islands', 'final', 'in', 'for', 'to',
        'republic', 'act', 'a', 'on', 'pdf'}


def norm_title(t):
    t = re.sub(r'\(([^)]*)\)', lambda m: ' ' + m.group(1) + ' ', t.lower())
    t = re.sub(r'\b(19|20)\d\d\b', ' ', t)
    t = t.replace('associations', 'association')
    return ' '.join(sorted({w for w in re.findall(r'[a-z]+', t) if w not in STOP}))


aby = json.load(open(os.path.join(ROOT, 'aby_index.json'), encoding='utf-8'))
ABY = {}
for a in aby:
    ABY.setdefault(norm_title(a['title']), []).append(a)


def commenced(a):
    try:
        return datetime.strptime(a['commenced'].split(', ', 1)[1], '%d %B %Y').date().isoformat()
    except Exception:
        return None


CERT = re.compile(r'(?:certif|certify|certified)[^.]{0,400}?(?:(\d{1,2})(?:st|nd|rd|th)?\s+day\s+of\s+(' + MONTHS + r'),?\s+(\d{4})|(' + MONTHS + r')\s+(\d{1,2}),?\s+(\d{4}))', re.I | re.S)

log = git('log', '--format=%H%x1f%an%x1f%ae%x1f%B%x1e', 'refs/heads/main', '--', 'public-laws')
items = []
for rec in log.split('\x1e'):
    rec = rec.strip('\n')
    if not rec:
        continue
    sha, an, ae, body = rec.split('\x1f')
    if 'In-force-basis: listing:' not in body:
        continue
    act = re.search(r'^Act: (\S+)', body, re.M).group(1)
    items.append({'sha': sha, 'an': an, 'ae': ae, 'body': body, 'path': act + '.md'})

tree = set(git('ls-tree', '-r', '--name-only', 'refs/heads/main').split('\n'))
fixed, held = [], []
for it in items:
    if it['path'] not in tree:
        held.append({'path': it['path'], 'why': 'no longer in the tree'})
        continue
    subj = it['body'].split('\n')[0]
    m = re.match(r'P\.L\. (\d{4})-(\d+): (.*?)(?:, as enacted)?$', subj) or re.match(r'P\.L\. (\d{4}) \(_(\d+)_(.*?)\):', subj)
    if not m:
        held.append({'path': it['path'], 'why': 'subject not understood'})
        continue
    pyear = int(m.group(1))
    title = m.group(3)
    text = git('show', f'refs/heads/main:{it["path"]}')
    d = basis = None
    for a in ABY.get(norm_title(title), []):
        c = commenced(a)
        if c and abs(int(c[:4]) - pyear) <= 1:
            d, basis = c, "commencement: the date the Nitijela's acts-by-year list gives for this Act"
            break
    if not d:
        for cm in CERT.finditer(text):
            try:
                if cm.group(1):
                    dd = datetime.strptime(f'{cm.group(2).title()} {cm.group(1)} {cm.group(3)}', '%B %d %Y').date()
                else:
                    dd = datetime.strptime(f'{cm.group(4).title()} {cm.group(5)} {cm.group(6)}', '%B %d %Y').date()
            except ValueError:
                continue
            if pyear - 1 <= dd.year <= pyear + 1:
                d, basis = dd.isoformat(), 'certification: the date of the certificate printed with the law'
                break
    if not d:
        held.append({'path': it['path'], 'title': title, 'why': 'no commencement in the acts-by-year list and no certificate date'})
        continue
    fixed.append(dict(it, date=d, basis=basis, text=text, subj=subj))

out = open(OUT, 'wb')
now = int(datetime.fromisoformat('2026-11-27T12:00:00+12:00').timestamp())
msg = ('Public Laws dated by the day the Nitijela uploaded them: removed, the datable ones added again\n\n'
       f'{len(items)} Public Laws had been dated by the date the Nitijela\'s Public Laws page gives the file, which is the '
       'day it was uploaded (many on the same day), not a day the law was certified or took effect. They are removed here. '
       f'The next {len(fixed)} commits add back those with a reliable date: the commencement in the Nitijela\'s acts-by-year '
       f'list, else the certificate printed with the law. {len(held)} stay out until a date is found.\n\n'
       'Kind: correction\nReason: dated by upload day, not by certification or commencement\n' +
       ''.join(f'Corrects: {it["sha"]}\n' for it in items))
m = msg.encode('utf-8')
out.write(b'commit refs/heads/main\n')
out.write(f'author Lexifina <marshall-islands-law@lexifina.com> {now} +1200\n'.encode())
out.write(f'committer Lexifina <marshall-islands-law@lexifina.com> {now} +1200\n'.encode())
out.write(f'data {len(m)}\n'.encode() + m + b'\nfrom refs/heads/main^0\n')
for it in items:
    if it['path'] in tree:
        out.write(f'D {it["path"]}\n'.encode('utf-8'))
out.write(b'\n')
for it in sorted(fixed, key=lambda x: (x['date'], x['path'])):
    when = int(datetime.fromisoformat(it['date'] + 'T12:00:00+12:00').timestamp())
    body = it['body']
    body = re.sub(r'^In-force: .*$', f'In-force: {it["date"]}', body, flags=re.M)
    body = re.sub(r'^In-force-basis: .*$', f'In-force-basis: {it["basis"]}', body, flags=re.M)
    body = body.rstrip('\n') + f'\nCorrects: {it["sha"]}\n'
    m = body.encode('utf-8')
    out.write(b'commit refs/heads/main\n')
    out.write(f'author {it["an"]} <{it["ae"]}> {when} +1200\n'.encode('utf-8'))
    out.write(f'committer Lexifina <marshall-islands-law@lexifina.com> {when} +1200\n'.encode())
    out.write(f'data {len(m)}\n'.encode() + m + b'\n')
    t = it['text'].encode('utf-8')
    out.write(f'M 100644 inline {it["path"]}\n'.encode('utf-8') + f'data {len(t)}\n'.encode() + t + b'\n\n')
out.close()
json.dump(held, open(os.path.join(ROOT, 'fix-pl-held.json'), 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
print(len(items), 'upload-dated;', len(fixed), 're-dated;', len(held), 'held')
for it in fixed[:8]:
    print(it['date'], it['subj'][:70], '|', it['basis'][:40])
