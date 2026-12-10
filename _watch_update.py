import json, os
base = os.path.dirname(os.path.abspath(__file__))
p = os.path.join(base, 'data', 'watch.json')
d = json.load(open(p, encoding='utf-8'))
items = d['items']

new = [
    {"name": "КуулКлевер (МясновЪ, Отдохни)", "type": "vacancy", "why": "открыт найм Team Lead CRM, Нижний Новгород", "trigger": "Выход Team Lead CRM, публикация о новой программе лояльности, вторая CRM-вакансия", "next_check": "24.12", "status": "в отчёте 10.12"},
    {"name": "МКК Срочноденьги", "type": "vacancy", "why": "открыта вакансия CRM/CVM Lead, Нижний Новгород", "trigger": "Выход CRM/CVM Lead, вакансия с упоминанием CDP или миграции", "next_check": "24.12", "status": "в отчёте 10.12"},
    {"name": "Novakid", "type": "vacancy", "why": "открыта вакансия CRM Manager, Москва", "trigger": "Выход CRM Manager, вакансия с требованием конкретной платформы", "next_check": "24.12", "status": "в отчёте 10.12"},
    {"name": "РУСМАРКЕТЦЕНТР (сеть FH)", "type": "vacancy", "why": "ищут CRM-маркетолога с Mindbox", "trigger": "Вторая CRM-вакансия, упоминание миграции с Mindbox, рост базы", "next_check": "24.12", "status": "клиент конкурента, в отчёте 10.12"},
    {"name": "ПРОМОМЕД", "type": "vacancy", "why": "открыта вакансия по омниканальному продвижению", "trigger": "Выход специалиста по омниканальности, вакансия с CRM-платформой, запуск пациентской программы", "next_check": "24.12", "status": "в отчёте 10.12"},
    {"name": "Hoff, выход на маркетплейс М.Видео", "type": "event", "why": "09.12 старт продаж на чужой площадке, 4 тыс. позиций", "trigger": "Расширение канала на другие площадки, вакансия по рекомендациям, запуск нового раздела", "next_check": "09.01", "status": "в отчёте 10.12"},
    {"name": "Точка, оптовый маркетплейс", "type": "event", "why": "09.12 запуск площадки на 150 млн позиций", "trigger": "Вторая волна категорий, вакансия по продукту маркетплейса, интеграция рекомендаций", "next_check": "09.01", "status": "в отчёте 10.12"}
]

names = {it.get('name') for it in items}
added = 0
for it in new:
    if it['name'] not in names:
        items.append(it)
        added += 1

for it in items:
    if it.get('name') == 'Техдетект, 30 доменов':
        it['status'] = 'пробел покрытия'
        it['next_check'] = '12.12'
        it['why'] = '26 доменов из 30, четыре банка не открылись, техдетект не дал карточек'

d['items'] = items
json.dump(d, open(p, 'w', encoding='utf-8'), ensure_ascii=False, indent=2)
print('items now', len(items), 'added', added)
for it in items:
    print('-', it['name'], '|', it.get('type'), '|', it.get('next_check'))
