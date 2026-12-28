import json
from html import escape as _esc
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data" / "lmcraft.json"


def e(x):
    return _esc(str(x or ""), quote=True)


def load():
    return json.loads(DATA.read_text(encoding="utf-8"))


def _cards(data):
    cards = [c for c in data.get("cards", []) if c.get("kind") == "signals"]
    return sorted(cards, key=lambda c: c.get("added") or "", reverse=True)


def _ru_date(s):
    parts = str(s or "").split("-")
    if len(parts) == 3:
        return "%s.%s.%s" % (parts[2], parts[1], parts[0])
    return ""


def _date_badge(card):
    d = _ru_date(card.get("added"))
    return '<span class="lm-date">в отчёте с %s</span>' % e(d) if d else ""


def _by_slug(data):
    return {c.get("slug"): c for c in _cards(data)}


def _prod_badge(card):
    prods = card.get("products") or []
    if not prods:
        return ""
    return ('<span class="lm-prod-wrap"><span class="lm-prod-key">предлагаем</span>%s</span>'
            % "".join('<span class="lm-prod">%s</span>' % e(p) for p in prods))


def _kind_badge(card):
    strength = card.get("strength") or ""
    color = "amber" if strength == "сильный" else "plain"
    out = '<span class="badge %s">сигнал</span>' % color
    if strength:
        out += ' <span class="lm-strength">%s</span>' % e(strength)
    return out


def mini(up="", slugs=None, title="LMCraft: компании с сигналами", note="Публичные сигналы внутреннего контура ИИ. Внутри компании: сигнал, гипотеза, контакты и первое касание."):
    data = load()
    by = _by_slug(data)
    chosen = [by[s] for s in (slugs or ["kassir", "magnit", "lemana"]) if s in by]
    if not chosen:
        return ""
    links = "".join(
        '<a href="%slm/%s.html"><b>%s</b><span>%s</span><em>%s</em></a>'
        % (up, e(c["slug"]), e(c["title"]), e(c.get("lead", "")),
           e(", ".join(c.get("products") or [])))
        for c in chosen
    )
    return (
        '<aside class="lm-mini">'
        '<div class="lm-mini-head"><div><b>%s</b><span>%s</span></div>'
        '<a class="lm-mini-all" href="%slmcraft.html">Все сигналы</a></div>'
        '<div class="lm-mini-links">%s</div>'
        '</aside>' % (e(title), e(note), up, links)
    )


def _letter(ex):
    if not ex:
        return ""
    subj = ex.get("subject") or ""
    body = "".join("<p>%s</p>" % e(p) for p in ex.get("body", []))
    sign = ex.get("sign") or ""
    sign_html = '<div class="sign">%s</div>' % e(sign) if sign else ""
    subj_html = '<div class="letter-subj">Тема: <b>%s</b></div>' % e(subj) if subj else ""
    label = ex.get("label") or ""
    label_html = '<h4 class="lm-ex-label">%s</h4>' % e(label) if label else ""
    return (
        '%s<div class="letter lm-letter"><button class="copy" type="button">Копировать</button>'
        '%s<div class="letter-body">%s%s</div></div>'
        % (label_html, subj_html, body, sign_html)
    )


def body(up=""):
    data = load()
    cards = _cards(data)
    total = len(cards)
    strong = sum(1 for c in cards if c.get("strength") == "сильный")
    blocks = []
    for c in cards:
        hyp = c.get("hypothesis") or ""
        if len(hyp) > 190:
            hyp = hyp[:187].rstrip() + "."
        contacts = c.get("contacts") or []
        contacts_html = ""
        if contacts:
            contacts_html = ('<p class="lm-card-contacts"><span>Контакты</span>%s</p>'
                             % e("; ".join(contacts[:2])))
        blocks.append(
            '<a class="lm-card" href="%slm/%s.html">'
            '<div class="lm-card-top">%s %s %s</div>'
            '<h3>%s</h3>'
            '<p class="lm-card-lead">%s</p>'
            '<p class="lm-card-hyp"><span>Гипотеза</span>%s</p>'
            '%s'
            '<span class="lm-open">Открыть разбор</span>'
            '</a>'
            % (up, e(c["slug"]), _kind_badge(c), _date_badge(c), _prod_badge(c), e(c["title"]),
               e(c.get("lead", "")), e(hyp), contacts_html)
        )
    if not blocks:
        blocks_html = '<p class="sub">Свободных от основного контура компаний сейчас нет.</p>'
    else:
        blocks_html = '<div class="lm-grid">%s</div>' % "".join(blocks)
    return """<div class="crumbs"><a href="{up}index.html">Сегодня</a><span class="sep">/</span><span>LMCraft</span></div>
<div class="head"><div>
  <h1>LMCraft</h1>
  <p class="sub">{lead}</p>
  <div class="chips">
    <span class="chip"><b>{total}</b> сигналов</span>
    <span class="chip"><b>{strong}</b> сильных</span>
  </div>
</div></div>
<section class="lm-sec" id="g-signals">
  {blocks}
</section>""".format(
        up=up, lead=e(data.get("lead", "")), total=total, strong=strong,
        blocks=blocks_html,
    )


def detail(slug, up="../"):
    data = load()
    by = _by_slug(data)
    c = by.get(slug)
    if not c:
        return '<div class="crumbs"><a href="%slmcraft.html">LMCraft</a></div><h1>Сигнал не найден</h1>' % up

    def list_block(label, items, cls=""):
        if not items:
            return ""
        return '<section class="card lm-block %s"><h2>%s</h2><ul>%s</ul></section>' % (
            cls, e(label), "".join("<li>%s</li>" % e(x) for x in items))

    watch = c.get("watch") or ""
    watch_html = '<section class="card lm-block lm-block-wide"><h2>Сигнал</h2><p>%s</p></section>' % e(watch) if watch else ""
    hyp = c.get("hypothesis") or ""
    hyp_html = '<section class="card lm-block lm-hyp-box"><h2>Гипотеза</h2><p>%s</p></section>' % e(hyp) if hyp else ""
    contacts_html = list_block("Контакты", c.get("contacts") or [], "lm-contacts")
    doors_html = list_block("Кто адресат", c.get("doors") or [], "lm-doors")
    where_html = list_block("Где искать", c.get("where") or [], "lm-where")
    links = c.get("links") or []
    links_html = ""
    if links:
        links_html = '<section class="card lm-block lm-block-wide"><h2>Ссылки</h2><ul>%s</ul></section>' % "".join(
            '<li><a href="%s" target="_blank" rel="noopener">%s</a></li>' % (e(x.get("url")), e(x.get("label") or x.get("url")))
            for x in links
        )

    examples = []
    if c.get("example"):
        examples.append(c["example"])
    examples.extend(c.get("examples") or [])
    example_html = ""
    if examples:
        example_html = '<section class="card lm-block lm-block-wide"><h2>Первое касание</h2>%s</section>' % "".join(
            _letter(x) for x in examples)

    check_html = list_block("Что проверить", c.get("check") or [], "lm-check")
    traps_html = list_block("Риски и стоп", c.get("traps") or [], "lm-traps")

    return """<div class="crumbs"><a href="{up}index.html">Сегодня</a><span class="sep">/</span><a href="{up}lmcraft.html">LMCraft</a><span class="sep">/</span><span>{title}</span></div>
<div class="head"><div>
  <h1>{title}</h1>
  <p class="sub">{lead}</p>
  <div class="chips">{badge} {date} {prods}</div>
</div><div class="meta"><a class="lm-back" href="{up}lmcraft.html">Все сигналы</a></div></div>
<div class="lm-detail">
  {watch}
  {hyp}
  {contacts}
  {doors}
  {where}
  {links}
  {example}
  {check}
  {traps}
</div>""".format(
        up=up, title=e(c["title"]), lead=e(c.get("lead", "")), badge=_kind_badge(c),
        date=_date_badge(c), prods=_prod_badge(c), watch=watch_html, hyp=hyp_html, contacts=contacts_html,
        doors=doors_html, where=where_html, links=links_html, example=example_html,
        check=check_html, traps=traps_html,
    )
