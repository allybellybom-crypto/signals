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
    return data.get("cards", [])


def _by_slug(data):
    return {c.get("slug"): c for c in _cards(data)}


def _kind_badge(card):
    strength = card.get("strength") or ""
    color = "amber" if strength == "сильный" else "plain"
    label = card.get("kind_label") or card.get("kind") or ""
    out = '<span class="badge %s">%s</span>' % (color, e(label))
    if strength:
        out += ' <span class="lm-strength">%s</span>' % e(strength)
    return out


def mini(up="", slugs=None, title="LMCraft: отдельный контур", note="Сигналы, гипотезы, контакты и примеры первого касания."):
    data = load()
    by = _by_slug(data)
    chosen = [by[s] for s in (slugs or ["vacancy", "internal-assistant", "who-buys"]) if s in by]
    if not chosen:
        return ""
    links = "".join(
        '<a href="%slm/%s.html"><b>%s</b><span>%s</span></a>'
        % (up, e(c["slug"]), e(c["title"]), e(c.get("lead", "")))
        for c in chosen
    )
    return (
        '<aside class="lm-mini">'
        '<div class="lm-mini-head"><div><b>%s</b><span>%s</span></div>'
        '<a class="lm-mini-all" href="%slmcraft.html">Вся вкладка</a></div>'
        '<div class="lm-mini-links">%s</div>'
        '</aside>' % (e(title), e(note), up, links)
    )


def _letter(ex, extra_class=""):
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
        '%s<div class="letter lm-letter %s"><button class="copy" type="button">Копировать</button>'
        '%s<div class="letter-body">%s%s</div></div>'
        % (label_html, extra_class, subj_html, body, sign_html)
    )


def body(up=""):
    data = load()
    cards = _cards(data)
    groups = data.get("groups", [])
    by_group = {}
    for c in cards:
        by_group.setdefault(c.get("kind"), []).append(c)

    total = len(cards)
    signals_n = len(by_group.get("signals", []))
    contacts_n = len(by_group.get("contacts", []))
    examples_n = len(by_group.get("examples", []))

    jump = "".join(
        '<a href="#g-%s">%s <span>%d</span></a>'
        % (e(g["id"]), e(g["label"]), len(by_group.get(g["id"], [])))
        for g in groups
    )

    sections = []
    for g in groups:
        gid = g["id"]
        items = by_group.get(gid, [])
        if not items:
            continue
        blocks = []
        for c in items:
            hyp = c.get("hypothesis") or ""
            if len(hyp) > 190:
                hyp = hyp[:187].rstrip() + "."
            blocks.append(
                '<a class="lm-card lm-card-%s" href="%slm/%s.html">'
                '<div class="lm-card-top">%s</div>'
                '<h3>%s</h3>'
                '<p class="lm-card-lead">%s</p>'
                '<p class="lm-card-hyp"><span>Гипотеза</span>%s</p>'
                '<span class="lm-open">Открыть карточку</span>'
                '</a>'
                % (e(gid), up, e(c["slug"]), _kind_badge(c), e(c["title"]),
                   e(c.get("lead", "")), e(hyp))
            )
        sections.append(
            '<section class="lm-sec" id="g-%s">'
            '<div class="lm-sec-head"><h2>%s</h2><span>%d</span></div>'
            '<div class="lm-grid">%s</div>'
            '</section>' % (e(gid), e(g["label"]), len(items), "".join(blocks))
        )

    return """<div class="crumbs"><a href="{up}index.html">Сегодня</a><span class="sep">/</span><span>LMCraft</span></div>
<div class="head"><div>
  <h1>LMCraft</h1>
  <p class="sub">{lead}</p>
  <div class="chips">
    <span class="chip"><b>{total}</b> карточек</span>
    <span class="chip"><b>{signals_n}</b> сигналов</span>
    <span class="chip"><b>{contacts_n}</b> карты контактов</span>
    <span class="chip"><b>{examples_n}</b> примера</span>
  </div>
</div></div>
<div class="lm-jump">{jump}</div>
<p class="note">Карточки открываются отдельными страницами. Внутри каждой: что видно, где искать, гипотеза, кто адресат, контакты, пример и ловушки.</p>
{sections}
<details class="card lm-about"><summary>Как устроена вкладка</summary>
<p class="note">Обновлено {updated}. Это отдельный контур для LMCraft, он не меняет дневной отчёт по Altcraft и MoodRec. Сигналы собраны по фиче-листу и исследованию, без привязки к отрасли и стеку. Контакты только публичные: имя и должность проверяются по сайту или реестру, выдуманные адреса не используются.</p>
</details>""".format(
        up=up, lead=e(data.get("lead", "")), total=total, signals_n=signals_n,
        contacts_n=contacts_n, examples_n=examples_n, jump=jump,
        sections="".join(sections), updated=e(data.get("updated", "")),
    )


def detail(slug, up="../"):
    data = load()
    by = _by_slug(data)
    c = by.get(slug)
    if not c:
        return '<div class="crumbs"><a href="%slmcraft.html">LMCraft</a></div><h1>Карточка не найдена</h1>' % up
    rel = [by[s] for s in c.get("related", []) if s in by]
    rel_html = ""
    if rel:
        rel_html = '<div class="lm-related"><h2>Связанные карточки</h2><div class="lm-related-links">%s</div></div>' % "".join(
            '<a href="%slm/%s.html"><b>%s</b><span>%s</span></a>'
            % (up, e(r["slug"]), e(r["title"]), e(r.get("lead", ""))) for r in rel
        )

    def list_block(label, items, cls=""):
        if not items:
            return ""
        return '<section class="card lm-block %s"><h2>%s</h2><ul>%s</ul></section>' % (
            cls, e(label), "".join("<li>%s</li>" % e(x) for x in items))

    examples = []
    if c.get("example"):
        examples.append(c["example"])
    examples.extend(c.get("examples") or [])
    example_html = ""
    if examples:
        example_html = '<section class="card lm-block lm-block-wide"><h2>Пример</h2>%s</section>' % "".join(
            _letter(x) for x in examples)

    hyp = c.get("hypothesis") or ""
    hyp_html = ""
    if hyp:
        hyp_html = '<section class="card lm-block lm-hyp-box"><h2>Гипотеза</h2><p>%s</p></section>' % e(hyp)

    doors_html = list_block("Кто адресат и какая дверь", c.get("doors") or [], "lm-doors")
    contacts_html = list_block("Контакты и вход", c.get("contacts") or [], "lm-contacts")
    where_html = list_block("Где искать", c.get("where") or [], "lm-where")
    check_html = list_block("Что проверить", c.get("check") or [], "lm-check")
    traps_html = list_block("Ловушки", c.get("traps") or [], "lm-traps")
    watch = c.get("watch") or ""
    watch_html = '<section class="card lm-block lm-block-wide"><h2>Что смотрим</h2><p>%s</p></section>' % e(watch) if watch else ""

    return """<div class="crumbs"><a href="{up}index.html">Сегодня</a><span class="sep">/</span><a href="{up}lmcraft.html">LMCraft</a><span class="sep">/</span><span>{title}</span></div>
<div class="head"><div>
  <h1>{title}</h1>
  <p class="sub">{lead}</p>
  <div class="chips">{badge}</div>
</div><div class="meta"><a class="lm-back" href="{up}lmcraft.html">Все карточки</a></div></div>
<div class="lm-detail">
  {watch}
  {hyp}
  {where}
  {doors}
  {contacts}
  {example}
  {check}
  {traps}
</div>
{rel}""".format(
        up=up, title=e(c["title"]), lead=e(c.get("lead", "")), badge=_kind_badge(c),
        watch=watch_html, hyp=hyp_html, where=where_html, doors=doors_html,
        contacts=contacts_html, example=example_html, check=check_html,
        traps=traps_html, rel=rel_html,
    )
