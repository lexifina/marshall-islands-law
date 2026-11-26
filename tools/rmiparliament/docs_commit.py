"""Write a fast-import stream that adds the documentation commit on top of refs/heads/main.
Usage: docs_commit.py <scratch> <out> <message>
"""
import os
import sys
from datetime import datetime

ROOT, OUT, MSG = sys.argv[1], sys.argv[2], sys.argv[3]
files = {
    'README.md': 'docs/README.md', 'REPRODUCE.md': 'docs/REPRODUCE.md', 'STRUCTURE.md': 'docs/STRUCTURE.md',
    'LICENSE': 'docs/LICENSE', 'corpus.json': 'docs/corpus.json', 'data/nitijela-index.json': 'index.json',
    'tools/rmiparliament/index.py': 'tools/index.py', 'tools/rmiparliament/fetch.py': 'tools/fetch.py',
    'tools/rmiparliament/parse.py': 'tools/parse.py', 'tools/rmiparliament/build.py': 'tools/build.py',
    'tools/rmiparliament/launch.py': 'tools/launch.py', 'tools/rmiparliament/docs_commit.py': 'tools/docs_commit.py',
    'tools/rmiparliament/pl_index.py': 'tools/pl_index.py', 'tools/rmiparliament/fetch_pl.py': 'tools/fetch_pl.py',
    'tools/rmiparliament/pl_build.py': 'tools/pl_build.py', 'tools/rmiparliament/caselaw_build.py': 'tools/caselaw_build.py',
    'data/public-laws-index.json': 'pl_index.json',
}
when = int(datetime.fromisoformat('2026-11-26T12:00:00+12:00').timestamp())
out = open(OUT, 'wb')
m = MSG.encode('utf-8')
out.write(b'commit refs/heads/main\n')
out.write(f'author Lexifina <marshall-islands-law@lexifina.com> {when} +1200\n'.encode())
out.write(f'committer Lexifina <marshall-islands-law@lexifina.com> {when} +1200\n'.encode())
out.write(f'data {len(m)}\n'.encode() + m + b'\n')
out.write(b'from refs/heads/main^0\n')
for dst, src in files.items():
    b = open(os.path.join(ROOT, src), 'rb').read()
    if src.startswith('tools/') or src.startswith('docs/'):
        b = b.replace(b'\r\n', b'\n')
        if b.startswith(b'\xef\xbb\xbf'):
            b = b[3:]
    out.write(f'M 100644 inline {dst}\n'.encode())
    out.write(f'data {len(b)}\n'.encode() + b + b'\n')
out.write(b'\n')
out.close()
