import json, os
base = os.path.dirname(os.path.abspath(__file__))
p = os.path.join(base, 'data', 'watch.json')
d = json.load(open(p, encoding='utf-8'))
items = d['items'] if isinstance(d, dict) else d
print('type', type(d).__name__, 'items', len(items))
for it in items:
    print('-', it.get('name'), '|', it.get('type'), '|', it.get('status'), '|', it.get('next_check'), '|', (it.get('trigger') or '')[:60])
