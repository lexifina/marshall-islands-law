"""Download the Public Laws as enacted (pl_index.json) into pl/ (3 in flight, back off on 429/5xx)."""
import concurrent.futures as cf
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request

ROOT = sys.argv[1]
UA = 'LexifinaLawArchive/1.0'
LOG = open(os.path.join(ROOT, 'progress-pl.log'), 'a', encoding='utf-8', buffering=1)
STOP = os.path.join(ROOT, 'STOP')


def log(*a):
    LOG.write(time.strftime('%Y-%m-%dT%H:%M:%S ') + ' '.join(str(x) for x in a) + '\n')


def target(url):
    m = re.search(r'download=(\d+)', url)
    return os.path.join(ROOT, 'pl', f'{m.group(1)}.pdf')


def get(url):
    out = target(url)
    if os.path.exists(out) and os.path.getsize(out) > 0:
        return 'have'
    delay = 5
    for _ in range(6):
        if os.path.exists(STOP):
            return 'stopped'
        try:
            req = urllib.request.Request(url, headers={'User-Agent': UA})
            with urllib.request.urlopen(req, timeout=600) as r:
                body = r.read()
            if not body.startswith(b'%PDF'):
                head = body[:400].decode('latin-1')
                if 'Just a moment' in head or 'cf-chl' in head:
                    open(STOP, 'w').write('challenge on ' + url)
                    log('CHALLENGE', url)
                    return 'challenge'
                log('NOTPDF', url, len(body), head[:80].replace('\n', ' '))
                return 'notpdf'
            open(out + '.part', 'wb').write(body)
            os.replace(out + '.part', out)
            return 'ok'
        except urllib.error.HTTPError as e:
            if e.code in (403, 404, 410):
                log(e.code, url)
                return str(e.code)
            log('HTTP', e.code, url, 'retry in', delay)
        except Exception as e:
            log('ERR', type(e).__name__, url, 'retry in', delay)
        time.sleep(delay)
        delay = min(delay * 2, 300)
    return 'failed'


recs = json.load(open(os.path.join(ROOT, 'pl_index.json'), encoding='utf-8'))
os.makedirs(os.path.join(ROOT, 'pl'), exist_ok=True)
urls = [r['url'] for r in recs]
log('START', len(urls))
from collections import Counter
res = Counter()
with cf.ThreadPoolExecutor(3) as ex:
    for i, r in enumerate(ex.map(get, urls), 1):
        res[r] += 1
        if i % 25 == 0:
            log('progress', i, '/', len(urls), dict(res))
log('DONE', dict(res))
