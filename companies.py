"""Страницы компаний: справочник, история сигналов, отметка касания."""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BASE = ROOT.parent
sys.path.insert(0, str(BASE / "scripts"))

import registry  # noqa: E402
import journal  # noqa: E402
import outcomes  # noqa: E402


def esc(s):
    s = "" if s is None else str(s)
    for a, b in (("&", "&amp;"), ("<", "&lt;"), (">", "&gt;"), ('"', "&quot;")):
        s = s.replace(a, b)
    for a, b in (("\u2014", "-"), ("\u2013", "-"), ("\u2192", ">"), ("\u21d2", ">"),
                 ("\u2026", "...")):
        s = s.replace(a, b)
    return s


def outcome_badge(key):
    o = outcomes.get(key)
    if not o or not o.get("status"):
        return ""
    label = outcomes.STATUSES.get(o.get("status"), o.get("status"))
    color = outcomes.COLORS.get(o.get("status"), "plain")
    return '<span class="badge %s">%s</span>' % (color, esc(label))


def company_link(name, up="", key=""):
    if not key:
        e = registry.resolve(name)
        key = e["key"] if e else registry.key_for(name)
    e = registry.resolve(key)
    slug = e.get("slug") if e else registry.slug_for(key)
    return '<a href="%scompany/%s.html">%s</a>' % (up, esc(slug), esc(name))


def chips(up="", name="", key=""):
    out = outcome_badge(key or registry.key_for(name))
    if name:
        out += ' <a class="chip" href="%scompany/%s.html">%s</a>' % (
            up, esc((registry.resolve(key or name) or {}).get("slug") or registry.slug_for(registry.key_for(name))),
            esc(name))
    return out


def history_link(name, up=""):
    e = registry.resolve(name)
    key = e["key"] if e else registry.key_for(name)
    slug = (e or {}).get("slug") or registry.slug_for(key)
    return '<a href="%scompany/%s.html">История компании</a>' % (up, esc(slug))


def _events_by_company():
    m = {}
    for ev in journal.events():
        k = ev.get("company_key") or registry.key_for(ev.get("company", ""))
        m.setdefault(k, []).append(ev)
    for k in m:
        m[k].sort(key=lambda x: ((x.get("date") or ""), x.get("strength") or 0), reverse=True)
    return m


def contacts_html(c):
    c = c or {}
    rows = []
    for k, label in (("emails", "Email"), ("phones", "Телефон"), ("sites", "Сайт"),
                     ("linkedin", "LinkedIn"), ("telegram", "Telegram"), ("vk", "VK")):
        val = c.get(k)
        if not val:
            continue
        if isinstance(val, list):
            val = ", ".join(str(x) for x in val)
        rows.append("<li><b>%s:</b> %s</li>" % (esc(label), esc(val)))
    return "<ul class=\"plainlist\">%s</ul>" % "".join(rows) if rows else "<p class=\"muted\">Контакты не собраны.</p>"


def body(radar=None, up=""):
    d = registry.load()
    entries = d.get("companies", [])
    evmap = _events_by_company()
    review = journal.review_items()
    out_sum = outcomes.summary()
    new_n = sum(1 for e in entries if e.get("status") == "new")
    with_ev = sum(1 for e in entries if evmap.get(e["key"]))
    rows = []
    for e in sorted(entries, key=lambda x: x["name"].lower()):
        evs = evmap.get(e["key"], [])
        last = evs[0].get("date", "") if evs else ""
        badge = '<span class="badge amber">новая</span>' if e.get("status") == "new" else ""
        rows.append(
            "<tr data-co=\"%s\"><td>%s %s</td><td>%d</td><td>%s</td><td>%s</td></tr>" % (
                esc(e["name"].lower()), company_link(e["name"], up, e["key"]), badge,
                len(evs), esc(last or "нет событий"), outcome_badge(e["key"]) or ""))

    rev = []
    for it in review[:60]:
        ckey = it.get("company_key") or registry.key_for(it.get("company", ""))
        rev.append("<li>%s <span class=\"muted\">%s, %s, уверенность %.2f</span><br>%s<br>"
                   "<span class=\"muted\">%s</span></li>" % (
                       company_link(it.get("company", ""), up, ckey),
                       esc(it.get("date", "")), esc(it.get("reason", "")),
                       float(it.get("confidence") or 0), esc(it.get("title", "")),
                       esc(it.get("origin", ""))))
    review_html = ""
    if rev:
        review_html = ("<section class=\"card\" style=\"margin-bottom:18px\"><h2>На проверке (%d)</h2>"
                       "<p class=\"muted\">Слабые сигналы и новые компании. В отчёт идут только после подтверждения. "
                       "Подтвердить или отклонить: <code>journal.py confirm/reject &lt;компания&gt;</code>.</p>"
                       "<ul class=\"review-list\">%s</ul></section>" % (len(review), "".join(rev)))

    fb_rows = []
    for r in outcomes.by_type():
        fb_rows.append(
            "<tr><td>%s</td><td>%d</td><td>%d</td><td>%d</td><td>%d%%</td></tr>"
            % (esc(r.get("type", "")), r.get("sent", 0), r.get("replied", 0),
               r.get("refused", 0), r.get("rate", 0)))
    fb_table = ""
    if fb_rows:
        fb_table = ("<div class=\"table-wrap\"><table class=\"cotable\"><thead><tr>"
                    "<th>Тип сигнала</th><th>Написал</th><th>Ответили</th><th>Отказ</th><th>Отклик</th>"
                    "</tr></thead><tbody>%s</tbody></table></div>" % "".join(fb_rows))
    fb_html = ("<section class=\"card fb-card\" style=\"margin-bottom:18px\"><h2>Обратная связь</h2>"
               "<p class=\"lead\">Диалогов: <b>%d</b> из %d касаний, отклик %d%%. "
               "Написал: %d, ответили: %d, отказ: %d, вернуться позже: %d.</p>%s</section>"
               % (out_sum.get("dialogs", 0), out_sum.get("contacted", 0),
                  out_sum.get("response_rate", 0), out_sum.get("sent", 0),
                  out_sum.get("replied", 0), out_sum.get("refused", 0), out_sum.get("later", 0),
                  fb_table))

    return """<div class="crumbs"><a href="{up}index.html">Сегодня</a><span class="sep">/</span><span>Компании</span></div>
<h1>Компании</h1>
<p class="lead">Единый справочник: {total} компаний, {new} новых, {withev} с сигналами. Журнал: {events} событий. Касания: {osent} написал, {orep} ответили.</p>
{fb}
{review}
<section class="card">
  <details class="co-all" open><summary>Весь справочник ({total})</summary>
  <p><input id="co-filter" class="co-filter" placeholder="Найти компанию" autocomplete="off"></p>
  <div class="table-wrap"><table class="cotable">
    <thead><tr><th>Компания</th><th>Сигналов</th><th>Последнее событие</th><th>Касание</th></tr></thead>
    <tbody>{rows}</tbody>
  </table></div>
  </details>
</section>""".format(
        up=up, total=len(entries), new=new_n, withev=with_ev,
        events=journal.load().get("count", len(journal.events())),
        osent=out_sum.get("sent", 0), orep=out_sum.get("replied", 0),
        fb=fb_html, review=review_html, rows="".join(rows)) + """<script>
(function(){
  var inp=document.getElementById('co-filter');
  if(!inp) return;
  inp.addEventListener('input',function(){
    var q=inp.value.trim().toLowerCase();
    document.querySelectorAll('.cotable tbody tr').forEach(function(tr){
      tr.style.display=(!q||(tr.getAttribute('data-co')||'').indexOf(q)>=0)?'':'none';
    });
  });
})();
</script>"""


def detail(key, up="../"):
    e = registry.resolve(key)
    if not e:
        return "<div class=\"crumbs\"><a href=\"%scompanies.html\">Компании</a></div><h1>Компания не найдена</h1>" % up
    k = e["key"]
    evs = _events_by_company().get(k, [])
    st = '<span class="badge amber">новая, требуется проверка</span>' if e.get("status") == "new" \
        else '<span class="badge plain">проверена</span>'
    aliases = ", ".join(e.get("aliases") or []) or "нет"
    srcs = ", ".join(e.get("sources") or []) or "нет"
    items = []
    for ev in evs:
        links = ""
        if ev.get("url"):
            links = '<a href="%s" target="_blank" rel="noopener">%s</a>' % (
                esc(ev["url"]), esc(ev.get("source") or "источник"))
        people = ""
        if ev.get("person"):
            people = " · %s%s" % (esc(ev.get("person")), (", " + esc(ev.get("role"))) if ev.get("role") else "")
        kinds = ", ".join(ev.get("types") or []) or ev.get("type", "")
        st_name = ev.get("review_status", "")
        st_color = "green" if st_name == "подтверждено" else ("plain" if st_name == "отклонено" else "amber")
        items.append(
            "<li class=\"ev-item\"><div class=\"ev-top\"><span class=\"ev-date\">%s</span> %s %s</div>"
            "<div class=\"ev-title\">%s</div><div class=\"ev-text\">%s</div>"
            "<div class=\"ev-meta\">%s · уверенность %.2f · %s · %s%s%s</div></li>" % (
                esc(ev.get("date", "")), esc(kinds),
                '<span class="badge %s">%s</span>' % (st_color, esc(st_name)),
                esc(ev.get("title", "")), esc(ev.get("text", ""))[:600],
                links, float(ev.get("confidence") or 0), esc(ev.get("nature", "")),
                esc(ev.get("origin", "")), people,
                ((" · " + esc(ev.get("review_note", ""))) if ev.get("review_note") else "")))
    hist = "<ul class=\"ev-list\">%s</ul>" % "".join(items) if items else "<p class=\"muted\">Событий пока нет.</p>"
    o = outcomes.get(k)
    outcome = ""
    if o and o.get("status"):
        outcome = "<p><b>Касание:</b> %s (%s)%s</p>" % (
            esc(outcomes.STATUSES.get(o.get("status"), o.get("status"))), esc(o.get("updated", "")),
            (": " + esc(o.get("note", ""))) if o.get("note") else "")
    return """<div class="crumbs"><a href="{up}index.html">Сегодня</a><span class="sep">/</span><a href="{up}companies.html">Компании</a><span class="sep">/</span><span>{name}</span></div>
<div class="head"><div><h1>{name}</h1><p class="muted">Алиасы: {aliases}. Источники: {srcs}.</p></div><div class="meta">{st} {ob}</div></div>
{outcome}
<div class="deal"><div class="deal-item"><h4>Контакты</h4>{contacts}</div></div>
<h2>История сигналов ({n})</h2>
{hist}""".format(
        up=up, name=esc(e["name"]), aliases=esc(aliases), srcs=esc(srcs), st=st,
        ob=outcome_badge(k), outcome=outcome, contacts=contacts_html(e.get("contacts")),
        n=len(evs), hist=hist)
