#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Сборка и публикация сайта: build.py, коммит, пуш, при необходимости создание
репозитория и включение GitHub Pages.

Запуск: python publish.py [--message "текст коммита"]
Токен берётся из git credential manager, в файлах не хранится.
"""
import json
import subprocess
import sys
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent
REPO = "altcraft-signals"
API = "https://api.github.com"


def sh(args, cwd=ROOT, check=True, capture=True):
    r = subprocess.run(args, cwd=str(cwd), capture_output=capture, text=True)
    if check and r.returncode != 0:
        raise RuntimeError("%s -> %s\n%s" % (" ".join(args), r.returncode, (r.stderr or "")[:800]))
    return r


def token():
    p = subprocess.run(["git", "credential", "fill"],
                       input="protocol=https\nhost=github.com\n\n",
                       capture_output=True, text=True, cwd=str(ROOT))
    for line in (p.stdout or "").splitlines():
        if line.startswith("password="):
            return line.split("=", 1)[1].strip()
    raise RuntimeError("не нашёл токен в git credential manager")


def api(method, path, tok, payload=None, ok=(200, 201, 204)):
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(API + path, data=data, method=method)
    req.add_header("Authorization", "Bearer " + tok)
    req.add_header("Accept", "application/vnd.github+json")
    req.add_header("User-Agent", "signals-publish")
    if data:
        req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            body = r.read().decode()
            return r.status, (json.loads(body) if body.strip() else {})
    except urllib.error.HTTPError as ex:
        body = ex.read().decode()
        try:
            parsed = json.loads(body)
        except Exception:
            parsed = {"raw": body[:400]}
        return ex.code, parsed


def main():
    msg = "update: %s" % datetime.now().strftime("%Y-%m-%d %H:%M")
    args = sys.argv[1:]
    if "--message" in args:
        msg = args[args.index("--message") + 1]

    build = subprocess.run([sys.executable, "build.py"] + (["--force"] if "--force" in args else []),
                           cwd=str(ROOT), text=True, capture_output=True)
    print(build.stdout.strip() or build.stderr.strip())
    if build.returncode != 0:
        print("сборка не прошла, публикация остановлена")
        return build.returncode

    tok = token()
    status, me = api("GET", "/user", tok)
    if status != 200:
        print("токен не принят: %s" % status)
        return 1
    owner = me["login"]

    status, _ = api("GET", "/repos/%s/%s" % (owner, REPO), tok)
    if status == 404:
        st, body = api("POST", "/user/repos", tok, {
            "name": REPO,
            "description": "Ежедневный отчёт по сигналам: кому писать, с каким заходом, первое касание",
            "public": True,
            "has_issues": False,
            "has_wiki": False,
        })
        print("репозиторий создан: %s" % (body.get("html_url") or st))
    elif status != 200:
        print("не смог проверить репозиторий: %s %s" % (status, body if isinstance(body, dict) else ""))
        return 1

    remote = "https://github.com/%s/%s.git" % (owner, REPO)
    has_origin = subprocess.run(["git", "remote"], cwd=str(ROOT), capture_output=True, text=True)
    if "origin" not in (has_origin.stdout or "").split():
        sh(["git", "remote", "add", "origin", remote])
    else:
        sh(["git", "remote", "set-url", "origin", remote])

    sh(["git", "add", "-A"])
    diff = subprocess.run(["git", "status", "--porcelain"], cwd=str(ROOT), capture_output=True, text=True)
    if (diff.stdout or "").strip():
        sh(["git", "-c", "user.name=Alexey Belokurov",
            "-c", "user.email=allybellybom@gmail.com", "commit", "-q", "-m", msg])
        print("коммит: %s" % msg)
    else:
        print("изменений нет, коммит не нужен")

    push = subprocess.run(["git", "push", "-q", "origin", "HEAD:main"],
                          cwd=str(ROOT), capture_output=True, text=True)
    if push.returncode != 0:
        print("пуш не прошёл:\n%s" % (push.stderr or "")[:800])
        return 1
    print("пуш: ок")

    st, body = api("GET", "/repos/%s/%s/pages" % (owner, REPO), tok)
    if st == 404:
        st2, body2 = api("POST", "/repos/%s/%s/pages" % (owner, REPO), tok,
                         {"source": {"branch": "main", "path": "/"}})
        print("Pages включён: %s" % (body2.get("html_url") or st2))
    else:
        print("Pages: %s" % (body.get("html_url") if isinstance(body, dict) else st))

    print("сайт: https://%s.github.io/%s/" % (owner.lower(), REPO))
    return 0


if __name__ == "__main__":
    sys.exit(main())
