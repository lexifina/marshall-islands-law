"""Index the Public Laws by year (rmiparliament.org phocadownload pages) -> pl_index.json.
Fetches each year page and its ?start=N pages, one request at a time."""
import html as H
import json
import os
import re
import sys
import time
import urllib.request

ROOT = sys.argv[1]
UA = 'LexifinaLawArchive/1.0'
BASE = 'https://rmiparliament.org'
os.makedirs(os.path.join(ROOT, 'raw', 'pl'), exist_ok=True)


def get(url, fn):
    p = os.path.join(ROOT, 'raw', 'pl', fn)
    if os.path.exists(p):
        return open(p, encoding='utf-8', errors='replace').read()
    for d in (5, 20, 60, 120):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': UA}), timeout=120) as r:
                h = r.read().decode('utf-8', 'replace')
            open(p, 'w', encoding='utf-8').write(h)
            time.sleep(0.5)
            return h
        except Exception as e:
            print('retry', url, e, flush=True)
            time.sleep(d)
    return ''


top = open(os.path.join(ROOT, 'raw', 'library_public-laws-by-years.html'), encoding='utf-8', errors='replace').read()
years = sorted(set(re.findall(r'href="(/cms/library/rmi-regulations/3-public-laws/[^"]+\.html)"', top)))
items = []
for y in years:
    fn = y.rsplit('/', 1)[1]
    h = get(BASE + y, fn)
    starts = sorted(set(int(s) for s in re.findall(r'\?start=(\d+)', h)))
    pages = [h] + [get(BASE + y.replace('rmi-regulations/3-public-laws', 'public-laws-by-years') + f'?start={s}', f'{fn}.start{s}') for s in starts]
    for ph in pages:
        for m in re.finditer(r'<div class="pd-float"><a class="" href="([^"]+download=\d+[^"]*)" >(.*?)</a>', ph, re.S):
            title = re.sub(r'\s+', ' ', H.unescape(m.group(2))).strip()
            tail = ph[m.end():m.end() + 2500]
            dm = re.search(r"pd-date-txt pd-col1'>Date:</div><div class='pd-fl-m pd-col2'>([^<]+)<", tail)
            sm = re.search(r"pd-filesize-txt pd-col1'>File Size:</div><div class='pd-fl-m pd-col2'>([^<]+)<", tail)
            items.append({'year_page': fn, 'url': BASE + H.unescape(m.group(1)), 'title': title,
                          'date': dm.group(1).strip() if dm else None, 'size': sm.group(1).strip() if sm else None})
seen = set()
res = [i for i in items if not (i['url'] in seen or seen.add(i['url']))]
json.dump(res, open(os.path.join(ROOT, 'pl_index.json'), 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
print(len(years), 'years', len(res), 'public laws')
