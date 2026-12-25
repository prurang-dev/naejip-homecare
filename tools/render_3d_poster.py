#!/usr/bin/env python3
"""3D 페이지(static/.../3d/index.html)를 렌더해 본문·공유용 대표 그림(JPG)을 만든다.

사용 예(난방 분배기):
  python3 tools/render_3d_poster.py guides/one-room-heating-cold/3d/ static/guides/one-room-heating-cold/heating-3d.jpg \
      --main "?still&lite" --inset "?still&man" --cap "싱크대 하부장 안 분배기" --cap "위: 공급(빨간 메인 밸브)  아래: 환수(파란)"

- static/ 폴더를 잠깐 로컬 서버로 띄우고 Playwright(Chromium, 소프트웨어 WebGL)로 1200x750 @2x 렌더한다.
- --inset 이 있으면 그 장면(이름표 없이)을 오른쪽 위에 작은 확대 그림으로 붙이고 --cap 글자를 얹는다.
"""
import argparse, asyncio, os, socket, subprocess, sys, time
from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FONT = next((f for f in ['/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc',
                         '/usr/share/fonts/noto-cjk/NotoSansCJK-Bold.ttc',
                         '/usr/share/fonts/truetype/noto/NotoSansCJK-Bold.ttc'] if os.path.exists(f)), None)


def free_port():
    s = socket.socket(); s.bind(('127.0.0.1', 0)); p = s.getsockname()[1]; s.close(); return p


async def shoot(url, path, hide_labels=False):
    from playwright.async_api import async_playwright
    async with async_playwright() as p:
        b = await p.chromium.launch(args=['--use-gl=swiftshader', '--enable-webgl', '--ignore-gpu-blocklist'])
        pg = await b.new_page(viewport={'width': 760, 'height': 475}, device_scale_factor=2)
        await pg.route('**/*googletagmanager*', lambda r: r.abort())
        await pg.goto(url, wait_until='commit')
        await pg.wait_for_function('window.__ready===true', timeout=180000)
        await pg.wait_for_timeout(12000)  # 작은 화면으로 움직임을 끝까지 진행
        await pg.set_viewport_size({'width': 1200, 'height': 750})
        await pg.wait_for_timeout(6000)
        if hide_labels:
            await pg.add_style_tag(content='.big,.pin,.call,svg.leaders,.badge,.gauge{display:none!important}')
            await pg.wait_for_timeout(300)
        await pg.screenshot(path=path, timeout=180000)
        await b.close()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('page'); ap.add_argument('out')
    ap.add_argument('--main', default='?still'); ap.add_argument('--inset'); ap.add_argument('--cap', action='append', default=[])
    a = ap.parse_args()
    port = free_port()
    srv = subprocess.Popen([sys.executable, '-m', 'http.server', str(port), '--bind', '127.0.0.1'], cwd=os.path.join(ROOT, 'static'),
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        time.sleep(1)
        base = f'http://127.0.0.1:{port}/' + a.page.lstrip('/')
        tmp = '/tmp/_3d_main.png'; asyncio.run(shoot(base + a.main, tmp))
        im = Image.open(tmp).convert('RGB').resize((1200, 750), Image.LANCZOS)
        if a.inset:
            tmp2 = '/tmp/_3d_inset.png'; asyncio.run(shoot(base + a.inset, tmp2, hide_labels=True))
            mc = Image.open(tmp2).convert('RGB').resize((1200, 750), Image.LANCZOS).crop((60, 30, 1140, 720))
            iw = 470; ih = int(mc.height * iw / mc.width); ins = mc.resize((iw, ih), Image.LANCZOS)
            x, y = 1200 - iw - 24, 22
            d = ImageDraw.Draw(im); d.rounded_rectangle((x - 6, y - 6, x + iw + 6, y + ih + 6), 14, fill='white')
            im.paste(ins, (x, y))
            if a.cap and FONT:
                f = ImageFont.truetype(FONT, 20)
                for i, t in enumerate(a.cap):
                    tw = d.textlength(t, font=f); yy = y + ih - 42 * len(a.cap) + i * 38
                    dark = i == 0
                    d.rounded_rectangle((x + 10, yy, x + 30 + tw, yy + 32), 8, fill='#1F3D36' if dark else '#FFFFFF',
                                        outline=None if dark else '#1F3D36', width=2)
                    d.text((x + 20, yy + 2), t, font=f, fill='white' if dark else '#1F3D36')
        os.makedirs(os.path.dirname(os.path.join(ROOT, a.out)), exist_ok=True)
        im.save(os.path.join(ROOT, a.out), quality=86, optimize=True, progressive=True)
        print('저장:', a.out)
    finally:
        srv.terminate()


if __name__ == '__main__':
    main()
