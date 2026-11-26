"""Parse the Nitijela 'by title' (and 'repealed') listings into index.json.

Usage: python -I index.py <by-title.html> <repealed.html> <out.json>
"""
import html as H
import json
import re
import sys
from datetime import datetime


def clean(s):
    s = re.sub(r'<[^>]+>', ' ', s)
    s = H.unescape(s).replace('\xa0', ' ')
    return re.sub(r'\s+', ' ', s).strip()


def pdate(s):
    s = clean(s)
    for fmt in ('%A, %d %B %Y', '%d %B %Y'):
        try:
            return datetime.strptime(s, fmt).date().isoformat()
        except ValueError:
            pass
    return None


def parse(path, status):
    h = open(path, encoding='utf-8', errors='replace').read()
    # modals: id -> list of versions
    modals = {}
    for m in re.finditer(r'id="myHistoryModal(\d+)"(.*?)<div class="modal-footer">', h, re.S):
        vers = []
        for r in re.finditer(r'<div class="rowHistory">(.*?)(?=<div class="rowHistory">|</div>\s*</div>\s*$|$)', m.group(2), re.S):
            body = r.group(1)
            u = re.search(r'href="([^"]+\.pdf)"', body)
            if not u:
                continue
            g = lambda k: (re.search(r'<b>' + k + r':</b>(.*?)</div>', body, re.S) or [None, ''])[1]
            vers.append({'url': u.group(1), 'commenced': pdate(g('Date Commenced')),
                         'details': clean(g('Details')), 'changed': clean(g('Date Changed'))})
        modals[m.group(1)] = vers
    acts = []
    rows = re.split(r'<tr class="', h)
    cur = None
    for row in rows[1:]:
        cls = row.split('"', 1)[0]
        notes = re.search(r'data-bs-content="Legislation Number: ([^"<]+)(?:<hr class=\'notes\'>([^"]*))?"', row)
        comm = re.search(r'title="Date Commenced" data-bs-content="([^"]+)"', row)
        if cls.startswith('row'):
            a = re.search(r'<a class="npWrap" href="([^"]+)"[^>]*>(.*?)<div', row, re.S)
            if not a:
                continue
            modal = re.search(r'href="#myHistoryModal(\d+)"', row)
            coll = re.search(r'data-bs-target="\.act-collapse(\d+)"', row)
            cat = re.search(r'title="Category\(s\)" data-bs-content="([^"]*)"', row)
            cur = {'number': clean(notes.group(1)) if notes else None,
                   'long_title': clean(notes.group(2) or '') if notes else '',
                   'title': clean(a.group(2)), 'current_url': a.group(1),
                   'commenced': pdate(comm.group(1)) if comm else None,
                   'category': clean(cat.group(1)) if cat else '',
                   'modal': modal.group(1) if modal else None,
                   'collapse': coll.group(1) if coll else None,
                   'status': status, 'children': []}
            acts.append(cur)
        elif cls.startswith('collapse') and cur is not None:
            a = re.search(r'<td class="hasTip ([a-z]+)">\s*<a (?:class="npWrap" )?href="([^"]+)"[^>]*>(.*?)(?:<div|&nbsp;<i)', row, re.S)
            if not a:
                continue
            cur['children'].append({'kind': a.group(1), 'url': a.group(2), 'title': re.sub(r'^amended by\.\.\. ', '', clean(a.group(3))),
                                    'number': clean(notes.group(1)) if notes else None,
                                    'commenced': pdate(comm.group(1)) if comm else None})
    for a in acts:
        vers = modals.get(a['modal']) or []
        if not vers:
            vers = [{'url': a['current_url'], 'commenced': a['commenced'], 'details': '', 'changed': ''}]
        for v in vers:
            n = re.search(r'_(\d+)\.pdf$', v['url'])
            v['n'] = int(n.group(1)) if n else 0
        seen = {}
        for v in vers:
            seen.setdefault(v['url'], v)
        a['versions'] = sorted(seen.values(), key=lambda v: v['n'])
    return acts


acts = parse(sys.argv[1], 'in-force') + parse(sys.argv[2], 'repealed')
json.dump(acts, open(sys.argv[3], 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
print(len(acts), 'acts;', sum(len(a['versions']) for a in acts), 'versions;',
      sum(len(a['children']) for a in acts), 'children')
from collections import Counter
print(Counter(a['status'] for a in acts))
print(Counter(c['kind'] for a in acts for c in a['children']))
