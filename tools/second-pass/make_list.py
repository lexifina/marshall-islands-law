"""Make fetch2-list.json: amending Acts, principal Acts not yet in index.json, the regulations library, and the
Judiciary's rules, regulations and local government constitutions. Usage: make_list.py <scratch>"""
import json, os, re, sys, urllib.parse
R = sys.argv[1]
idx = json.load(open(os.path.join(R, 'index.json'), encoding='utf-8'))
known = set()
for a in idx:
    for v in a['versions']:
        known.add(v['url'].split('/LEGISLATION/')[-1])
    for c in a['children']:
        known.add(c['url'].split('/LEGISLATION/')[-1])
items = []
extra_principal = 0
for a in json.load(open(os.path.join(R, 'aby_index.json'), encoding='utf-8')):
    tail = a['url'].split('/LEGISLATION/')[-1]
    if tail in known:
        continue
    if a['kind'] == 'principal':
        extra_principal += 1
    items.append({'url': a['url'], 'out': 'pdf/' + tail})
for r in json.load(open(os.path.join(R, 'reg_index.json'), encoding='utf-8')):
    did = re.search(r'download=(\d+)', r['url']).group(1)
    items.append({'url': r['url'], 'out': f'regs/lib-{did}.pdf'})
SKIP = re.compile(r'Form\.pdf|form_2021|Personnel_Guide|bailiffs|ttr_and_milr|Professional_Conduct_Comm|2025-Const|VMV|'
                  r'Court-Policies|ct-impvmnt|COOP|Evidence-Act|kabua|tobin|majurovillage|PIFS|Kajin|Time-Standards|'
                  r'Continuance-Policy|Guidance|Memorandum|De-listing', re.I)
for line in open(os.path.join(R, 'court-docs.txt'), encoding='utf-8'):
    parts = [p.strip() for p in line.split('|')]
    if len(parts) != 3 or not parts[2].startswith('http'):
        continue
    u = parts[2]
    if SKIP.search(u):
        continue
    name = urllib.parse.unquote(u.rsplit('/', 1)[1])
    items.append({'url': u, 'out': 'court-docs/' + re.sub(r'[^A-Za-z0-9._-]+', '_', name), 'group': parts[0], 'title': parts[1]})
json.dump(items, open(os.path.join(R, 'fetch2-list.json'), 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
print(len(items), 'to fetch; principal not in index:', extra_principal)
