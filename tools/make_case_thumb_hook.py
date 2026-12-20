"""네이버 현장일지 썸네일 - 공감형 후킹 디자인(1080x1080). 2026-12-20 길남 요청: 제목은 공감형 후킹, 썸네일은 덜 차분하게.
사용: python3 tools/make_case_thumb_hook.py <A|B> <사진> <출력.jpg> <번호> <지역 키워드> "<후킹 질문>" "<제목 줄1|*강조*|줄2>" "<부제>"
예: python3 tools/make_case_thumb_hook.py A a.jpg out.jpg 37 "아산 누수탐지" "혹시 우리 집도?" "아랫집 천장이|*젖는다면*" "범인은 주방 바닥 속 온수배관"
A = 사진 위 노란 말풍선 + 굵은 외곽선 글자. B(기본) = 위 사진 / 아래 테라코타 판에 큰 글자, 말풍선·하단 띠 없음, hook은 "".
사진은 실제 현장 사진 그대로(AI로 바꾸지 않음). 숫자·장면은 현장 사실만."""
import base64, html, os, re, sys
from playwright.sync_api import sync_playwright
ROOT = os.path.join(os.path.dirname(__file__), '..')
LOGO = open(os.path.join(ROOT, 'static/logo.svg')).read()
F = "'Noto Sans CJK KR','Noto Sans KR',sans-serif"
style, img, out, no, kw, hook, title, sub = sys.argv[1:9]
Y = '#FFD43B'


def t(x, hi):
    return '<br>'.join(re.sub(r'\*(.+?)\*', rf'<span style="color:{hi}">\1</span>', html.escape(l)) for l in x.split('|'))


d = base64.b64encode(open(img, 'rb').read()).decode()
no = html.escape(no.lstrip('#'))
stroke = 'paint-order:stroke fill;-webkit-text-stroke:14px #111;'
foot = f'''<div style="position:absolute;left:0;right:0;bottom:0;height:104px;background:#111;display:flex;align-items:center;gap:18px;padding:0 56px">
<div style="width:64px;height:64px">{LOGO}</div><div style="font-size:40px;font-weight:900;color:#fff">내집홈케어</div>
<div style="font-size:32px;color:{Y};font-weight:800;margin-left:auto">배관무사 · 010-2877-5304</div></div>'''
badge = f'''<div style="position:absolute;left:56px;top:56px;display:flex;gap:12px;align-items:center">
<span style="background:#E03131;color:#fff;border-radius:12px;padding:8px 22px;font-size:40px;font-weight:900">작업일지 #{no}</span>
<span style="background:#fff;color:#111;border-radius:12px;padding:8px 22px;font-size:38px;font-weight:900">{html.escape(kw)}</span></div>'''
if style == 'A':
    body = f'''<div style="position:absolute;inset:0;background:url(data:image/jpeg;base64,{d}) 50% 50%/cover"></div>
<div style="position:absolute;inset:0;background:linear-gradient(180deg,rgba(0,0,0,.35) 0%,rgba(0,0,0,0) 25%,rgba(0,0,0,.15) 50%,rgba(0,0,0,.8) 88%)"></div>
{badge}
<div style="position:absolute;left:56px;bottom:520px;background:{Y};color:#111;font-size:64px;font-weight:900;padding:14px 34px;border-radius:40px;transform:rotate(-3deg);box-shadow:0 8px 0 #111">{html.escape(hook)}</div>
<div style="position:absolute;left:56px;right:56px;bottom:205px;font-size:122px;font-weight:900;line-height:1.12;color:#fff;{stroke}">{t(title, Y)}</div>
<div style="position:absolute;left:56px;right:56px;bottom:128px;font-size:42px;font-weight:800;color:#fff;text-shadow:0 2px 10px #000">{html.escape(sub)}</div>
{foot}'''
else:
    # B (2026-12-20 길남 확정): 위 사진 / 아래 테라코타 판. 말풍선·하단 띠(로고·전화) 없음.
    # 후킹 질문은 제목 안에 넣는다(예: "아랫집 천장이|젖는다면..|*문제는 우리 집?*"). hook 인자는 비워 둔다("").
    body = f'''<div style="position:absolute;left:0;right:0;top:0;height:520px;background:url(data:image/jpeg;base64,{d}) 50% 50%/cover"></div>
{badge}
<div style="position:absolute;left:0;right:0;top:520px;bottom:0;background:#A8472A"></div>
<div style="position:absolute;left:60px;right:60px;top:572px;font-size:100px;font-weight:900;line-height:1.14;color:#fff">{t(title, Y)}</div>
<div style="position:absolute;left:60px;right:60px;bottom:58px;font-size:40px;font-weight:800;color:#FBE3D6">{html.escape(sub)}</div>'''
h = f'<div style="width:1080px;height:1080px;position:relative;overflow:hidden;font-family:{F};letter-spacing:-.04em;word-break:keep-all">{body}</div>'
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(viewport={'width': 1080, 'height': 1080})
    pg.set_content(f'<html><body style="margin:0">{h}</body></html>'); pg.wait_for_timeout(300)
    pg.screenshot(path=out, type='jpeg', quality=88); b.close()
print('thumb', out)
