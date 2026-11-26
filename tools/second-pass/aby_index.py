"""Index the Nitijela 'Acts passed in the year' lists (POST year=YYYY) and the RMI regulations library pages.
Writes aby_index.json and reg_index.json. One request at a time, ~1 s apart; stops on a challenge.
Usage: python -I aby_index.py <scratch dir>"""
import html as H
import json
import os
import re
import sys
import time
import urllib.parse
import urllib.request

ROOT = sys.argv[1]
UA = 'LexifinaLawArchive/1.0'
BASE = 'https://rmiparliament.org'
RAW = os.path.join(ROOT, 'raw', 'aby')
os.makedirs(RAW, exist_ok=True)


def get(url, fn, data=None):
    p = os.path.join(RAW, fn)
    if os.path.exists(p):
        return open(p, encoding='utf-8', errors='replace').read()
    for d in (5, 20, 60, 120):
        try:
            body = urllib.parse.urlencode(data).encode() if data else None
            req = urllib.request.Request(url, data=body, headers={'User-Agent': UA})
            with urllib.request.urlopen(req, timeout=120) as r:
                h = r.read().decode('utf-8', 'replace')
            if 'Just a moment' in h[:2000] or 'cf-chl' in h[:4000]:
                print('CHALLENGE', url, flush=True)
                sys.exit(2)
            open(p, 'w', encoding='utf-8').write(h)
            time.sleep(1.0)
            return h
        except urllib.error.HTTPError as e:
            print('HTTP', e.code, url, flush=True)
            if e.code in (403, 404, 429):
                if e.code != 429:
                    return ''
            time.sleep(d)
        except Exception as e:
            print('retry', url, e, flush=True)
            time.sleep(d)
    return ''


ROW = re.compile(r'Legislation Number: ([0-9A-Za-z-]+)(?:<hr class=\'notes\'>([^"]*))?".*?<a class="npWrap" href="([^"]+\.pdf)"[^>]*>(.*?)</div>.*?'
                 r'title="Date Commenced" data-bs-content="([^"]*)"', re.S)
out = []
for y in range(2026, 1929, -1):
    h = get(BASE + '/cms/legislation/acts-of-nitijela/acts-by-year.html', f'year-{y}.html', {'year': str(y)})
    # split into rows so a missing field cannot pull from the next row
    for row in h.split('<tr ')[1:]:
        m = ROW.search(row)
        if not m:
            continue
        out.append({'year': y, 'number': m.group(1), 'url': BASE + H.unescape(m.group(3)),
                    'long_title': re.sub(r'\s+', ' ', H.unescape(m.group(2) or '')).strip(),
                    'title': re.sub(r'\s+', ' ', H.unescape(re.sub(r'<[^>]+>', '', m.group(4)))).strip(),
                    'commenced': m.group(5).strip(), 'kind': 'amending' if '/AMENDING/' in m.group(3) else 'principal'})
    print(y, sum(1 for o in out if o['year'] == y), flush=True)
json.dump(out, open(os.path.join(ROOT, 'aby_index.json'), 'w', encoding='utf-8'), indent=1, ensure_ascii=False)

# regulations library (phocadownload, like the Public Laws pages)
regs = []
lib = get(BASE + '/cms/library/rmi-regulations/65-rmi-regulations.html', 'regs-top.html')
cats = sorted(set(re.findall(r'href="(/cms/library/rmi-regulations/65-rmi-regulations/[^"?]+\.html)"', lib)))
seen_pages = set()
queue = list(cats)
while queue:
    c = queue.pop(0)
    if c in seen_pages:
        continue
    seen_pages.add(c)
    fn = 'reg-' + re.sub(r'[^0-9A-Za-z.-]+', '_', c.rsplit('65-rmi-regulations/', 1)[1])
    h = get(BASE + c, fn)
    for sub in re.findall(r'href="(/cms/library/rmi-regulations/65-rmi-regulations/[^"?]+\.html)"', h):
        if sub not in seen_pages:
            queue.append(sub)
    starts = sorted(set(int(s) for s in re.findall(r'\?start=(\d+)', h)))
    pages = [h] + [get(BASE + c + f'?start={s}', fn + f'.start{s}') for s in starts]
    for ph in pages:
        for m in re.finditer(r'<div class="pd-float"><a class="" href="([^"]+download=\d+[^"]*)" >(.*?)</a>', ph, re.S):
            title = re.sub(r'\s+', ' ', H.unescape(re.sub(r'<[^>]+>', '', m.group(2)))).strip()
            tail = ph[m.end():m.end() + 2500]
            dm = re.search(r"pd-date-txt pd-col1'>Date:</div><div class='pd-fl-m pd-col2'>([^<]+)<", tail)
            regs.append({'page': c, 'url': BASE + H.unescape(m.group(1)), 'title': title,
                         'date': dm.group(1).strip() if dm else None})
seen = set()
regs = [r for r in regs if not (r['url'] in seen or seen.add(r['url']))]
json.dump(regs, open(os.path.join(ROOT, 'reg_index.json'), 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
print('acts', len(out), 'regs', len(regs), 'reg pages', len(seen_pages), flush=True)
