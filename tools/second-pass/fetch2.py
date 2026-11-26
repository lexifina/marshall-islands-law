"""Download every PDF named in fetch2-list.json ([{url, out}]) -> files under the scratch dir.
Per host: 2 in flight, ~1 s between starts; backs off on 429/5xx; stops on a challenge page.
Usage: python -I fetch2.py <scratch dir>"""
import concurrent.futures as cf
import json
import os
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter

ROOT = sys.argv[1]
UA = 'LexifinaLawArchive/1.0'
LOG = open(os.path.join(ROOT, 'progress-fetch2.log'), 'a', encoding='utf-8', buffering=1)
STOP = os.path.join(ROOT, 'STOP')
locks, last = {}, {}
glock = threading.Lock()


def log(*a):
    LOG.write(time.strftime('%Y-%m-%dT%H:%M:%S ') + ' '.join(str(x) for x in a) + '\n')


def pace(host):
    with glock:
        lk = locks.setdefault(host, threading.Lock())
    with lk:
        w = last.get(host, 0) + 1.0 - time.time()
        if w > 0:
            time.sleep(w)
        last[host] = time.time()


def get(item):
    url, out = item['url'], os.path.join(ROOT, item['out'])
    if os.path.exists(out) and os.path.getsize(out) > 0:
        return 'have'
    os.makedirs(os.path.dirname(out), exist_ok=True)
    delay = 5
    host = urllib.parse.urlsplit(url).netloc
    for _ in range(6):
        if os.path.exists(STOP):
            return 'stopped'
        try:
            pace(host)
            req = urllib.request.Request(urllib.parse.quote(url, safe=':/?=&%#,+()~'), headers={'User-Agent': UA})
            with urllib.request.urlopen(req, timeout=600) as r:
                body = r.read()
            if not body.startswith(b'%PDF'):
                head = body[:600].decode('latin-1')
                if 'Just a moment' in head or 'cf-chl' in head or 'captcha' in head.lower():
                    open(STOP, 'w').write('challenge on ' + url)
                    log('CHALLENGE', url)
                    return 'challenge'
                log('NOTPDF', url, len(body))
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


items = json.load(open(os.path.join(ROOT, 'fetch2-list.json'), encoding='utf-8'))
log('START', len(items))
res = Counter()
status = {}
with cf.ThreadPoolExecutor(4) as ex:
    for i, (it, r) in enumerate(zip(items, ex.map(get, items)), 1):
        res[r] += 1
        status[it['url']] = r
        if i % 25 == 0:
            log('progress', i, '/', len(items), dict(res))
json.dump(status, open(os.path.join(ROOT, 'fetch2-status.json'), 'w', encoding='utf-8'), indent=0)
log('DONE', dict(res))
