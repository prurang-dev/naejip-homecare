#!/usr/bin/env python3
"""static/favicon.svg 로 구글 검색 결과용 아이콘을 만든다(48의 배수 PNG + favicon.ico).
구글은 48px 배수 크기의 아이콘을 권장하고, 사이트 뿌리의 /favicon.ico 도 찾는다.
사용: python3 tools/make_favicons.py  (로고를 바꾼 뒤 한 번 실행)"""
import asyncio, os
from PIL import Image
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
S = os.path.join(ROOT, 'static')


async def render(svg, sizes):
    from playwright.async_api import async_playwright
    async with async_playwright() as p:
        b = await p.chromium.launch()
        for s in sizes:
            pg = await b.new_page(viewport={'width': s, 'height': s})
            await pg.set_content('<html><body style="margin:0;background:transparent">'
                                 + svg.replace('<svg ', f'<svg width="{s}" height="{s}" ', 1) + '</body></html>')
            await pg.screenshot(path=os.path.join(S, f'favicon-{s}.png'), omit_background=True)
        await b.close()


def main():
    svg = open(os.path.join(S, 'favicon.svg'), encoding='utf-8').read()
    asyncio.run(render(svg, [48, 96, 192]))
    Image.open(os.path.join(S, 'favicon-192.png')).convert('RGBA').save(os.path.join(S, 'favicon.ico'), sizes=[(16, 16), (32, 32), (48, 48)])
    print('만듦: favicon.ico, favicon-48.png, favicon-96.png, favicon-192.png')


if __name__ == '__main__':
    main()
