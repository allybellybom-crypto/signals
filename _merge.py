import json, os, re, sys

base = os.path.dirname(os.path.abspath(__file__))
rep = os.path.join(base, 'data', 'reports', '2026-12-10.json')
old = json.load(open(rep, encoding='utf-8'))

parts = []
for i in (1, 2, 3):
    p = os.path.join(base, 'data', '_parts', '2026-12-10-%d.json' % i)
    parts.extend(json.load(open(p, encoding='utf-8'))['addressees'])

addrs = old['addressees'] + parts
ids = [a['id'] for a in addrs]
assert len(ids) == len(set(ids)), 'duplicate ids: %s' % ids

old['date'] = '2026-12-10'
old['built'] = '10.12.2026, 14:05'
old['summary'] = ('Крон собрал 1014 материалов из 23 источников, после фильтра 30 кандидатов. '
                  'Семь адресатов взяты из найма и новостей этого прогона, три карточки утренней ручной проверки сохранены и дополнены. '
                  'Логика отбора: сначала senior-найм в CRM и клиенты конкурента, затем запуски каналов и маркетплейсов.')
old['chips'] = ['1014 материалов', '23 источника', '30 кандидатов', '10 адресатов']
old['run'] = {'materials': 1014, 'sources': 23, 'candidates': 30}
old['source_status'] = [
    {'name': 'hh.ru', 'state': 'ok', 'note': '73 вакансии за 7 дней, 28 в кандидатах'},
    {'name': 'Retail.ru, Oborot.ru, RB.ru, Коммерсантъ, Ведомости', 'state': 'ok', 'note': 'новостные ленты отдали 812 материалов'},
    {'name': 'Telegram', 'state': 'partial', 'note': 'digitalmarketing_ru без постов'},
    {'name': 'techscan', 'state': 'partial', 'note': 'проверено 26 доменов из 30, четыре банка не открылись'},
    {'name': 'Поиск по персонам', 'state': 'fail', 'note': 'внешние поисковые бэкенды и браузер не ответили в этом прогоне'}
]
old['gaps'] = [
    'tg/digitalmarketing_ru: нет постов в веб-превью.',
    'techscan: не открылись alfabank.ru, tbank.ru, sovcombank.ru, gold585.ru.',
    'Поиск по людям не работал: браузер отдал таймаут, поисковые бэкенды отдали заглушки. У семи новых адресатов имя не подтверждено, стоит роль без имени.',
    'РУСМАРКЕТЦЕНТР и КуулКлевер: корпоративные сайты не открылись для проверки, есть только карточка вакансии.'
]
old['excluded'] = [
    {'name': '99 БАЛЛОВ', 'why': 'микрозаймы, малый штат, найм одного специалиста без закупки'},
    {'name': 'ИТИНЕРО', 'why': 'туризм вне ICP, вакансия контент-маркетолога'},
    {'name': 'Технопарк Офис', 'why': 'аренда офисов, малый бизнес'},
    {'name': 'VK', 'why': 'вакансия без признака закупки платформы, аккаунт уже в работе по другим линиям'},
    {'name': 'Ювелирная сеть Залог Успеха', 'why': 'малая сеть, один найм без бюджета на платформу'}
]
old['addressees'] = addrs

json.dump(old, open(rep, 'w', encoding='utf-8'), ensure_ascii=False, indent=2)

bad = re.compile(r'[\u2014\u2192\u2190\u2194\u21d2\u2026]')
problems = []
def walk(o, path):
    if isinstance(o, dict):
        for k, v in o.items():
            walk(v, path + '.' + str(k))
    elif isinstance(o, list):
        for i, v in enumerate(o):
            walk(v, path + '[%d]' % i)
    elif isinstance(o, str):
        m = bad.search(o)
        if m:
            problems.append((path, o[:80]))

walk(old, 'report')
print('addressees:', len(addrs))
for a in addrs:
    print(' -', a['id'], '|', a['company'], '|', a['person'], '|', a['deal_type'], '| touches', len(a['touches']), '| chain', len(a['chain']))
print('bad chars:', len(problems))
for p in problems[:10]:
    print('  !', p)
print('keys:', sorted(old.keys()))
