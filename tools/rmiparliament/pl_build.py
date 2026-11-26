"""Public Laws as enacted -> fast-import stream appended to main of marshall-islands-law.
Usage: pl_build.py <scratch> <out.fi>
"""
import json
import os
import re
import sys
from datetime import datetime, date

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from caselaw_build import pdf_text  # noqa: E402

ROOT, OUT = sys.argv[1], sys.argv[2]
RETRIEVED = '2026-11-26'
MONTHS = 'January|February|March|April|May|June|July|August|September|October|November|December'
D1 = re.compile(r'((?:' + MONTHS + r'))\s+(\d{1,2})(?:st|nd|rd|th)?,?\s+(\d{4})')
D2 = re.compile(r'(\d{1,2})(?:st|nd|rd|th)?\s+(?:day\s+of\s+)?((?:' + MONTHS + r')),?\s+(\d{4})')


def dates_in(s):
    out = []
    for m in D1.finditer(s):
        try:
            out.append((m.start(), datetime.strptime(f'{m.group(1)} {m.group(2)} {m.group(3)}', '%B %d %Y').date()))
        except ValueError:
            pass
    for m in D2.finditer(s):
        try:
            out.append((m.start(), datetime.strptime(f'{m.group(2)} {m.group(1)} {m.group(3)}', '%B %d %Y').date()))
        except ValueError:
            pass
    return out


def main():
    recs = json.load(open(os.path.join(ROOT, 'pl_index.json'), encoding='utf-8'))
    held, commits, used = [], [], set()
    for r in recs:
        did = re.search(r'download=(\d+)', r['url']).group(1)
        p = os.path.join(ROOT, 'pl', f'{did}.pdf')
        m = re.match(r'P\.?\s*L\.?\s*(\d{4})\s*[-–]\s*(\d+)\s*(.*)$', r['title'])
        if m:
            year, no, name = int(m.group(1)), int(m.group(2)), m.group(3).strip(' -:')
            key = f'pl-{year}-{no:03d}'
        else:
            ym = re.search(r'(\d{4})', r['title']) or re.search(r'-(\d{4})\.html', r['year_page'])
            year, no, name = int(ym.group(1)), None, re.sub(r'^P\.?\s*L\.?\s*(\d{4})?\s*[-–]?\s*', '', r['title']).strip()
            key = f'pl-{year}-download-{did}'
        if not os.path.exists(p):
            held.append({'title': r['title'], 'url': r['url'], 'why': 'not fetched'})
            continue
        try:
            paras, created = pdf_text(p)
        except Exception as e:
            held.append({'title': r['title'], 'url': r['url'], 'why': f'unreadable: {e!r}'})
            continue
        if sum(len(x) for x in paras) < 300:
            held.append({'title': r['title'], 'url': r['url'], 'why': 'no text layer (image-only; OCR not used)'})
            continue
        path = f'public-laws/{year}/{key}.md'
        if path in used:
            path = f'public-laws/{year}/{key}-{did}.md'
        used.add(path)
        text = ' '.join(paras)
        d = basis = None
        ci = [mm.start() for mm in re.finditer(r'[Cc]ertif', text)]
        cands = []
        for pos, dd in dates_in(text):
            if any(0 <= pos - c <= 900 for c in ci) and year - 1 <= dd.year <= year + 1 and dd.isoformat() <= RETRIEVED:
                cands.append(dd)
        if cands:
            d, basis = max(cands).isoformat(), 'certification: the date of the certificate printed with the law'
        else:
            try:
                d = datetime.strptime(r['date'], '%d %B %Y').date().isoformat()
                basis = 'listing: the date the Nitijela\'s Public Laws page gives the file (upload; no certificate date found)'
            except Exception:
                d, basis = RETRIEVED, 'retrieved'
        label = f'P.L. {year}-{no}' if no is not None else f'P.L. {year} ({name})'
        body = f'# {label}: {name}\n\n- Source: {r["url"]}\n\n' + '\n\n'.join(paras) + '\n'
        commits.append({'path': path, 'body': body, 'date': d, 'basis': basis, 'label': label, 'name': name,
                        'year': year, 'no': no, 'url': r['url']})
    commits.sort(key=lambda c: (c['date'], c['path']))
    out = open(OUT, 'wb')
    first = True
    for c in commits:
        when = int(datetime.fromisoformat(c['date'] + 'T12:00:00+12:00').timestamp())
        ae = f'pl-{c["year"]}-{c["no"]}@rmiparliament-org.invalid' if c['no'] is not None else 'legislative-counsel@rmiparliament-org.invalid'
        an = c['label'] if c['no'] is not None else 'Office of the Legislative Counsel, Nitijela'
        msg = (f'{c["label"]}: {c["name"]}, as enacted\n\n'
               f'Kind: enactment\nIn-force: {c["date"]}\nIn-force-basis: {c["basis"]}\n'
               f'Act: {c["path"][:-3]}\nSource: {c["url"]}\nRetrieved: {RETRIEVED}\n').encode('utf-8')
        out.write(b'commit refs/heads/main\n')
        out.write(f'author {an} <{ae}> {when} +1200\n'.encode('utf-8'))
        out.write(f'committer Lexifina <marshall-islands-law@lexifina.com> {when} +1200\n'.encode())
        out.write(f'data {len(msg)}\n'.encode() + msg + b'\n')
        if first:
            out.write(b'from refs/heads/main^0\n')
            first = False
        b = c['body'].encode('utf-8')
        out.write(f'M 100644 inline {c["path"]}\n'.encode('utf-8') + f'data {len(b)}\n'.encode() + b + b'\n\n')
    out.close()
    json.dump(held, open(os.path.join(ROOT, 'pl-held.json'), 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
    from collections import Counter
    print(len(commits), 'public laws;', len(held), 'held', Counter(h['why'][:25] for h in held),
          Counter(c['basis'].split(':')[0] for c in commits))


if __name__ == '__main__':
    main()
