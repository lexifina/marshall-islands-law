"""Build the Marshall Islands law history from the Nitijela PDFs and append it to main.

Usage: python -I build.py <scratch dir> <parent sha> <out fast-import stream> [--only constitution]
Writes parsed/*.json (cache), plan.json (the commits), held.json (items not built).
"""
import concurrent.futures as cf
import json
import os
import re
import sys
from datetime import date, datetime, timezone, timedelta

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from parse import parse_pdf, SEC  # noqa: E402

ROOT = sys.argv[1]
PARENT = sys.argv[2]
OUT = sys.argv[3]
ONLY = sys.argv[5] if len(sys.argv) > 5 and sys.argv[4] == '--only' else None
BASE = 'https://rmiparliament.org'
RETRIEVED = '2026-11-26'
TZ = '+1200'  # Pacific/Majuro: UTC+12 throughout the period covered
COMMITTER = 'Lexifina <marshall-islands-law@lexifina.com>'
OLC = ('Office of the Legislative Counsel, Nitijela', 'legislative-counsel@rmiparliament-org.invalid')


def pdf_path(url):
    return os.path.join(ROOT, 'pdf', url.split('/LEGISLATION/', 1)[1].replace('/', os.sep))


def cache_path(url):
    return os.path.join(ROOT, 'parsed', url.split('/LEGISLATION/', 1)[1].replace('/', '_') + '.json')


def do_parse(job):
    url, kind = job
    cp = cache_path(url)
    if os.path.exists(cp):
        return url, json.load(open(cp, encoding='utf-8'))
    p = pdf_path(url)
    if not os.path.exists(p):
        return url, None
    try:
        r = parse_pdf(p, kind)
    except Exception as e:  # unreadable PDF
        r = {'error': repr(e)}
    os.makedirs(os.path.dirname(cp), exist_ok=True)
    json.dump(r, open(cp, 'w', encoding='utf-8'), ensure_ascii=False)
    return url, r


def slug(s, n=60):
    s = re.sub(r'[^a-z0-9]+', '-', s.lower()).strip('-')
    return s[:n].rstrip('-')


def pdfdate(s):
    m = re.match(r"D:(\d{4})(\d{2})(\d{2})", s or '')
    if not m:
        return None
    try:
        return date(int(m.group(1)), int(m.group(2)), int(m.group(3))).isoformat()
    except ValueError:
        return None


def us_date(s):
    try:
        return datetime.strptime(s, '%B %d, %Y').date().isoformat()
    except Exception:
        return None


def secnum(n):
    m = re.match(r'(\d+)(.*)$', n)
    return f'{int(m.group(1)):03d}{m.group(2).lower().replace(".", "-")}' if m else slug(n)


def render_unit(u):
    head = u['heading'] or ''
    if u['key'][0] == 'section':
        title = f"{SEC}{u['num']}. {head}".rstrip()
    else:
        title = head
    body = '\n\n'.join(u['paras'])
    return f'# {title}\n\n{body}\n' if body else f'# {title}\n'


def front_paras(front):
    idx = None
    for i, p in enumerate(front):
        if re.match(r'^(AN ACT|AN ORDINANCE|A LAW|TO )', p, re.I):
            idx = i
    if idx is None:
        return [p for p in front if not p.startswith(SEC) and not re.fullmatch(r'[\d\s]+|Section Page|ENDNOTES.*', p)]
    return front[idx:]


def files_for(base, parsed, act, kind):
    files = {}
    units = parsed.get('units') or []
    secs = [u for u in units if u['key'][0] in ('section', 'preamble', 'amendments', 'article')]
    if kind == 'constitution':
        fr = parsed.get('front') or []
        if not any(u['key'][0] == 'preamble' for u in units) and 'PREAMBLE' in fr:
            k = len(fr) - 1 - fr[::-1].index('PREAMBLE')
            if fr[k + 1:]:
                files[f'{base}/preamble.md'] = '# Preamble\n\n' + '\n\n'.join(fr[k + 1:]) + '\n'
        for u in units:
            k = u['key']
            if k[0] == 'preamble':
                files[f'{base}/preamble.md'] = render_unit(u)
            elif k[0] == 'article':
                p = f'{base}/article-{k[1]:02d}/article.md'
                if p not in files or u['paras']:
                    files[p] = render_unit(u)
            elif k[0] == 'section':
                p = f'{base}/article-{k[1]:02d}/section-{secnum(k[2])[1:] if secnum(k[2]).startswith("0") else secnum(k[2])}.md'
                if p in files:
                    files[p] = files[p].rstrip('\n') + '\n\n' + render_unit(u)
                else:
                    files[p] = render_unit(u)
            elif k[0] == 'amendments':
                files[f'{base}/amendments.md'] = render_unit(u)
        if parsed.get('endnotes'):
            files[f'{base}/endnotes.md'] = '# Endnotes\n\n' + '\n\n'.join(parsed['endnotes']) + '\n'
        return files
    head = [f"# {act['title']}", '']
    if parsed.get('title_heading'):
        head += [parsed['title_heading'], '']
    if parsed.get('chapter_heading'):
        head += [parsed['chapter_heading'], '']
    fp = front_paras(parsed.get('front') or [])
    head += ['\n\n'.join(fp)] if fp else []
    parts = [u['heading'] for u in units if u['key'][0] == 'heading']
    if parts:
        head += ['', '## Parts', ''] + [f'- {p}' for p in parts]
    files[f'{base}/chapter.md'] = '\n'.join(head).rstrip() + '\n'
    n_sec = 0
    for u in units:
        if u['key'][0] == 'section':
            p = f'{base}/section-{secnum(u["num"])}.md'
            n_sec += 1
            if p in files:
                files[p] = files[p].rstrip('\n') + '\n\n' + render_unit(u)
            else:
                files[p] = render_unit(u)
    if n_sec == 0:
        # no numbered sections (regulations, orders): the whole text in one file
        body = [p for u in units for p in ([u['heading']] if u['heading'] else []) + u['paras']]
        txt = '\n\n'.join(fp + body)
        files[f'{base}/text.md'] = f"# {act['title']}\n\n{txt}\n"
    if parsed.get('endnotes'):
        files[f'{base}/endnotes.md'] = '# Endnotes\n\n' + '\n\n'.join(parsed['endnotes']) + '\n'
    return files


def main():
    idx = json.load(open(os.path.join(ROOT, 'index.json'), encoding='utf-8'))
    items = []  # (act dict, kind, group)
    for a in idx:
        if ONLY == 'constitution' and a['number'] != '1979-0000':
            continue
        kind = 'constitution' if a['number'] == '1979-0000' else 'act'
        items.append((a, kind, a['status']))
        if ONLY != 'constitution':
            for c in a['children']:
                if c['kind'] == 'sub':
                    sub = {'number': c['number'], 'title': c['title'], 'commenced': c['commenced'],
                           'versions': [{'url': c['url'], 'n': 1, 'commenced': c['commenced']}],
                           'status': 'subsidiary', 'parent': a['title'], 'long_title': '', 'category': ''}
                    items.append((sub, 'act', 'subsidiary'))
    jobs = [(v['url'], k) for a, k, g in items for v in a['versions']]
    parsed = {}
    with cf.ProcessPoolExecutor(6) as ex:
        for url, r in ex.map(do_parse, jobs, chunksize=4):
            parsed[url] = r
    held = []
    # bases
    bases = {}
    used = {}
    order = sorted(items, key=lambda t: ({'in-force': 0, 'subsidiary': 1, 'repealed': 2}[t[2]], t[0]['number'] or ''))
    for a, kind, group in order:
        cur = None
        for v in reversed(a['versions']):
            if parsed.get(v['url']) and 'units' in parsed[v['url']]:
                cur = parsed[v['url']]
                break
        if cur is None:
            held.append({'number': a['number'], 'title': a['title'], 'why': 'no PDF fetched or unreadable'})
            continue
        if kind == 'constitution':
            base = 'constitution'
        elif group == 'repealed':
            base = f"repealed/{a['number']}-{slug(a['title'])}"
        elif group == 'subsidiary':
            base = f"subsidiary/{a['number']}-{slug(a['title'])}"
        elif cur.get('mirc'):
            t, ch = cur['mirc']
            m = re.match(r'(\d+)([A-Z]?)', ch)
            base = f'revised-code/title-{t:02d}/chapter-{int(m.group(1)):02d}{m.group(2).lower()}'
        else:
            base = f"acts/{slug(a['title'])}"
        if base in used:
            base = f"{base}-{a['number']}"
        used[base] = a['number']
        bases[a['number'] + '|' + group] = base
    # versions -> commits
    commits = []
    for a, kind, group in order:
        base = bases.get(a['number'] + '|' + group)
        if not base:
            continue
        prev_date = None
        prev_pls = set()
        prev_files = None
        prev_refs = set()
        listing_comm = a.get('commenced')
        for v in a['versions']:
            r = parsed.get(v['url'])
            url = BASE + v['url']
            if not r or 'units' not in r:
                held.append({'number': a['number'], 'title': a['title'], 'version': v['n'], 'url': url,
                             'why': 'not fetched (404)' if r is None else 'unreadable PDF'})
                continue
            if r.get('image_only') or (not r['units'] and not r.get('front')):
                held.append({'number': a['number'], 'title': a['title'], 'version': v['n'], 'url': url,
                             'why': 'no text layer (image-only PDF; OCR not used)'})
                continue
            files = files_for(base, r, a, kind)
            pls = set(map(tuple, r.get('sources') or [])) | set(map(tuple, r.get('cited') or []))
            new = sorted(pls - prev_pls)
            reprint = pdfdate(r.get('created')) or pdfdate(r.get('modified'))
            own_comm = us_date(r.get('commencement') or '') or listing_comm
            amended = len(pls) > 1
            refs = set()
            if kind == 'constitution':
                alltxt = ' '.join(p for u in r['units'] for p in u['paras'])
                refs = set(re.findall(r'[Rr]eferendum was held on (\d{1,2} [A-Z][a-z]+ \d{4})', alltxt))
                amended = True  # the Nitijela's text already carries the referendum amendments
                pls = set()
                new = []
            if not amended and prev_files is None:
                d, basis = own_comm, 'commencement (stated in the text and the Nitijela listing)'
            elif prev_files is None:
                d, basis = reprint, 'reprint-date: the day this consolidation was produced (PDF creation date); the amending laws\' own commencement days are not stated'
            else:
                d, basis = reprint, 'reprint-date: the day this consolidation was produced (PDF creation date); the amending laws\' own commencement days are not stated'
            if not d:
                d, basis = RETRIEVED, 'retrieved: no date in the source'
            if prev_date and d < prev_date:
                d, basis = prev_date, basis + f'; moved to {prev_date}, the date of the previous version'
            if d > RETRIEVED:
                d = RETRIEVED
            if new and prev_files is not None:
                author_pl = new[-1]
            elif amended and prev_files is None:
                author_pl = max(pls) if pls else None
            elif not amended and prev_files is None:
                author_pl = max(pls) if pls else None
            else:
                author_pl = None
            new_refs = sorted(refs - prev_refs, key=lambda s: datetime.strptime(s, '%d %B %Y')) if prev_files is not None else []
            if kind == 'constitution':
                author_pl = ('referendum', new_refs[-1]) if new_refs else None
            prev_refs = refs
            if kind == 'constitution':
                basis = 'reprint-date: the day this text was produced (PDF creation date); the Speaker\'s certificate dates are not stated'
            commits.append({'act': a, 'kind': kind, 'group': group, 'base': base, 'version': v['n'], 'url': url,
                            'date': d, 'basis': basis, 'files': files, 'new_pls': new, 'pls': sorted(pls),
                            'author_pl': author_pl, 'first': prev_files is None, 'reprint': reprint,
                            'details': v.get('details', ''), 'commencement': own_comm, 'new_refs': new_refs})
            prev_date, prev_pls, prev_files = d, pls, files
    commits.sort(key=lambda c: (c['date'], 0 if c['kind'] == 'constitution' else 1, c['base'], c['version']))
    write_stream(commits)
    json.dump(held, open(os.path.join(ROOT, 'held.json'), 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
    plan = [{k: c[k] for k in ('base', 'version', 'date', 'basis', 'new_pls', 'author_pl', 'url', 'group')} | {'title': c['act']['title'], 'nfiles': len(c['files'])} for c in commits]
    json.dump(plan, open(os.path.join(ROOT, 'plan.json'), 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
    print(len(commits), 'versions;', len(held), 'held')


def ts(d):
    y = int(d[:4])
    if y < 1970:
        d = '1970-01-01'
    dt = datetime.fromisoformat(d + 'T12:00:00+12:00')
    return int(dt.timestamp())


def plstr(p):
    return f'P.L. {p[0]}-{p[1]}'


def write_stream(commits):
    out = open(OUT, 'wb')
    state = {}  # path -> text
    owned = {}  # base -> set(paths)
    mark = 0
    n = 0
    first = True
    for c in commits:
        a = c['act']
        old = owned.get(c['base'], set())
        newf = c['files']
        dels = sorted(old - set(newf))
        mods = sorted(p for p in newf if state.get(p) != newf[p])
        if not dels and not mods:
            continue
        owned[c['base']] = set(newf)
        for p in dels:
            state.pop(p, None)
        for p in mods:
            state[p] = newf[p]
        if c['author_pl'] and c['author_pl'][0] == 'referendum':
            rd = datetime.strptime(c['author_pl'][1], '%d %B %Y').date().isoformat()
            an = f'Constitutional amendments approved at the referendum of {c["author_pl"][1]}'
            ae = f'referendum-{rd}@rmiparliament-org.invalid'
        elif c['author_pl']:
            an = plstr(c['author_pl'])
            ae = f'pl-{c["author_pl"][0]}-{c["author_pl"][1]}@rmiparliament-org.invalid'
        else:
            an, ae = OLC
        when = ts(c['date'])
        label = {'constitution': 'Constitution'}.get(c['kind'], a['title'])
        if c['kind'] == 'constitution':
            if c['first']:
                subj = 'Constitution: oldest version the Nitijela publishes, with the amendments made to that day'
                kindt = 'consolidated'
            elif c['new_refs']:
                subj = f'Constitution: amendments approved at the referendum of {c["new_refs"][-1]}'
                kindt = 'amendment'
            else:
                subj = f'Constitution: version {c["version"]} of the Nitijela\'s text, no new amendment recorded'
                kindt = 'unexplained'
        elif c['basis'].startswith('retrieved'):
            subj = f'{label}: text as the Nitijela publishes it, retrieved {RETRIEVED}'
            kindt = 'publisher'
        elif c['first'] and len(c['pls']) <= 1:
            subj = f'{label}: as enacted, in force {c["date"]}'
            kindt = 'enactment'
        elif c['first']:
            subj = f'{label}: oldest version the Nitijela publishes, consolidated to {plstr(max(c["pls"]))}'
            kindt = 'consolidated'
        elif c['new_pls']:
            subj = f'{label}: amended by {", ".join(plstr(p) for p in c["new_pls"])}'
            kindt = 'amendment' if len(c['new_pls']) == 1 else 'several-acts'
        else:
            subj = f'{label}: version {c["version"]} of the Nitijela\'s consolidation, no new amending law cited'
            kindt = 'unexplained'
        body = [subj, '']
        if c['kind'] == 'constitution':
            if c['first']:
                body += ['The Nitijela publishes the Constitution only as amended, with notes on each referendum,',
                         'so this commit holds the whole text as amended to the day of this reprint and is credited',
                         'to the Office of the Legislative Counsel, which publishes it.', '']
            elif kindt == 'amendment':
                body += [f'This version is the first to record the referendum of {c["new_refs"][-1]}. The amendments enter',
                         'into force on the date of the Speaker\'s certificate (Article XII, Section 4), which the text',
                         'does not give, so the commit is dated by the day this reprint was produced.', '']
        elif c['first'] and len(c['pls']) > 1:
            body += ['The Nitijela publishes this law only as a consolidation that already includes the amendments',
                     'listed in its Source note, so this commit holds the whole consolidated text and is credited',
                     f'to the latest amending law it cites ({plstr(max(c["pls"]))}).', '']
        elif kindt == 'several-acts':
            body += ['This consolidation is the first to cite more than one new amending law, so the change',
                     f'cannot be split between them; it is credited to the latest ({an}).', '']
        elif kindt == 'unexplained':
            body += ['This reprint cites no amending law that the previous one did not; the change is credited',
                     'to the Office of the Legislative Counsel, which publishes the consolidation.', '']
        body += [f"{a['title']} ({'Legislation Number ' + a['number'] if a['number'] else ''}), version {c['version']} as published by the Nitijela.", '']
        tr = [f'Kind: {kindt}', f'In-force: {c["date"]}', f'In-force-basis: {c["basis"]}']
        if c['reprint']:
            tr.append(f'Consolidated: {c["reprint"]}')
        if c['commencement']:
            tr.append(f'Commenced: {c["commencement"]}')
        tr.append(f'Act: {c["base"]}')
        tr.append(f'Version: {c["version"]}')
        if c['pls']:
            tr.append('Cites: ' + ', '.join(plstr(p) for p in c['pls']))
        if c['new_pls'] and len(c['new_pls']) > 1:
            tr.append('Candidate: ' + ', '.join(plstr(p) for p in c['new_pls']))
        tr.append(f'Source: {c["url"]}')
        tr.append(f'Retrieved: {RETRIEVED}')
        msg = '\n'.join(body + tr) + '\n'
        mb = msg.encode('utf-8')
        out.write(b'commit refs/heads/main\n')
        mark += 1
        out.write(f'mark :{mark}\n'.encode())
        out.write(f'author {an} <{ae}> {when} {TZ}\n'.encode('utf-8'))
        out.write(f'committer {COMMITTER} {when} {TZ}\n'.encode('utf-8'))
        out.write(f'data {len(mb)}\n'.encode() + mb + b'\n')
        if first:
            out.write(f'from {PARENT}\n'.encode())
            first = False
        for p in dels:
            out.write(f'D {p}\n'.encode('utf-8'))
        for p in mods:
            b = newf[p].encode('utf-8')
            out.write(f'M 100644 inline {p}\n'.encode('utf-8'))
            out.write(f'data {len(b)}\n'.encode() + b + b'\n')
        out.write(b'\n')
        n += 1
    out.close()
    print(n, 'commits written')


if __name__ == '__main__':
    main()
