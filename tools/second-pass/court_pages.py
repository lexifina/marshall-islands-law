import html as H, os, re, sys
ROOT = sys.argv[1]
seen = {}
for slug in ['home', 'selected-regulations', 'constitutions-of-the-local-governments-of-the-republic-of-the-marshall-islands',
             'legal-research-resources', 'original-rmi-constitution-in-marshallese']:
    p = os.path.join(ROOT, 'raw', f'court_{slug}.html')
    h = open(p, encoding='utf8', errors='replace').read()
    for m in re.finditer(r'<a [^>]*href="((?:https://rmicourts\.org)?/wp-content/uploads/[^"]+\.pdf)"[^>]*>(.*?)</a>', h, re.S | re.I):
        u = m.group(1)
        if u.startswith('/'):
            u = 'https://rmicourts.org' + u
        t = re.sub(r'\s+', ' ', H.unescape(re.sub(r'<[^>]+>', ' ', m.group(2)))).strip()
        if u not in seen:
            seen[u] = (slug, t)
for u, (s, t) in seen.items():
    print(s[:12], '|', t, '|', u)
print(len(seen))
