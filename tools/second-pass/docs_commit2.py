"""fast-import stream: the second-pass documentation, scripts and held list on top of refs/heads/main.
Usage: docs_commit2.py <scratch> <out> <message>"""
import os
import sys
from datetime import datetime

ROOT, OUT, MSG = sys.argv[1], sys.argv[2], sys.argv[3]
files = {'README.md': 'docs2/README.md', 'REPRODUCE.md': 'docs2/REPRODUCE.md', 'STRUCTURE.md': 'docs2/STRUCTURE.md',
         'LICENSE': 'docs2/LICENSE', 'data/second-pass-held.json': 'build2-held.json',
         'data/acts-by-year-index.json': 'aby_index.json', 'data/regulations-library-index.json': 'reg_index.json'}
for n in ('aby_index.py', 'fetch2.py', 'make_list.py', 'court_pages.py', 'faolex_fetch.py', 'build2.py', 'docs_commit2.py'):
    files[f'tools/second-pass/{n}'] = f'tools2/{n}'
when = int(datetime.fromisoformat('2026-11-26T12:00:00+12:00').timestamp())
out = open(OUT, 'wb')
m = MSG.encode('utf-8')
out.write(b'commit refs/heads/main\n')
out.write(f'author Lexifina <marshall-islands-law@lexifina.com> {when} +1200\n'.encode())
out.write(f'committer Lexifina <marshall-islands-law@lexifina.com> {when} +1200\n'.encode())
out.write(f'data {len(m)}\n'.encode() + m + b'\n')
out.write(b'from refs/heads/main^0\n')
for dst, src in files.items():
    b = open(os.path.join(ROOT, src), 'rb').read().replace(b'\r\n', b'\n')
    if b.startswith(b'\xef\xbb\xbf'):
        b = b[3:]
    out.write(f'M 100644 inline {dst}\n'.encode())
    out.write(f'data {len(b)}\n'.encode() + b + b'\n')
out.write(b'\n')
out.close()
