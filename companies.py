"""Страницы компаний: справочник, история сигналов, отметка касания."""

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BASE = ROOT.parent
sys.path.insert(0, str(BASE / "scripts"))

import registry  # noqa: E402
import journal  # noqa: E402
import outcomes  # noqa: E402

TYPE_INFO = {
    "hiring": ("f", "вакансия", "вакансии", "вакансий"),
    "loyalty": ("m", "сигнал о лояльности", "сигнала о лояльности", "сигналов о лояльности"),
    "people": ("n", "кадровое изменение", "кадровых изменения", "кадровых изменений"),
    "competitor": ("n", "упоминание конкурента", "упоминания конкурента", "упоминаний конкурента"),
    "business": ("f", "новость", "новости", "новостей"),
    "cases": ("m", "кейс", "кейса", "кейсов"),
    "product": ("m", "продуктовый сигнал", "продуктовых сигнала", "продуктовых сигналов"),
    "other": ("m", "сигнал", "сигнала", "сигналов"),
}

_SNAP = None


def esc(s):
    s = "" if s is None else str(s)
    for a, b in (("&", "&amp;"), ("<", "&lt;"), (">", "&gt;"), ('"', "&quot;")):
        s = s.replace(a, b)
    for a, b in (("\u2014", "-"), ("\u2013", "-"), ("\u2192", ">"), ("\u21d2", ">"),
                 ("\u2026", "...")):
        s = s.replace(a, b)
    return s


def plural(n, one, few, many):
    n = abs(int(n))
    if n % 10 == 1 and n % 100 != 11:
        return one
    if 2 <= n % 10 <= 4 and not (12 <= n % 100 <= 14):
        return few
    return many


def _pretty_date(iso):
    iso = iso or ""
    if len(iso) < 10:
        return iso
    months = ("января", "февраля", "марта", "апреля", "мая", "июня",
              "июля", "августа", "сентября", "октября", "ноября", "декабря")
    try:
        m = int(iso[5:7])
        return "%d %s" % (int(iso[8:10]), months[m - 1])
    except Exception:
        return iso


def _event_types(ev):
    return ev.get("types") or ([ev.get("type")] if ev.get("type") else ["other"])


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


# ---------------------------------------------------------------- изменения

def _snapshot(today, before_today=False):
    entries = registry.load().get("companies", [])
    evmap = _events_by_company()
    comps = {}
    for en in entries:
        if before_today and en.get("first_seen") == today:
            continue
        evs = evmap.get(en["key"], [])
        if before_today:
            evs = [x for x in evs if x.get("date") != today]
        types = {}
        for ev in evs:
            for tp in _event_types(ev):
                types[tp] = types.get(tp, 0) + 1
        comps[en["key"]] = {
            "name": en["name"],
            "slug": en.get("slug") or registry.slug_for(en["key"]),
            "n": len(evs),
            "types": types,
        }
    return {"date": today, "companies": comps}


def _message(delta, total, tp):
    gender, one, few, many = TYPE_INFO.get(tp, TYPE_INFO["other"])
    if delta == 1:
        verb = {"f": "добавилась", "m": "добавился", "n": "добавилось"}.get(gender, "добавился")
        tail = "их уже %d" if tp == "hiring" else "теперь %d"
        return "%s %s, %s" % (verb, one, tail % total)
    tail = "их уже %d" if tp == "hiring" else "теперь %d"
    return "добавились %d %s, %s" % (delta, plural(delta, one, few, many), tail % total)


def _today_items(today, cur, base):
    items = []
    for key, c in cur["companies"].items():
        b = base["companies"].get(key)
        if not b:
            items.append({"key": key, "name": c["name"], "slug": c["slug"],
                          "text": ("появилась новая компания, есть первый сигнал." if c["n"] == 1
                                   else "появилась новая компания, сигналов уже %d." % c["n"]),
                          "priority": 0})
            continue
        for tp, n in (c.get("types") or {}).items():
            old = (b.get("types") or {}).get(tp, 0)
            if n > old:
                items.append({"key": key, "name": c["name"], "slug": c["slug"],
                              "text": _message(n - old, n, tp),
                              "priority": 1 if tp == "hiring" else 2})
    items.sort(key=lambda x: (x.get("priority", 3), x["name"].lower()))
    return items[:12]


def snapshot_payload():
    global _SNAP
    if _SNAP is not None:
        return _SNAP
    evs = journal.events()
    dates = [x.get("date") for x in evs if x.get("date")]
    today = max(dates) if dates else ""
    cur = _snapshot(today)
    base = _snapshot(today, before_today=True)
    _SNAP = {"date": today, "pretty": _pretty_date(today), "snapshot": cur,
             "today": _today_items(today, cur, base)}
    return _SNAP


def snapshot_script():
    data = snapshot_payload()
    raw = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    js = r"""
(function(){
  var el = document.getElementById("signals-data");
  var panel = document.getElementById("change-panel");
  if (!el || !panel) return;
  var data;
  try { data = JSON.parse(el.textContent); } catch (e) { return; }
  if (!data || !data.snapshot) return;
  var KEY = "signals_snap_v1";
  var prev = null;
  try { prev = JSON.parse(localStorage.getItem(KEY) || "null"); } catch (e) { prev = null; }
  var cur = data.snapshot;
  var base = (location.pathname.indexOf("/day/") !== -1) ? "../" : "";
  var INFO = {
    hiring:["f","вакансия","вакансии","вакансий"],
    loyalty:["m","сигнал о лояльности","сигнала о лояльности","сигналов о лояльности"],
    people:["n","кадровое изменение","кадровых изменения","кадровых изменений"],
    competitor:["n","упоминание конкурента","упоминания конкурента","упоминаний конкурента"],
    business:["f","новость","новости","новостей"],
    cases:["m","кейс","кейса","кейсов"],
    product:["m","продуктовый сигнал","продуктовых сигнала","продуктовых сигналов"],
    other:["m","сигнал","сигнала","сигналов"]
  };
  function plural(n, one, few, many) {
    n = Math.abs(n);
    if (n % 10 === 1 && n % 100 !== 11) return one;
    if (n % 10 >= 2 && n % 10 <= 4 && !(n % 100 >= 12 && n % 100 <= 14)) return few;
    return many;
  }
  function msg(delta, total, tp) {
    var i = INFO[tp] || INFO.other;
    var verb = delta === 1 ? (i[0] === "f" ? "добавилась" : (i[0] === "n" ? "добавилось" : "добавился")) : "";
    var r = delta === 1 ? ("добавилась " + i[1]) : ("добавились " + delta + " " + plural(delta, i[1], i[2], i[3]));
    return r + (tp === "hiring" ? (", их уже " + total) : (", теперь " + total));
  }
  function esc(s) {
    return String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
  }
  var items = [];
  var lead = "Коротко о том, что появилось в базе с прошлого визита.";
  if (prev && prev.snapshot && prev.snapshot.companies) {
    var old = prev.snapshot.companies;
    Object.keys(cur.companies).forEach(function (k) {
      var c = cur.companies[k];
      var b = old[k];
      if (!b) {
        items.push({p: 0, name: c.name, slug: c.slug,
          text: c.n === 1 ? "появилась новая компания, есть первый сигнал."
                          : "появилась новая компания, сигналов уже " + c.n + "."});
        return;
      }
      Object.keys(c.types || {}).forEach(function (tp) {
        var n = c.types[tp] || 0;
        var o = (b.types || {})[tp] || 0;
        if (n > o) items.push({p: tp === "hiring" ? 1 : 2, name: c.name, slug: c.slug, text: msg(n - o, n, tp)});
      });
    });
  } else {
    (data.today || []).forEach(function (x) {
      items.push({p: x.priority == null ? 2 : x.priority, name: x.name, slug: x.slug, text: x.text});
    });
    lead = "Коротко о том, что появилось в базе за сегодня.";
  }
  items.sort(function (a, b) {
    if (a.p !== b.p) return a.p - b.p;
    return String(a.name).toLowerCase().localeCompare(String(b.name).toLowerCase());
  });
  var list = document.getElementById("np-list");
  var empty = document.getElementById("np-empty");
  var more = panel.querySelector(".np-more");
  var leadEl = document.getElementById("np-lead");
  var dateEl = panel.querySelector(".np-date");
  if (leadEl) leadEl.textContent = lead;
  if (dateEl && data.pretty) dateEl.textContent = data.pretty;
  if (list) {
    list.innerHTML = items.slice(0, 8).map(function (x) {
      return '<li><a href="' + base + 'company/' + encodeURIComponent(x.slug) + '.html">' +
        esc(x.name) + '</a>: ' + esc(x.text) + '</li>';
    }).join("");
    list.hidden = !items.length;
  }
  if (empty) {
    empty.hidden = !!items.length;
    if (!items.length) empty.textContent = prev ? "С прошлого визита новых сигналов нет."
                                                : "Сегодня новых компаний и сигналов нет.";
  }
  if (more) {
    if (items.length > 8) { more.textContent = "Всего изменений: " + items.length + "."; more.hidden = false; }
    else { more.hidden = true; }
  }
  try { localStorage.setItem(KEY, JSON.stringify({date: data.date, snapshot: cur})); } catch (e) {}
})();
"""
    return ('<script id="signals-data" type="application/json">%s</script>'
            '<script>%s</script>' % (raw, js))


def _msg_html(it, up=""):
    return ('<li><a href="%scompany/%s.html">%s</a>: %s</li>'
            % (up, esc(it.get("slug", "")), esc(it.get("name", "")), esc(it.get("text", ""))))


def change_panel(up=""):
    data = snapshot_payload()
    items = data.get("today") or []
    body = "".join(_msg_html(x, up) for x in items[:8])
    if body:
        content = '<ul class="np-list" id="np-list">%s</ul>' % body
        if len(items) > 8:
            content += '<p class="np-more">Всего изменений: %d.</p>' % len(items)
    else:
        content = '<p class="muted" id="np-empty">Сегодня новых компаний и сигналов нет.</p>'
    return """<section class="card new-panel" id="change-panel">
  <div class="np-head"><h2 id="np-title">Что нового</h2><span class="np-date">%s</span></div>
  <p class="np-lead" id="np-lead">Коротко о том, что появилось в базе за сегодня.</p>
  %s
</section>""" % (esc(_pretty_date(data.get("date", ""))), content)


# ---------------------------------------------------------------- контакты

def _contact_value(val, kind):
    val = str(val)
    if kind == "emails" and "@" in val:
        return '<a href="mailto:%s">%s</a>' % (esc(val), esc(val))
    if kind == "sites":
        href = val if val.startswith("http") else "https://" + val
        return '<a href="%s" target="_blank" rel="noopener">%s</a>' % (esc(href), esc(val))
    if kind in ("linkedin", "telegram", "vk") and val.startswith("http"):
        return '<a href="%s" target="_blank" rel="noopener">%s</a>' % (esc(val), esc(val))
    return esc(val)


def contacts_html(c):
    c = c or {}
    rows = []
    for k, label in (("emails", "Email"), ("phones", "Телефон"), ("sites", "Сайт"),
                     ("linkedin", "LinkedIn"), ("telegram", "Telegram"), ("vk", "VK")):
        val = c.get(k)
        if not val:
            continue
        items = val if isinstance(val, list) else [val]
        shown = ", ".join(_contact_value(x, k) for x in items)
        rows.append("<li><b>%s:</b> %s</li>" % (esc(label), shown))
    return "<ul class=\"plainlist\">%s</ul>" % "".join(rows) if rows else "<p class=\"muted\">Контакты не собраны.</p>"


_REPORT_CONTACTS = None


def _contact_weight(c):
    c = c or {}
    n = 0
    for p in c.get("people") or []:
        n += sum(1 for ch in p.get("channels") or [] if ch.get("type") != "none" and ch.get("value"))
    n += sum(1 for ch in c.get("company") or [] if ch.get("type") != "none" and ch.get("value"))
    return n


def _report_contacts():
    """Последние найденные контакты по компании из карточек сделок."""
    global _REPORT_CONTACTS
    if _REPORT_CONTACTS is not None:
        return _REPORT_CONTACTS
    m = {}
    for p in sorted((ROOT / "data" / "reports").glob("*.json")):
        try:
            d = json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            continue
        date = d.get("date") or p.stem
        for a in d.get("addressees") or []:
            c = a.get("contacts") or {}
            w = _contact_weight(c)
            if not w:
                continue
            k = registry.key_for(a.get("company", ""))
            if not k:
                continue
            prev = m.get(k)
            key = (date, p.name, a.get("id", ""))
            if not prev or key >= prev["key"]:
                m[k] = {"key": key, "date": date, "aid": a.get("id", ""), "contacts": c}
    _REPORT_CONTACTS = m
    return m


def _chans_html(items):
    out = []
    for ch in items:
        t = ch.get("type", "")
        label = esc(ch.get("label", ""))
        value = esc(ch.get("value", ""))
        if t == "none":
            out.append('<span class="chan none"><span class="k">%s</span> %s</span>' % (label, value))
            continue
        href = ch.get("href") or "#"
        ext = "" if href.startswith("mailto:") or href.startswith("tel:") else ' target="_blank" rel="noopener"'
        copy = ""
        if t in ("email", "phone"):
            copy = ('<button class="ccopy" type="button" data-copy="%s">копировать</button>'
                    % esc(ch.get("value", "")))
        out.append('<span class="chan %s"><span class="k">%s</span>'
                   '<a href="%s"%s>%s</a>%s</span>'
                   % (esc(t), label, esc(href), ext, value, copy))
    return "".join(out)


def _report_contacts_html(key, up=""):
    m = _report_contacts()
    rec = m.get(key)
    if not rec:
        return ""
    c = rec.get("contacts") or {}
    people = c.get("people") or []
    company = c.get("company") or []
    rows = []
    for p in people:
        mark = "<em>основной</em>" if p.get("primary") else ""
        rows.append('<div class="cperson"><div class="cname"><b>%s</b> <span>%s</span>%s</div>'
                    '<div class="chans">%s</div></div>'
                    % (esc(p.get("name", "")), esc(p.get("role", "")), mark,
                       _chans_html(p.get("channels") or [])))
    if company:
        rows.append('<div class="cperson org"><div class="cname"><b>Корпоративные каналы</b></div>'
                    '<div class="chans">%s</div></div>' % _chans_html(company))
    note = c.get("note")
    note_html = '<p class="note">%s</p>' % esc(note) if note else ""
    link = '<p class="note">Контакты из последнего отчёта. Открыть <a href="%sd/%s-%s.html">карточку сделки за %s</a>.</p>' % (
        up, esc(rec.get("date", "")), esc(rec.get("aid", "")), esc(_pretty_date(rec.get("date", ""))))
    return '<div class="contacts">%s%s%s</div>' % ("".join(rows), note_html, link)


# ---------------------------------------------------------------- справочник

def body(radar=None, up=""):
    d = registry.load()
    entries = d.get("companies", [])
    evmap = _events_by_company()
    review = journal.review_items()
    new_n = sum(1 for e in entries if e.get("status") == "new")
    with_ev = sum(1 for e in entries if evmap.get(e["key"]))
    contact_map = _report_contacts()
    with_contacts = sum(1 for e in entries if e["key"] in contact_map)

    rows = []
    for e in sorted(entries, key=lambda x: x["name"].lower()):
        evs = evmap.get(e["key"], [])
        last = evs[0].get("date", "") if evs else ""
        badge = '<span class="badge amber">новая</span>' if e.get("status") == "new" else ""
        rows.append(
            "<tr data-co=\"%s\" data-ckey=\"%s\"><td>%s %s</td><td>%d</td><td>%s</td><td>%s</td></tr>" % (
                esc(e["name"].lower()), esc(e["key"]), company_link(e["name"], up, e["key"]), badge,
                len(evs), esc(last or "нет событий"), outcome_badge(e["key"]) or ""))

    # что требует внимания: свежие сигналы и проверка
    recent = []
    for e in entries:
        evs = evmap.get(e["key"], [])
        if evs:
            recent.append((e, evs[0], len(evs)))
    recent.sort(key=lambda x: ((x[1].get("date") or ""), x[1].get("strength") or 0), reverse=True)
    att = []
    for e, ev, n in recent[:8]:
        title = ev.get("title") or ev.get("text") or ""
        if len(title) > 150:
            title = title[:147].rstrip() + "."
        badge = '<span class="badge amber">новая</span>' if e.get("status") == "new" else ""
        att.append(
            '<a class="att-card" href="%scompany/%s.html" data-ckey="%s">'
            '<div class="att-top"><b>%s</b> %s %s</div>'
            '<div class="att-sig">%s</div>'
            '<div class="att-meta">%s, сигналов %d</div></a>' % (
                up, esc(e.get("slug") or registry.slug_for(e["key"])), esc(e["key"]),
                esc(e["name"]), badge, outcome_badge(e["key"]),
                esc(title), esc(ev.get("date") or "без даты"), n))
    att_html = '<div class="att-grid">%s</div>' % "".join(att) if att else '<p class="muted">Сигналов пока нет.</p>'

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
        review_html = ("<p class=\"muted\">Слабые сигналы и новые компании. В отчёт идут только после подтверждения. "
                       "Подтвердить или отклонить: <code>journal.py confirm/reject &lt;компания&gt;</code>.</p>"
                       "<ul class=\"review-list\">%s</ul>" % "".join(rev))
    else:
        review_html = '<p class="muted">Очередь проверки пуста.</p>'

    return """<div class="crumbs"><a href="{up}index.html">Сегодня</a><span class="sep">/</span><span>Компании</span></div>
<div class="head">
  <div><h1>Компании</h1>
  <p class="sub">В базе {total} компаний, у {withev} есть история сигналов, по {withcontacts} есть контакты из отчётов. Поиск по названию, свежие поводы и очередь на проверку. Сигналы внутреннего контура ИИ смотрите в разделе <a href="{up}lmcraft.html">LMCraft</a>.</p></div>
  <div class="meta"><span class="chip">новых: {new}</span><span class="chip">с контактами: {withcontacts}</span></div>
</div>
<div class="co-tools"><input id="co-filter" class="co-filter" placeholder="Найти компанию" autocomplete="off"></div>
<div class="co-tabs" role="tablist">
  <button class="on" data-cotab="dir" role="tab">Справочник ({total})</button>
  <button data-cotab="fresh" role="tab">Свежие поводы ({recentn})</button>
  <button data-cotab="review" role="tab">На проверке ({reviewn})</button>
</div>
<div class="cotab-panel" data-copanel="dir">
  <div class="table-wrap"><table class="cotable">
    <thead><tr><th>Компания</th><th>Сигналов</th><th>Последнее событие</th><th>Касание</th></tr></thead>
    <tbody>{rows}</tbody>
  </table></div>
</div>
<div class="cotab-panel" data-copanel="fresh" hidden>{att}</div>
<div class="cotab-panel" data-copanel="review" hidden>{review}</div>""".format(
        up=up, total=len(entries), new=new_n, withev=with_ev, withcontacts=with_contacts,
        recentn=len(recent), reviewn=len(review),
        att=att_html, review=review_html, rows="".join(rows)) + """<script>
(function(){
  var btns=[].slice.call(document.querySelectorAll('[data-cotab]'));
  var panels=[].slice.call(document.querySelectorAll('[data-copanel]'));
  function show(name){
    btns.forEach(function(b){b.classList.toggle('on',b.getAttribute('data-cotab')===name);});
    panels.forEach(function(p){p.hidden=p.getAttribute('data-copanel')!==name;});
  }
  btns.forEach(function(b){b.addEventListener('click',function(){show(b.getAttribute('data-cotab'));});});
  var inp=document.getElementById('co-filter');
  if(inp) inp.addEventListener('input',function(){
    var q=inp.value.trim().toLowerCase();
    if(q) show('dir');
    [].forEach.call(document.querySelectorAll('.cotable tbody tr'),function(tr){
      var ok=(!q||(tr.getAttribute('data-co')||'').indexOf(q)>=0);
      tr.style.display=ok?'':'none';
    });
  });
})();
</script>"""


# ---------------------------------------------------------------- страница компании

def _clean_body(ev):
    title = ev.get("title") or ""
    text = ev.get("text") or ""
    if not text or text == title:
        return ""
    k = 0
    lim = min(len(text), len(title))
    while k < lim and text[k] == title[k]:
        k += 1
    if k >= 40:
        text = text[k:].lstrip(" .,;:-\n\t")
    return text[:600]


def _type_labels(evs):
    counts = {}
    for ev in evs:
        for tp in _event_types(ev):
            counts[tp] = counts.get(tp, 0) + 1
    out = []
    for tp, n in sorted(counts.items(), key=lambda x: -x[1]):
        gender, one, few, many = TYPE_INFO.get(tp, TYPE_INFO["other"])
        out.append('<span class="chip">%s: %d</span>' % (esc(plural(n, one, few, many)), n))
    return "".join(out)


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
        url = ev.get("url")
        title = ev.get("title", "")
        if url:
            title_html = '<a class="ev-title-link" href="%s" target="_blank" rel="noopener">%s</a>' % (esc(url), esc(title))
            src_btn = '<a class="src-btn" href="%s" target="_blank" rel="noopener">Открыть источник: %s</a>' % (
                esc(url), esc(ev.get("source") or "ссылка"))
        else:
            title_html = '<span class="ev-title-text">%s</span>' % esc(title)
            src_btn = '<span class="muted">Ссылки на источник нет.</span>'
        body = _clean_body(ev)
        body_html = '<div class="ev-text">%s</div>' % esc(body) if body else ""
        people = ""
        if ev.get("person") and ev.get("person") != "Имя не найдено":
            people = "%s%s" % (esc(ev.get("person")), (", " + esc(ev.get("role"))) if ev.get("role") else "")
        kinds = ", ".join(ev.get("types") or []) or ev.get("type", "")
        st_name = ev.get("review_status", "")
        st_color = "green" if st_name == "подтверждено" else ("plain" if st_name == "отклонено" else "amber")
        tech = ['<span>уверенность %.2f</span>' % float(ev.get("confidence") or 0)]
        if ev.get("nature"):
            tech.append('<span>%s</span>' % esc(ev.get("nature")))
        if ev.get("origin"):
            tech.append('<span>%s</span>' % esc(ev.get("origin")))
        if people:
            tech.append('<span>%s</span>' % people)
        if ev.get("review_note"):
            tech.append('<span>%s</span>' % esc(ev.get("review_note")))
        items.append(
            '<article class="ev-card"><div class="ev-top"><span class="ev-date">%s</span> %s %s</div>'
            '<div class="ev-title">%s</div>%s'
            '<div class="ev-actions">%s</div>'
            '<details class="ev-tech"><summary>Детали проверки</summary><div class="ev-meta">%s</div></details></article>' % (
                esc(ev.get("date", "") or "без даты"), esc(kinds),
                '<span class="badge %s">%s</span>' % (st_color, esc(st_name)),
                title_html, body_html, src_btn, " · ".join(tech)))
    hist = "<div class=\"ev-list\">%s</div>" % "".join(items) if items else "<p class=\"muted\">Событий пока нет.</p>"
    o = outcomes.get(k)
    outcome = ""
    if o and o.get("status"):
        outcome = "<p class=\"co-outcome\"><b>Касание:</b> %s (%s)%s</p>" % (
            esc(outcomes.STATUSES.get(o.get("status"), o.get("status"))), esc(o.get("updated", "")),
            (": " + esc(o.get("note", ""))) if o.get("note") else "")

    last_date = evs[0].get("date") if evs else ""
    if evs:
        summary = ("В истории компании %d %s. Последний появился %s."
                   % (len(evs), plural(len(evs), "сигнал", "сигнала", "сигналов"),
                      _pretty_date(last_date)))
    else:
        summary = "Сигналов пока нет. Компания есть в справочнике."
    contacts = _report_contacts_html(k, up) or contacts_html(e.get("contacts"))
    return """<div class="crumbs"><a href="{up}index.html">Сегодня</a><span class="sep">/</span><a href="{up}companies.html">Компании</a><span class="sep">/</span><span>{name}</span></div>
<div class="head"><div><h1>{name}</h1><p class="sub">{summary}</p><div class="chips">{types}</div></div><div class="meta">{st} {ob}</div></div>
{outcome}
<div class="co-grid">
  <section class="card co-contacts"><h2>Контакты</h2>{contacts}</section>
  <details class="card co-tech"><summary>Служебные данные</summary>
    <p class="muted">Алиасы: {aliases}. Источники: {srcs}.</p>
  </details>
</div>
<h2 class="sec">История сигналов ({n})</h2>
{hist}""".format(
        up=up, name=esc(e["name"]), summary=esc(summary), types=_type_labels(evs),
        aliases=esc(aliases), srcs=esc(srcs), st=st, ob=outcome_badge(k), outcome=outcome,
        contacts=contacts, n=len(evs), hist=hist)
