"""FAOLEX: read each Marshall Islands record page (faolex/mh-urls.txt), keep its prerendered JSON, and download the
full-text PDF of legislation and regulations. One request at a time, ~1.2 s apart; stops on a challenge.
Usage: python -I faolex_fetch.py <scratch>"""
import json, os, re, sys, time, urllib.request, urllib.error
R = os.path.join(sys.argv[1], 'faolex')
UA = 'LexifinaLawArchive/1.0'
LOG = open(os.path.join(R, 'progress.log'), 'a', encoding='utf-8', buffering=1)


def log(*a):
    LOG.write(time.strftime('%Y-%m-%dT%H:%M:%S ') + ' '.join(str(x) for x in a) + '\n')


def get(url):
    for d in (5, 20, 60, 120):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': UA}), timeout=300) as r:
                b = r.read()
            time.sleep(1.2)
            return b
        except urllib.error.HTTPError as e:
            log('HTTP', e.code, url)
            if e.code in (403, 404, 410):
                return None
        except Exception as e:
            log('ERR', type(e).__name__, url)
        time.sleep(d)
    return None


recs = []
for u in open(os.path.join(R, 'mh-urls.txt'), encoding='utf-8-sig').read().split():
    fid = re.search(r'(LEX-FAOC\d+)', u).group(1)
    p = os.path.join(R, 'rec', fid + '.json')
    os.makedirs(os.path.dirname(p), exist_ok=True)
    if not os.path.exists(p):
        b = get(u)
        if b is None:
            continue
        h = b.decode('utf-8', 'replace')
        if 'Just a moment' in h[:3000]:
            log('CHALLENGE', u)
            sys.exit(2)
        m = re.search(r'id="prerendered-document">(.*?)</script>', h, re.S)
        if not m:
            log('NOJSON', u)
            continue
        open(p, 'w', encoding='utf-8').write(m.group(1))
    doc = json.load(open(p, encoding='utf-8'))['doc']
    doc['_url'] = u
    recs.append(doc)
    types = {t['code'] for t in doc.get('type_of_text') or []}
    if types & {'L', 'R'}:
        for f in doc.get('links_to_full_text') or []:
            if not f.lower().endswith('.pdf'):
                continue
            out = os.path.join(R, 'pdf', f)
            os.makedirs(os.path.dirname(out), exist_ok=True)
            if os.path.exists(out):
                continue
            b = get('https://faolex.fao.org/docs/pdf/' + f)
            if b and b.startswith(b'%PDF'):
                open(out, 'wb').write(b)
                log('ok', f)
            else:
                log('NOPDF', f)
json.dump(recs, open(os.path.join(R, 'records.json'), 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
log('DONE', len(recs))
