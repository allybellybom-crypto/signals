# -*- coding: utf-8 -*-
"""Страница «База Mindbox»: справочник установленной базы конкурента."""

import json
import re
from html import escape
from pathlib import Path
from string import Template

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data" / "mindbox.json"

try:
    import companies
except Exception:
    companies = None

EMAILS = {
    "gmail.com", "mail.ru", "yandex.ru", "ya.ru", "rambler.ru", "list.ru",
    "bk.ru", "inbox.ru", "outlook.com", "hotmail.com", "vk.com", "t.me",
    "telegram.me", "linkedin.com", "facebook.com", "ok.ru",
}
HOST = re.compile(
    r"(?i)\b((?:https?://)?(?:[a-z0-9-]+\.)+(?:ru|com|net|org|io|su|рф|biz|"
    r"info|kz|by|ua|uz|md|am|ge|tr|de|fr|it|es|nl|pl|fi|cz|ch|se|no|eu|co|"
    r"me|tv|cc|pro|tech|online|store|shop|app|dev|ai)(?:/[^\s\"'<>]*)?)"
)


def e(s):
    s = re.sub("[\u200b\u200e\u200f\u2060\ufeff]", "", str(s or ""))
    return escape(s, quote=True)


def _hosts(s):
    out = set()
    for m in HOST.finditer(str(s or "")):
        h = re.sub(r"^https?://", "", m.group(1).lower()).split("/")[0].strip(".,);")
        if h.startswith("www."):
            h = h[4:]
        if "." in h and h not in EMAILS:
            out.add(h)
    return out


def _apex(h):
    h = (h or "").lower().strip(".")
    parts = h.split(".")
    if len(parts) >= 3 and parts[-2] in ("com", "co", "net", "org", "msk", "spb"):
        return ".".join(parts[-3:])
    return ".".join(parts[-2:])


def _norm(s):
    s = (s or "").lower().replace("ё", "е")
    s = re.sub(r"\([^)]*\)", " ", s)
    s = re.sub(r"\b(ооо|оао|зао|пао|ао|ип|гк|холдинг|компания|россия|рус|русь)\b", " ", s)
    s = re.sub(r"[^a-zа-я0-9]+", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def _directory_links():
    """Совпадения с публичными страницами нашего справочника."""
    if companies is None:
        return [], {}
    ents = companies.public_entries()
    domains = {}
    for ent in ents:
        ds = set()
        for c in (ent.get("contacts") or {}).get("company") or []:
            typ = c.get("type")
            if typ == "email":
                val = str(c.get("value") or c.get("href") or "").lower()
                m = re.search(r"[a-z0-9_.+-]+@([a-z0-9.-]+\.[a-z]{2,})", val)
                if m and m.group(1) not in EMAILS:
                    ds.add(_apex(m.group(1)))
            else:
                for f in ("value", "href", "note"):
                    for h in _hosts(c.get(f, "")):
                        ds.add(_apex(h))
        domains[ent["key"]] = ds
    return ents, domains


def _matches(item, ents, domains):
    md = _apex(item.get("site")) if item.get("site") else ""
    if md:
        hits = [ent for ent in ents if md in domains.get(ent["key"], set())]
        if len(hits) == 1:
            return hits[0]
        if len(hits) > 1:
            nx = _norm(item.get("name"))
            exact = [ent for ent in hits if _norm(ent.get("name")) == nx]
            if len(exact) == 1:
                return exact[0]
            return None
    nx = _norm(item.get("name"))
    if not nx:
        return None
    hits = []
    for ent in ents:
        if nx != _norm(ent.get("name")):
            continue
        ds = domains.get(ent["key"], set())
        if md and ds and md not in ds:
            continue
        hits.append(ent)
    return hits[0] if len(hits) == 1 else None


def _clean_name(raw_name):
    name = re.sub(r"\s+-\s+опубликован.*$", "", raw_name)
    name = re.sub(r"\s*\(есть кейс\)\s*", "", name, flags=re.I).strip()
    return name or raw_name


_BADGE_CACHE = None


def company_badges():
    """Бейджи Mindbox для карточек компаний нашего справочника."""
    global _BADGE_CACHE
    if _BADGE_CACHE is not None:
        return _BADGE_CACHE
    out = {}
    if not DATA.exists():
        _BADGE_CACHE = out
        return out
    try:
        data = json.loads(DATA.read_text(encoding="utf-8"))
    except Exception:
        _BADGE_CACHE = out
        return out
    ents, domains = _directory_links()
    for it in data.get("items") or []:
        match = _matches(it, ents, domains) if ents else None
        if not match:
            continue
        rec = out.setdefault(match["key"], {"show": False, "scan": False, "spf": False, "ended": []})
        status = it.get("status") or ""
        if status == "active" and it.get("in_showcase"):
            rec["show"] = True
        if it.get("in_scanner"):
            rec["scan"] = True
        if it.get("spf") == 1:
            rec["spf"] = True
        if status == "ended":
            end = str(it.get("date_end") or "").strip()
            if end and end not in rec["ended"]:
                rec["ended"].append(end)
    badges = {}
    for key, rec in out.items():
        lst = []
        if rec["show"]:
            lst.append(("ok", "В витрине Mindbox"))
        if rec["scan"]:
            lst.append(("scan", "Сканер видит Mindbox"))
        if rec["spf"]:
            lst.append(("spf", "SPF Mindbox"))
        for end in sorted(rec["ended"]):
            lst.append(("warn", "Витрина: окончание %s, проверить" % end))
        if lst:
            badges[key] = lst
    _BADGE_CACHE = badges
    return badges


def _row(it, match):
    raw_name = it.get("name") or ""
    name = _clean_name(raw_name)
    site = it.get("site") or ""
    status = it.get("status") or ""
    st = it.get("spf")
    scans = int(it.get("scans") or 0)
    ind = it.get("industry") or ""
    end = it.get("date_end") or ""
    parts = []
    if it.get("in_showcase"):
        parts.append("витрина")
    if it.get("in_scanner"):
        parts.append("сканер")
    if st == 1:
        parts.append("SPF")
    if status == "active":
        badge = '<span class="mb-badge ok">активна по витрине</span>'
    elif status == "ended":
        badge = '<span class="mb-badge warn">окончание %s</span>' % e(end or "указано")
    else:
        badge = '<span class="mb-badge scan">только сканер</span>'
    if status == "active" and parts == ["витрина"]:
        conf = '<span class="mb-muted">только витрина</span>'
    else:
        conf = ", ".join(parts) if parts else '<span class="mb-muted">нет</span>'
    case = ""
    if it.get("case_url"):
        case = ' <a class="mb-case" href="%s" target="_blank" rel="noopener">кейс</a>' % e(it["case_url"])
    if site:
        site_html = '<a href="%s" target="_blank" rel="noopener">%s</a>' % (
            e(site if site.startswith("http") else "https://" + site), e(site))
    else:
        site_html = '<span class="mb-muted">нет сайта</span>'
    if match:
        slug = match.get("slug") or companies.registry.slug_for(match["key"]) if companies is not None else ""
        ours = '<a class="mb-ours" href="company/%s.html">в справочнике</a>' % e(slug)
    else:
        ours = '<span class="mb-muted">нет</span>'
    if st == 1:
        spf_html = '<span class="mb-spf yes">да</span>'
    elif st == 0:
        spf_html = '<span class="mb-spf no">нет</span>'
    else:
        spf_html = '<span class="mb-muted">-</span>'
    scan_html = str(scans) if scans else '<span class="mb-muted">0</span>'
    if it.get("last_scan"):
        ls = str(it["last_scan"])[:10].split("-")
        if len(ls) == 3:
            scan_html += '<small>%s</small>' % e(".".join(reversed(ls)))
    if status == "active":
        seg = "active"
        conf_flag = "1" if (it.get("in_scanner") or st == 1) else "0"
        if conf_flag == "1":
            seg += " confirm"
        else:
            seg += " showonly"
    elif status == "ended":
        seg = "ended"
    else:
        seg = "scanner"
    attrs = [
        'class="mb-row"',
        'data-q="%s"' % e(" ".join([name, site, ind]).lower()),
        'data-ind="%s"' % e(ind),
        'data-seg="%s"' % e(seg),
        'data-conf="%s"' % ('1' if (status == "active" and (it.get("in_scanner") or st == 1)) else '0'),
        'data-showonly="%s"' % ('1' if (status == "active" and not it.get("in_scanner") and st != 1) else '0'),
        'data-scanonly="%s"' % ('1' if (it.get("in_scanner") and not it.get("in_showcase")) else '0'),
        'data-end2026="%s"' % ('1' if (status == "ended" and end == "2026") else '0'),
        'data-endother="%s"' % ('1' if (status == "ended" and end != "2026") else '0'),
        'data-indir="%s"' % ('1' if match else '0'),
    ]
    return (
        '<tr %s><td class="mb-name"><b>%s</b>%s</td>'
        '<td class="mb-site">%s</td><td class="mb-ind">%s</td>'
        '<td>%s</td><td class="mb-conf">%s</td>'
        '<td class="mb-num">%s</td><td>%s</td><td>%s</td></tr>'
        % (" ".join(attrs), e(name), case, site_html, e(ind or "не указана"),
           badge, conf, scan_html, spf_html, ours)
    )


def body(up=""):
    data = json.loads(DATA.read_text(encoding="utf-8"))
    items = data.get("items") or []
    ents, domains = _directory_links() if DATA.exists() else ([], {})
    rows = []
    stats = {
        "active": 0, "active_conf": 0, "showonly": 0, "scanonly": 0,
        "ended": 0, "ended2026": 0, "indir": 0,
    }
    prepared = []
    for it in items:
        match = _matches(it, ents, domains) if ents else None
        prepared.append((it, match))
    ended_pairs = []
    def sort_key(pair):
        it, match = pair
        status = it.get("status") or ""
        st = it.get("spf")
        rank = 0 if status == "active" else (1 if status == "ended" else 2)
        conf = 0 if (status == "active" and (it.get("in_scanner") or st == 1)) else 1
        return (rank, conf, -int(it.get("scans") or 0), (it.get("name") or "").lower())
    prepared.sort(key=sort_key)
    for it, match in prepared:
        rows.append(_row(it, match))
        status = it.get("status") or ""
        st = it.get("spf")
        if status == "active":
            stats["active"] += 1
            if it.get("in_scanner") or st == 1:
                stats["active_conf"] += 1
            else:
                stats["showonly"] += 1
        if status == "ended":
            stats["ended"] += 1
            if it.get("date_end") == "2026":
                stats["ended2026"] += 1
                ended_pairs.append((it, match))
        if it.get("in_scanner") and not it.get("in_showcase"):
            stats["scanonly"] += 1
        if match:
            stats["indir"] += 1
    inds = sorted({(it.get("industry") or "") for it in items if it.get("industry")})
    ind_opts = "".join('<option value="%s">%s</option>' % (e(x), e(x)) for x in inds)
    total = len(items)
    as_of = data.get("as_of") or ""
    ended_rows = []
    for it, match in sorted(ended_pairs, key=lambda p: (_clean_name(p[0].get("name") or "").lower())):
        nm = _clean_name(it.get("name") or "")
        st_site = it.get("site") or ""
        if st_site:
            site_part = '<a href="%s" target="_blank" rel="noopener">%s</a>' % (
                e(st_site if st_site.startswith("http") else "https://" + st_site), e(st_site))
        else:
            site_part = '<span class="mb-muted">нет сайта</span>'
        own_part = ""
        if match:
            slug = match.get("slug") or companies.registry.slug_for(match["key"]) if companies is not None else ""
            if slug:
                own_part = ' <a class="mb-own-link" href="company/%s.html">в справочнике</a>' % e(slug)
        ended_rows.append(
            '<li><b>%s</b> %s <span class="mb-muted">%s</span>%s</li>'
            % (e(nm), site_part, e(it.get("industry") or "отрасль не указана"), own_part)
        )
    ended_block = ""
    if ended_rows:
        ended_block = (
            '<details class="fold mb-ended" open>'
            '<summary>Окончание в витрине 2026: %d компаний, проверить вручную</summary>'
            '<p class="mb-ended-note">Год окончания в витрине не значит, что компания ушла: карточку могли просто снять. '
            'Эти компании не попадают во «Второй заход» без ручной проверки сайта, SPF и контактов.</p>'
            '<ul class="mb-ended-list">%s</ul></details>'
        ) % (len(ended_rows), "".join(ended_rows))
    return Template("""<div class="crumbs"><a href="${up}analytics.html">Рынок</a><span class="sep">/</span><span>База Mindbox</span></div>
<div class="head">
  <div><h1>База Mindbox</h1>
  <p class="sub">Кто уже на Mindbox: витрина клиентов, сканер urlscan и SPF. Срез на ${as_of}. Справочный слой для проверки и контекста, не повод для письма.</p></div>
</div>
<div class="mb-stats">
  <span><b>${total}</b> компаний</span>
  <span><b>${active_conf}</b> подтверждены</span>
  <span><b>${showonly}</b> только витрина</span>
  <span><b>${scanonly}</b> сканер без витрины</span>
  <span><b>${ended}</b> окончание в витрине</span>
  <span><b>${indir}</b> есть в нашем справочнике</span>
</div>
${ended_block}
<div class="co-tools mb-tools"><input id="mb-filter" class="co-filter" placeholder="Найти компанию или сайт" autocomplete="off"><select id="mb-ind" class="mb-select" aria-label="Отрасль"><option value="">Все отрасли</option>${ind_opts}</select><a class="mb-dl" href="data/mindbox.csv" download>Скачать CSV</a></div>
<div class="co-filters mb-filters">
  <button type="button" class="on" data-mbfilter="all">Все <b>${total}</b></button>
  <button type="button" data-mbfilter="confirmed">Подтверждены <b>${active_conf}</b></button>
  <button type="button" data-mbfilter="showonly">Только витрина <b>${showonly}</b></button>
  <button type="button" data-mbfilter="scanonly">Сканер, нет в витрине <b>${scanonly}</b></button>
  <button type="button" data-mbfilter="end2026">Окончание 2026 <b>${ended2026}</b></button>
  <button type="button" data-mbfilter="endother">Окончание раньше <b>${endother}</b></button>
  <button type="button" data-mbfilter="indir">Есть в справочнике <b>${indir}</b></button>
</div>
<p class="mb-countline">Показано <b id="mb-count">${total}</b> компаний</p>
<div class="mb-wrap"><table class="mb-table">
<thead><tr><th>Компания</th><th>Сайт</th><th>Отрасль</th><th>Статус</th><th>Подтверждение</th><th class="mb-num">Сканы</th><th>SPF</th><th>У нас</th></tr></thead>
<tbody>${rows}</tbody>
</table></div>
<p class="co-empty" id="mb-nomatch" hidden>Ничего не найдено.</p>
<details class="fold">
  <summary>Как читать базу</summary>
  <ul class="plainlist">
    <li><b>Витрина</b> — карточка клиента на сайте Mindbox. Год окончания в карточке не значит, что компания ушла: часть карточек просто снимают с витрины.</li>
    <li><b>Сканер</b> — домен, на котором urlscan видел код Mindbox. Число в колонке «Сканы» и дата последнего скана показывают, насколько свежее наблюдение.</li>
    <li><b>SPF</b> — запись <code>include:spf.mindbox.ru</code> в DNS. Подтверждает почтовую инфраструктуру, но не текущий контракт.</li>
    <li><b>Активна по витрине</b> — в карточке не указан год окончания. Это не проверка сайта в день среза.</li>
    <li><b>Только витрина</b> — компания есть в витрине, но её не подтверждают ни сканер, ни SPF. Низкая уверенность.</li>
    <li><b>В справочнике</b> — у нас есть публичная страница компании с сигналами. Ссылка ведёт на неё.</li>
    <li>В срезе ${total} компаний: ${showcase} есть в витрине, ${scan} видны сканеру, ${spf} подтверждаются SPF. У ${ended2026} в витрине указано окончание в 2026 году.</li>
  </ul>
</details>
<script>
(function(){
  var rows=[].slice.call(document.querySelectorAll('.mb-row'));
  var btns=[].slice.call(document.querySelectorAll('[data-mbfilter]'));
  var inp=document.getElementById('mb-filter');
  var sel=document.getElementById('mb-ind');
  var cnt=document.getElementById('mb-count');
  var nm=document.getElementById('mb-nomatch');
  var active='all';
  function apply(){
    var q=inp?inp.value.trim().toLowerCase():'';
    var ind=sel?sel.value:'';
    var vis=0;
    rows.forEach(function(r){
      var ok=!q||(r.getAttribute('data-q')||'').indexOf(q)>=0;
      if(ind) ok=ok&&r.getAttribute('data-ind')===ind;
      if(active==='confirmed') ok=ok&&r.getAttribute('data-conf')==='1';
      if(active==='showonly') ok=ok&&r.getAttribute('data-showonly')==='1';
      if(active==='scanonly') ok=ok&&r.getAttribute('data-scanonly')==='1';
      if(active==='end2026') ok=ok&&r.getAttribute('data-end2026')==='1';
      if(active==='endother') ok=ok&&r.getAttribute('data-endother')==='1';
      if(active==='indir') ok=ok&&r.getAttribute('data-indir')==='1';
      r.hidden=!ok;
      if(ok) vis++;
    });
    if(cnt) cnt.textContent=vis;
    if(nm) nm.hidden=vis>0;
  }
  if(inp) inp.addEventListener('input',apply);
  if(sel) sel.addEventListener('change',apply);
  btns.forEach(function(b){b.addEventListener('click',function(){
    active=b.getAttribute('data-mbfilter');
    btns.forEach(function(x){x.classList.toggle('on',x===b);});
    apply();
  });});
})();
</script>""").substitute(
        up=up, as_of=e(as_of), total=total, active_conf=stats["active_conf"],
        showonly=stats["showonly"], scanonly=stats["scanonly"], ended=stats["ended"],
        indir=stats["indir"], ind_opts=ind_opts, rows="".join(rows),
        ended2026=stats["ended2026"], endother=stats["ended"] - stats["ended2026"],
        ended_block=ended_block,
        showcase=sum(1 for it in items if it.get("in_showcase")),
        scan=sum(1 for it in items if it.get("in_scanner")),
        spf=sum(1 for it in items if it.get("spf") == 1))
