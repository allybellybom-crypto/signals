"""Страницы компаний: справочник, история сигналов и контакты."""

import json
import re
import sys
from datetime import date as _date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BASE = ROOT.parent
sys.path.insert(0, str(BASE / "scripts"))

import registry  # noqa: E402
import journal  # noqa: E402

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

TYPE_RU = {
    "hiring": "вакансии",
    "loyalty": "лояльность",
    "people": "кадровые изменения",
    "competitor": "конкуренты",
    "business": "новости",
    "cases": "кейсы",
    "product": "продукт",
    "readiness": "готовность",
    "pain": "боли",
    "other": "прочее",
}

_SNAP = None
_PUB = None
_DEALS = None
_LM = None


def _lm_multi():
    global _LM
    if _LM is None:
        _LM = {}
        try:
            data = json.loads((ROOT / "data" / "lmcraft.json").read_text(encoding="utf-8"))
            for c in data.get("cards", []):
                key = c.get("company_key")
                text = c.get("multisignal")
                if key and text:
                    _LM[key] = text
        except Exception:
            pass
    return _LM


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
    return ""


def _entry_for(name, key=""):
    cands = [key, name, (name or "").split(",")[0].strip(), (name or "").split(" ")[0].strip()]
    for cand in cands:
        if not cand:
            continue
        e = registry.resolve(cand)
        if e:
            return e
    return None


def company_link(name, up="", key="", anchor=""):
    e = _entry_for(name, key)
    k = e["key"] if e else (key or registry.key_for(name))
    if k not in _public_events_by_company():
        return esc(name)
    slug = (e or {}).get("slug") or registry.slug_for(k)
    tail = ("#" + esc(anchor)) if anchor else ""
    return '<a href="%scompany/%s.html%s">%s</a>' % (up, esc(slug), tail, esc(name))


def chips(up="", name="", key=""):
    out = ""
    if name:
        out += ' <a class="chip" href="%scompany/%s.html">%s</a>' % (
            up, esc((registry.resolve(key or name) or {}).get("slug") or registry.slug_for(registry.key_for(name))),
            esc(name))
    return out


def history_link(name, up=""):
    e = _entry_for(name)
    k = e["key"] if e else registry.key_for(name)
    if k not in _public_events_by_company():
        return ""
    slug = (e or {}).get("slug") or registry.slug_for(k)
    return '<a href="%scompany/%s.html">История компании</a>' % (up, esc(slug))


def _events_by_company():
    m = {}
    for ev in journal.events():
        k = ev.get("company_key") or registry.key_for(ev.get("company", ""))
        m.setdefault(k, []).append(ev)
    for k in m:
        m[k].sort(key=lambda x: ((x.get("date") or ""), x.get("strength") or 0), reverse=True)
    return m


# ---------------------------------------------------------------- публичные сигналы и сделки

def _event_date(ev):
    d = ev.get("date") or ""
    if d:
        return d[:10]
    m = re.search(r"(\d{2})\.(\d{2})\.(\d{4})", ev.get("title") or ev.get("text") or "")
    if m:
        return "%s-%s-%s" % (m.group(3), m.group(2), m.group(1))
    return (ev.get("sort_date") or "")[:10]


def _tokens(s):
    return set(re.findall(r"[а-яёa-z0-9]{4,}", (s or "").lower()))


def _is_dup(a, b):
    return journal.same_event(a, b)


def _public_events_by_company():
    global _PUB
    if _PUB is not None:
        return _PUB
    out = {}
    for k, evs in _events_by_company().items():
        kept = []
        for ev in sorted(evs, key=lambda x: (_event_date(x), x.get("strength") or 0), reverse=True):
            if ev.get("origin") in ("excluded", "watch"):
                continue
            if ev.get("status") == "excluded" or ev.get("review_status") == "отклонено":
                continue
            if any(_is_dup(ev, prev) for prev in kept):
                continue
            kept.append(ev)
        if kept:
            out[k] = kept
    _PUB = out
    return out


def public_entries():
    evmap = _public_events_by_company()
    return [e for e in registry.load().get("companies", []) if evmap.get(e["key"])]


def _iso_ddmmyyyy(s):
    m = re.match(r"^\s*(\d{2})\.(\d{2})\.(\d{4})", s or "")
    if not m:
        return (s or "")[:10]
    return "%s-%s-%s" % (m.group(3), m.group(2), m.group(1))


def _deals_by_company():
    global _DEALS
    if _DEALS is not None:
        return _DEALS
    out = {}
    for p in sorted((ROOT / "data" / "reports").glob("*.json")):
        try:
            d = json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            continue
        date = d.get("date") or p.stem
        for a in d.get("companies") or []:
            k = registry.key_for(a.get("company", ""))
            if not k:
                continue
            deal = a.get("deal") or {}
            sig = a.get("signal") or {}
            rec = {
                "report_date": date,
                "aid": a.get("id", ""),
                "signal_date": _iso_ddmmyyyy(sig.get("date", "")),
                "hypothesis": (deal.get("hypothesis") or "").strip(),
                "person": a.get("person") or "",
                "role": a.get("role") or "",
            }
            out.setdefault(k, []).append(rec)
    for k in out:
        out[k].sort(key=lambda x: (x["report_date"], x["aid"]), reverse=True)
    _DEALS = out
    return out


def _deal_for_event(key, ev):
    date = _event_date(ev)
    for rec in _deals_by_company().get(key, []):
        if date and date in (rec["report_date"], rec["signal_date"]):
            return rec
    return None


def _short(text, n=170):
    text = re.sub(r"\s+", " ", text or "").strip()
    if len(text) <= n:
        return text
    cut = text[:n].rsplit(" ", 1)[0].rstrip(" ,.;:")
    words = cut.split()
    stop = {"с", "в", "на", "по", "к", "о", "у", "и", "а", "но", "для", "от", "до", "из", "за", "при", "что"}
    while words and (len(words[-1]) <= 1 or words[-1].lower() in stop):
        words.pop()
    cut = " ".join(words).rstrip(" ,.;:")
    return cut + "."


# ---------------------------------------------------------------- изменения

def _snapshot(today, before_today=False):
    entries = registry.load().get("companies", [])
    evmap = _public_events_by_company()
    comps = {}
    for en in entries:
        if en["key"] not in evmap:
            continue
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
    return """<div class="new-panel" id="change-panel">
  <div class="np-head"><span class="np-date">%s</span></div>
  <p class="np-lead" id="np-lead">Коротко о том, что появилось в базе за сегодня.</p>
  %s
</div>""" % (esc(_pretty_date(data.get("date", ""))), content)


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
        for a in d.get("companies") or []:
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
        pname = p.get("name", "")
        if pname == "Имя не найдено":
            pname = ""
        role = p.get("role", "")
        if pname:
            head = '<b>%s</b> <span>%s</span>' % (esc(pname), esc(role))
            mark = "<em>основной</em>" if p.get("primary") else ""
        else:
            head = '<b>%s</b>' % esc(role or "Контактное лицо")
            mark = ""
        rows.append('<div class="cperson"><div class="cname">%s%s</div>'
                    '<div class="chans">%s</div></div>'
                    % (head, mark, _chans_html(p.get("channels") or [])))
    if company:
        rows.append('<div class="cperson org"><div class="cname"><b>Корпоративные каналы</b></div>'
                    '<div class="chans">%s</div></div>' % _chans_html(company))
    note = c.get("note")
    note_html = '<p class="note">%s</p>' % esc(note) if note else ""
    src_note = '<p class="note">Контакты из последнего отчёта.</p>'
    return '<div class="contacts">%s%s%s</div>' % ("".join(rows), note_html, src_note)


# ---------------------------------------------------------------- справочник

READ_BY_TYPE = {
    "hiring": "Компания нанимает под CRM: работа с клиентской базой вынесена в отдельную задачу, инструменты ещё выбираются.",
    "loyalty": "Есть программа лояльности и повторные покупки. Вопрос в том, где собирается единый профиль клиента и кто им управляет.",
    "people": "Появился новый руководитель. Пока он не зафиксировал приоритеты, решения по клиентским данным могут пересматриваться.",
    "competitor": "Компания рядом с конкурентной платформой. Повод не в первом письме, а в сравнении инструментов и данных.",
    "cases": "Есть публичный кейс по клиентским коммуникациям. Можно опереться на их опыт в разговоре о данных и сценариях.",
    "readiness": "В сигналах видна работа с данными и CRM как отдельная задача. Это признак готовности к разговору о платформе.",
    "product": "Запуск продукта или сервиса добавляет данные и новые точки коммуникации с клиентом.",
    "business": "Бизнес-изменение может поменять приоритеты и бюджет на клиентские технологии.",
    "pain": "В сигналах есть явная боль вокруг клиентских данных или коммуникаций. Это прямой повод для разговора.",
    "other": "Явного окна для первого касания по этим сигналам пока не видно.",
}

HYPO_BY_TYPE = {
    "hiring": "Спросить у нанимающего руководителя или нового CRM-маркетолога, где сейчас живёт единый профиль клиента и какие сценарии уже работают. Речь про инструменты и данные, не про продажу платформы.",
    "loyalty": "Проверить, на какой платформе работает программа лояльности и как строятся коммуникации. Гипотеза: единый профиль и сценарии поверх существующих каналов.",
    "people": "Выйти на нового руководителя после вступления в должность с вопросом, кто отвечает за клиентский опыт и данные.",
    "competitor": "Сравнить текущую платформу с альтернативой без первого письма про продажу, через вопрос об инструментах и данных.",
    "cases": "Опираться на опубликованный кейс и спросить, как у них устроены сегменты и сценарии.",
    "readiness": "Уточнить, где собираются клиентские данные и что делается руками. Если база разбросана по системам, предложить разговор про единый профиль и сценарии.",
    "product": "Проверить, есть ли отдельная задача по клиентским данным и повторным продажам. Если да, повод для разговора про профиль и сценарии.",
    "business": "Проверить, кто отвечает за клиентские данные после изменений, и есть ли отдельная задача по работе с базой.",
    "other": "Явного повода для первого касания нет. Вернуться, когда появится вакансия под CRM или новость о работе с клиентской базой.",
}


def _types_ordered(evs):
    cnt = {}
    for ev in evs:
        for t in ev.get("types") or []:
            cnt[t] = cnt.get(t, 0) + 1
    return sorted(cnt.items(), key=lambda x: (-x[1], x[0]))


def _conclusion(evs):
    n = len(evs)
    dates = [d for d in (_event_date(e) for e in evs) if d]
    last = _pretty_date(dates[0]) if dates else ""
    th = _types_ordered(evs)
    names = [TYPE_RU.get(t, t) for t, _ in th[:3]]
    primary = th[0][0] if th else "other"
    first = "У компании %d %s" % (n, plural(n, "сигнал", "сигнала", "сигналов"))
    if last:
        first += ", последний появился %s" % last
    first += "."
    if names:
        first += " Главные темы: %s." % ", ".join(names)
    return first + " " + READ_BY_TYPE.get(primary, READ_BY_TYPE["other"])


def _hypothesis(evs, deal=None):
    if deal and deal.get("hypothesis"):
        return deal["hypothesis"]
    th = _types_ordered(evs)
    primary = th[0][0] if th else "other"
    return HYPO_BY_TYPE.get(primary, HYPO_BY_TYPE["other"])


def _co_row(e, evs, up, has_contacts=False, cutoff=""):
    last = evs[0]
    title = _short(last.get("title") or last.get("text") or "", 170)
    d = _event_date(last)
    date = _pretty_date(d) if d else "без даты"
    n = len(evs)
    types = set()
    for ev in evs:
        for t in ev.get("types") or []:
            types.add(t)
    fresh = "1" if (cutoff and d and d >= cutoff) else "0"
    return (
        '<a class="co-row" href="%scompany/%s.html" data-ckey="%s" data-co="%s"'
        ' data-types="%s" data-count="%d" data-date="%s" data-contacts="%s" data-fresh="%s">'
        '<div class="co-row-main"><div class="co-row-title"><b>%s</b></div>'
        '<div class="co-row-desc">%s</div></div>'
        '<div class="co-row-side"><span class="co-count">%d %s</span>'
        '<span class="co-date">%s</span></div></a>'
    ) % (
        up, esc(e.get("slug") or registry.slug_for(e["key"])), esc(e["key"]),
        esc(e["name"].lower()), esc(",".join(sorted(types))), n, esc(d or ""),
        "1" if has_contacts else "0", fresh, esc(e["name"]), esc(title), n,
        plural(n, "сигнал", "сигнала", "сигналов"), esc(date))


def _review_row(it, up, public_keys):
    ckey = it.get("company_key") or registry.key_for(it.get("company", ""))
    name = it.get("company", "")
    if ckey and ckey in public_keys:
        name_html = company_link(name, up, ckey)
    else:
        name_html = esc(name)
    title = _short(it.get("title", ""), 170)
    d = _iso_ddmmyyyy(it.get("date", ""))
    date = _pretty_date(d) if d else "без даты"
    return (
        '<div class="co-row co-row-static" data-co="%s">'
        '<div class="co-row-main"><div class="co-row-title"><b>%s</b></div>'
        '<div class="co-row-desc">%s</div></div>'
        '<div class="co-row-side"><span class="co-date">%s</span></div></div>'
    ) % (esc((name or "").lower()), name_html, esc(title), esc(date))


def body(radar=None, up=""):
    entries = public_entries()
    evmap = _public_events_by_company()
    review = journal.review_items()
    public_keys = set(evmap)
    contact_map = _report_contacts()
    with_contacts = sum(1 for e in entries if e["key"] in contact_map or e.get("contacts"))
    as_of = (radar or {}).get("as_of") or ""
    cutoff = ""
    if as_of:
        try:
            cutoff = (_date.fromisoformat(as_of[:10]) - timedelta(days=14)).isoformat()
        except Exception:
            cutoff = ""
    def has_c(e):
        return e["key"] in contact_map or bool(e.get("contacts"))
    dir_rows = "".join(_co_row(e, evmap[e["key"]], up, has_c(e), cutoff)
                       for e in sorted(entries, key=lambda x: x["name"].lower()))
    all_types = {}
    for e in entries:
        for t in {t for ev in evmap[e["key"]] for t in (ev.get("types") or [])}:
            all_types[t] = all_types.get(t, 0) + 1
    type_opts = "".join('<option value="%s">%s</option>' % (esc(t), esc(TYPE_RU.get(t, t)))
                        for t, _n in sorted(all_types.items(), key=lambda x: (-x[1], x[0])))

    fresh = []
    for e in entries:
        evs = evmap.get(e["key"]) or []
        if evs:
            fresh.append((e, evs))
    fresh.sort(key=lambda x: ((_event_date(x[1][0]) or ""), x[1][0].get("strength") or 0), reverse=True)
    fresh = fresh[:12]
    fresh_html = "".join(_co_row(e, evs, up, has_c(e), cutoff) for e, evs in fresh) or '<p class="co-empty">Свежих поводов нет.</p>'

    if review:
        review_html = "".join(_review_row(it, up, public_keys) for it in review[:60])
    else:
        review_html = '<p class="co-empty">Очередь проверки пуста.</p>'

    return """<div class="crumbs"><a href="{up}index.html">Сегодня</a><span class="sep">/</span><span>Компании</span></div>
<div class="head">
  <div><h1>Компании</h1>
  <p class="sub">Компании с реальными сигналами, свежие поводы и очередь на проверку. Контакты есть по {withcontacts} компаниям из {total}. Сигналы внутреннего контура ИИ смотрите в разделе <a href="{up}lmcraft.html">LMCraft</a>.</p></div>
</div>
<div class="co-tools"><input id="co-filter" class="co-filter" placeholder="Найти компанию" autocomplete="off"><select id="co-type" class="co-type" aria-label="Тип сигнала"><option value="">Все типы</option>{type_opts}</select></div>
<div class="co-filters">
  <button type="button" class="on" data-cofilter="all">Все</button>
  <button type="button" data-cofilter="contacts">С контактами</button>
  <button type="button" data-cofilter="multi">Несколько сигналов</button>
  <button type="button" data-cofilter="fresh">За 14 дней</button>
</div>
<div class="co-tabs" role="tablist">
  <button class="on" data-cotab="dir" role="tab">Справочник ({total})</button>
  <button data-cotab="fresh" role="tab">Свежие поводы ({freshn})</button>
  <button data-cotab="review" role="tab">На проверке ({reviewn})</button>
</div>
<div class="cotab-panel" data-copanel="dir">
  <div class="co-list">{dirrows}</div>
  <p class="co-empty co-nomatch" hidden>Ничего не найдено.</p>
</div>
<div class="cotab-panel" data-copanel="fresh" hidden>
  <div class="co-list">{fresh}</div>
  <p class="co-empty co-nomatch" hidden>Ничего не найдено.</p>
</div>
<div class="cotab-panel" data-copanel="review" hidden>
  <div class="co-list">{review}</div>
  <p class="co-empty co-nomatch" hidden>Ничего не найдено.</p>
</div>""".format(
        up=up, total=len(entries), withcontacts=with_contacts,
        freshn=len(fresh), reviewn=len(review),
        dirrows=dir_rows, fresh=fresh_html, review=review_html,
        type_opts=type_opts) + """<script>
(function(){
  var btns=[].slice.call(document.querySelectorAll('[data-cotab]'));
  var panels=[].slice.call(document.querySelectorAll('[data-copanel]'));
  var cbtns=[].slice.call(document.querySelectorAll('[data-cofilter]'));
  var ctype=document.getElementById('co-type');
  var active='all';
  function show(name){
    btns.forEach(function(b){b.classList.toggle('on',b.getAttribute('data-cotab')===name);});
    panels.forEach(function(p){
      p.hidden=p.getAttribute('data-copanel')!==name;
      if(!p.hidden) filter();
    });
  }
  function filter(){
    var q=inp?inp.value.trim().toLowerCase():'';
    var tp=ctype?ctype.value:'';
    panels.forEach(function(p){
      var rows=[].slice.call(p.querySelectorAll('.co-row'));
      var vis=0;
      rows.forEach(function(r){
        var ok=!q||(r.getAttribute('data-co')||'').indexOf(q)>=0;
        if(tp) ok=ok&&(r.getAttribute('data-types')||'').split(',').indexOf(tp)>=0;
        if(active==='contacts') ok=ok&&r.getAttribute('data-contacts')==='1';
        if(active==='multi') ok=ok&&parseInt(r.getAttribute('data-count')||'0',10)>1;
        if(active==='fresh') ok=ok&&r.getAttribute('data-fresh')==='1';
        r.style.display=ok?'':'none';
        if(ok) vis++;
      });
      var nm=p.querySelector('.co-nomatch');
      if(nm) nm.hidden=!(vis===0&&(q||tp||active!=='all'));
    });
  }
  var inp=document.getElementById('co-filter');
  if(inp) inp.addEventListener('input',function(){
    if(inp.value.trim()) show('dir');
    filter();
  });
  if(ctype) ctype.addEventListener('change',function(){show('dir');});
  cbtns.forEach(function(b){b.addEventListener('click',function(){
    active=b.getAttribute('data-cofilter');
    cbtns.forEach(function(x){x.classList.toggle('on',x===b);});
    show('dir');
  });});
  btns.forEach(function(b){b.addEventListener('click',function(){show(b.getAttribute('data-cotab'));});});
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


def _ev_links(ev):
    links = [l for l in (ev.get("links") or []) if l.get("url")]
    if not links and ev.get("url"):
        links = [{"url": ev.get("url"), "label": ev.get("source") or "источник"}]
    return links


def _ev_types_ru(ev):
    raw = ev.get("types") or ([ev.get("type")] if ev.get("type") else [])
    names = []
    for t in raw:
        n = TYPE_RU.get(t, t)
        if n and n not in names:
            names.append(n)
    return ", ".join(names)


def _detail_event(ev, key, up):
    links = _ev_links(ev)
    title = ev.get("title") or "Без названия"
    if links:
        title_html = '<a class="ev-title-link" href="%s" target="_blank" rel="noopener">%s</a>' % (
            esc(links[0]["url"]), esc(title))
    else:
        title_html = '<span>%s</span>' % esc(title)
    body = _clean_body(ev)
    body_html = '<div class="ev-text">%s</div>' % esc(body) if body else ""
    person = ""
    if ev.get("person") and ev.get("person") not in ("Имя не найдено", "роль без имени"):
        person = '<div class="ev-person">%s%s</div>' % (
            esc(ev.get("person")),
            (", " + esc(ev.get("role"))) if ev.get("role") else "")
    types = _ev_types_ru(ev)
    types_html = '<span class="ev-types">%s</span>' % esc(types) if types else ""
    raw_types = ev.get("types") or ([ev.get("type")] if ev.get("type") else [])
    eid = ev.get("id") or ""
    id_attr = (' id="event-%s"' % esc(eid)) if eid else ""
    d = _event_date(ev)
    date = _pretty_date(d) if d else "без даты"
    deal = _deal_for_event(key, ev)
    deal_link = ""
    if deal and deal.get("aid"):
        deal_link = '<a class="ev-deal-link" href="%sd/%s-%s.html">Карточка в отчёте</a>' % (
            up, esc(deal["report_date"]), esc(deal["aid"]))
    srcs = ""
    if len(links) > 0:
        parts = []
        for l in links[:4]:
            parts.append('<a class="ev-src" href="%s" target="_blank" rel="noopener">%s</a>' % (
                esc(l["url"]), esc(l.get("label") or "источник")))
        srcs = '<div class="ev-links">%s</div>' % "".join(parts)
    return (
        '<article class="ev-card"%s data-types="%s">'
        '<div class="ev-head"><span class="ev-date">%s</span>%s%s</div>'
        '<div class="ev-title">%s</div>%s%s%s</article>'
    ) % (id_attr, esc(",".join(raw_types)), esc(date), types_html, deal_link, title_html, body_html, person, srcs)


def detail(key, up="../"):
    e = registry.resolve(key)
    if not e:
        return "<div class=\"crumbs\"><a href=\"%scompanies.html\">Компании</a></div><h1>Компания не найдена</h1>" % up
    k = e["key"]
    evs = _public_events_by_company().get(k, [])
    recs = _deals_by_company().get(k, [])
    top_deal = recs[0] if recs else None
    hyp_deal = next((r for r in recs if r.get("hypothesis")), None)
    conclusion = _conclusion(evs) if evs else "Публичных сигналов по компании пока нет."
    hypothesis = _hypothesis(evs, hyp_deal)

    deal_link = ""
    if top_deal and top_deal.get("aid"):
        deal_link = '<a class="co-deal-link" href="%sd/%s-%s.html">Карточка в отчёте</a>' % (
            up, esc(top_deal["report_date"]), esc(top_deal["aid"]))
    multi = ""
    lm_text = _lm_multi().get(k)
    if lm_text:
        multi = (
            '<div class="co-hyp co-multi"><div class="co-insight-label">Мультисигнал</div>'
            '<p>%s</p></div>'
        ) % esc(lm_text)
    mb_mark = ""
    try:
        import mindbox as _mb
        mb_list = _mb.company_badges().get(k) or []
        if mb_list:
            mb_mark = '<div class="co-mb">%s<a class="co-mb-link" href="%smindbox.html">База Mindbox</a></div>' % (
                "".join('<span class="mb-badge %s">%s</span>' % (esc(cls), esc(txt)) for cls, txt in mb_list),
                up,
            )
    except Exception:
        mb_mark = ""
    insight = (
        '<section class="co-insight">'
        '<div class="co-insight-label">Что говорят сигналы</div>'
        '<p class="co-insight-text">%s</p>'
        '<div class="co-hyp"><div class="co-insight-label">Гипотеза</div>'
        '<p>%s</p></div>%s%s</section>'
    ) % (esc(conclusion), esc(hypothesis), multi, deal_link)

    items = [_detail_event(ev, k, up) for ev in evs]
    hist = '<div class="ev-list">%s</div>' % "".join(items) if items else '<p class="co-empty">Публичных сигналов пока нет.</p>'
    tcnt = _types_ordered(evs)
    evfilter = ""
    if len(tcnt) > 1:
        b = ['<button type="button" class="on" data-evfilter="">Все <span>%d</span></button>' % len(evs)]
        for t, cnt in tcnt:
            b.append('<button type="button" data-evfilter="%s">%s <span>%d</span></button>'
                     % (esc(t), esc(TYPE_RU.get(t, t)), cnt))
        evfilter = '<div class="ev-filters" data-evfilters>%s</div>' % "".join(b)
    contacts = _report_contacts_html(k, up) or contacts_html(e.get("contacts"))
    return """<div class="crumbs"><a href="{up}index.html">Сегодня</a><span class="sep">/</span><a href="{up}companies.html">Компании</a><span class="sep">/</span><span>{name}</span></div>
<div class="head"><div><h1>{name}</h1>{mb_mark}</div></div>
{insight}
<section class="card co-contacts"><h2>Контакты</h2>{contacts}</section>
<div class="ev-history-head"><h2 class="sec">История сигналов ({n})</h2><a class="ev-back" href="{up}analytics.html#feed">К ленте сигналов</a></div>
{evfilter}
{hist}""".format(
        up=up, name=esc(e["name"]), insight=insight, mb_mark=mb_mark,
        contacts=contacts, n=len(evs), hist=hist, evfilter=evfilter)
