"""Third pass for marshall-islands-law: Nitijela files that the site no longer links (amending Acts, Public Laws in
its old download area, regulations), Public Laws and regulations the Judiciary once posted, and the Maritime
Regulations (MI-108) of the Maritime Administrator -> fast-import stream appended to refs/heads/main.

Dating (never the day a file was read):
  * an Act in the Nitijela's acts-by-year list: the commencement that list gives;
  * otherwise a date printed in the text next to an effect/certification/approval word (build2.text_date);
  * otherwise held.
Usage: build3.py <scratch> <repo.git> <out.fi>
"""
import hashlib
import json
import os
import re
import subprocess
import sys
import urllib.parse
from collections import Counter
from datetime import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), 'rmiparliament'))
from caselaw_build import pdf_text  # noqa: E402

ROOT, GITDIR, OUT = sys.argv[1], sys.argv[2], sys.argv[3]
RETRIEVED = '2026-11-27'
MONTHS = 'January|February|March|April|May|June|July|August|September|October|November|December'
D1 = re.compile(r'(' + MONTHS + r')\s+(\d{1,2})(?:st|nd|rd|th)?,?\s+(\d{4})', re.I)
D2 = re.compile(r'(\d{1,2})(?:st|nd|rd|th)?\s+(?:day\s+of\s+)?(' + MONTHS + r'),?\s+(\d{4})', re.I)
KEY = re.compile(r'effective|promulgat|adopt|approv|signed|enter|issued|certif|ratif|made|passed|enacted', re.I)
STOP = {'of', 'the', 'and', 'amended', 'as', 'rmi', 'marshall', 'islands', 'final', 'reg', 'regs', 'in', 'for', 'to',
        'republic', 'revised', 'act', 'a', 'on', 'pdf', 'pl', 'p', 'l', 'no', 'nb', 'nd'}


def slug(s):
    return re.sub(r'-+', '-', re.sub(r'[^a-z0-9]+', '-', s.lower())).strip('-')[:80].strip('-')


def norm_title(t):
    t = re.sub(r'\(([^)]*)\)', lambda m: ' ' + m.group(1) + ' ', t.lower())
    t = re.sub(r'regulations?', 'reg', t)
    t = re.sub(r'\b(19|20)\d\d\b', ' ', t)
    return ' '.join(sorted({w for w in re.findall(r'[a-z]+', t) if w not in STOP}))


def dates_in(s):
    out = []
    for m in D1.finditer(s):
        try:
            out.append((m.start(), datetime.strptime(f'{m.group(1).title()} {m.group(2)} {m.group(3)}', '%B %d %Y').date()))
        except ValueError:
            pass
    for m in D2.finditer(s):
        try:
            out.append((m.start(), datetime.strptime(f'{m.group(2).title()} {m.group(1)} {m.group(3)}', '%B %d %Y').date()))
        except ValueError:
            pass
    return out


def text_date(text, lo, hi):
    keys = [(m.start(), m.group(0).lower()) for m in KEY.finditer(text)]
    eff, other = [], []
    for pos, d in dates_in(text):
        if not (lo <= d.year <= hi) or d.isoformat() > RETRIEVED:
            continue
        near = [k for p, k in keys if -80 <= pos - p <= 300]
        if not near:
            continue
        (eff if any(k.startswith('effective') for k in near) else other).append(d)
    if eff:
        return min(eff).isoformat(), 'text: the effective date printed in it'
    if other:
        return max(other).isoformat(), 'text: the date of certification, approval or signature printed in it'
    return None, None


def scanned(p):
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


def read(p):
    try:
        paras, created = pdf_text(p)
    except Exception as e:
        return None, f'unreadable: {e!r}', False
    if sum(len(x) for x in paras) < 300:
        return None, 'no text layer (image-only PDF; OCR not used)', False
    try:
        ocr = scanned(p)
    except Exception:
        ocr = False
    return paras, None, ocr


def git(*a):
    return subprocess.run(['git', '--git-dir', GITDIR] + list(a), capture_output=True, text=True, encoding='utf-8').stdout


tree = set(git('ls-tree', '-r', '--name-only', 'refs/heads/main').split('\n'))
PL_TITLES = set()
for s in git('log', '--format=%s', 'refs/heads/main', '--', 'public-laws').split('\n'):
    s = re.sub(r'^(P\.L\.|Act) [^:]*: ', '', s).replace(', as enacted', '')
    PL_TITLES.add(norm_title(s))
SUB = {}
for p in tree:
    m = re.match(r'subsidiary/([^/]+)/', p)
    if m:
        SUB[norm_title(re.sub(r'^\d{4}-\d{4}R?-', '', m.group(1)).replace('-', ' '))] = m.group(1)

aby = json.load(open(os.path.join(ROOT, 'aby_index.json'), encoding='utf-8'))
ABY_NUM = {a['number']: a for a in aby}
ABY_TITLE = {}
for a in aby:
    ABY_TITLE.setdefault(norm_title(a['title']), a)


def commenced(a):
    try:
        return datetime.strptime(a['commenced'].split(', ', 1)[1], '%d %B %Y').date().isoformat()
    except Exception:
        return None


def load(sub):
    p = os.path.join(ROOT, sub, 'list.json')
    items = json.load(open(p, encoding='utf-8-sig'))
    st = json.load(open(os.path.join(ROOT, sub, 'status.json'), encoding='utf-8'))
    for it in items:
        s = st.get(it['path'])
        if s and s['result'] in ('live', 'wayback'):
            it['out'] = s['out']
            it['how'] = s['result']
            it['capture'] = s.get('capture')
            it['url'] = it.get('live') or ('https://rmiparliament.org' + it['path'])
            yield it


held, commits, dup = [], [], []
seen_hash, used = set(), set()


def source_lines(it, publisher):
    if it['how'] == 'wayback':
        return (f'Source-status: secondary copy (Internet Archive capture of the {publisher} file, which the live site '
                f'no longer serves, {it["capture"]})\n')
    return ''


def pl_entry(it, pyear, no, title, d, basis, publisher, paras, ocr, extra=''):
    path = f'public-laws/{pyear}/pl-{pyear}-{no:03d}.md'
    if path in tree or path in used:
        dup.append({'title': title, 'path': path})
        return
    if norm_title(title) in PL_TITLES:
        dup.append({'title': title, 'path': 'public-laws (same title)'})
        return
    used.add(path)
    PL_TITLES.add(norm_title(title))
    label = f'P.L. {pyear}-{no}'
    body = f'# {label}: {title}\n\n- Source: {it["url"]}\n\n' + '\n\n'.join(paras) + '\n'
    commits.append({'path': path, 'body': body, 'date': d, 'basis': basis, 'ocr': ocr,
                    'author': (label, f'pl-{pyear}-{no}@rmiparliament-org.invalid'),
                    'subject': f'{label}: {title}, as enacted', 'kind': 'enactment', 'url': it['url'],
                    'extra': extra + source_lines(it, publisher)})


def prep(it):
    paras, why, ocr = read(it['out'])
    if why:
        held.append({'url': it['url'], 'why': why})
        return None, None
    h = hashlib.sha1('\n'.join(paras).encode()).hexdigest()
    if h in seen_hash:
        dup.append({'url': it['url'], 'path': 'same text as another file in this pass'})
        return None, None
    seen_hash.add(h)
    return paras, ocr


PL_RE = re.compile(r'(?:P\.\s?L\.?|Public\s+Law|PL)\s*(?:No\.?\s*)?[\s_.-]*(\d{4})\s*[-–_]\s*(\d{1,3})(?!\d)', re.I)

# A. Nitijela: amending Acts and Public Laws in the old download area, unlisted principal Acts
for it in load('p3'):
    fn = urllib.parse.unquote(it['path'].rsplit('/', 1)[1])
    if it['kind'] == 'subordinate':
        continue  # handled in C
    paras, ocr = prep(it)
    if paras is None:
        continue
    head = ' '.join(paras)[:4000]
    if re.search(r'MIRC\s*Ch', head[:600]):
        held.append({'url': it['url'], 'why': 'consolidation of the principal Act (Revised Code versions come from the by-title list)'})
        continue
    if it['kind'] in ('amending', 'principal-unlisted-act'):
        m = re.search(r'/(\d{4}-\d{2,4})A?/', it['path'])
        num = m.group(1) if m else ''
        a = ABY_NUM.get(num)
        if it['kind'] == 'principal-unlisted-act' and not a:
            held.append({'url': it['url'], 'why': 'principal Act no longer listed; no commencement in the acts-by-year list'})
            continue
        title = a['title'] if a else None
        d, basis = (commenced(a), "commencement: the date the Nitijela's acts-by-year list gives") if a else (None, None)
        if not title:
            t = re.match(r'(.{10,160}?(?:Act|ACT),?\s*\d{4})', head)
            title = re.sub(r'\s+', ' ', t.group(1)).strip() if t else None
        if not d:
            d, basis = text_date(' '.join(paras), int(it['path'].split('/')[5][:4]) - 1, int(it['path'].split('/')[5][:4]) + 2) if re.match(r'\d{4}', it['path'].split('/')[5]) else (None, None)
        if not d or not title:
            held.append({'url': it['url'], 'why': 'no reliable date or title'})
            continue
        pm = PL_RE.search(head)
        year = int(d[:4])
        if pm and abs(int(pm.group(1)) - year) <= 2:
            pl_entry(it, int(pm.group(1)), int(pm.group(2)), title, d, basis, "Nitijela's", paras, ocr,
                     f'Legislation-number: {num}\n' if num else '')
        else:
            path = f'public-laws/{year}/act-{num.lower() or slug(title)}.md'
            if path in tree or path in used or norm_title(title) in PL_TITLES:
                dup.append({'title': title, 'path': path})
                continue
            used.add(path)
            PL_TITLES.add(norm_title(title))
            body = f'# {title}\n\n- Legislation number: {num}\n- Source: {it["url"]}\n\n' + '\n\n'.join(paras) + '\n'
            commits.append({'path': path, 'body': body, 'date': d, 'basis': basis, 'ocr': ocr,
                            'author': ('Office of the Legislative Counsel, Nitijela', 'legislative-counsel@rmiparliament-org.invalid'),
                            'subject': f'Act {num}: {title}, as enacted', 'kind': 'enactment', 'url': it['url'],
                            'extra': (f'Legislation-number: {num}\n' if num else '') + source_lines(it, "Nitijela's")})
        continue
    # phoca: Public Laws by file name
    m = PL_RE.search(fn)
    if not m:
        held.append({'url': it['url'], 'why': 'no Public Law number in the file name'})
        continue
    pyear, no = int(m.group(1)), int(m.group(2))
    title = re.sub(r'\.pdf$', '', fn[m.end():], flags=re.I)
    title = re.sub(r'(?<=[a-z])(?=Act)', ' ', re.sub(r'[_]+', ' ', title)).strip(' -_.')
    title = re.sub(r'\s+', ' ', re.sub(r'(Act)\s?(\d{4})', r'\1 \2', title))
    a = ABY_TITLE.get(norm_title(title))
    if a and commenced(a) and abs(int(commenced(a)[:4]) - pyear) <= 1:
        d, basis = commenced(a), "commencement: the date the Nitijela's acts-by-year list gives"
        title = a['title']
    else:
        d, basis = text_date(' '.join(paras), pyear - 1, pyear + 1)
    if not d:
        held.append({'url': it['url'], 'why': 'no reliable date (not in the acts-by-year list; no certification date printed)'})
        continue
    pl_entry(it, pyear, no, title, d, basis, "Nitijela's", paras, ocr)


def reg_entry(it, title, paras, ocr, publisher, author, secondary=None, lo=1979, hi=2026, num=None):
    if SUB_find(title):
        dup.append({'title': title, 'path': 'subsidiary/' + SUB_find(title)})
        return
    ty = [int(y) for y in re.findall(r'\b(19[7-9]\d|20[0-2]\d)\b', title)]
    if ty:
        lo, hi = min(ty) - 1, max(ty) + 1
    d, basis = text_date(' '.join(paras), lo, hi)
    if not d:
        held.append({'url': it['url'], 'title': title, 'why': 'no reliable date printed'})
        return
    path = f'subsidiary/{num + "-" if num else ""}{slug(title)}/text.md'
    if path in tree or path in used:
        dup.append({'title': title, 'path': path})
        return
    used.add(path)
    SUB[norm_title(title)] = slug(title)
    body = f'# {title}\n\n- Source: {it["url"]}\n\n' + '\n\n'.join(paras) + '\n'
    extra = source_lines(it, publisher)
    if secondary and not extra:
        extra = f'Source-status: secondary copy ({secondary}, {it["url"]})\n'
    elif secondary:
        extra = extra.replace('Source-status: secondary copy (', f'Source-status: secondary copy ({secondary}; ')
    commits.append({'path': path, 'body': body, 'date': d, 'basis': basis, 'ocr': ocr, 'author': author,
                    'subject': f'{title}: text as made', 'kind': 'regulation', 'url': it['url'], 'extra': extra})


def SUB_find(title):
    a = set(norm_title(title).split())
    if not a:
        return None
    for k, v in SUB.items():
        b = set(k.split())
        if a == b:
            return v
        small, big = (a, b) if len(a) <= len(b) else (b, a)
        if len(small) >= 2 and small <= big and len(big - small) <= 1:
            return v
    return None


# C. Nitijela regulations (SUBORDINATE)
LC = ('Office of the Legislative Counsel, Nitijela', 'legislative-counsel@rmiparliament-org.invalid')
for it in load('p3'):
    if it['kind'] != 'subordinate':
        continue
    if '2002-0001' in it['path']:
        held.append({'url': it['url'], 'why': 'Anti-Money Laundering Regulations 2002: held (no reliable date; see the earlier correction)'})
        continue
    num = re.search(r'/(\d{4}-\d{4}R?)/', it['path']).group(1)
    if any(re.match(rf'subsidiary/{num.rstrip("R")}R?-', p) for p in tree):
        dup.append({'url': it['url'], 'path': f'subsidiary/{num}-...'})
        continue
    paras, ocr = prep(it)
    if paras is None:
        continue
    joined = ' '.join(paras[:60])
    m = re.search(r'may be cited as (?:the )?["“]?([^"”]{5,120}?(?:Regulations?|Rules?)(?:,? (?:of )?\d{4})?)', joined, re.I)
    t = m.group(1) if m else next((p for p in paras[:15] if re.search(r'REGULATIONS?\b|RULES\b', p) and len(p) < 120), None)
    if not t:
        held.append({'url': it['url'], 'why': 'no title found'})
        continue
    title = re.sub(r'\s+', ' ', t).strip(' .,"')
    if title.isupper():
        title = title.title()
    reg_entry(it, title, paras, ocr, "Nitijela's", LC, num=num)

# E. The Judiciary's former uploads: Public Laws and regulations
JUD = ('RMI Judiciary, rmicourts.org')
for it in load('p3c'):
    if it['kind'] != 'law':
        continue
    fn = it['name']
    paras, ocr = prep(it)
    if paras is None:
        continue
    m = PL_RE.search(fn)
    if m:
        pyear, no = int(m.group(1)), int(m.group(2))
        title = re.sub(r'\.pdf$', '', fn[m.end():], flags=re.I).replace('-', ' ').strip()
        title = re.sub(r'^NB No\.? \S+ ', '', title)
        title = re.sub(r'\s+1$', '', re.sub(r'(?i)act(\d{4})', r'Act \1', title)).strip()
        a = ABY_TITLE.get(norm_title(title))
        if a and commenced(a) and abs(int(commenced(a)[:4]) - pyear) <= 1:
            d, basis = commenced(a), "commencement: the date the Nitijela's acts-by-year list gives"
            title = a['title']
        else:
            d, basis = text_date(' '.join(paras), pyear - 1, pyear + 1)
        if not d:
            held.append({'url': it['url'], 'why': 'no reliable date'})
            continue
        it2 = dict(it)
        pl_entry(it2, pyear, no, title.title() if title.isupper() else title, d, basis, "Judiciary's", paras, ocr,
                 '' if it['how'] == 'wayback' else f'Source-status: secondary copy (RMI Judiciary, {it["url"]})\n')
        continue
    if re.search(r'legal-aid', fn, re.I):
        held.append({'url': it['url'], 'why': 'superseded edition of a court order already here (later edition is current)'})
        continue
    title = re.sub(r'\.pdf$', '', fn, flags=re.I)
    title = re.sub(r'-?(FINAL|PDF_?\d*|Final)\b', '', title).replace('_', ' ').replace('-', ' ')
    title = re.sub(r'\s+', ' ', title).strip()
    title = re.sub(r'(?i)\bregs\b', 'Regulations', title)
    title = title[:1].upper() + title[1:] if not title.isupper() else title.title()
    reg_entry(it, title, paras, ocr, "Judiciary's", ('RMI Judiciary', 'judiciary@rmicourts-org.invalid'),
              secondary='copy posted by the RMI Judiciary')

# D. Maritime Regulations (MI-108), Maritime Administrator: one commit per revision.
# Each revision prints only its month ("Rev. Mar/2021"); it is dated by the PDF's creation date (the day this
# reprint was produced, as for the Nitijela's consolidations) when that falls in the printed month or within the
# 62 days after it; otherwise held.
MIR = re.compile(r'Rev\.?\s*(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\w*/(\d{4})')
MON = {m: i for i, m in enumerate(['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'], 1)}
import pymupdf  # noqa: E402
mi = {}
# NOT USED: International Registries' terms (register-iri.com/terms-conditions) say "Reproduction of any material on
# the Site, other than for personal use, is prohibited without the prior written consent of IRI." Held for permission.
for it in (load('p3i') if os.environ.get('MH_IRI_PERMITTED') else []):
    paras, why, ocr = read(it['out'])
    if why:
        held.append({'url': it.get('capture') or it['url'], 'why': why})
        continue
    m = MIR.search(' '.join(paras[:40]))
    cd = re.match(r'D:(\d{4})(\d{2})(\d{2})', pymupdf.open(it['out']).metadata.get('creationDate') or '')
    if not m or not cd:
        held.append({'url': it.get('capture') or it['url'], 'why': 'MI-108 revision without a revision month or creation date'})
        continue
    ry, rm = int(m.group(2)), MON[m.group(1)]
    created = datetime(int(cd.group(1)), int(cd.group(2)), int(cd.group(3))).date()
    start = datetime(ry, rm, 1).date()
    end = datetime(ry + (rm == 12), rm % 12 + 1, 1).date()
    if not (start <= created and (created - end).days <= 62):
        held.append({'url': it.get('capture') or it['url'], 'why': f'MI-108 reissue of Rev. {m.group(1)}/{ry} created {created}, outside the revision month'})
        continue
    label = f'{m.group(1)}/{ry}'
    if label in mi and mi[label][0] <= created.isoformat():
        dup.append({'url': it.get('capture') or it['url'], 'path': f'MI-108 Rev. {label} already taken'})
        continue
    mi[label] = (created.isoformat(), it, paras, ocr, label)
last_text = None
for d, it, paras, ocr, label in sorted(mi.values(), key=lambda x: x[0]):
    if paras == last_text:
        continue
    last_text = paras
    url = 'https://www.register-iri.com/wp-content/uploads/MI-108.pdf'
    body = f'# Marshall Islands Maritime Regulations (MI-108)\n\n- Revision: {label}\n- Source: {url}\n\n' + '\n\n'.join(paras) + '\n'
    extra = ''
    if it['how'] == 'wayback':
        extra = (f'Source-status: secondary copy (Internet Archive capture of the Maritime Administrator\'s MI-108 as it '
                 f'stood then; the live file now holds a later revision, {it["capture"]})\n')
    commits.append({'path': 'subsidiary/maritime-regulations-mi-108/text.md', 'body': body, 'date': d,
                     'basis': f'reprint-date: the PDF\'s creation date, within the revision month it prints (Rev. {label})', 'ocr': ocr,
                     'author': ('Maritime Administrator, Republic of the Marshall Islands', 'maritime-administrator@register-iri-com.invalid'),
                     'subject': f'Maritime Regulations (MI-108), Rev. {label}', 'kind': 'regulation',
                     'url': url, 'extra': extra})
# F. The Constitution as adopted in 1979, in Marshallese (the Judiciary's scan, with the publisher's text layer).
#    Its closing section (Section 6, 'Ran eo enaj jejet kitien Jemen-Ei in') sets 1 May 1979, after approval at the referendum.
for it in load('p3m'):
    paras, why, ocr = read(it['out'])
    if why:
        held.append({'url': it['url'], 'why': why})
        continue
    body = ('# Jemen-Ei in an Republic eo an Majol (Constitution of the Republic of the Marshall Islands), 1979: '
            'Marshallese text\n\n- Adopted by the Marshall Islands Constitutional Convention; in force 1 May 1979\n'
            f'- Source: {it["url"]}\n- Text: the text layer of the Judiciary\'s scan of the typed original, as it reads '
            '(not corrected)\n\n' + '\n\n'.join(paras) + '\n')
    commits.append({'path': 'constitution/marshallese/constitution-1979.md', 'body': body, 'date': '1979-05-01',
                    'basis': 'commencement: the closing Section 6 of the text (\'ilo May 1, 1979\', once approved at the referendum)',
                    'ocr': True, 'author': ('Marshall Islands Constitutional Convention', 'constitutional-convention-1979@rmicourts-org.invalid'),
                    'subject': 'Constitution of the Republic of the Marshall Islands, 1979: Marshallese text as adopted',
                    'kind': 'enactment', 'url': it['url'],
                    'extra': f'Language: mh\nSource-status: secondary copy (RMI Judiciary, {it["url"]})\n'})

order = {k: i for i, k in enumerate(['public-laws', 'subsidiary'])}
mi_c = [c for c in commits if 'mi-108' in c['path']]
rest = sorted([c for c in commits if 'mi-108' not in c['path']], key=lambda c: (c['date'], c['path']))
commits = rest + mi_c
out = open(OUT, 'wb')
first = True
for c in commits:
    real = c['date']
    gd = real if real >= '1970-01-01' else '1970-01-01'
    when = int(datetime.fromisoformat(gd + 'T12:00:00+12:00').timestamp())
    subj = c['subject'] if real >= '1970-01-01' else f'{c["subject"]} ({real})'
    act = c['path'][:-3] if not c['path'].endswith('/text.md') else c['path'][:-8]
    msg = (f'{subj}\n\nKind: {c["kind"]}\nIn-force: {real}\nIn-force-basis: {c["basis"]}\nAct: {act}\n'
           f'{c["extra"]}{"Text-source: publisher OCR" + chr(10) if c["ocr"] else ""}Source: {c["url"]}\nRetrieved: {RETRIEVED}\n').encode('utf-8')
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
json.dump({'held': held, 'duplicates': dup}, open(os.path.join(ROOT, 'build3-held.json'), 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
print(len(commits), 'commits;', Counter(c['path'].split('/')[0] for c in commits), len(held), 'held',
      Counter(h['why'][:40] for h in held), len(dup), 'duplicates')
