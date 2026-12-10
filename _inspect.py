import json, os, sys, glob
base = os.path.dirname(os.path.abspath(__file__))
p = os.path.join(base, 'data', 'reports', '2026-12-10.json')
if os.path.exists(p):
    d = json.load(open(p, encoding='utf-8'))
    print('date', d.get('date'), 'built', d.get('built'), 'n', len(d.get('addressees', [])))
    print('keys', list(d.keys()))
    for a in d.get('addressees', []):
        print(a['id'], '|', a['company'], '|', a['person'], '|', len(a.get('touches', [])))
else:
    print('NO JSON')
print('parts', glob.glob(os.path.join(base, 'data', '_parts', '*')))
