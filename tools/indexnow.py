#!/usr/bin/env python3
"""IndexNow ping for naezipcare.kr (Bing · Naver · Yandex · Seznam · Yep).

deploy.yml의 indexnow job에서 GitHub Pages 배포 직후 실행한다.
- 이번 push에서 바뀐 content/*.md 를 URL로 바꾼다.
    content/cases/<slug>.md   -> /case/<slug>/   (+ /case/, /)
    content/guides/<slug>.md  -> /guide/<slug>/  (+ /guide/)
    content/local/<slug>.md   -> /area/<slug>/   (+ /area/)
- 키 파일: data/indexnow_key.txt (사이트 루트의 <key>.txt 로 이미 공개 중)
- 새 URL이 라이브 sitemap에 나타나고 200을 줄 때까지 최대 WAIT_SECONDS 초 기다린다.

env: BEFORE_SHA, AFTER_SHA, SETTLE_SECONDS(기본 0), WAIT_SECONDS(기본 180)
"""
import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request

HOST = "naezipcare.kr"
ORIGIN = f"https://{HOST}"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KEY = open(os.path.join(ROOT, "data", "indexnow_key.txt"), encoding="utf-8").read().strip()
BEFORE = os.environ.get("BEFORE_SHA", "").strip()
AFTER = os.environ.get("AFTER_SHA", "HEAD").strip()
SETTLE = int(os.environ.get("SETTLE_SECONDS", "0"))
WAIT = int(os.environ.get("WAIT_SECONDS", "180"))
UA = {"User-Agent": "naezipcare-indexnow/1.0"}


def log(*a):
    print("[indexnow]", *a, flush=True)


def git(*args):
    try:
        return subprocess.run(["git", *args], capture_output=True, text=True, check=True).stdout.strip()
    except Exception:
        return ""


def http_get(url, timeout=20):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.status, r.read().decode("utf-8", "replace")


def file_to_urls(path):
    m = re.match(r"^content/(cases|guides|local)/([^/]+)\.md$", path)
    if not m:
        return []
    kind, slug = m.group(1), m.group(2)
    if slug.startswith(".") or slug.startswith("_"):
        return []
    if kind == "cases":
        return [f"/case/{slug}/", "/case/", "/"]
    if kind == "guides":
        return [f"/guide/{slug}/", "/guide/"]
    return [f"/area/{slug}/", "/area/"]


def changed_files():
    base = BEFORE
    if not base or set(base) == {"0"}:
        base = git("rev-parse", f"{AFTER}~1")
    if not base:
        return []
    out = git("diff", "--name-only", base, AFTER)
    return [x for x in out.splitlines() if x.strip()]


def live_sitemap():
    try:
        _, xml = http_get(f"{ORIGIN}/sitemap.xml")
        return set(re.findall(r"<loc>([^<]+)</loc>", xml))
    except Exception as e:
        log("sitemap fetch failed:", e)
        return set()


def is_live(url):
    try:
        status, _ = http_get(url)
        return 200 <= status < 300
    except Exception:
        return False


def main():
    # 0) 키 파일 확인
    try:
        status, body = http_get(f"{ORIGIN}/{KEY}.txt")
        if body.strip() != KEY:
            raise RuntimeError(f"key file mismatch ({status})")
    except Exception as e:
        raise SystemExit(f"[indexnow] key file check failed for {ORIGIN}/{KEY}.txt: {e}")

    # 1) 후보 URL
    candidates = set()
    for f in changed_files():
        candidates.update(file_to_urls(f))
    if not candidates:
        log("no changed content files in this push — nothing to submit")
        return
    log("candidates:", ", ".join(sorted(candidates)))

    # 2) 배포 반영 대기 (GitHub Pages 배포 job 다음에 돌므로 보통 즉시 반영)
    if SETTLE > 0:
        time.sleep(SETTLE)
    deadline = time.time() + WAIT
    ready, pending = [], sorted(candidates)
    while True:
        sm = live_sitemap()
        ready = [u for u in pending if (ORIGIN + u) in sm and is_live(ORIGIN + u)]
        pending = [u for u in pending if u not in ready]
        # 목록·홈(/)은 sitemap에 있음. 새 글이 아직 sitemap에 없으면 대기
        if not pending or time.time() > deadline:
            break
        log(f"waiting for {len(pending)} URL(s) to go live…")
        time.sleep(15)

    if not ready:
        log("none of the candidates are live yet — skipping this run")
        return

    # 3) IndexNow POST
    payload = json.dumps({
        "host": HOST,
        "key": KEY,
        "keyLocation": f"{ORIGIN}/{KEY}.txt",
        "urlList": [ORIGIN + u for u in ready],
    }).encode("utf-8")
    req = urllib.request.Request(
        "https://api.indexnow.org/indexnow",
        data=payload,
        headers={"Content-Type": "application/json; charset=utf-8", **UA},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            status, text = r.status, r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        status, text = e.code, e.read().decode("utf-8", "replace")
    log(f"POST api.indexnow.org -> HTTP {status} {text[:200]}")
    for u in ready:
        log("submitted:", ORIGIN + u)
    if status not in (200, 202):
        sys.exit(f"[indexnow] rejected: HTTP {status}")


if __name__ == "__main__":
    main()
