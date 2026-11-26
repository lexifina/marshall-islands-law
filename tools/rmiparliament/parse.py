"""Turn one Nitijela PDF (Revised Code chapter, Constitution, or other) into files.

parse_pdf(path, kind) -> dict(
    title, mirc=(title_no, chapter_no) or None, title_heading, chapter_heading,
    commencement (text), sources [(year, no)], front [paragraphs], endnotes [paragraphs],
    units: list of dict(key, num, heading, paras), cited [(year,no)], image_only bool, created)
"""
import re
import unicodedata

import pymupdf

SEC = '§'
TOP, BOTTOM = 80.0, 728.0
LEADER = re.compile(r'\.{5,}\s*\d*\s*$')
PL = re.compile(r'P\.\s?L\.\s*(\d{4})\s*[-‐-—]\s*(\d+)')
ROMAN = {'I': 1, 'V': 5, 'X': 10, 'L': 50, 'C': 100}


def roman(s):
    s = s.upper()
    t = 0
    for i, c in enumerate(s):
        v = ROMAN.get(c, 0)
        t += -v if i + 1 < len(s) and ROMAN.get(s[i + 1], 0) > v else v
    return t


def norm(t):
    t = unicodedata.normalize('NFC', t).replace(' ', ' ').replace(' ', ' ').replace(' ', ' ')
    t = t.replace('', SEC)
    return t


def rows_of(page):
    """Rows of text inside the body band: list of (y0, x0, text, bold, size, ylast)."""
    lines = []
    for b in page.get_text('dict')['blocks']:
        if b['type'] != 0:
            continue
        for l in b['lines']:
            spans = [s for s in l['spans'] if s['text'].strip()]
            if not spans:
                continue
            x0, y0, x1, y1 = l['bbox']
            if y0 < TOP or y1 > BOTTOM:
                continue
            f = spans[0]['font']
            if f.startswith('MarshallIslands') or f.startswith('Arial'):
                continue
            text = norm(''.join(s['text'] for s in spans))
            bold = all(('Bold' in s['font'] or 'Bol' in s['font'] or (s['flags'] & 16)) for s in spans)
            size = max(s['size'] for s in spans)
            lines.append([y0, x0, text, bold, size, y1])
    lines.sort(key=lambda r: (round(r[0] / 3), r[1]))
    rows = []
    for ln in lines:
        if rows and abs(rows[-1][0] - ln[0]) < 3:
            r = rows[-1]
            r[2] = r[2].rstrip() + ' ' + ln[2].lstrip()
            r[3] = r[3] and ln[3]
            r[4] = max(r[4], ln[4])
        else:
            rows.append(list(ln))
    for r in rows:
        r[2] = re.sub(r'\s+', ' ', r[2]).strip()
    return [r for r in rows if r[2]]


def join(a, b):
    if a.endswith('-') and not a.endswith(' -') and b[:1].islower():
        return a + b
    return a + ' ' + b


MARK = re.compile(r'^\((?:[a-z]{1,4}|\d{1,3}|[A-Z]{1,3}|[ivxl]+)\)(?:\s|$)')


def parse_pdf(path, kind='act'):
    doc = pymupdf.open(path)
    out = {'title': (doc.metadata or {}).get('title', '').replace('\xa0', ' ').strip(),
           'created': (doc.metadata or {}).get('creationDate', ''),
           'modified': (doc.metadata or {}).get('modDate', ''), 'pages': doc.page_count}
    allrows = []
    header_text = []
    chars = 0
    for pno, page in enumerate(doc):
        txt = page.get_text()
        chars += len(txt.strip())
        # header line (MIRC reference) for title/chapter
        for b in page.get_text('dict')['blocks']:
            if b['type'] == 0:
                for l in b['lines']:
                    if l['bbox'][1] < TOP:
                        header_text.append(norm(''.join(s['text'] for s in l['spans'])))
        for r in rows_of(page):
            allrows.append((pno, r))
    out['image_only'] = chars < 200 * max(1, doc.page_count) * 0.1 and chars < 400
    mirc = None
    for h in header_text:
        m = re.search(r'(\d+)\s*MIRC\s*Ch\.?\s*(\d+[A-Z]?)', h)
        if m:
            mirc = (int(m.group(1)), m.group(2))
            break
    out['mirc'] = mirc

    # walk rows
    units = []
    front, endnotes = [], []
    cur = None
    article = None
    in_end = False
    seen_body = False
    title_heading = chapter_heading = None
    prev = None  # (pno, y0, size)
    para_target = front

    def add_line(text, newpara):
        target = endnotes if in_end else (cur['paras'] if cur is not None else front)
        if newpara or not target:
            target.append(text)
        else:
            target[-1] = join(target[-1], text)

    i = 0
    while i < len(allrows):
        pno, (y0, x0, text, bold, size, y1) = allrows[i]
        i += 1
        if LEADER.search(text) or re.fullmatch(r'(Section|Page|Index|Arrangement of Sections|Table of Contents)', text, re.I):
            prev = None
            continue
        if not seen_body and re.fullmatch(r'\d{1,3}', text):
            continue
        if bold and re.search(r'\s\d{1,3}$', text) and re.match(r'^(ARTICLE|PREAMBLE|PART|ENDNOTES|AMENDMENT|SCHEDULE|DIVISION|SUBCHAPTER)', text, re.I):
            prev = None  # table-of-contents entry with its page number
            continue
        if bold and re.fullmatch(r'ENDNOTES', text.strip(), re.I) and seen_body:
            in_end = True
            prev = None
            continue
        if in_end:
            if text.strip() in ('Endnote References',):
                continue
            newp = prev is None or pno != prev[0] or y0 - prev[1] > 18 or re.match(r'^\d+\s', text)
            add_line(text, newp)
            prev = (pno, y0, size)
            continue
        if bold and re.match(r'^TITLE\s+\d+', text):
            title_heading = title_heading or text
            prev = None
            continue
        if bold and re.match(r'^CHAPTER\s+\d+', text) and not seen_body:
            chapter_heading = chapter_heading or text
            prev = None
            continue
        if text in ('Republic of the Marshall Islands', 'Jepilpilin Ke Ejukaan') and not seen_body:
            continue
        m_art = re.match(r'^ARTICLE\s+([IVXL]+)\b\s*[-–—.:]?\s*(.*)$', text) if bold else None
        if m_art and kind == 'constitution':
            article = roman(m_art.group(1))
            cur = {'key': ('article', article, None), 'num': None, 'heading': text, 'paras': []}
            units.append(cur)
            seen_body = True
            prev = None
            continue
        if kind == 'constitution' and bold and re.match(r'^PREAMBLE\b', text) and not any(u['key'][0] == 'preamble' for u in units):
            cur = {'key': ('preamble', None, None), 'num': None, 'heading': 'Preamble', 'paras': []}
            units.append(cur)
            seen_body = True
            prev = None
            continue
        if kind == 'constitution' and bold and re.match(r'^AMENDMENT No', text, re.I) and seen_body:
            cur = {'key': ('amendments', None, None), 'num': None, 'heading': 'Amendments', 'paras': []} \
                if not (cur and cur['key'][0] == 'amendments') else cur
            if cur not in units:
                units.append(cur)
            add_line(text, True)
            prev = (pno, y0, size)
            continue
        m_sec = re.match(r'^' + SEC + r'\s?(\d+[A-Za-z]?(?:[.-]\d+[A-Za-z]?)?)\.?\s*(.*)$', text)
        if m_sec and bold and size >= 12.5:
            num = m_sec.group(1)
            heading = m_sec.group(2).strip()
            # heading may be on the next row(s), bold
            while not heading and i < len(allrows) and allrows[i][1][3] and abs(allrows[i][1][0] - y0) < 3:
                heading = allrows[i][1][2]
                i += 1
            ly = y0
            while i < len(allrows) and allrows[i][1][3] and allrows[i][0] == pno and allrows[i][1][0] - ly < 18 \
                    and allrows[i][1][4] >= 12.5 and not allrows[i][1][2].startswith(SEC) \
                    and not re.match(r'^(PART|ARTICLE|CHAPTER|DIVISION)\b', allrows[i][1][2]):
                heading = (heading + ' ' + allrows[i][1][2]).strip()
                ly = allrows[i][1][0]
                i += 1
            key = ('section', article if kind == 'constitution' else None, num)
            cur = {'key': key, 'num': num, 'heading': heading, 'paras': []}
            units.append(cur)
            seen_body = True
            prev = None
            continue
        if bold and re.match(r'^(PART|DIVISION|SUBCHAPTER|SUB-PART|SUBPART)\s+[\dIVXLA-Z]+', text) and seen_body:
            # structural heading: record as its own unit (kept in the act file)
            units.append({'key': ('heading', None, None), 'num': None, 'heading': text, 'paras': []})
            cur_hold = cur
            prev = None
            continue
        newp = (prev is None or pno != prev[0] or y0 - prev[1] > 18 or MARK.match(text))
        if prev is not None and pno != prev[0] and not MARK.match(text) and y0 < TOP + 30:
            # continue a paragraph across the page break
            last = (cur['paras'] if cur is not None else front)
            if last and not re.search(r'[.;:\]]$', last[-1]):
                newp = False
        add_line(text, newp)
        prev = (pno, y0, size)

    # merge marker-only paragraphs with their following paragraph: "(a)" then text
    def tidy(paras):
        res = []
        for p in paras:
            if res and re.fullmatch(r'\((?:[a-z]{1,4}|\d{1,3}|[A-Z]{1,3})\)', res[-1].strip()):
                res[-1] = res[-1].strip() + ' ' + p
            else:
                res.append(p)
        return [p.strip() for p in res if p.strip()]

    for u in units:
        u['paras'] = tidy(u['paras'])
    out['units'] = units
    out['front'] = tidy(front)
    out['endnotes'] = tidy(endnotes)
    out['title_heading'] = title_heading
    out['chapter_heading'] = chapter_heading
    alltext = ' '.join(out['front']) + ' ' + ' '.join(p for u in units for p in u['paras'])
    out['cited'] = sorted({(int(a), int(b)) for a, b in PL.findall(alltext)})
    src = []
    joined = ' '.join(out['front'])
    m = re.search(r'Source:(.*?)(?:$|' + SEC + ')', joined)
    if m:
        src = sorted({(int(a), int(b)) for a, b in PL.findall(m.group(1))})
    out['sources'] = src
    m = re.search(r'Commencement:\s*([A-Z][a-z]+ \d{1,2}, \d{4})', joined)
    out['commencement'] = m.group(1) if m else None
    return out


if __name__ == '__main__':
    import json, sys
    r = parse_pdf(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else 'act')
    units = r.pop('units')
    print(json.dumps(r, indent=1, ensure_ascii=False)[:3000])
    print(len(units), 'units')
    for u in units[: int(sys.argv[3]) if len(sys.argv) > 3 else 4]:
        print('---', u['key'], u['heading'])
        for p in u['paras']:
            print('   ', p[:300])
