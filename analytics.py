#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Страница аналитики: режимы Сейчас и Динамика по data/radar.json."""

import json
import sys
from html import escape
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE / "scripts"))
try:
    import outcomes as outcomes_mod
except Exception:
    outcomes_mod = None
try:
    import companies as companies_mod
except Exception:
    companies_mod = None

ORIGIN = {
    "report": ("в отчёте", "green"),
    "excluded": ("отсеяно", "plain"),
    "watch": ("наблюдение", "plain"),
    "second_look": ("второй заход", "amber"),
    "feed": ("лента", "plain"),
}

LOYALTY_STATUS = {
    "изменение": ("запуск или изменение", "amber"),
    "программа": ("программа", "green"),
    "упоминание": ("упоминание", "plain"),
}


def e(v):
    return escape("" if v is None else str(v), quote=True)


def cname(name, key="", up=""):
    """Название компании ссылкой на её страницу, если страница есть."""
    name = "" if name is None else str(name)
    if not name:
        return ""
    try:
        if companies_mod:
            return companies_mod.company_link(name, up, key=key or "")
    except Exception:
        pass
    return e(name)


def d(iso):
    if not iso:
        return "без даты"
    return "%s.%s.%s" % (iso[8:10], iso[5:7], iso[0:4]) if len(iso) >= 10 else iso


def dm(iso):
    return "%s.%s" % (iso[8:10], iso[5:7]) if len(iso) >= 10 else iso


def chip(gid, labels, colors):
    label = labels.get(gid, gid)
    color = colors.get(gid, "#8a857a")
    return ('<span class="an-chip"><i style="background:%s"></i>%s</span>'
            % (e(color), e(label)))


def chips(ids, labels, colors):
    return " ".join(chip(x, labels, colors) for x in (ids or []))


def badge(text, color):
    return '<span class="an-badge %s">%s</span>' % (e(color), e(text))


def bar_rows(rows, labels, colors, unit="", show_total=False):
    top = max([r["count"] for r in rows] or [1]) or 1
    out = []
    for r in rows:
        pct = max(2, int(round(100.0 * r["count"] / top)))
        color = colors.get(r["id"], "#8a857a") if r.get("id") else "#5a6b2f"
        extra = ""
        if show_total and r.get("total") is not None:
            extra = ' <span class="an-muted">всего %d</span>' % r["total"]
        out.append(
            '<div class="an-grow"><span class="an-gl">%s%s</span>'
            '<span class="an-gn">%d</span>'
            '<span class="an-gbar"><span class="an-gfill" style="width:%d%%;background:%s"></span></span></div>'
            % (e(r["label"]), extra, r["count"], pct, e(color)))
    return '<div class="an-rows">%s</div>' % "".join(out)


def loyalty_items(items, labels, colors, limit=None, up=""):
    rows = items if limit is None else items[:limit]
    out = []
    for x in rows:
        st, col = LOYALTY_STATUS.get(x.get("status", ""), ("упоминание", "plain"))
        link = ('<a href="%s" target="_blank" rel="noopener">источник</a>' % e(x["url"])) if x.get("url") else ""
        out.append(
            '<div class="an-item"><div class="an-it-top"><b>%s</b> %s '
            '<span class="an-muted">%s</span>%s</div>'
            '<div class="an-quote" title="%s">%s</div></div>'
            % (cname(x.get("company", ""), x.get("company_key", ""), up), badge(st, col),
               e(d(x.get("date", ""))),
               (' <span class="an-muted">%s</span>' % link) if link else "",
               e(x.get("quote", "")), e(x.get("quote", ""))))
    return "".join(out)


def competitor_block(groups, labels, colors, up=""):
    out = []
    for g in groups:
        items = g.get("items", [])
        mentions = g.get("mentions", [])
        head = ('<div class="an-vhead"><b>%s</b> <span class="an-muted">клиентов %d, упоминаний %d</span></div>'
                % (e(g["vendor"]), g.get("clients", 0), g.get("total", 0)))
        body = []
        for x in items:
            link = ('<a href="%s" target="_blank" rel="noopener">источник</a>' % e(x["url"])) if x.get("url") else ""
            body.append('<div class="an-item"><div class="an-it-top"><b>%s</b> <span class="an-muted">%s</span>%s</div>'
                        '<div class="an-quote" title="%s">%s</div></div>'
                        % (cname(x.get("company", ""), x.get("company_key", "") or x.get("key", ""), up),
                           e(d(x.get("date", ""))),
                           (' <span class="an-muted">%s</span>' % link) if link else "",
                           e(x.get("quote", "")), e(x.get("quote", ""))))
        if not items:
            for x in mentions[:4]:
                body.append('<div class="an-item"><div class="an-it-top"><b>%s</b> <span class="an-muted">%s</span></div>'
                            '<div class="an-quote">%s</div></div>'
                            % (cname(x.get("company", ""), x.get("company_key", "") or x.get("key", ""), up),
                               e(d(x.get("date", ""))), e(x.get("quote", ""))))
            if not body:
                body.append('<div class="an-empty">Подтверждённых клиентов и упоминаний в ленте пока нет.</div>')
        out.append(head + "".join(body))
    return "".join(out)


def stack_chart(series, labels, colors, order):
    dates = series.get("dates", [])
    total = series.get("total", [])
    by = series.get("by_type", {})
    top = max(total or [1]) or 1
    out = []
    for i, dt in enumerate(dates):
        segs = []
        for gid in order:
            arr = by.get(gid, [])
            val = arr[i] if i < len(arr) else 0
            if val:
                h = 100.0 * val / top
                segs.append('<span class="an-seg" style="height:%.1f%%;background:%s" title="%s, %s: %d"></span>'
                            % (h, e(colors.get(gid, "#8a857a")), e(dm(dt)), e(labels.get(gid, gid)), val))
        tip = "%s, всего %d" % (d(dt), total[i] if i < len(total) else 0)
        out.append('<div class="an-barcol" title="%s">%s<span class="an-xlab">%s</span></div>'
                   % (e(tip), "".join(segs), e(dm(dt))))
        if i >= len(total):
            continue
    legend = " ".join(chip(g, labels, colors) for g in order if g != "other")
    return '<div class="an-chart">%s</div><div class="an-legend">%s</div>' % ("".join(out), legend)


def body(radar, up="", lmradar=None):
    groups = radar.get("groups", [])
    labels = {g["id"]: g.get("short") or g.get("label") for g in groups}
    colors = radar.get("group_colors", {})
    order = radar.get("group_order", [g["id"] for g in groups])
    t = radar.get("totals", {})
    hot = radar.get("hot", [])
    loyalty = radar.get("loyalty", [])
    groups_all = radar.get("competitor_groups", [])
    events = radar.get("latest_events", [])
    hiring = radar.get("hiring", [])
    people = radar.get("people", [])
    market = radar.get("market", [])
    families = radar.get("role_families", [])
    series = radar.get("series", {})
    lm = lmradar or {}
    lmt = lm.get("totals", {})
    lm_fresh = lm.get("fresh", [])

    labels_full = {g["id"]: g.get("label", g["id"]) for g in groups}
    labels_full["other"] = "Прочее"

    # ------------------------------------------------------------ Сейчас
    hot_rows = []
    for x in hot:
        st, col = ORIGIN.get("report", ("", "plain"))
        status = x.get("status", "")
        if status == "в отчёте":
            st, col = "в отчёте", "green"
        elif status == "второй заход":
            st, col = "второй заход", "amber"
        elif status == "наблюдение":
            st, col = "наблюдение", "plain"
        hist = []
        for ev in x.get("recent_events", []):
            hist.append('<li><span class="an-muted">%s</span> %s</li>'
                        % (e(d(ev.get("date", "")) or "без даты"), e(ev.get("title", ""))))
        links = " ".join('<a href="%s" target="_blank" rel="noopener">%s</a>'
                         % (e(l["url"]), e(l.get("label") or "ссылка"))
                         for l in x.get("links", []) if l.get("url"))
        hot_rows.append(
            '<details class="an-hotrow"><summary>'
            '<span class="an-name">%s</span> %s '
            '<span class="an-score">балл %d</span>'
            '<span class="an-muted an-right">сигналов %d, %s</span></summary>'
            '<div class="an-hist"><div class="an-hist-types">%s</div>'
            '<ul>%s</ul>%s</div></details>'
            % (cname(x.get("company", ""), x.get("key", ""), up), badge(st, col), x.get("hot_score", 0),
               x.get("signal_count", 0), e(d(x.get("last_date", ""))),
               chips([y["id"] for y in x.get("types", [])], labels_full, colors),
               "".join(hist),
               ('<div class="an-hist-links">%s</div>' % links) if links else ""))

    feed_rows = []
    for ev in events:
        origin = ev.get("origin", "")
        st, col = ORIGIN.get(origin, (origin or "событие", "plain"))
        link = ('<a href="%s" target="_blank" rel="noopener">источник</a>' % e(ev["url"])) if ev.get("url") else ""
        tlist = ev.get("types", [])
        feed_rows.append(
            '<div class="an-ev" data-types="%s">'
            '<span class="dt">%s</span>'
            '<div><div class="an-ev-head"><b>%s</b> %s %s %s</div>'
            '<div class="an-ev-title">%s</div></div></div>'
            % (e(",".join(tlist)), e(dm(ev.get("date", ""))),
               cname(ev.get("company", "") or "рынок", ev.get("company_key", ""), up),
               badge(st, col), chips(tlist, labels_full, colors),
               ('<span class="an-src">%s</span>' % link) if link else "",
               e(ev.get("title", ""))))

    filter_btns = ['<button class="on" data-afilter="all">Все</button>']
    for gid in order:
        if gid == "other":
            continue
        filter_btns.append('<button data-afilter="%s">%s</button>'
                           % (e(gid), e(labels_full.get(gid, gid))))

    feedback = ""
    if outcomes_mod:
        try:
            fs = outcomes_mod.summary()
            if fs.get("contacted", 0):
                frows = []
                for r in outcomes_mod.by_type():
                    frows.append("<tr><td>%s</td><td>%d</td><td>%d</td><td>%d</td><td>%d%%</td></tr>"
                                 % (e(r.get("type", "")), r.get("sent", 0), r.get("replied", 0),
                                    r.get("refused", 0), r.get("rate", 0)))
                ftable = ""
                if frows:
                    ftable = ("<table><thead><tr><th>Тип сигнала</th><th>Написал</th><th>Ответили</th>"
                              "<th>Отказ</th><th>Отклик</th></tr></thead><tbody>%s</tbody></table>"
                              % "".join(frows))
                feedback = ('<div class="an-card" style="margin-top:14px"><h3 class="an-h">Обратная связь</h3>'
                            '<p class="an-sub">Сколько касаний дали диалог. Отметки ставятся вручную: '
                            '<code>outcomes.py set &lt;компания&gt; &lt;sent|replied|refused|later&gt;</code>.</p>'
                            '<p class="an-sub"><b>Диалогов: %d</b> из %d касаний, отклик %d%%. '
                            'Написал: %d, ответили: %d, отказ: %d, вернуться позже: %d.</p>%s</div>'
                            % (fs.get("dialogs", 0), fs.get("contacted", 0), fs.get("response_rate", 0),
                               fs.get("sent", 0), fs.get("replied", 0), fs.get("refused", 0),
                               fs.get("later", 0), ftable))
        except Exception:
            feedback = ""

    loyalty_all = loyalty_items(loyalty, labels_full, colors, up=up)
    loyalty_block = loyalty_items(loyalty[:12], labels_full, colors, up=up)
    if len(loyalty) > 12:
        loyalty_block += ('<details class="an-more"><summary>Показать все (%d)</summary>%s</details>'
                          % (len(loyalty), loyalty_all))

    hot_block = "".join(hot_rows[:5]) or '<div class="an-empty">Пока нет компаний с двумя сигналами.</div>'
    if len(hot_rows) > 5:
        hot_block += ('<details class="an-more"><summary>Остальные горячие компании (%d)</summary>%s</details>'
                      % (len(hot_rows) - 5, "".join(hot_rows[5:])))

    hiring_block = (
        bar_rows([{"id": "", "label": x["family"], "count": x["count"]} for x in families], labels_full, colors)
        + '<h4 class="an-h4">Свежие вакансии</h4>'
        + ("".join(
            '<div class="an-item"><div class="an-it-top"><b>%s</b> <span class="an-muted">%s</span> %s</div>'
            '<div class="an-quote" title="%s">%s</div></div>'
            % (cname(x.get("company", ""), x.get("company_key", "") or x.get("key", ""), up),
               e(d(x.get("date", ""))),
               ('<a href="%s" target="_blank" rel="noopener">вакансия</a>' % e(x["url"])) if x.get("url") else "",
               e(x.get("title", "")), e(x.get("title", "")))
            for x in hiring[:8]) or '<div class="an-empty">Вакансий в ленте пока нет.</div>')
    )

    people_block = "".join(
        '<div class="an-item"><div class="an-it-top"><b>%s</b> <span class="an-muted">%s</span> %s</div>'
        '<div class="an-quote" title="%s">%s</div>'
        '<div class="an-muted an-small">%s %s</div></div>'
        % (cname(x.get("company", ""), x.get("company_key", "") or x.get("key", ""), up),
           e(d(x.get("date", ""))),
           ('<a href="%s" target="_blank" rel="noopener">источник</a>' % e(x["url"])) if x.get("url") else "",
           e(x.get("title", "")), e(x.get("title", "")),
           e(x.get("person", "")), e(x.get("role", "")))
        for x in people[:10]) or '<div class="an-empty">Кадровых изменений в ленте пока нет.</div>'

    feed_top = "".join(feed_rows[:20])
    feed_rest = "".join(feed_rows[20:])
    feed_block = '<div class="an-feed">%s</div>' % feed_top if feed_top else '<div class="an-empty">Событий пока нет.</div>'
    if feed_rest:
        feed_block += ('<details class="an-more"><summary>Показать ещё (%d)</summary>'
                       '<div class="an-feed">%s</div></details>' % (len(feed_rows) - 20, feed_rest))

    def sec(title, count, inner, opened=False):
        return ('<details class="an-sec"%s><summary><span class="an-sec-t">%s</span>'
                '<span class="an-cnt">%s</span></summary><div class="an-sec-b">%s</div></details>'
                % (' open' if opened else '', e(title), e(count), inner))

    sections = "".join([
        sec("Программы лояльности", t.get("loyalty", 0), loyalty_block),
        sec("Клиенты конкурентов", t.get("competitor_clients", 0), competitor_block(groups_all, labels_full, colors, up=up)),
        sec("Кто ищет людей", t.get("hiring", 0), hiring_block),
        sec("Кадровые изменения", len(people), people_block),
        sec("Лента сигналов", len(events), '<div class="an-filters">%s</div>%s' % ("".join(filter_btns), feed_block), opened=True),
    ])
    fb_block = feedback

    now = """
<div class="an-panel" data-apanel="now">
  <div class="metrics an-metrics">
    <div class="metric"><div class="k">Компаний в базе</div><div class="v">%d</div><div class="d">всего с историей %d</div></div>
    <div class="metric"><div class="k">Активных сигналов</div><div class="v">%d</div><div class="d">за 14 дней %d, за 7 дней %d</div></div>
    <div class="metric"><div class="k">Горячих компаний</div><div class="v">%d</div><div class="d">два и более независимых сигнала</div></div>
  </div>

  <div class="an-card an-hot-card">
    <h3 class="an-h">Горячие компании</h3>
    <p class="an-sub">Пять компаний с самым сильным набором сигналов. Нажмите на компанию, чтобы раскрыть историю.</p>
    %s
  </div>

  %s

  %s

  <div class="an-card">
    <h3 class="an-h">Группы сигналов за 14 дней</h3>
    <p class="an-sub">Сколько событий каждого типа попало в журнал.</p>
    %s
  </div>
</div>
""" % (
        t.get("companies", 0), t.get("companies_all", 0),
        t.get("active_events", 0), t.get("events_14d", 0), t.get("events_7d", 0),
        t.get("hot", 0),
        hot_block,
        sections,
        fb_block,
        bar_rows([{"id": g["id"], "label": g["label"], "count": g.get("count", 0), "total": g.get("total", 0)}
                  for g in groups if g["id"] != "other"], labels_full, colors, show_total=True),
    )

    # ------------------------------------------------------------ Динамика
    month_loyalty = {}
    for x in loyalty:
        m = (x.get("date") or "")[:7]
        if m:
            month_loyalty[m] = month_loyalty.get(m, 0) + 1
    month_rows = [{"id": "", "label": m, "count": n} for m, n in sorted(month_loyalty.items())]

    by_signals = None
    group_table = []
    for g in groups:
        if g["id"] == "other":
            continue
        group_table.append(
            '<tr><td>%s</td><td>%d</td><td>%d</td><td>%d</td><td class="an-muted">%s</td></tr>'
            % (chip(g["id"], labels_full, colors), g.get("count", 0), g.get("total", 0),
               g.get("companies", 0), e(g.get("description", ""))))

    comp_rows = []
    for g in groups_all:
        comp_rows.append('<tr><td><b>%s</b></td><td>%d</td><td>%d</td></tr>'
                         % (e(g["vendor"]), g.get("clients", 0), g.get("total", 0)))

    changes = [x for x in loyalty if x.get("status") in ("изменение", "программа")][:12]

    trend = """
<div class="an-panel" data-apanel="trend" hidden>
  <div class="an-card">
    <h3 class="an-h">Сигналы по датам</h3>
    <p class="an-sub">Все события журнала с датой: адресаты отчётов, отсеянные кандидаты, наблюдение, второй заход и лента. Цвет сегмента показывает группу сигнала.</p>
    %s
  </div>

  <div class="an-card">
    <h3 class="an-h">Типы сигналов: за 14 дней и всего</h3>
    <p class="an-sub">Что накапливается в базе и какие группы дают больше всего компаний.</p>
    <table><thead><tr><th>Группа</th><th>14 дней</th><th>Всего</th><th>Компаний</th><th>Что отслеживаем</th></tr></thead>
    <tbody>%s</tbody></table>
  </div>

  <div class="an-grid">
    <div class="an-card">
      <h3 class="an-h">Лояльность по месяцам</h3>
      <p class="an-sub">Упоминания программ лояльности в журнале.</p>
      %s
      <h4 class="an-h4">Запуски и изменения</h4>
      %s
    </div>
    <div class="an-card">
      <h3 class="an-h">Конкуренты и их клиенты</h3>
      <p class="an-sub">Сколько компаний подтверждены как клиенты вендора и сколько раз вендор упомянут в журнале.</p>
      <table><thead><tr><th>Вендор</th><th>Клиентов</th><th>Упоминаний</th></tr></thead>
      <tbody>%s</tbody></table>
      <h4 class="an-h4">Рынок и регуляторика</h4>
      %s
    </div>
  </div>

  <div class="an-card">
    <h3 class="an-h">Как считается журнал</h3>
    <p class="an-sub">%s</p>
    <p class="an-sub">%s</p>
  </div>
</div>
""" % (
        stack_chart(series, labels_full, colors, order),
        "".join(group_table),
        bar_rows(month_rows, labels_full, colors) if month_rows else '<div class="an-empty">Нет данных по месяцам.</div>',
        loyalty_items(changes, labels_full, colors, up=up) if changes else '<div class="an-empty">Изменений пока нет.</div>',
        "".join(comp_rows) or '<tr><td colspan="3" class="an-muted">Пока нет данных</td></tr>',
        "".join(
            '<div class="an-item"><div class="an-it-top"><b>%s</b> <span class="an-muted">%s</span> %s</div>'
            '<div class="an-quote" title="%s">%s</div></div>'
            % (cname(x.get("company", ""), x.get("company_key", "") or x.get("key", ""), up),
               e(d(x.get("date", ""))),
               ('<a href="%s" target="_blank" rel="noopener">источник</a>' % e(x["url"])) if x.get("url") else "",
               e(x.get("title", "")), e(x.get("title", "")))
            for x in market[:8]) or '<div class="an-empty">Пока нет событий.</div>',
        e(radar.get("method", "")), e(radar.get("note", "")),
    )

    # ------------------------------------------------------------ LMCraft
    lm_rows = []
    for x in lm_fresh:
        status = x.get("status") or "candidate"
        if status == "card":
            st = badge("карточка", "green")
            if x.get("card_slug"):
                st += ' <a href="lm/%s.html">открыть</a>' % e(x["card_slug"])
        elif status == "excluded":
            st = badge("отклонён", "plain")
        else:
            st = badge("кандидат", "amber")
        src = ('<a href="%s" target="_blank" rel="noopener">источник</a>' % e(x["url"])) if x.get("url") else ""
        comp = x.get("company") or ""
        comp_html = (cname(comp, x.get("company_key", "") or x.get("key", ""), up)) if comp else '<span class="an-muted">не определена</span>'
        lm_rows.append(
            '<tr><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td>%s %s <span class="an-muted an-small">%s</span></td></tr>'
            % (e(d(x.get("date", ""))), comp_html, e(x.get("title", "")), src, st,
               "" if not x.get("score") else '<span class="an-muted an-small">балл %d</span>' % x.get("score", 0),
               e(x.get("source", "")))
        )
    lm_head = ("<table><thead><tr><th>Дата</th><th>Компания</th><th>Сигнал</th>"
               "<th>Источник</th><th>Статус</th></tr></thead><tbody>%s</tbody></table>")
    if lm_rows:
        lm_table = lm_head % "".join(lm_rows[:25])
        if len(lm_rows) > 25:
            lm_table += ('<details class="an-more"><summary>Показать остальные (%d)</summary>'
                         '<div style="overflow-x:auto">%s</div></details>'
                         % (len(lm_rows) - 25, lm_head % "".join(lm_rows[25:])))
    else:
        lm_table = '<div class="an-empty">Сигналов LMCraft в журнале пока нет.</div>'

    lm_prod = bar_rows(lm.get("by_product") or [], {}, {}) if (lm.get("by_product") or []) else '<div class="an-empty">Карточек пока нет.</div>'
    lm_str = bar_rows(lm.get("by_strength") or [], {}, {}) if (lm.get("by_strength") or []) else '<div class="an-empty">Карточек пока нет.</div>'

    lm_panel = """
<div class="an-panel" data-apanel="lmcraft" hidden>
  <div class="metrics an-metrics">
    <div class="metric"><div class="k">Сигналов за 30 дней</div><div class="v">%d</div><div class="d">в журнале всего %d</div></div>
    <div class="metric"><div class="k">Компаний с сигналами</div><div class="v">%d</div><div class="d">уникальных за 30 дней</div></div>
    <div class="metric"><div class="k">Карточек</div><div class="v">%d</div><div class="d">полный разбор сделан</div></div>
    <div class="metric"><div class="k">Сильных карточек</div><div class="v">%d</div><div class="d">сила сигнала: сильный</div></div>
  </div>

  <div class="an-grid">
    <div class="an-card">
      <h3 class="an-h">Карточки по продуктам</h3>
      <p class="an-sub">Какие продукты LMCraft названы в карточках: Gateway, Workspace, Enterprise Access.</p>
      %s
    </div>
    <div class="an-card">
      <h3 class="an-h">Карточки по силе сигнала</h3>
      <p class="an-sub">Распределение сделанных карточек по силе: сильный, средний, слабый.</p>
      %s
    </div>
  </div>

  <div class="an-card">
    <h3 class="an-h">Свежие сигналы LMCraft</h3>
    <p class="an-sub">Отдельный журнал: поиск по своим запросам и источникам. Кандидат это сигнал, из которого ещё не сделана карточка. Карточка открывается по ссылке рядом со статусом.</p>
    %s
  </div>

  <div class="an-card">
    <h3 class="an-h">Как считается LMCraft</h3>
    <p class="an-sub">%s</p>
    <p class="an-sub">%s</p>
  </div>
</div>
""" % (
        lmt.get("signals_30d", 0), lmt.get("journal_total", 0),
        lmt.get("companies_30d", 0),
        lmt.get("cards", 0), lmt.get("strong_cards", 0),
        lm_prod, lm_str, lm_table,
        e(lm.get("method", "")), e(lm.get("note", "")),
    )

    return """
<div class="crumbs"><a href="%sindex.html">Сегодня</a><span class="sep">/</span><span>Рынок</span></div>
<div class="head">
  <div>
    <h1>Рынок</h1>
    <p class="sub">Кто ищет людей, у кого меняется программа лояльности, кто клиент конкурента, где назначаются руководители. Вкладка «Сейчас» показывает момент, вкладка «Динамика» показывает тренды, вкладка «LMCraft» показывает отдельный журнал сигналов по внутреннему контуру ИИ. Справочник компаний живёт в разделе «Компании».</p>
  </div>
  <div class="meta"><span class="chip">обновлено %s</span><span class="chip">данных за 14 дней: %d</span></div>
</div>
%s

<div class="an-tabs" role="tablist">
  <button class="an-tab on" data-atab="now" role="tab">Сейчас</button>
  <button class="an-tab" data-atab="trend" role="tab">Динамика</button>
  <button class="an-tab" data-atab="lmcraft" role="tab">LMCraft</button>
</div>
%s
%s
%s
""" % (e(up), e(radar.get("updated", "")), t.get("events_14d", 0), "", now, trend, lm_panel)
