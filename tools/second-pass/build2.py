"""Second pass for marshall-islands-law: amending Acts as enacted (Nitijela acts-by-year), the regulations
library, and the Judiciary's court rules, regulations and local government constitutions -> fast-import stream
appended to refs/heads/main. Usage: build2.py <scratch> <out.fi>"""
import json
import os
import re
import subprocess
import sys
import urllib.parse
from collections import Counter
from datetime import datetime, date

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'tools'))
from caselaw_build import pdf_text  # noqa: E402

ROOT, OUT = sys.argv[1], sys.argv[2]
RETRIEVED = '2026-11-26'
MONTHS = 'January|February|March|April|May|June|July|August|September|October|November|December'
D1 = re.compile(r'(' + MONTHS + r')\s+(\d{1,2})(?:st|nd|rd|th)?,?\s+(\d{4})')
D2 = re.compile(r'(\d{1,2})(?:st|nd|rd|th)?\s+(?:day\s+of\s+)?(' + MONTHS + r'),?\s+(\d{4})')
KEY = re.compile(r'effective|promulgat|adopt|approv|dated|signed|enter|issued|certif|ratif|made', re.I)
JUD = 'RMI Judiciary, rmicourts.org'


def slug(s):
    s = re.sub(r'\bfinal\b', ' ', s.lower())
    return re.sub(r'-+', '-', re.sub(r'[^a-z0-9]+', '-', s)).strip('-')[:80].strip('-')


def rules_path(title):
    """One folder per set of court rules, without its year, so later editions are later commits of the same file."""
    t = re.sub(r'\((?:\d{4}|for courts other than the Supreme Court)?\)', ' ', title, flags=re.I)
    t = re.sub(r'\b(19|20)\d\d\b(?!-\d)', ' ', t)
    return f'court-rules/{slug(t)}/text.md'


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


def text_date(text, lo, hi):
    """A date printed in the text near an adoption/effect keyword, within [lo, hi] years."""
    keys = [(m.start(), m.group(0).lower()) for m in KEY.finditer(text)]
    eff, other = [], []
    for pos, d in dates_in(text):
        if not (lo <= d.year <= hi) or d.isoformat() > RETRIEVED:
            continue
        near = [k for p, k in keys if -60 <= pos - p <= 300]
        if not near:
            continue
        (eff if any(k.startswith('effective') for k in near) else other).append(d)
    if eff:
        return min(eff).isoformat(), 'text: the effective date printed in it'
    if other:
        return max(other).isoformat(), 'text: the date of adoption, approval or signature printed in it'
    return None, None


STOP = {'of', 'the', 'and', 'amended', 'as', 'rmi', 'marshall', 'islands', 'final', 'reg', 'regs', 'in', 'for', 'to',
          'republic', 'revised', 'pops', 'persistent', 'governing', 'act', 'a', 'on', 'pdf'}


def norm_title(t):
    t = re.sub(r'\(([^)]*)\)', lambda m: '' if re.search(r'\d', m.group(1)) else ' ' + m.group(1) + ' ', t.lower())
    t = re.sub(r'regulations?', 'reg', t)
    t = re.sub(r'\bpsc\b', 'public service', t)
    toks = [w for w in re.findall(r'[a-z]+', t) if w not in STOP]
    return ' '.join(sorted(set(toks)))


class SubIndex(dict):
    """Regulations already held, looked up by title words (years and filler ignored; one extra word allowed)."""
    def find(self, title):
        a = set(norm_title(title).split())
        if not a:
            return None
        for k, v in self.items():
            b = set(k.split())
            if a == b:
                return v
            small, big = (a, b) if len(a) <= len(b) else (b, a)
            if len(small) >= 2 and small <= big and len(big - small) <= 1:
                return v
        return None


def scanned(p):
    """True when most pages are a full-page image: the text layer is the publisher's OCR."""
    import pymupdf
    d = pymupdf.open(p)
    n = 0
    for page in d:
        area = abs(page.rect)
        best = 0
        for info in page.get_image_info():
            r = pymupdf.Rect(info['bbox']) & page.rect
            best = max(best, abs(r))
        if area and best / area > 0.7:
            n += 1
    return n * 2 > len(d)


OCR_PATHS = set()


def read(p):
    try:
        paras, created = pdf_text(p)
    except Exception as e:
        return None, None, f'unreadable: {e!r}'
    if sum(len(x) for x in paras) < 300:
        return None, None, 'no text layer (image-only PDF; OCR not used)'
    try:
        if scanned(p):
            OCR_PATHS.add(p)
    except Exception:
        pass
    return paras, created, None


tree = set(subprocess.run(['git', '--git-dir', os.path.join(ROOT, 'repo.git'), 'ls-tree', '-r', '--name-only', 'refs/heads/main'],
                          capture_output=True, text=True, encoding='utf-8').stdout.split('\n'))
have_sub = SubIndex()
for p in tree:
    m = re.match(r'subsidiary/([^/]+)/', p)
    if m:
        have_sub[norm_title(re.sub(r'^\d{4}-\d{4}R?-', '', m.group(1)).replace('-', ' '))] = m.group(1)
held, commits, dup = [], [], []
PL_TITLES = set()
for s in subprocess.run(['git', '--git-dir', os.path.join(ROOT, 'repo.git'), 'log', '--format=%s', 'refs/heads/main', '--', 'public-laws'],
                        capture_output=True, text=True, encoding='utf-8').stdout.split('\n'):
    s = re.sub(r'^P\.L\. [^:]*: ', '', s).replace(', as enacted', '')
    PL_TITLES.add(norm_title(s).replace('association ', 'associations '))
used = set()

# A. Acts as enacted from the acts-by-year lists
fetch_list = {i['url']: i for i in json.load(open(os.path.join(ROOT, 'fetch2-list.json'), encoding='utf-8'))}
for a in json.load(open(os.path.join(ROOT, 'aby_index.json'), encoding='utf-8')):
    it = fetch_list.get(a['url'])
    if not it:
        continue
    p = os.path.join(ROOT, it['out'])
    if not os.path.exists(p):
        held.append({'title': a['title'], 'url': a['url'], 'why': 'not fetched'})
        continue
    paras, created, why = read(p)
    if why:
        held.append({'title': a['title'], 'url': a['url'], 'why': why})
        continue
    try:
        d = datetime.strptime(a['commenced'].split(', ', 1)[1], '%d %B %Y').date().isoformat()
    except Exception:
        held.append({'title': a['title'], 'url': a['url'], 'why': 'no commencement date in the listing'})
        continue
    head = ' '.join(paras)[:4000]
    if re.search(r'MIRC\s*Ch', head[:400]):
        held.append({'title': a['title'], 'url': a['url'], 'why': 'consolidation of the principal Act, not the amending law (Revised Code versions come from the by-title list)'})
        continue
    m = re.search(r'(?:P\.\s?L\.?|Public\s+Law)\s*(?:No\.?\s*)?(\d{4})\s*[-–]\s*(\d{1,3})\b', head)
    year = int(a['number'][:4])
    if m and abs(int(m.group(1)) - year) <= 1:
        pyear, no = int(m.group(1)), int(m.group(2))
        path = f'public-laws/{pyear}/pl-{pyear}-{no:03d}.md'
        label = f'P.L. {pyear}-{no}'
        author = (label, f'pl-{pyear}-{no}@rmiparliament-org.invalid')
    else:
        pyear = year
        if norm_title(a['title']).replace('association ', 'associations ') in PL_TITLES:
            dup.append({'title': a['title'], 'path': 'public-laws (same title)'})
            continue
        path = f'public-laws/{year}/act-{a["number"].lower()}.md'
        label = f'Act {a["number"]}'
        author = ('Office of the Legislative Counsel, Nitijela', 'legislative-counsel@rmiparliament-org.invalid')
    if path in tree:
        dup.append({'title': a['title'], 'path': path})
        continue
    if path in used:
        path = path[:-3] + f'-{a["number"].lower()}.md'
    used.add(path)
    lt = f'\n- Long title: {a["long_title"]}' if a.get('long_title') else ''
    body = (f'# {label}: {a["title"]}\n\n- Legislation number: {a["number"]}{lt}\n- Commenced: {a["commenced"]}\n'
            f'- Source: {a["url"]}\n\n' + '\n\n'.join(paras) + '\n')
    commits.append({'ocr': p in OCR_PATHS, 'path': path, 'body': body, 'date': d,
                    'basis': "commencement: the date the Nitijela's acts-by-year list gives", 'author': author,
                    'subject': f'{label}: {a["title"]}, as enacted', 'kind': 'enactment', 'url': a['url'],
                    'extra': f'Legislation-number: {a["number"]}\n'})

# B. Regulations library (Nitijela)
for r in json.load(open(os.path.join(ROOT, 'reg_index.json'), encoding='utf-8')):
    did = re.search(r'download=(\d+)', r['url']).group(1)
    p = os.path.join(ROOT, 'regs', f'lib-{did}.pdf')
    title = re.sub(r'\.pdf$', '', r['title'], flags=re.I).strip()
    if have_sub.find(title):
        dup.append({'title': title, 'path': 'subsidiary/' + have_sub.find(title)})
        continue
    if not os.path.exists(p):
        held.append({'title': title, 'url': r['url'], 'why': 'not fetched'})
        continue
    paras, created, why = read(p)
    if why:
        held.append({'title': title, 'url': r['url'], 'why': why})
        continue
    ty = [int(y) for y in re.findall(r'\b(19[5-9]\d|20[0-2]\d)\b', title)]
    lo, hi = (min(ty), max(ty) + 2) if ty else (1979, 2026)
    d, basis = text_date(' '.join(paras), lo, hi)
    if not d and r.get('date'):
        try:
            ld = datetime.strptime(r['date'], '%d %B %Y').date()
            if ty and ld.year <= max(ty) + 1:
                d, basis = ld.isoformat(), "listing: the date the Nitijela's regulations page gives the file (no date printed in it)"
        except ValueError:
            pass
    if not d:
        held.append({'title': title, 'url': r['url'], 'why': 'no reliable date'})
        continue
    ministry = re.sub(r'^\d+-', '', r['page'].rsplit('/', 1)[1][:-5]).replace('-', ' ').replace(',', '')
    path = f'subsidiary/{slug(title)}/text.md'
    if path in used:
        path = f'subsidiary/{slug(title)}-{did}/text.md'
    used.add(path)
    have_sub[norm_title(title)] = path.split('/')[1]
    body = f'# {title}\n\n- Listed under: {ministry}\n- Source: {r["url"]}\n\n' + '\n\n'.join(paras) + '\n'
    commits.append({'ocr': p in OCR_PATHS, 'path': path, 'body': body, 'date': d, 'basis': basis,
                    'author': ('Office of the Legislative Counsel, Nitijela', 'legislative-counsel@rmiparliament-org.invalid'),
                    'subject': f'{title}: text as the Nitijela publishes it', 'kind': 'publisher', 'url': r['url'], 'extra': ''})

# C. The Judiciary's documents
RULES = re.compile(r'Rules|Order|Code of Conduct|Cash Bail|Costs and Fees', re.I)
for it in fetch_list.values():
    if not it['out'].startswith('court-docs/'):
        continue
    group, title, url = it['group'].lstrip('﻿').strip(), it['title'], it['url']
    p = os.path.join(ROOT, it['out'])
    if not os.path.exists(p):
        held.append({'title': title, 'url': url, 'why': 'not fetched'})
        continue
    paras, created, why = read(p)
    if why:
        held.append({'title': title, 'url': url, 'why': why})
        continue
    text = ' '.join(paras)
    fn = urllib.parse.unquote(url.rsplit('/', 1)[1])
    ty = [int(y) for y in re.findall(r'\b(19[5-9]\d|20[0-2]\d)\b', title)]
    secondary = None
    if group.startswith('constitution'):
        if 'Marshallese' in title:
            lang = 'marshallese'
        else:
            lang = 'english'
        place = re.sub(r'\s+(English|Marshallese)\s+Version.*$', '', title, flags=re.I).strip()
        place = {'Jalut Atoll': 'Jaluit Atoll', 'Namdrik AToll': 'Namdrik Atoll'}.get(place, place)
        path = f'local-government/{slug(place)}/constitution-{lang}.md'
        d, basis = text_date(text, 1979, 2020)
        name = f'Constitution of {place} Local Government ({lang.capitalize()} version)'
        author = (f'{place} Local Government', f'{slug(place)}-local-government@rmicourts-org.invalid')
        kind = 'enactment'
        secondary = JUD
    elif group.startswith('selected') and not RULES.search(title) or 'Regulation' in title:
        if have_sub.find(title):
            dup.append({'title': title, 'path': 'subsidiary/' + have_sub.find(title)})
            continue
        path = f'subsidiary/{slug(title)}/text.md'
        lo, hi = (min(ty), max(ty) + 2) if ty else (1979, 2026)
        d, basis = text_date(text, lo, hi)
        name = title
        author = ('Office of the Legislative Counsel, Nitijela', 'legislative-counsel@rmiparliament-org.invalid')
        kind = 'publisher'
        secondary = JUD
    else:
        path = rules_path(title)
        name = title
        author = ('RMI Judiciary', 'judiciary@rmicourts-org.invalid')
        kind = 'enactment'
        d = basis = None
        m = re.match(r'(\d{2})(\d{2})(\d{2})-', fn)
        if m:
            try:
                d = date(2000 + int(m.group(1)), int(m.group(2)), int(m.group(3))).isoformat()
                basis = "file name: the yymmdd date the Judiciary puts on the file"
            except ValueError:
                pass
        if not d:
            lo, hi = (min(ty), max(ty) + 1) if ty else (1979, 2026)
            d, basis = text_date(text, lo, hi)
    if not d:
        held.append({'title': title, 'url': url, 'why': 'no reliable date'})
        continue
    if path in used:
        held.append({'title': title, 'url': url, 'why': f'same path as another item ({path})'})
        continue
    used.add(path)
    if path.startswith('subsidiary/'):
        have_sub[norm_title(title)] = path.split('/')[1]
    body = f'# {name}\n\n- Source: {url}\n\n' + '\n\n'.join(paras) + '\n'
    commits.append({'ocr': p in OCR_PATHS, 'path': path, 'body': body, 'date': d, 'basis': basis, 'author': author,
                    'subject': f'{name}: text as the Judiciary publishes it', 'kind': kind, 'url': url,
                    'extra': f'Source-status: secondary copy ({secondary}, {url})\n' if secondary else ''})

# D. FAOLEX (FAO): secondary copies of laws as enacted and regulations the official sites lack in text
PLRE = re.compile(r'(?:P\.\s?L\.?|Public\s+Law)\s*(?:No\.?\s*)?(\d{4})\s*[-–]\s*(\d{1,3})\b', re.I)
FR = os.path.join(ROOT, 'faolex')
ABY = {norm_title(a['title']): a for a in json.load(open(os.path.join(ROOT, 'aby_index.json'), encoding='utf-8'))}
for fn in sorted(os.listdir(os.path.join(FR, 'rec'))):
    doc = json.load(open(os.path.join(FR, 'rec', fn), encoding='utf-8'))['doc']
    types = {t['code'] for t in doc.get('type_of_text') or []}
    if not types & {'L', 'R'}:
        continue
    title = doc['title_of_text'].rstrip('.').strip()
    rec_url = f'https://faolex.fao.org/en/documents/{doc["faolex_id"]}/{doc["slug"]}'
    pdfs = [f for f in doc.get('links_to_full_text') or [] if f.lower().endswith('.pdf')]
    p = os.path.join(FR, 'pdf', pdfs[0]) if pdfs else None
    if not p or not os.path.exists(p):
        held.append({'title': title, 'url': rec_url, 'why': 'not fetched (no full-text PDF)'})
        continue
    paras, created, why = read(p)
    if why:
        held.append({'title': title, 'url': rec_url, 'why': why})
        continue
    if re.search(r'advisory', title, re.I):
        held.append({'title': title, 'url': rec_url, 'why': 'not a legal record (advisory)'})
        continue
    d = doc.get('date_of_text') if not doc.get('has_partial_date_of_text') else None
    if d and d.endswith('-01-01'):
        d = None  # FAOLEX's 1 January is usually a year-only placeholder
    m = PLRE.search(title)
    pdf_url = 'https://faolex.fao.org/docs/pdf/' + pdfs[0]
    if m and (not d or abs(int(m.group(1)) - int(d[:4])) <= 1):
        pyear, no = int(m.group(1)), int(m.group(2))
        path = f'public-laws/{pyear}/pl-{pyear}-{no:03d}.md'
        if path in tree or path in used:
            dup.append({'title': title, 'path': path})
            continue
        label = f'P.L. {pyear}-{no}'
        author = (label, f'pl-{pyear}-{no}@rmiparliament-org.invalid')
        subject, kind = f'{label}: {re.sub(r"\s*\((?:P\.?\s?L|Public Law)[^)]*\)", "", title)}, as enacted', 'enactment'
    elif re.search(r'Court Rules', title):
        path = rules_path(title)
        author = ('RMI Judiciary', 'judiciary@rmicourts-org.invalid')
        subject, kind = f'{title}: text as FAOLEX holds it', 'enactment'
    elif 'R' in types or (re.search(r'\bregulations?\b', title, re.I) and not re.search(r'\bAct\b', title)):
        if have_sub.find(title):
            dup.append({'title': title, 'path': 'subsidiary/' + have_sub.find(title)})
            continue
        path = f'subsidiary/{slug(title)}/text.md'
        if path in used:
            dup.append({'title': title, 'path': path})
            continue
        author = ('Office of the Legislative Counsel, Nitijela', 'legislative-counsel@rmiparliament-org.invalid')
        subject, kind = f'{title}: text as FAOLEX holds it', 'publisher'
    else:
        held.append({'title': title, 'url': rec_url, 'why': 'consolidated or undated copy: version not identifiable'})
        continue
    basis = 'FAOLEX: the date of the text it records'
    if not d:
        hit = ABY.get(norm_title(re.sub(r'\((?:P\.?\s?L|Public Law)[^)]*\)', '', title)))
        if hit:
            try:
                d = datetime.strptime(hit['commenced'].split(', ', 1)[1], '%d %B %Y').date().isoformat()
                basis = "commencement: the date the Nitijela's acts-by-year list gives for this Act"
            except Exception:
                d = None
    if not d:
        yy = int(m.group(1)) if m else int((doc.get('date_of_text') or '0000')[:4])
        d, basis = text_date(' '.join(paras), yy - 1, yy + 1) if yy else (None, None)
    if not d:
        held.append({'title': title, 'url': rec_url, 'why': 'no reliable date (FAOLEX gives only a year)'})
        continue
    used.add(path)
    if path.startswith('subsidiary/'):
        have_sub[norm_title(title)] = path.split('/')[1]
    body = f'# {title}\n\n- FAOLEX record: {rec_url}\n- Source: {pdf_url}\n\n' + '\n\n'.join(paras) + '\n'
    commits.append({'ocr': p in OCR_PATHS, 'path': path, 'body': body, 'date': d,
                    'basis': basis, 'author': author, 'subject': subject,
                    'kind': kind, 'url': pdf_url,
                    'extra': f'Source-status: secondary copy (FAOLEX, {rec_url})\n'})

commits.sort(key=lambda c: (c['date'], c['path']))
out = open(OUT, 'wb')
first = True
for c in commits:
    real = c['date']
    gd = real if real >= '1970-01-01' else '1970-01-01'
    when = int(datetime.fromisoformat(gd + 'T12:00:00+12:00').timestamp())
    subj = c['subject'] if real >= '1970-01-01' else f'{c["subject"]} ({real})'
    msg = (f'{subj}\n\nKind: {c["kind"]}\nIn-force: {real}\nIn-force-basis: {c["basis"]}\n'
           f'Act: {c["path"][:-3] if not c["path"].endswith("/text.md") else c["path"][:-8]}\n'
           f'{c["extra"]}{"Text-source: publisher OCR\n" if c["ocr"] else ""}Source: {c["url"]}\nRetrieved: {RETRIEVED}\n').encode('utf-8')
    an, ae = c['author']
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
json.dump({'held': held, 'duplicates': dup}, open(os.path.join(ROOT, 'build2-held.json'), 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
print(len(commits), 'commits;', Counter(c['path'].split('/')[0] for c in commits), len(held), 'held',
      Counter(h['why'][:30] for h in held), len(dup), 'duplicates')
