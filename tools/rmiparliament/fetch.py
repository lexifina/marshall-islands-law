"""Download every PDF named in index.json (versions + children) into pdf/.

Up to 5 requests in flight; backs off on 429/5xx; stops on a challenge page.
Usage: python -I fetch.py <scratch dir>
"""
import concurrent.futures as cf
import json
import os
import sys
import time
import urllib.request
import urllib.error

ROOT = sys.argv[1]
BASE = 'https://rmiparliament.org'
UA = 'LexifinaLawArchive/1.0'
LOG = open(os.path.join(ROOT, 'progress.log'), 'a', encoding='utf-8', buffering=1)
STOP = os.path.join(ROOT, 'STOP')


def log(*a):
    LOG.write(time.strftime('%Y-%m-%dT%H:%M:%S ') + ' '.join(str(x) for x in a) + '\n')


def target(url):
    return os.path.join(ROOT, 'pdf', url.split('/LEGISLATION/', 1)[1].replace('/', os.sep))


def get(url):
    out = target(url)
    if os.path.exists(out) and os.path.getsize(out) > 0:
        return 'have'
    os.makedirs(os.path.dirname(out), exist_ok=True)
    delay = 5
    for attempt in range(6):
        if os.path.exists(STOP):
            return 'stopped'
        try:
            req = urllib.request.Request(BASE + url, headers={'User-Agent': UA})
            with urllib.request.urlopen(req, timeout=180) as r:
                body = r.read()
            if not body.startswith(b'%PDF'):
                head = body[:400].decode('latin-1')
                if 'Just a moment' in head or 'cf-chl' in head or 'captcha' in head.lower():
                    open(STOP, 'w').write('challenge on ' + url)
                    log('CHALLENGE', url)
                    return 'challenge'
                log('NOTPDF', url, len(body))
                return 'notpdf'
            tmp = out + '.part'
            open(tmp, 'wb').write(body)
            os.replace(tmp, out)
            return 'ok'
        except urllib.error.HTTPError as e:
            if e.code == 404:
                log('404', url)
                return '404'
            if e.code in (403,):
                log('403', url)
                return '403'
            log('HTTP', e.code, url, 'retry in', delay)
        except Exception as e:  # network
            log('ERR', type(e).__name__, url, 'retry in', delay)
        time.sleep(delay)
        delay = min(delay * 2, 300)
    return 'failed'


def main():
    idx = json.load(open(os.path.join(ROOT, 'index.json'), encoding='utf-8'))
    urls = []
    for a in idx:
        for v in a['versions']:
            urls.append(v['url'])
        for c in a['children']:
            urls.append(c['url'])
    # Constitution first, then the rest
    urls.sort(key=lambda u: (0 if '1979-0000' in u else 1, u))
    urls = list(dict.fromkeys(urls))
    log('START', len(urls), 'pdfs')
    from collections import Counter
    res = Counter()
    with cf.ThreadPoolExecutor(3) as ex:
        for i, r in enumerate(ex.map(get, urls), 1):
            res[r] += 1
            if i % 25 == 0:
                log('progress', i, '/', len(urls), dict(res))
    log('DONE', dict(res))
    json.dump(dict(res), open(os.path.join(ROOT, 'fetch-status.json'), 'w'))


if __name__ == '__main__':
    main()
