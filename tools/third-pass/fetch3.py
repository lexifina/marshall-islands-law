"""Third pass: fetch the Nitijela files that the live site no longer links or serves.

Input: <scratch>/p3/list.json, [{"path": "/cms/images/LEGISLATION/...", "ts": "<wayback timestamp>", "original": url}].
For each file: try the live site first (rmiparliament.org); only when the live site answers 404 (file gone) is the
Internet Archive's capture used. Never used for a file the live site refuses (403/429/challenge).
One request at a time, about 1 s apart on the live host and 2 s apart on web.archive.org.
Usage: python -I fetch3.py <scratch>
"""
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

ROOT = os.path.join(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else 'p3')
UA = 'LexifinaLawArchive/1.0'
LOG = open(os.path.join(ROOT, 'progress.log'), 'a', encoding='utf-8', buffering=1)
STOP = os.path.join(ROOT, 'STOP')
STATUS = os.path.join(ROOT, 'status.json')


def log(*a):
    LOG.write(time.strftime('%Y-%m-%dT%H:%M:%S ') + ' '.join(str(x) for x in a) + '\n')


def get(url, tries=4):
    delay = 5
    for _ in range(tries):
        try:
            req = urllib.request.Request(url, headers={'User-Agent': UA})
            with urllib.request.urlopen(req, timeout=120) as r:
                return r.status, r.read()
        except urllib.error.HTTPError as e:
            if e.code in (404, 410, 403, 401):
                return e.code, b''
            log('HTTP', e.code, url, 'retry in', delay)
        except Exception as e:
            log('ERR', type(e).__name__, url, 'retry in', delay)
        time.sleep(delay)
        delay = min(delay * 3, 120)
    return 0, b''


def blocked(body):
    h = body[:600].decode('latin-1', 'replace').lower()
    return 'just a moment' in h or 'cf-chl' in h or 'captcha' in h


def main():
    items = json.load(open(os.path.join(ROOT, 'list.json'), encoding='utf-8'))
    status = json.load(open(STATUS, encoding='utf-8')) if os.path.exists(STATUS) else {}
    os.makedirs(os.path.join(ROOT, 'pdf'), exist_ok=True)
    log('START', len(items))
    for i, it in enumerate(items, 1):
        if os.path.exists(STOP):
            log('STOP file'); break
        key = it['path']
        if key in status and status[key]['result'] in ('live', 'wayback', 'notpdf', 'refused'):
            continue
        out = os.path.join(ROOT, 'pdf', urllib.parse.unquote(key).lstrip('/').replace('/', '__'))
        if it.get('wayback_only'):
            code, body = 404, b''
        else:
            code, body = get(it.get('live') or 'https://rmiparliament.org' + key)
            time.sleep(1.0)
        if code == 200 and body.startswith(b'%PDF'):
            open(out, 'wb').write(body)
            status[key] = {'result': 'live', 'out': out}
        elif code == 200 and blocked(body):
            open(STOP, 'w').write('challenge on ' + key); log('CHALLENGE', key); break
        elif code in (403, 401, 429):
            status[key] = {'result': 'refused', 'code': code}
        else:
            # the live site no longer serves this file (404, or an HTML "not found" page): archived capture
            wb = f'https://web.archive.org/web/{it["ts"]}id_/{it["original"]}'
            c2, b2 = get(wb)
            time.sleep(2.0)
            if c2 == 200 and b2.startswith(b'%PDF'):
                open(out, 'wb').write(b2)
                status[key] = {'result': 'wayback', 'out': out, 'capture': wb, 'live': code}
            else:
                status[key] = {'result': 'notpdf' if c2 == 200 else 'failed', 'code': c2, 'live': code}
        if i % 10 == 0:
            json.dump(status, open(STATUS, 'w', encoding='utf-8'), indent=0)
            log('progress', i, '/', len(items))
    json.dump(status, open(STATUS, 'w', encoding='utf-8'), indent=0)
    from collections import Counter
    log('DONE', dict(Counter(v['result'] for v in status.values())))


if __name__ == '__main__':
    main()
