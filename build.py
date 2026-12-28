#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Собирает статический сайт из data/reports/*.json и data/watch.json.

Страницы:
  index.html                  последний отчёт, компании и поводы дня
  day/YYYY-MM-DD.html         страница дня: компании, поводы и карточки разборов
  d/YYYY-MM-DD-slug.html      карточка компании из отчёта: сигнал, гипотеза, письма, контакты
  watch.html                  за кем следить
  second-look.html            второй заход: всё, что не взяли за неделю
  sources.html                источники и дыры покрытия
  archive.html                архив по датам

Запуск: python build.py [--force]
Без --force падает, если в данных есть длинное тире, стрелки или многоточие.
"""

import datetime
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
REPORTS = ROOT / "data" / "reports"
WATCH = ROOT / "data" / "watch.json"
SECOND = ROOT / "data" / "second_look.json"
RADAR = ROOT / "data" / "radar.json"

sys.path.insert(0, str(ROOT))
import analytics
import companies
import lmcraft


def registry_key(name):
    try:
        e = companies.registry.resolve(name)
        if e:
            return e["key"]
    except Exception:
        pass
    return companies.registry.key_for(name)

WD = ["понедельник", "вторник", "среда", "четверг", "пятница", "суббота", "воскресенье"]

DEAL = {
    "greenfield": ("вход с нуля", "green"),
    "displacement": ("вытеснение", "amber"),
    "expansion": ("расширение", "plain"),
    "readiness": ("деньги в базе", "green"),
    "news": ("новостное окно", "plain"),
}

WTYPES = {
    "client": "клиент конкурента",
    "competitor": "конкурент",
    "vacancy": "вакантная роль",
    "event": "событие",
    "paused": "приглушён",
    "source": "источник",
}

BAD = re.compile(r"[\u2014\u2013\u2192\u21d2\u2026]")


def e(v):
    s = "" if v is None else str(v)
    return (s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
             .replace('"', "&quot;"))


def clean_person(a):
    p = (a.get("person") or "").strip()
    if p.lower() in ("имя не найдено", "не найдено", "имя не найдено.", "роль без имени"):
        return ""
    return p


def person_role(a):
    return ", ".join(x for x in (clean_person(a), (a.get("role") or "").strip()) if x)


def human_date(iso):
    d = datetime.date.fromisoformat(iso)
    months = ("января", "февраля", "марта", "апреля", "мая", "июня",
              "июля", "августа", "сентября", "октября", "ноября", "декабря")
    return "%d %s %d" % (d.day, months[d.month - 1], d.year)


def short_date(iso):
    return datetime.date.fromisoformat(iso).strftime("%d.%m")


def walk_strings(obj, path=""):
    if isinstance(obj, str):
        yield path, obj
    elif isinstance(obj, dict):
        for k, v in obj.items():
            yield from walk_strings(v, "%s.%s" % (path, k))
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            yield from walk_strings(v, "%s[%d]" % (path, i))


def check_artifacts(reports, watch, second=None):
    bad = []
    for rep in reports:
        for p, s in walk_strings(rep, rep.get("date", "?")):
            m = BAD.search(s)
            if m:
                bad.append("%s: %r" % (p, s[max(0, m.start() - 40):m.start() + 40]))
    for p, s in walk_strings(watch, "watch"):
        m = BAD.search(s)
        if m:
            bad.append("%s: %r" % (p, s[max(0, m.start() - 40):m.start() + 40]))
    if second:
        for p, s in walk_strings(second, "second_look"):
            m = BAD.search(s)
            if m:
                bad.append("%s: %r" % (p, s[max(0, m.start() - 40):m.start() + 40]))
    return bad


# ---------------------------------------------------------------- shell

NAV_GROUP = {"second-look": "companies", "watch": "analytics", "sources": "archive"}


def nav(up, active, wcount):
    items = [("index.html", "Сегодня"), ("companies.html", "Компании"),
             ("analytics.html", "Рынок"), ("lmcraft.html", "LMCraft"),
             ("archive.html", "Архив")]
    group = NAV_GROUP.get(active, active)
    out = []
    for href, label in items:
        on = " on" if href.split(".")[0] == group else ""
        out.append('<a class="%s" href="%s%s">%s</a>'
                   % (on.strip(), up, href, e(label)))
    return "".join(out)


def subnav(up, active, wcount):
    if active in ("companies", "second-look"):
        links = [("companies.html", "Справочник", "companies"),
                 ("second-look.html", "Второй заход", "second-look")]
    elif active in ("analytics", "watch"):
        links = [("analytics.html", "Рынок", "analytics"),
                 ("watch.html", "За кем следить", "watch")]
    elif active in ("archive", "sources"):
        links = [("archive.html", "Архив", "archive"),
                 ("sources.html", "Источники", "sources")]
    else:
        return ""
    out = []
    for href, label, key in links:
        on = " on" if key == active else ""
        count = ""
        if key == "watch":
            count = '<span class="count">%d</span>' % wcount
        out.append('<a class="%s" href="%s%s">%s%s</a>'
                   % (on.strip(), up, href, e(label), count))
    return '<div class="subnav">%s</div>' % "".join(out)


def page(up, active, wcount, title, body, desc):
    return """<!doctype html>
<html lang="ru"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<meta name="description" content="{desc}">
<link rel="stylesheet" href="{up}assets/style.css">
</head><body>
<header class="topnav"><div class="inner">
  <a class="brand" href="{up}index.html">Сигналы</a>
  <nav>{nav}</nav>
</div></header>
<div class="wrap">
{subnav}
{body}
<footer>
  Сбор: RSS СМИ, публичные Telegram-каналы, hh.ru, техдетект сайтов. Отчёт выходит по будням в 08:30.<br>
  Данные в <code>data/reports/*.json</code>, список наблюдения в <code>data/watch.json</code>.
</footer>
</div>
{snapshot}
<script src="{up}assets/app.js"></script>
</body></html>
""".format(title=e(title), desc=e(desc), up=up, nav=nav(up, active, wcount),
           subnav=subnav(up, active, wcount), body=body,
           snapshot=companies.snapshot_script())


# ---------------------------------------------------------------- bits

def deal_badge(rep, a):
    label, color = DEAL.get(a.get("deal_type", "greenfield"), ("вход с нуля", "green"))
    return '<span class="badge %s">%s</span>' % (color, e(label))


def row(up, rep, a):
    sig = (a.get("signal") or {}).get("text", "")
    first = sig.split(". ")[0]
    if not first.endswith("."):
        first += "."
    ckey = registry_key(a.get("company", ""))
    return """<a class="rrow" href="{up}d/{date}-{aid}.html" data-ckey="{ckey}">
  <div>
    <div class="who"><span class="who-co">{company}</span> <span>{whom}</span></div>
    <p class="what"><span class="why-lbl">Почему сейчас</span> {sig}</p>
  </div>
  <div class="side">{badge}<div class="note" style="margin-top:6px">{fresh}</div></div>
</a>""".format(
        up=up, date=e(rep["date"]), aid=e(a.get("id", "")), ckey=e(ckey),
        company=e(a["company"]), whom=e(person_role(a)),
        sig=e(first), badge=deal_badge(rep, a), fresh=e(a.get("freshness", "")),
    )


def metrics(rep):
    m = rep.get("run", {})
    cells = [("материалов", m.get("materials", "-"), "собрано за прогон"),
             ("источников", m.get("sources", "-"), "отдали данные"),
             ("кандидатов", m.get("candidates", "-"), "после фильтра"),
             ("компаний", len(rep.get("companies", [])), "в отчёте")]
    return '<div class="metrics">%s</div>' % "".join(
        '<div class="metric"><div class="k">%s</div><div class="v">%s</div><div class="d">%s</div></div>'
        % (e(k), e(v), e(d)) for k, v, d in cells)


def source_strip(rep, up):
    st = rep.get("source_status", [])
    ok = sum(1 for s in st if s.get("state") == "ok")
    part = sum(1 for s in st if s.get("state") == "partial")
    bad = sum(1 for s in st if s.get("state") not in ("ok", "partial"))
    parts = ['<span class="chip"><b>%d</b> работают</span>' % ok]
    if part:
        parts.append('<span class="chip"><b>%d</b> частично</span>' % part)
    if bad:
        parts.append('<span class="chip"><b>%d</b> без ответа</span>' % bad)
    return ('<div class="chips" style="margin-top:0">%s<a class="chip" href="%ssources.html">'
            'разбор источников</a></div>' % ("".join(parts), up))


def _plain(v):
    s = str(v or "")
    for a, b in (
        ("была адресатом", "была в отчёте"), ("был адресатом", "был в отчёте"),
        ("были адресатами", "были в отчёте"), ("как адресаты", "как компании в отчёте"),
        ("Второй адресат", "Второй контакт"), ("второй адресат", "второй контакт"),
        ("смена адресата", "смена контакта"), ("к тому же адресату", "к тому же человеку"),
        ("объясняет адресату", "объясняет собеседнику"), ("отдано адресату", "отдано компании"),
        ("лимит в пять адресатов", "лимит в пять компаний"), ("кто адресат", "кто в фокусе"),
    ):
        s = s.replace(a, b)
    s = s.replace("адресатов", "компаний").replace("адресатам", "компаниям")
    s = s.replace("адресатами", "компаниями").replace("адресатом", "компанией")
    s = s.replace("адресату", "компании").replace("адресате", "компании")
    s = s.replace("адресата", "компании").replace("адресаты", "компании")
    s = s.replace("адресат", "компания")
    s = s.replace("Адресатов", "Компаний").replace("Адресаты", "Компании")
    s = s.replace("Адресат", "Компания")
    return s


def excluded_block(rep):
    items = rep.get("excluded", [])
    if not items:
        return ""
    rows = "".join(
        '<div class="gap"><span class="tag">не взяли</span><div><b>%s</b> %s</div></div>'
        % (e(x.get("name", "")), e(_plain(x.get("why", "")))) for x in items)
    return '<h2 class="sec">Что не взяли и почему</h2><div class="gap-list">%s</div>' % rows


TYPE_RU = {
    "hiring": "найм", "loyalty": "лояльность", "business": "бизнес",
    "readiness": "готовность к CDP", "competitor": "конкуренты",
    "product": "продукт", "cases": "кейсы", "people": "кадровые изменения",
    "speakers": "спикеры", "pain": "боли", "market": "рынок", "other": "прочее",
}


def _clip(s, n=240):
    s = re.sub(r"\s+", " ", str(s or "")).strip()
    if len(s) <= n:
        return s
    m = re.match(r"^(.{40,%d}?[.!?])\s" % n, s)
    if m:
        return m.group(1)
    return s[:n].rsplit(" ", 1)[0].rstrip(" ,;:-") + ". Подробнее в карточке."


def summary_block(rep):
    """Сводка по всей базе: состояние, разрезы день/неделя/месяц, фокус и текст эксперта."""
    try:
        evdoc = json.loads((ROOT.parent / "state" / "events.json").read_text(encoding="utf-8"))
        events = [x for x in evdoc.get("events", []) if x.get("date") and x.get("review_status", "подтверждено") != "отклонено" and x.get("origin") != "excluded"]
    except Exception:
        events = []
    if not events:
        return ""
    try:
        entries = companies.public_entries()
    except Exception:
        entries = []
    cw = {}
    for x in entries:
        try:
            cw[str(x.get("key", "")).lower()] = companies._contact_weight(x.get("contacts"))
        except Exception:
            cw[str(x.get("key", "")).lower()] = 0
    for k in companies._report_contacts():
        cw[k.lower()] = max(cw.get(k.lower(), 0), 1)
    contacts = {k for k, w in cw.items() if w > 0}
    bykey = {str(x.get("key", "")).lower(): x for x in entries}
    contacts &= set(bykey)
    asof = datetime.date.fromisoformat(rep["date"])

    def window(days):
        start = asof - datetime.timedelta(days=days - 1)
        return [x for x in events if start <= datetime.date.fromisoformat(x["date"][:10]) <= asof]

    def cut(days):
        items = window(days)
        comps = {str(x.get("company_key") or x.get("company") or "").lower() for x in items}
        cnt = {}
        for x in items:
            for t in (x.get("types") or []):
                cnt[t] = cnt.get(t, 0) + 1
        top = ", ".join("%s (%d)" % (TYPE_RU.get(t, t), n) for t, n in sorted(cnt.items(), key=lambda p: -p[1])[:4])
        return len(items), len(comps), top

    day_n, day_c, day_t = cut(1)
    week_n, week_c, week_t = cut(7)
    month_n, month_c, month_t = cut(30)

    with_contacts = len(contacts)
    week_companies = {str(x.get("company_key") or x.get("company") or "").lower() for x in window(7)}
    hot = 0
    for k in week_companies:
        if sum(1 for x in window(7) if str(x.get("company_key") or x.get("company") or "").lower() == k) >= 2:
            hot += 1
    st = rep.get("source_status", [])
    ok_src = sum(1 for s in st if s.get("state") in ("ok", "partial"))
    run_src = int((rep.get("run") or {}).get("sources") or 0)
    fails = len(st) - ok_src

    ov = rep.get("overview") or {}
    def ovtext(k):
        v = ov.get(k)
        if isinstance(v, list):
            v = " ".join(str(x) for x in v)
        return '<p class="sum-text">%s</p>' % e(v) if v else ""

    week = window(7)
    score = {}
    for x in week:
        k = str(x.get("company_key") or x.get("company") or "").lower()
        if not k or k not in contacts:
            continue
        rec = score.setdefault(k, {"n": 0, "s": 0, "last": x, "types": set()})
        rec["n"] += 1
        rec["s"] += int(x.get("strength") or 2)
        rec["types"].update(x.get("types") or [])
        if str(x.get("date", "")) >= str(rec["last"].get("date", "")):
            rec["last"] = x
    ranked = sorted(score.items(), key=lambda kv: (str(kv[1]["last"].get("date", "")), kv[1]["s"], cw.get(kv[0], 0), kv[1]["n"]), reverse=True)[:5]
    focus = []
    for k, rec in ranked:
        ent = bykey.get(k) or {}
        name = ent.get("name") or rec["last"].get("company") or k
        slug = ent.get("slug") or ""
        aid = rec["last"].get("id") or ""
        href = "company/%s.html" % slug + ("#event-%s" % aid if aid else "")
        link = '<a href="%s">%s</a>' % (e(href), e(name)) if slug else e(name)
        tps = ", ".join(str(TYPE_RU.get(t, t)) for t in list(rec["types"])[:4])
        why = _clip(rec["last"].get("title") or rec["last"].get("text") or "", 240)
        focus.append('<li>%s <span class="sum-meta">сигналов за неделю %d, %s</span><div class="sum-why">%s</div></li>'
                     % (link, rec["n"], e(tps), e(why)))
    focus_html = '<ol class="sum-focus-list">%s</ol>' % "".join(focus) if focus else ""

    expert = ov.get("expert") or []
    if isinstance(expert, str):
        expert = [expert]
    expert_html = ""
    if expert:
        expert_html = ('<div class="sum-expert"><h3>Взгляд эксперта</h3><ul>%s</ul></div>'
                       % "".join("<li>%s</li>" % e(x) for x in expert))

    return """<section class="sum">
  <div class="sum-head"><h2>Сводка по базе</h2><span class="sum-asof">на %s</span></div>
  <div class="metrics sum-metrics">
    <div class="metric"><div class="k">Компаний в базе</div><div class="v">%d</div><div class="d">с контактами %d</div></div>
    <div class="metric"><div class="k">Сигналов в журнале</div><div class="v">%d</div><div class="d">подтверждённых</div></div>
    <div class="metric"><div class="k">Сигналов за 7 дней</div><div class="v">%d</div><div class="d">компаний %d, с двумя и более %d</div></div>
    <div class="metric"><div class="k">Источников в прогоне</div><div class="v">%d</div><div class="d">сбоев при проверке %d</div></div>
  </div>
  <div class="sum-cuts">
    <article class="sum-cut"><div class="sum-k">День</div><div class="sum-big">%d</div><div class="sum-sub">сигналов, компаний %d</div>%s<div class="sum-top">%s</div></article>
    <article class="sum-cut"><div class="sum-k">Неделя</div><div class="sum-big">%d</div><div class="sum-sub">сигналов, компаний %d</div>%s<div class="sum-top">%s</div></article>
    <article class="sum-cut"><div class="sum-k">Месяц</div><div class="sum-big">%d</div><div class="sum-sub">сигналов, компаний %d</div>%s<div class="sum-top">%s</div></article>
  </div>
  %s
  %s
</section>""" % (
        e(human_date(rep["date"])), len(entries), with_contacts, len(events),
        week_n, week_c, hot, run_src, fails,
        day_n, day_c, ovtext("day"), e(day_t or "нет данных"),
        week_n, week_c, ovtext("week"), e(week_t or "нет данных"),
        month_n, month_c, ovtext("month"), e(month_t or "нет данных"),
        ('<div class="sum-focus"><h3>С кем попробовать связаться</h3>%s</div>' % focus_html) if focus_html else "",
        expert_html,
    )


# ---------------------------------------------------------------- pages

def day_body(rep, reports, up, permalink, summary=""):
    addrs = rep.get("companies", [])
    rows = "".join(row(up, rep, a) for a in addrs) or '<p class="note">Компаний в отчёте нет.</p>'
    prev_link = next_link = ""
    dates = [r["date"] for r in reports]
    idx = dates.index(rep["date"])
    if idx + 1 < len(reports):
        prev_link = ('<a class="prev" href="%sday/%s.html"><span class="k">Предыдущий день</span>'
                     '<span class="v">%s</span></a>'
                     % (up, reports[idx + 1]["date"], human_date(reports[idx + 1]["date"])))
    if idx > 0:
        next_link = ('<a class="next" href="%sday/%s.html"><span class="k">Следующий день</span>'
                     '<span class="v">%s</span></a>'
                     % (up, reports[idx - 1]["date"], human_date(reports[idx - 1]["date"])))
    pager = '<div class="pager">%s<span></span>%s</div>' % (prev_link, next_link) if (prev_link or next_link) else ""
    chips = "".join('<span class="chip">%s</span>' % e(_plain(c)) for c in rep.get("chips", []))
    d = datetime.date.fromisoformat(rep["date"])
    n = len(addrs)
    if up == "":
        if n == 1:
            sub = "Одна компания в отчёте. В карточке: повод, письмо, контакты и план шагов."
        else:
            sub = "%d компаний в отчёте. В карточке каждой: повод, письмо, контакты и план шагов." % n
        changes = companies.change_panel(up)
    else:
        if n == 1:
            sub = "Одна компания в отчёте за этот день. В карточке: повод, письмо, контакты и план шагов."
        else:
            sub = "%d компаний в отчёте за этот день. В карточке каждой: повод, письмо, контакты и план шагов." % n
        changes = ""
    return """<div class="crumbs"><a href="{up}index.html">Сегодня</a><span class="sep">/</span><span>{date}</span></div>
<div class="head">
  <div>
    <h1>{h1}</h1>
    <p class="sub">{sub}</p>
  </div>
</div>
{summary}
{changes}
<h2 class="sec">Компании и поводы<span class="hint">откройте строку, внутри письмо и контакты</span></h2>
<div class="rows">{rows}</div>
<details class="run-more"><summary>Цифры и источники</summary>
<div class="run-chips">{chips}{strip}</div>{metrics}
</details>
{excluded}
{pager}
<p class="note">Постоянная ссылка на этот день: <a href="{permalink}">{permalink}</a></p>""".format(
        up=up, date=e(human_date(rep["date"])),
        h1=e("%s, %s" % (human_date(rep["date"]), WD[d.weekday()])),
        sub=e(sub), changes=changes, chips=chips, strip=source_strip(rep, up),
        metrics=metrics(rep), rows=rows, excluded=excluded_block(rep), pager=pager,
        summary=summary,
        permalink=e(permalink),
    )


def render_touch(touches):
    if not touches:
        return '<p class="note">Тексты не подготовлены.</p>'
    tabs, panels = [], []
    for i, t in enumerate(touches):
        name = t.get("channel", "ch%d" % i)
        on = " on" if i == 0 else ""
        tabs.append('<button class="%s" data-tab="%s">%s</button>'
                    % (on.strip(), e(name), e(t.get("label", name))))
        subj = ""
        if t.get("subject"):
            subj = '<div class="letter-subj">Тема: <b>%s</b></div>' % e(t["subject"])
        body = "".join("<p>%s</p>" % e(p) for p in t.get("body", []))
        sign = ""
        if t.get("sign"):
            sign = '<div class="sign">%s</div>' % e(t["sign"])
        logic = "".join("<li>%s</li>" % e(x) for x in t.get("logic", []))
        logic_block = ('<div class="logic"><h4>Логика: почему текст такой</h4><ol>%s</ol></div>'
                       % logic) if logic else ""
        panels.append("""<div class="panel" data-panel="{name}"{hidden}>
  <div class="letter">
    <button class="copy" type="button">Копировать</button>
    {subj}
    <div class="letter-body">{body}{sign}</div>
  </div>
  {logic}
</div>""".format(name=e(name), hidden="" if i == 0 else " hidden",
                 subj=subj, body=body, sign=sign, logic=logic_block))
    return '<div class="touch"><div class="tabs">%s</div>%s</div>' % ("".join(tabs), "".join(panels))


def render_contacts(a):
    c = a.get("contacts") or {}
    people = c.get("people") or []
    company = c.get("company") or []
    if not people and not company:
        return '<p class="note">Контакты не собраны.</p>'

    def chans(items):
        out = []
        for ch in items:
            t = ch.get("type", "")
            label = e(ch.get("label", ""))
            value = e(ch.get("value", ""))
            if t == "none":
                out.append('<span class="chan none"><span class="k">%s</span> %s</span>' % (label, value))
                continue
            href = ch.get("href") or "#"
            ext = "" if href.startswith("mailto:") or href.startswith("tel:") else ' target="_blank" rel="noopener"'
            copy = ""
            if t in ("email", "phone"):
                copy = ('<button class="ccopy" type="button" data-copy="%s">копировать</button>'
                        % e(ch.get("value", "")))
            out.append('<span class="chan %s"><span class="k">%s</span>'
                       '<a href="%s"%s>%s</a>%s</span>' % (e(t), label, e(href), ext, value, copy))
        return "".join(out)

    rows = []
    for p in people:
        mark = '<em>основной</em>' if p.get("primary") else ""
        nm = clean_person(p)
        nm_html = ("<b>%s</b>" % e(nm)) if nm else ""
        rows.append('<div class="cperson"><div class="cname">%s <span>%s</span>%s</div>'
                    '<div class="chans">%s</div></div>'
                    % (nm_html, e(p.get("role", "")), mark, chans(p.get("channels", []))))
    if company:
        rows.append('<div class="cperson org"><div class="cname"><b>Корпоративные каналы</b></div>'
                    '<div class="chans">%s</div></div>' % chans(company))
    note = c.get("note")
    note_html = '<p class="note">%s</p>' % e(note) if note else ""
    return "".join(rows) + note_html


def deal_body(rep, a, idx, up):
    addrs = rep.get("companies", [])
    deal = a.get("deal") or {}
    sig = a.get("signal") or {}
    src = "".join('<a href="%s" target="_blank" rel="noopener">%s</a>'
                  % (e(s.get("url", "#")), e(s.get("label", "источник")))
                  for s in sig.get("sources", []))
    people = "".join('<li><span class="who">%s</span> %s</li>'
                     % (e(p.get("role", "")), e(clean_person(p))) for p in deal.get("people", []))
    qual = "".join("<li>%s</li>" % e(q) for q in deal.get("qualification", []))
    chain = "".join('<li><div class="day">%s</div><div><b>%s</b><p>%s</p></div></li>'
                    % (e("Д%d" % c.get("day", 0)) if isinstance(c.get("day"), int) else e(c.get("day", "")),
                       e(c.get("what", "")), e(c.get("why", "")))
                    for c in a.get("chain", []))
    touch = render_touch(a.get("touches", []))
    contacts = render_contacts(a)

    prev_a = addrs[idx - 1] if idx > 0 else None
    next_a = addrs[idx + 1] if idx + 1 < len(addrs) else None
    pager = []
    if prev_a:
        pager.append('<a class="prev" href="%sd/%s-%s.html"><span class="k">Предыдущая компания</span>'
                     '<span class="v">%s</span></a>'
                     % (up, rep["date"], prev_a.get("id", ""), e(prev_a["company"])))
    pager.append('<a href="%sday/%s.html"><span class="k">Все компании дня</span>'
                 '<span class="v">%s</span></a>' % (up, rep["date"], e(human_date(rep["date"]))))
    if next_a:
        pager.append('<a class="next" href="%sd/%s-%s.html"><span class="k">Следующая компания</span>'
                     '<span class="v">%s</span></a>'
                     % (up, rep["date"], next_a.get("id", ""), e(next_a["company"])))

    return """<div class="crumbs"><a href="{up}index.html">Сегодня</a><span class="sep">/</span>
<a href="{up}day/{date}.html">{short}</a><span class="sep">/</span><span>{company}</span></div>
<div class="head">
  <div>
    <h1>{company_link}</h1>
    <p class="person">{person_block}<span>{role}</span></p>
  </div>
  <div class="meta">{badge}<span class="badge plain">{fresh}</span></div>
</div>

<article class="card">
  <div class="signal">
    <div class="sig-meta"><span>Сигнал</span><span class="sep"></span><span>{sigdate}</span></div>
    <p>{sigtext}</p>
    <div class="src">{src}</div>
  </div>

  <h3 class="lbl">Гипотеза сделки</h3>
  <div class="deal">
    <div class="deal-item wide"><p>{hyp}</p></div>
    <div class="deal-item"><h4>Карта людей</h4><ul>{people}</ul></div>
    <div class="deal-item"><h4>Что проверить на квалификации</h4><ul>{qual}</ul></div>
  </div>

  <h3 class="lbl">Контакты</h3>
  <div class="contacts">{contacts}</div>

  <h3 class="lbl">План шагов</h3>
  <ol class="chain">{chain}</ol>

  <h3 class="lbl">Первое письмо</h3>
  {touch}

  <h3 class="lbl" style="margin-top:24px">Риски и стоп</h3>
  <p class="note" style="margin-top:0">{stop}</p>
</article>

<div class="pager">{pager}</div>""".format(
        up=up, date=e(rep["date"]), short=e(short_date(rep["date"])),
        company_link=companies.company_link(a["company"], up, registry_key(a["company"])),
        company=e(a["company"]), person_block=("<b>%s</b> " % e(clean_person(a))) if clean_person(a) else "",
        role=e(a.get("role", "")),
        badge=deal_badge(rep, a), fresh=e(a.get("freshness", "")),
        sigdate=e(sig.get("date", "")), sigtext=e(sig.get("text", "")), src=src,
        hyp=e(deal.get("hypothesis", "")), people=people or "<li>роли уточняются</li>",
        qual=qual or "<li>вопросы не сформулированы</li>",
        chain=chain or "<li><div class='day'>Д0</div><div><b>Письмо</b><p>Шаги не заданы.</p></div></li>",
        touch=touch, stop=e(deal.get("stop", "")), pager="".join(pager),
        contacts=contacts,
        co_link=companies.history_link(a["company"], up),
    )


def watch_body(watch, up):
    rows = []
    for w in watch.get("items", []):
        t = w.get("type", "client")
        rows.append("""<div class="wrow" data-wtype="{t}">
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
    <b>{nxt}</b>
    <span class="st">{status}</span>
  </div>
</div>""".format(t=e(t), tname=e(WTYPES.get(t, t)), name=e(w["name"]),
                 why=e(w.get("why", "")), trig=e(w.get("trigger", "")),
                 nxt=e(w.get("next_check", "")), status=e(w.get("status", "следим"))))
    types = [("all", "все")] + [(k, v) for k, v in WTYPES.items()]
    buttons = "".join('<button class="%s" data-wfilter="%s">%s</button>'
                      % ("on" if k == "all" else "", k, e(lbl)) for k, lbl in types)
    return """<div class="crumbs"><a href="{up}index.html">Сегодня</a><span class="sep">/</span><a href="{up}analytics.html">Рынок</a><span class="sep">/</span><span>За кем следить</span></div>
<div class="head"><div>
  <h1>За кем следить</h1>
  <p class="sub">{note}</p>
</div></div>
<div class="watchbox">
  <div class="watch-filters">{buttons}</div>
  {rows}
</div>
<p class="note">Обновлено {updated}. Запись живёт, пока не наступил триггер: сработавший триггер попадает в дневной отчёт, запись снимается или получает новый срок проверки.</p>""".format(
        up=up, note=e(watch.get("note", "")), buttons=buttons,
        rows="".join(rows) or '<p class="note">Список пуст.</p>',
        updated=e(watch.get("updated", "")),
    )


def sources_body(rep, up):
    st = rep.get("source_status", [])
    state_label = {"ok": "работает", "partial": "частично"}
    rows = "".join(
        '<tr><td>%s</td><td class="%s">%s</td><td>%s</td></tr>'
        % (e(s.get("name", "")),
           {"ok": "ok", "partial": "warn"}.get(s.get("state"), "bad"),
           state_label.get(s.get("state"), "сбой"),
           e(s.get("note", "")))
        for s in st)
    gaps = "".join('<div class="gap"><span class="tag">дыра</span><div>%s</div></div>' % e(g)
                   for g in rep.get("gaps", []))
    return """<div class="crumbs"><a href="{up}index.html">Сегодня</a><span class="sep">/</span><a href="{up}archive.html">Архив</a><span class="sep">/</span><span>Источники</span></div>
<div class="head"><div>
  <h1>Источники и дыры</h1>
  <p class="sub">Что отдало данные в прогоне {date}, что отдало частично и почему. Счётчики берутся из самого прогона, не из памяти.</p>
</div></div>
<h2 class="sec">Состояние источников</h2>
<table><thead><tr><th>Источник</th><th>Статус</th><th>Комментарий</th></tr></thead>
<tbody>{rows}</tbody></table>
<h2 class="sec">Дыры покрытия</h2>
<div class="gap-list">{gaps}</div>
<p class="note">Как устроен сбор: RSS СМИ, публичные Telegram-каналы, вакансии hh.ru через HTML, техдетект сайтов на ESP и рекомендательные блоки. Тендеры в контур не входят.</p>""".format(
        up=up, date=e(human_date(rep["date"])), rows=rows, gaps=gaps or '<p class="note">Дыр нет.</p>')


DECISION = {
    "return": ("вернуться", "green"),
    "watch": ("наблюдать", "amber"),
    "no": ("не возвращаться", "plain"),
}


def second_look_body(second, reports, up):
    latest = datetime.date.fromisoformat(reports[0]["date"])
    ws = latest - datetime.timedelta(days=latest.weekday())
    we = ws + datetime.timedelta(days=6)
    batch = [r for r in reports
             if ws <= datetime.date.fromisoformat(r["date"]) <= we]
    records = []
    for rep in batch:
        for x in rep.get("excluded", []):
            records.append((rep["date"], x))
    analyses = second.get("analyses", [])
    groups = {}
    order = []
    for date, x in records:
        name = x.get("name", "")
        a = next((c for c in analyses if c.get("match", "").casefold() in name.casefold()), None)
        key = a["company"] if a else name.split(",")[0].strip()
        if key not in groups:
            groups[key] = {"dates": [], "names": [], "why": [], "a": a}
            order.append(key)
        g = groups[key]
        if date not in g["dates"]:
            g["dates"].append(date)
        g["names"].append(name)
        if x.get("why") and x["why"] not in g["why"]:
            g["why"].append(x["why"])
    order.sort(key=lambda k: max(groups[k]["dates"]), reverse=True)

    counts = {"all": len(order), "return": 0, "watch": 0, "no": 0}
    cards = []
    for key in order:
        g = groups[key]
        a = g["a"] or {}
        decision = a.get("decision", "watch")
        counts[decision] = counts.get(decision, 0) + 1
        label, color = DECISION.get(decision, DECISION["watch"])
        dates = ", ".join(short_date(d) for d in sorted(g["dates"]))
        signal = a.get("signal") or "; ".join(g["names"])
        why = " ".join(g["why"])
        interesting = a.get("interesting", "Разбор ещё не готов.")
        via = a.get("via", "уточняется")
        approach = a.get("approach", "Карточка появится после разбора.")
        step = a.get("step", "")
        when = a.get("when", "")
        links = a.get("links") or []
        contacts = a.get("contacts") or []
        links_html = "".join(
            '<li><a href="{href}" target="_blank" rel="noopener">{label}</a></li>'.format(
                href=e(x.get("url", "")), label=e(x.get("label", x.get("url", "")))
            ) for x in links
        )
        contact_items = []
        for c in contacts:
            href = c.get("href") or ""
            if href:
                target = ' target="_blank" rel="noopener"' if href.startswith("http") else ""
                value = '<a href="{href}"{target}>{value}</a>'.format(
                    href=e(href), target=target, value=e(c.get("value", ""))
                )
            else:
                value = '<span class="miss">{value}</span>'.format(value=e(c.get("value", "")))
            note = c.get("note", "")
            note_html = '<span class="note">{note}</span>'.format(note=e(note)) if note else ""
            contact_items.append(
                '<li><span class="lbl">{label}</span> {value}{note}</li>'.format(
                    label=e(c.get("label", "")), value=value, note=note_html
                )
            )
        contacts_html = "".join(contact_items)
        note = a.get("contacts_note", "")
        contacts_block = """
  <div class="sl-contacts">
    <h4>Контакты</h4><ul class="sl-contactlist">{contacts}</ul>{note}
  </div>""".format(
            contacts=contacts_html or "<li>контакт не найден</li>",
            note='<p class="sl-cnote">%s</p>' % e(note) if note else "",
        )
        links_details = """<details class="sl-det">
    <summary>Ссылки и источники ({n})</summary>
    <ul class="sl-linklist">{links}</ul>
  </details>""".format(n=len(links), links=links_html or "<li>ссылок пока нет</li>")
        cards.append("""<article class="sl-card" data-sdecision="{decision}">
  <div class="sl-top">
    <div><div class="sl-company">{company}</div><div class="sl-meta">{dates}</div></div>
    <span class="badge {color}">{label}</span>
  </div>
  <div class="sl-signal">{signal}</div>
  <div class="sl-grid">
    <div><h4>Что здесь интересного</h4><p>{interesting}</p></div>
    <div><h4>Другой заход</h4><p><b>Через: {via}.</b> {approach}</p></div>
  </div>
  <div class="sl-foot">
    <div><span>Первый шаг</span> {step}</div>
    <div><span>Когда</span> {when}</div>
  </div>{contacts}
  <details class="sl-det">
    <summary>Почему не взяли</summary>
    <div class="sl-why">{why}</div>
  </details>{links}
</article>""".format(
            decision=e(decision), company=e(key), dates=e(dates),
            color=e(color), label=e(label), signal=e(signal), why=e(why),
            interesting=e(interesting), via=e(via), approach=e(approach),
            step=e(step or "уточняется"), when=e(when or "уточняется"),
            contacts=contacts_block, links=links_details,
        ))

    fbuttons = ['<button class="on" data-sfilter="all">все <b>%d</b></button>' % counts["all"]]
    for code in ("return", "watch", "no"):
        if counts.get(code):
            label = DECISION[code][0]
            fbuttons.append('<button data-sfilter="%s">%s <b>%d</b></button>'
                            % (code, e(label), counts[code]))
    entry_count = len(records)
    chips = [
        '<span class="chip"><b>%d</b> записей</span>' % entry_count,
        '<span class="chip"><b>%d</b> компаний</span>' % len(order),
        '<span class="chip"><b>%d</b> вернуться</span>' % counts["return"],
        '<span class="chip"><b>%d</b> наблюдать</span>' % counts["watch"],
        '<span class="chip"><b>%d</b> не возвращаться</span>' % counts["no"],
    ]
    lead = ("Кандидаты, которые не попали в дневной отчёт за неделю %s - %s. "
            "Это не окончательный отказ: у части есть другой заход, другая роль или другой повод. "
            "Повторные сигналы по одной компании сведены в одну карточку. "
            "Сначала показаны десять свежих карточек, остальные под раскрытием."
            % (short_date(ws.isoformat()), short_date(we.isoformat())))
    primary = "".join(cards[:10])
    rest = "".join(cards[10:])
    more = ""
    if rest:
        more = ('<details class="sl-more"><summary>Показать остальные карточки (%d)</summary>%s</details>'
                % (len(cards) - 10, rest))
    return """<div class="crumbs"><a href="{up}index.html">Сегодня</a><span class="sep">/</span><a href="{up}companies.html">Компании</a><span class="sep">/</span><span>Второй заход</span></div>
<div class="head"><div>
  <h1>Второй заход</h1>
  <p class="sub">{lead}</p>
  <div class="chips">{chips}</div>
</div></div>
<div class="secondbox">
  <div class="sl-filters">{buttons}</div>
  {cards}
</div>
<details class="sl-about"><summary>Как устроен раздел</summary>
<p class="note">Обновлено {updated}. Сюда автоматически попадает всё из поля excluded дневных отчётов за текущую неделю. Разбор и альтернативный заход хранятся в <code>data/second_look.json</code>. Если разбора ещё нет, карточка появится с пометкой.</p>
</details>""".format(
        up=up, lead=e(lead), chips="".join(chips),
        buttons="".join(fbuttons),
        cards=(primary + more) or '<p class="note">За эту неделю записей нет.</p>',
        updated=e(second.get("updated", "")),
    )


def archive_body(reports, up):
    rows = "".join(
        '<tr><td><a href="%sday/%s.html">%s</a></td><td>%s</td><td>%s</td><td>%s</td></tr>'
        % (up, r["date"], e(human_date(r["date"])),
           e(WD[datetime.date.fromisoformat(r["date"]).weekday()]),
           e(len(r.get("companies", []))),
           e(", ".join(a["company"] for a in r.get("companies", []))))
        for r in reports)
    return """<div class="crumbs"><a href="{up}index.html">Сегодня</a><span class="sep">/</span><span>Архив</span></div>
<div class="head"><div>
  <h1>Архив</h1>
  <p class="sub">Все прогоны по датам. Внутри дня список компаний и карточка каждой с письмами и планом.</p>
</div></div>
<table><thead><tr><th>Дата</th><th>День</th><th>Компаний</th><th>Компании в отчёте</th></tr></thead>
<tbody>{rows}</tbody></table>""".format(up=up, rows=rows)


# ---------------------------------------------------------------- build

def main():
    force = "--force" in sys.argv
    reports = []
    for f in sorted(REPORTS.glob("*.json"), reverse=True):
        reports.append(json.loads(f.read_text(encoding="utf-8")))
    if not reports:
        sys.exit("нет данных в data/reports")
    watch = json.loads(WATCH.read_text(encoding="utf-8")) if WATCH.exists() else {"items": []}
    second = json.loads(SECOND.read_text(encoding="utf-8")) if SECOND.exists() else {"analyses": []}
    try:
        sys.path.insert(0, str(ROOT.parent / "scripts"))
        import radar as radar_mod
        radar_mod.build()
    except Exception as ex:
        print("radar: обновление не удалось, беру прежний radar.json:", ex)
    radar = json.loads(RADAR.read_text(encoding="utf-8")) if RADAR.exists() else {}
    try:
        import lmcraft_radar as lmradar_mod
        lmradar_mod.build()
    except Exception as ex:
        print("lmcraft_radar: обновление не удалось, беру прежний файл:", ex)
    lmradar_path = ROOT / "data" / "lmcraft_radar.json"
    lmradar = json.loads(lmradar_path.read_text(encoding="utf-8")) if lmradar_path.exists() else {}

    bad = check_artifacts(reports, watch, second)
    if bad and not force:
        print("найдены артефакты, сборка остановлена:")
        for b in bad[:20]:
            print(" ", b)
        sys.exit(1)

    wcount = len(watch.get("items", []))
    latest = reports[0]

    (ROOT / "day").mkdir(exist_ok=True)
    (ROOT / "d").mkdir(exist_ok=True)

    body = day_body(latest, reports, "", "day/%s.html" % latest["date"], summary_block(latest))
    (ROOT / "index.html").write_text(
        page("", "index", wcount, "Сигналы, %s" % human_date(latest["date"]), body,
             "Что в фокусе сегодня: сигналы по компаниям, разборы и первые письма."),
        encoding="utf-8")

    for rep in reports:
        body = day_body(rep, reports, "../", "../day/%s.html" % rep["date"])
        (ROOT / "day" / ("%s.html" % rep["date"])).write_text(
            page("../", "index", wcount, "Сигналы, %s" % human_date(rep["date"]), body,
                 "Отчёт за %s: компании, сигналы, первое письмо." % human_date(rep["date"])),
            encoding="utf-8")
        for i, a in enumerate(rep.get("companies", [])):
            b = deal_body(rep, a, i, "../")
            who = clean_person(a)
            (ROOT / "d" / ("%s-%s.html" % (rep["date"], a.get("id", str(i))))).write_text(
                page("../", "index", wcount,
                     ("%s, %s" % (a["company"], who)) if who else a["company"], b,
                     "Сигнал, гипотеза и первое письмо: %s." % a["company"]),
                encoding="utf-8")

    (ROOT / "watch.html").write_text(
        page("", "watch", wcount, "За кем следить", watch_body(watch, ""),
             "Список наблюдения: клиенты конкурента, вакантные роли, события, источники."),
        encoding="utf-8")
    (ROOT / "second-look.html").write_text(
        page("", "second-look", wcount, "Второй заход", second_look_body(second, reports, ""),
             "Кандидаты, которые не попали в отчёт за неделю: что в них интересного и какой есть другой заход."),
        encoding="utf-8")
    lmdata = lmcraft.load()
    (ROOT / "lmcraft.html").write_text(
        page("", "lmcraft", wcount, "LMCraft", lmcraft.body(""),
             "LMCraft: компании с сигналами внутреннего контура ИИ. Внутри: сигнал, гипотеза, контакты и первое письмо."),
        encoding="utf-8")
    lmdir = ROOT / "lm"
    lmdir.mkdir(exist_ok=True)
    lm_wanted = set()
    for card in lmcraft._cards(lmdata):
        slug = card["slug"]
        lm_wanted.add(slug + ".html")
        (lmdir / (slug + ".html")).write_text(
            page("../", "lmcraft", wcount, "%s, LMCraft" % card["title"],
                 lmcraft.detail(slug, "../"),
                 "LMCraft: %s" % card.get("lead", "")),
            encoding="utf-8")
    for old in lmdir.glob("*.html"):
        if old.name not in lm_wanted:
            old.unlink()
    if radar:
        (ROOT / "analytics.html").write_text(
            page("", "analytics", wcount, "Рынок", analytics.body(radar, "", lmradar),
                 "Журнал сигналов и справочник компаний: сейчас, в динамике и отдельный контур LMCraft."),
            encoding="utf-8")
        (ROOT / "companies.html").write_text(
            page("", "companies", wcount, "Компании", companies.body(radar, ""),
                 "Единый справочник компаний, история сигналов и контакты."),
            encoding="utf-8")
        cdir = ROOT / "company"
        cdir.mkdir(exist_ok=True)
        wanted = set()
        for ent in companies.public_entries():
            slug = ent.get("slug") or companies.registry.slug_for(ent["key"])
            wanted.add(slug + ".html")
            (cdir / (slug + ".html")).write_text(
                page("../", "companies", wcount, ent["name"],
                     companies.detail(ent["key"], "../"),
                     "Сигналы, вывод, гипотеза и контакты: %s." % ent["name"]),
                encoding="utf-8")
        for old in cdir.glob("*.html"):
            if old.name not in wanted:
                old.unlink()
    (ROOT / "sources.html").write_text(
        page("", "sources", wcount, "Источники и дыры", sources_body(latest, ""),
             "Состояние источников и дыры покрытия в прогоне."),
        encoding="utf-8")
    (ROOT / "archive.html").write_text(
        page("", "archive", wcount, "Архив", archive_body(reports, ""),
             "Архив отчётов по датам."),
        encoding="utf-8")

    nfix = 0
    for hp in ROOT.rglob("*.html"):
        try:
            src = hp.read_text(encoding="utf-8")
        except Exception:
            continue
        dst = _plain(src)
        if dst != src:
            hp.write_text(dst, encoding="utf-8")
            nfix += 1

    print("собрано: index.html, %d страниц дней, %d карточек, lmcraft, watch, second-look, analytics, companies, sources, archive (очищено страниц: %d)"
          % (len(reports), sum(len(r.get("companies", [])) for r in reports), nfix))


if __name__ == "__main__":
    main()
