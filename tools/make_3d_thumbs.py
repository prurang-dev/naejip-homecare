#!/usr/bin/env python3
"""3D 갤러리(/3d/) 정사각 썸네일: 이름표·버튼 없이 모형만 찍는다.
사용: python3 tools/make_3d_thumbs.py [id ...]   (비우면 썸네일이 없는 것만)  → static/guides/3d-gallery/<id>.jpg (900x900)
목록: data/models3d.json (shot = 찍을 주소 옵션, vw = 화면 폭, cx = 가로로 자를 위치 0~1)"""
import json, os, socket, subprocess, sys, time
from PIL import Image
from playwright.sync_api import sync_playwright
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'static/guides/3d-gallery'); os.makedirs(OUT, exist_ok=True)
items = json.load(open(os.path.join(ROOT, 'data/models3d.json'), encoding='utf-8'))['items']
want = sys.argv[1:] or [i['id'] for i in items if not os.path.exists(f"{OUT}/{i['id']}.jpg")]
s = socket.socket(); s.bind(('127.0.0.1', 0)); port = s.getsockname()[1]; s.close()
srv = subprocess.Popen([sys.executable, '-m', 'http.server', str(port), '--bind', '127.0.0.1'], cwd=os.path.join(ROOT, 'static'), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
try:
    time.sleep(1)
    with sync_playwright() as p:
        b = p.chromium.launch(args=['--use-gl=swiftshader', '--enable-webgl', '--ignore-gpu-blocklist'])
        for i in items:
            if i['id'] not in want: continue
            emb = 'embed' in i['shot']
            pg = b.new_page(viewport={'width': i.get('vw', 900), 'height': 1090 if emb else 900})
            pg.route('**/*googletagmanager*', lambda r: r.abort())
            pg.goto(f"http://127.0.0.1:{port}{i['page']}{i['shot']}&run", wait_until='commit')
            pg.wait_for_function('window.__ready===true', timeout=180000); pg.wait_for_timeout(9000)
            # 캔버스만 남기고 화면 위 글자·단추를 모두 숨김
            pg.evaluate("()=>{const c=document.querySelector('canvas');for(let e=c;e&&e!==document.body;e=e.parentElement)for(const s of e.parentElement.children)if(s!==e)s.style.setProperty('visibility','hidden','important');}")
            pg.wait_for_timeout(500)
            f = f"{OUT}/{i['id']}.jpg"; q = pg.evaluate("()=>{const r=document.querySelector('canvas').getBoundingClientRect();return {x:r.x,y:r.y,width:r.width,height:Math.min(r.height,innerHeight-r.y)}}"); pg.screenshot(path='/tmp/_g.png', clip=q, timeout=180000)
            im = Image.open('/tmp/_g.png').convert('RGB'); n = min(im.size); l, t = int((im.width - n) * i.get('cx', .5)), (im.height - n) // 2
            im.crop((l, t, l + n, t + n)).resize((900, 900), Image.LANCZOS).save(f, quality=86, optimize=True, progressive=True)
            print('저장', i['id'], im.size, flush=True); pg.close()
        b.close()
finally:
    srv.terminate()
