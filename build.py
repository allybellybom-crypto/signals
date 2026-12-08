#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Собирает статический сайт из data/reports/*.json + data/watch.json.

Запуск:  python build.py [--force]
Проверяет тексты на ИИ-артефакты (длинное тире, стрелки, многоточие) и падает,
если они есть. --force собирает несмотря на замечания.
"""
import html
import json
import re
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
OUT = ROOT

ARTIFACTS = ["\u2014", "\u2192", "\u21d2", "\u2026", "\u2705", "\U0001f525"]
WD = {
    0: "понедельник", 1: "вторник", 2: "среда", 3: "четверг",
    4: "пятница", 5: "суббота", 6: "воскресенье",
}
MONTHS = ["", "января", "февраля", "марта", "апреля", "мая", "июня",
          "июля", "августа", "сентября", "октября", "ноября", "декабря"]

DEAL_TYPES = {
    "greenfield": ("вход с нуля", "green"),
    "displacement": ("вытеснение", "amber"),
    "expansion": ("расширение", "green"),
}

WTYPES = {
    "competitor": "конкуренты",
    "client": "клиенты конкурента",
    "vacancy": "вакантные должности",
    "event": "ожидаемые события",
    "paused": "приглушённые",
    "source": "источники",
}


def e(s):
    return html.escape(str(s), quote=False)


def human_date(iso):
    d = datetime.strptime(iso, "%Y-%m-%d")
    return "%02d.%02d.%04d" % (d.day, d.month, d.year)


def short_date(iso):
    d = datetime.strptime(iso, "%Y-%m-%d")
    return "%02d.%02d" % (d.day, d.month)


# ---------- validation ----------

def scan_artifacts(obj, path=""):
    bad = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            bad += scan_artifacts(v, path + "/" + str(k))
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            bad += scan_artifacts(v, path + "[%d]" % i)
    elif isinstance(obj, str):
        for a in ARTIFACTS:
            if a in obj:
                bad.append((path, a, obj[:90]))
                break
    return bad


# ---------- render ----------

def render_card(a):
    label, color = DEAL_TYPES.get(a.get("deal_type"), ("сделка", "green"))
    sig = a.get("signal", {})
    src = "".join(
        '<a href="%s" target="_blank" rel="noopener">%s</a>' % (e(s["url"]), e(s["label"]))
        for s in sig.get("sources", [])
    )
    deal = a.get("deal", {})

    people = "".join(
        '<li><span class="who">%s.</span> %s</li>' % (e(p["role"]), e(p["name"]))
        for p in deal.get("people", [])
    )
    qual = "".join("<li>%s</li>" % e(x) for x in deal.get("qualification", []))
    risks = "".join("<li>%s</li>" % e(x) for x in deal.get("risks", []))

    chain = "".join(
        '<li><span class="day">%s</span><div><b>%s</b><p>%s</p></div></li>'
        % ("Д%d" % c["day"] if isinstance(c["day"], int) else e(c["day"]),
           e(c["what"]), e(c.get("why", "")))
        for c in a.get("chain", [])
    )

    touches = a.get("touches", [])
    tabs, panels = [], []
    for i, t in enumerate(touches):
        on = " on" if i == 0 else ""
        tabs.append('<button data-tab="%s" class="%s">%s</button>'
                    % (e(t["channel"]), on.strip(), e(t["label"])))
        subj = ('<div class="letter-subj">Тема: <b>%s</b></div>' % e(t["subject"])) if t.get("subject") else ""
        body = "".join("<p>%s</p>" % e(p) for p in t.get("body", []))
        sign = ('<div class="sign">%s</div>' % e(t["sign"])) if t.get("sign") else ""
        logic = "".join("<li>%s</li>" % e(x) for x in t.get("logic", []))
        panels.append(
            '<div class="panel" data-panel="%s"%s>'
            '<div class="letter"><button class="copy">Копировать</button>%s'
            '<div class="letter-body">%s%s</div></div>'
            '<div class="logic"><h4>Логика: почему текст такой</h4><ol>%s</ol></div>'
            "</div>" % (e(t["channel"]), "" if i == 0 else " hidden", subj, body, sign, logic)
        )

    touch_block = ""
    if touches:
        touch_block = (
            '<h3 class="sec">Первое касание, готовый текст</h3>'
            '<div class="touch"><div class="tabs">%s</div>%s</div>'
            % ("".join(tabs), "".join(panels))
        )

    return """
<article class="card" data-type="{dtype}" id="{aid}">
  <div class="card-head">
    <div>
      <h2>{company}</h2>
      <p class="person"><b>{person}</b> <span>{role}</span></p>
    </div>
    <span class="badge {color}">{label}</span>
  </div>

  <div class="signal">
    <div class="sig-meta"><span>{sigdate}</span><span class="sep"></span><span>свежесть: {fresh}</span></div>
    <p>{sigtext}</p>
    <div class="src">{src}</div>
  </div>

  <h3 class="sec">Сделка</h3>
  <div class="deal">
    <div class="deal-item wide"><h4>Гипотеза</h4><p>{hyp}</p></div>
    <div class="deal-item"><h4>Карта людей</h4><ul>{people}</ul></div>
    <div class="deal-item"><h4>Квалификация</h4><ul>{qual}</ul></div>
    <div class="deal-item wide"><h4>Риски и стоп-условие</h4><p>{stop}</p></div>
  </div>

  <h3 class="sec">Цепочка касаний</h3>
  <ol class="chain">{chain}</ol>

  {touch}
</article>""".format(
        dtype=e(a.get("deal_type", "greenfield")), aid=e(a.get("id", "")),
        company=e(a["company"]), person=e(a["person"]), role=e(a.get("role", "")),
        color=color, label=e(label), sigdate=e(sig.get("date", "")),
        fresh=e(a.get("freshness", "")), sigtext=e(sig.get("text", "")), src=src,
        hyp=e(deal.get("hypothesis", "")), people=people, qual=qual,
        stop=e(deal.get("stop", "")), chain=chain, touch=touch_block,
    )


def render_watch(watch):
    rows = []
    for w in watch.get("items", []):
        t = w.get("type", "client")
        rows.append("""
<div class="wrow" data-wtype="{t}">
  <div>
    <div class="name">{name}<span class="tag">{tname}</span></div>
    <div class="why">{why}</div>
  </div>
  <div>
    <span class="lbl">Триггер возврата</span>
    <div class="trig">{trig}</div>
  </div>
  <div class="next">
    <span class="lbl">Проверить</span>
    <b>{next}</b>
    <span class="st">{status}</span>
  </div>
</div>""".format(
            t=e(t), tname=e(WTYPES.get(t, t)), name=e(w["name"]),
            why=e(w.get("why", "")), trig=e(w.get("trigger", "")),
            next=e(w.get("next_check", "")), status=e(w.get("status", "следим")),
        ))

    types_present = []
    for w in watch.get("items", []):
        t = w.get("type", "client")
        if t not in types_present:
            types_present.append(t)

    filters = ['<button class="on" data-wfilter="all">все</button>']
    for t in types_present:
        filters.append('<button data-wfilter="%s">%s</button>' % (e(t), e(WTYPES.get(t, t))))

    return """
<section class="watch" id="watch">
  <div class="watch-head">
    <h2>За кем следить</h2>
    <p class="hint">Это не адресаты сегодня. Здесь то, что должно сработать позже: событие, назначение, смена платформы. Пока триггер не наступил, писем нет.</p>
  </div>
  <div class="watch-filters">{filters}</div>
  {rows}
</section>""".format(filters="".join(filters), rows="".join(rows))


def render_page(rep, all_reports, watch, root, page_title):
    m = rep.get("run", {})
    metrics = """
  <div class="metrics">
    <div class="metric"><div class="k">материалов</div><div class="v">{mat}</div><div class="d">сырой поток за прогон</div></div>
    <div class="metric"><div class="k">источников</div><div class="v">{src}</div><div class="d">RSS, Telegram, hh, сайты</div></div>
    <div class="metric"><div class="k">кандидатов</div><div class="v">{cand}</div><div class="d">после фильтра и скоринга</div></div>
    <div class="metric"><div class="k">адресатов</div><div class="v">{addr}</div><div class="d">в отчёте, с цепочкой</div></div>
  </div>""".format(
        mat=e(m.get("materials", "-")), src=e(m.get("sources", "-")),
        cand=e(m.get("candidates", "-")), addr=e(len(rep.get("addressees", []))),
    )

    cards = "".join(render_card(a) for a in rep.get("addressees", []))

    src_rows = "".join(
        '<tr><td>%s</td><td class="%s">%s</td><td>%s</td></tr>'
        % (e(s["name"]),
           {"ok": "ok", "partial": "warn"}.get(s.get("state"), "warn"),
           {"ok": "работает", "partial": "частично"}.get(s.get("state"), "сбой"),
           e(s.get("note", "")))
        for s in rep.get("source_status", [])
    )
    gaps = "".join(
        '<div class="gap"><span class="tag">дыра</span><span>%s</span></div>' % e(g)
        for g in rep.get("gaps", [])
    )
    excluded = "".join(
        '<div class="gap"><span class="tag" style="color:#5c584f;background:#eae6dc">мимо</span><span><b>%s.</b> %s</span></div>'
        % (e(x["name"]), e(x["why"]))
        for x in rep.get("excluded", [])
    )

    dates = []
    for r in all_reports:
        cls = "now" if r["date"] == rep["date"] else ""
        if r["date"] == rep["date"]:
            href = "#today"
        elif root:
            href = "%s.html" % r["date"]
        else:
            href = "reports/%s.html" % r["date"]
        dates.append('<a class="%s" href="%s"><span>%s</span><span class="n">%s</span></a>'
                     % (cls, e(href), short_date(r["date"]), e(len(r.get("addressees", [])))))

    wcount = len(watch.get("items", []))
    day = datetime.strptime(rep["date"], "%Y-%m-%d")

    return """<!doctype html>
<html lang="ru">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<meta name="description" content="Ежедневный отчёт по сигналам: кому писать, с каким заходом и что говорить в первом касании.">
<link rel="stylesheet" href="{root}assets/style.css">
</head>
<body>
<div class="shell">
  <aside class="rail">
    <div class="brand">Signals<span>Altcraft / Moodrec</span></div>
    <nav>
      <a class="active" href="#today">Отчёт за {short}</a>
      <a href="#watch">За кем следить <span class="count">{wcount}</span></a>
      <a href="#sources">Источники</a>
      <a href="{archive_href}">Архив</a>
      {home_href}
    </nav>
    <div class="rail-dates">
      <div class="rail-label">Прогоны</div>
      <div class="dates">{dates}</div>
    </div>
    <div class="rail-foot">
      Обновляется по будням в 08:30.<br>
      Сбор: RSS, Telegram, hh, техдетект сайтов.
    </div>
  </aside>

  <main>
    <div class="topbar" id="today">
      <div>
        <h1>{h1}</h1>
        <p class="sub">{sub}</p>
      </div>
    </div>
    <div class="chips">{chips}</div>

    <div class="controls">
      <div class="filters">
        <button class="on" data-filter="all">все</button>
        <button data-filter="greenfield">вход с нуля</button>
        <button data-filter="displacement">вытеснение</button>
        <button data-filter="expansion">расширение</button>
      </div>
      <div class="search">
        <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="11" cy="11" r="7"/><path d="M20 20l-3.5-3.5"/></svg>
        <input type="search" placeholder="поиск по компании, сигналу, человеку" aria-label="Поиск">
      </div>
    </div>

    {metrics}
    {cards}
    {watch}

    <section class="block" id="sources">
      <h2>Источники и дыры покрытия</h2>
      <p class="lead">Сбой канала пишется как сбой, а не как отсутствие сигналов.</p>
      <table>
        <thead><tr><th>Источник</th><th>Статус</th><th>Комментарий</th></tr></thead>
        <tbody>{src_rows}</tbody>
      </table>
      <div class="gap-list" style="margin-top:12px">{gaps}</div>
    </section>

    <section class="block">
      <h2>Что отсеяно и почему</h2>
      <p class="lead">Чтобы не возвращаться к одному и тому же каждый день.</p>
      <div class="gap-list">{excluded}</div>
    </section>

    <footer>
      Сбор и сборка: <code>signals/scripts/collect.py</code>, <code>signals/site/build.py</code>.
      Отчёт за день лежит в <code>data/reports/{date}.json</code>, список наблюдения в <code>data/watch.json</code>.
      Обновлено {built}.
    </footer>
  </main>
</div>
<script src="{root}assets/app.js"></script>
</body>
</html>""".format(
        title=e(page_title), root=root, short=short_date(rep["date"]),
        wcount=wcount, dates="".join(dates),
        archive_href="%sarchive.html" % root,
        home_href=('' if not root else '<a href="../index.html">К последнему отчёту</a>'),
        h1="%s, %s" % (human_date(rep["date"]), WD[day.weekday()]),
        sub=e(rep.get("summary", "")),
        chips="".join('<span class="chip">%s</span>' % e(c) for c in rep.get("chips", [])),
        metrics=metrics, cards=cards, watch=render_watch(watch),
        src_rows=src_rows, gaps=gaps, excluded=excluded,
        date=rep["date"], built=e(rep.get("built", "")),
    )


def render_archive(reports, watch, root):
    rows = "".join(
        '<tr><td><a href="%s">%s</a></td><td>%s</td><td>%s</td><td>%s</td></tr>'
        % (e("reports/" + r["date"] + ".html"), e(human_date(r["date"])),
           e(WD[datetime.strptime(r["date"], "%Y-%m-%d").weekday()]),
           e(len(r.get("addressees", []))),
           e(", ".join(a["company"] for a in r.get("addressees", []))))
        for r in reports
    )
    return """<!doctype html>
<html lang="ru"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Архив отчётов</title>
<link rel="stylesheet" href="{root}assets/style.css"></head>
<body><div class="shell">
<aside class="rail">
  <div class="brand">Signals<span>Altcraft / Moodrec</span></div>
  <nav><a href="index.html">К последнему отчёту</a>
  <a href="index.html#watch">За кем следить <span class="count">{wcount}</span></a></nav>
  <div class="rail-foot">Каждый день отдельной страницей. История в git.</div>
</aside>
<main>
  <h1>Архив</h1>
  <p class="sub">Все прогоны, кому писали и с каким заходом.</p>
  <table style="margin-top:22px"><thead><tr><th>Дата</th><th>День</th><th>Адресатов</th><th>Компании</th></tr></thead>
  <tbody>{rows}</tbody></table>
</main></div></body></html>""".format(root=root, wcount=len(watch.get("items", [])), rows=rows)


def main():
    force = "--force" in sys.argv
    reports = []
    for p in sorted(DATA.glob("reports/*.json"), reverse=True):
        with open(p, encoding="utf-8") as f:
            reports.append(json.load(f))
    if not reports:
        print("нет данных в data/reports")
        return 1

    watch_path = DATA / "watch.json"
    watch = json.load(open(watch_path, encoding="utf-8")) if watch_path.exists() else {"items": []}

    problems = scan_artifacts(reports) + scan_artifacts(watch)
    if problems and not force:
        print("НАЙДЕНЫ ИИ-АРТЕФАКТЫ, сборка остановлена:")
        for path, a, snippet in problems[:20]:
            print("  %s  символ %r  %s" % (path, a, snippet))
        print("Исправь тексты или запусти с --force")
        return 2
    if problems:
        print("предупреждение: артефакты есть, собираю по --force: %d" % len(problems))

    latest = reports[0]
    (OUT / "index.html").write_text(
        render_page(latest, reports, watch, "", "Сигналы, %s" % human_date(latest["date"])),
        encoding="utf-8")

    (OUT / "reports").mkdir(exist_ok=True)
    for r in reports:
        (OUT / "reports" / ("%s.html" % r["date"])).write_text(
            render_page(r, reports, watch, "../", "Сигналы, %s" % human_date(r["date"])),
            encoding="utf-8")

    (OUT / "archive.html").write_text(render_archive(reports, watch, ""), encoding="utf-8")
    print("собрано: index.html, %d страниц отчётов, archive.html" % len(reports))
    return 0


if __name__ == "__main__":
    sys.exit(main())
