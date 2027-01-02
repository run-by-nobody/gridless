# Usage: python3 -I split.py <files dir with exam_*/parts.json and grade.txt>
import collections, glob, json, os, re, sys
root = sys.argv[1]
pat = re.compile(r'^(\S+)\s+file (.*?)\s+corpus (.*?)\s+engine (.*)$')
rows = []
for line in open(os.path.join(root, 'grade.txt'), encoding='utf8'):
    m = pat.match(line.rstrip('\n'))
    if m: rows.append(m.groups())
# case id -> saved cell: type attribute and cached value, from Calc-saved parts
saved = {}
for pj in glob.glob(os.path.join(root, 'exam_*', 'parts.json')):
    d = json.load(open(pj, encoding='utf8'))
    wb = d.get('xl/workbook.xml', '')
    rels = d.get('xl/_rels/workbook.xml.rels', '')
    for name, rid in re.findall(r'<sheet name="([^"]+)"[^>]*r:id="(rId\d+)"', wb):
        t = re.search(r'<Relationship[^>]*Id="%s"[^>]*Target="([^"]+)"' % rid, rels) or re.search(r'Target="([^"]+)"[^>]*Id="%s"' % rid, rels)
        if not t: continue
        p = 'xl/' + t.group(1).replace('/xl/', '').lstrip('/')
        x = d.get(p)
        if x is None: continue
        c = re.search(r'<c r="ZZ999"([^>]*)>(.*?)</c>', x)
        if c and 'aca=' in c.group(2):
            typ = re.search(r't="(\w+)"', c.group(1))
            v = re.search(r'<v>([^<]*)</v>', c.group(2))
            saved[name] = (typ.group(1) if typ else 'n', v.group(1) if v else None, 'array' in c.group(2))
print('graded', len(rows), 'with a saved Calc cell', sum(1 for r in rows if r[0] in saved))
cat = collections.Counter(); ex = collections.defaultdict(list)
for cid, f, c, e in rows:
    if f == c: continue
    s = saved.get(cid)
    if c in ('TRUE', 'FALSE') and f in ('0.0', '1.0'):
        k = 'corpus boolean, file number (type n)' if s and s[0] == 'n' else 'corpus boolean, file number (no saved cell)'
    elif f.startswith('#') and c.startswith('#'):
        k = 'error kind differs'
    else:
        k = 'other value differs'
    cat[k] += 1
    if len(ex[k]) < 3: ex[k].append(cid)
for k, n in cat.most_common(): print(f'{n:4}  {k}   e.g. {ex[k]}')
print('total mismatches', sum(cat.values()))
