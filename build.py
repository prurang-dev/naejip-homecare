#!/usr/bin/env python3
"""의존성 없는 정적 사이트 빌더.

  python3 build.py                 # dist/ 에 사이트 생성
  BASE=/repo/ python3 build.py     # GitHub Pages 프로젝트 주소용
  SITE_URL=https://xxx.kr INDEX=1 python3 build.py   # 정식 도메인 + 검색 노출 허용

콘텐츠: content/cases/*.md (현장) · content/guides/*.md (설비 상식) · 업체 정보: data/business.json · 이미지/영상: static/
"""
import html, json, os, re, shutil, glob

ROOT = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(ROOT, 'dist')
BASE = os.environ.get('BASE', '/')
if not BASE.endswith('/'):
    BASE += '/'
SITE_URL = os.environ.get('SITE_URL', '').rstrip('/')
INDEX = os.environ.get('INDEX') == '1'   # 도메인 확정 전까지는 검색 노출 차지

B = json.load(open(os.path.join(ROOT, 'data/business.json'), encoding='utf-8'))
RV = json.load(open(os.path.join(ROOT, 'data/reviews.json'), encoding='utf-8'))
TEL = re.sub(r'[^0-9]', '', B['phone'])
import hashlib
CSS_VER = hashlib.md5(open(os.path.join(ROOT, 'static/assets/site.css'), 'rb').read()).hexdigest()[:8]
SMS = re.sub(r'[^0-9]', '', B['sms'])
KAKAO = B.get('kakao', '')

SERVICE = {'leak': '누수 탐지·공사', 'drain': '하수구·배관', 'inspect': '배관 점검'}
AREA = {'pyeongtaek': '평택', 'cheonan': '천안', 'cheonan-seobuk': '천안', 'suwon': '수원',
        'yongin': '용인', 'osan': '오산', 'hwaseong': '화성', 'seoul-gangnam': '서울 강남', 'anseong': '안성', 'asan': '아산'}


def u(path):
    """사이트 내부 경로에 BASE를 붙인다."""
    return BASE + path.lstrip('/')


_VM_PATH = os.path.join(ROOT, 'static/v/manifest.json')
VMAN = json.load(open(_VM_PATH, encoding='utf-8')) if os.path.exists(_VM_PATH) else {}


def pic(src, alt='', sizes='100vw', lazy=True, cls='', priority=False):
    """사진 태그. tools/make_variants.py 가 만든 WebP(640·1200)가 있으면 <picture>로 먼저 내보내고,
    원본 크기를 width/height 로 넣어 화면 밀림을 막는다."""
    rel = src.lstrip('/')
    m = VMAN.get(rel)
    attrs = f' class="{cls}"' if cls else ''
    attrs += ' loading="lazy"' if lazy else ''
    attrs += ' fetchpriority="high"' if priority else ''
    if m:
        attrs += f' width="{m["w"]}" height="{m["h"]}"'
    img = f'<img src="{u(src)}" alt="{esc(alt)}"{attrs} decoding="async">'
    if not m:
        return img
    stem = os.path.splitext(rel)[0]
    srcset = ', '.join(f'{u("v/" + stem + "-" + str(w) + ".webp")} {w}w' for w in m['v'])
    return f'<picture><source type="image/webp" srcset="{srcset}" sizes="{sizes}">{img}</picture>'


def esc(s):
    return html.escape(str(s), quote=True)


# ---------------- frontmatter / markdown ----------------
def parse_md(path):
    raw = open(path, encoding='utf-8').read()
    _, fm, body = raw.split('---', 2)
    meta, images, cur = {}, [], None
    for line in fm.strip('\n').split('\n'):
        line = re.sub(r'\s+#.*$', '', line)
        if not line.strip():
            continue
        if line.startswith('  - src:'):
            cur = {'src': line.split(':', 1)[1].strip()}
            images.append(cur)
        elif line.startswith('    alt:') and cur is not None:
            cur['alt'] = line.split(':', 1)[1].strip()
        elif re.match(r'^[a-z_]+:', line):
            k, v = line.split(':', 1)
            v = v.strip()
            if v.startswith('"') and v.endswith('"'):
                v = v[1:-1]
            meta[k] = v
    meta['images'] = images
    meta['body'] = body.strip()
    meta['slug'] = os.path.splitext(os.path.basename(path))[0]
    return meta


def inline(s):
    s = esc(s)
    s = re.sub(r'\[([^\]]+)\]\(((?:https?://|/)[^)\s]+)\)', r'<a href="\2">\1</a>', s)
    return re.sub(r'\*\*(.+?)\*\*', r'<strong>\1</strong>', s)


def md_to_html(md):
    out = []
    h2n = 0
    for block in re.split(r'\n\s*\n', md.strip()):
        lines = block.strip().split('\n')
        first = lines[0]
        m = re.match(r'^!\[(.*?)\]\((.+?)\)$', first)
        if m and len(lines) <= 2:
            cap = inline(lines[1]) if len(lines) == 2 else esc(m.group(1))
            out.append(f'<figure class="fig">{pic(m.group(2), m.group(1), '(min-width: 760px) 720px, 100vw')}'
                       f'<figcaption>{cap}</figcaption></figure>')
            continue
        if first.startswith('### '):
            out.append(f'<h3>{inline(first[4:])}</h3>')
            if len(lines) > 1:
                out.append('<p>' + '<br>'.join(inline(l) for l in lines[1:]) + '</p>')
        elif first.startswith('## '):
            h2n += 1
            out.append(f'<h2 id="s{h2n}">{inline(first[3:])}</h2>')
            if len(lines) > 1:
                out.append('<p>' + '<br>'.join(inline(l) for l in lines[1:]) + '</p>')
        elif all(re.match(r'^\d+\. ', l) for l in lines):
            out.append('<ol>' + ''.join(f'<li>{inline(re.sub(r"^\d+\. ", "", l))}</li>' for l in lines) + '</ol>')
        elif all(l.startswith('- ') for l in lines):
            out.append('<ul>' + ''.join(f'<li>{inline(l[2:])}</li>' for l in lines) + '</ul>')
        else:
            out.append('<p>' + '<br>'.join(inline(l) for l in lines) + '</p>')
    return '\n'.join(out)


def case_date(c):
    d = c.get('date', '')
    parts = [p for p in d.split('-') if p]
    return '.'.join(parts)


def case_place(c):
    area = AREA.get(c.get('area', ''), '')
    dong = c.get('dong', '')
    return area if (not dong or dong == area) else f'{area} {dong}'


def sort_key(c):
    d = c.get('date', '')
    parts = [p for p in d.split('-') if p] + ['00', '00']
    return '-'.join(parts[:3])


CASES = sorted([parse_md(p) for p in glob.glob(os.path.join(ROOT, 'content/cases/*.md'))],
               key=sort_key, reverse=True)
BY_SLUG = {c['slug']: c for c in CASES}
LOCALS = sorted([parse_md(p) for p in glob.glob(os.path.join(ROOT, 'content/local/*.md'))], key=lambda x: x.get('order', 99))
GUIDES = sorted([parse_md(p) for p in glob.glob(os.path.join(ROOT, 'content/guides/*.md'))],
                key=sort_key, reverse=True)
GUIDE_CAT = {'leak': '누수', 'drain': '하수구·막힘', 'pipe': '배관', 'heating': '난방·보일러배관',
             'bath': '욕실·방수', 'season': '계절 관리', 'cost': '비용·책임'}
# 시사성 글 표시(2026-11-26 길남): frontmatter issue: <기사 날짜> 가 있으면 '오늘의 설비 이슈' 배지와 목록 칸
ISSUE_LABEL = '오늘의 설비 이슈'
ISSUES = [g for g in GUIDES if g.get('issue')]
# 3D 모형 갤러리(2026-12-25 길남): 목록은 data/models3d.json, 썸네일은 tools/make_3d_thumbs.py
M3 = json.load(open(os.path.join(ROOT, 'data/models3d.json'), encoding='utf-8'))
M3_CAT, M3D = M3['cats'], M3['items']
_miss = [g['slug'] for g in GUIDES if g.get('model_page') and g['model_page'] not in {m['page'] for m in M3D}]
if _miss:
    raise SystemExit('3D 갤러리 목록(data/models3d.json)에 빠진 모형: ' + ', '.join(_miss))


def news_card(g):
    # 이슈 글 맨 위 기사 카드: 매체·날짜·제목 + 원문 링크(기사 사진은 저작권 때문에 쓰지 않음)
    if not (g.get('issue') and g.get('issue_url') and g.get('issue_title')):
        return ''
    src = ' · '.join(x for x in [g.get('issue_source', ''), g.get('issue', '').replace('-', '.')] if x)
    return (f'<a class="news-card" href="{esc(g["issue_url"])}" target="_blank" rel="noopener nofollow">'
            f'<span class="news-k">이 글의 계기가 된 기사</span><span class="news-t">{esc(g["issue_title"])}</span>'
            f'<span class="news-s">{esc(src)} · 원문 보기 ↗</span></a>')


def guide_tags(g):
    cat = f'<span class="tag">{esc(GUIDE_CAT.get(g.get("category"), "설비 상식"))}</span>'
    return (f'<span class="tag issue">{ISSUE_LABEL}</span>' + cat) if g.get('issue') else cat


# ---------------- icons ----------------
def icon(name, size=22):
    paths = {
        'phone': '<path d="M22 16.9v3a2 2 0 0 1-2.2 2 19.8 19.8 0 0 1-8.6-3.1 19.5 19.5 0 0 1-6-6A19.8 19.8 0 0 1 2.1 4.2 2 2 0 0 1 4.1 2h3a2 2 0 0 1 2 1.7c.1.9.4 1.8.7 2.7a2 2 0 0 1-.5 2.1L8 9.8a16 16 0 0 0 6 6l1.3-1.3a2 2 0 0 1 2.1-.4c.9.3 1.8.6 2.7.7a2 2 0 0 1 1.7 2z"/>',
        'msg': '<path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/>',
        'talk': '<path fill="currentColor" stroke="none" d="M12 3.5c-5 0-9 3.2-9 7.1 0 2.5 1.6 4.7 4.1 5.9l-.9 3.4c-.1.3.3.6.6.4l4-2.7c.4 0 .8.1 1.2.1 5 0 9-3.2 9-7.1S17 3.5 12 3.5z"/>',
        'check': '<path d="M20 6 9 17l-5-5"/>',
        'arrow': '<path d="M5 12h14M13 6l6 6-6 6"/>',
        'pin': '<path d="M12 22s7-6.2 7-12a7 7 0 0 0-14 0c0 5.8 7 12 7 12z"/><circle cx="12" cy="10" r="2.5"/>',
        'drop': '<path d="M12 3c3 4.5 6 7.8 6 11a6 6 0 0 1-12 0c0-3.2 3-6.5 6-11z"/>',
        'drain': '<circle cx="12" cy="12" r="9"/><path d="M8.5 7.5v9M12 6v12M15.5 7.5v9"/>',
        'toilet': '<path d="M6 3h6v7H6zM4 10h16a7 7 0 0 1-7 7h-2l1 4H8l1-4.4"/>',
        'ceiling': '<path d="M3 5h18M7 9v2M12 9v5M17 9v3"/><path d="M12 17c1 1.3 1.5 2.2 1.5 3a1.5 1.5 0 0 1-3 0c0-.8.5-1.7 1.5-3z"/>',
        'floor': '<path d="M3 19h18M6 15c1.2-1.5 2.4-1.5 3.6 0s2.4 1.5 3.6 0 2.4-1.5 3.6 0"/><path d="M12 4v7M9 8l3 3 3-3"/>',
        'won': '<path d="M4 7l3 10 3-8 2 0 3 8 3-10M3 11h18M3 14h18"/>',
        'clock': '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
        'camera': '<path d="M4 7h3l2-3h6l2 3h3v12H4z"/><circle cx="12" cy="13" r="3.5"/>',
        'shield': '<path d="M12 3l8 3v6c0 5-3.5 8-8 9-4.5-1-8-4-8-9V6z"/><path d="m9 12 2 2 4-4"/>',
    }
    return (f'<svg width="{size}" height="{size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
            f'stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">{paths[name]}</svg>')


# ---------------- layout ----------------
def ld_website():
    d = {'@context': 'https://schema.org', '@type': 'WebSite', 'name': B['name'],
         'alternateName': ['내집 홈케어', 'naezipcare', '평택 내집홈케어'], 'url': (SITE_URL or '') + '/'}
    return '<script type="application/ld+json">' + json.dumps(d, ensure_ascii=False) + '</script>'


def ld_business():
    d = {
        '@context': 'https://schema.org', '@type': 'Plumber',
        'name': B['name'], 'telephone': B['phone'],
        'areaServed': [{'@type': 'City', 'name': a} for a in B['areas'] + B['areas_more']],
        'description': f"{B['region']} {'·'.join(B['areas'])} {B['tagline']}",
    }
    if SITE_URL:
        d['url'] = SITE_URL + BASE
    if not B['address'].startswith('['):
        d['address'] = B['address']
    same = [x for x in [RV.get('google_profile_url'), RV.get('naver_place_url'), B.get('naver_blog')] if x]
    if same:
        d['sameAs'] = same
    d['openingHours'] = 'Mo-Su 00:00-23:59'
    return json.dumps(d, ensure_ascii=False)


def og_ver(rel):
    """공유 이미지 주소 끝에 내용 해시를 붙인다. 카톡·페이스북 등은 같은 주소의 이미지를 오래 캐시하므로,
    그림을 다시 만들면 주소가 바뀌어 새 그림을 가져가게 한다(2026-12-02, 색 개편 뒤 카톡에 옛 그림이 남던 문제)."""
    f = os.path.join(ROOT, 'static', rel.lstrip('/'))
    try:
        return '?v=' + hashlib.md5(open(f, 'rb').read()).hexdigest()[:8]
    except OSError:
        return ''


def page(title, desc, path, body, og_image=None, body_cls=''):
    canonical = (SITE_URL + u(path)) if SITE_URL else ''
    robots = 'index,follow' if INDEX else 'noindex,nofollow'
    og_image = og_image or 'og/default.jpg'
    og = (f'<meta property="og:image" content="{esc((SITE_URL or "") + u(og_image) + og_ver(og_image))}">'
          '<meta property="og:image:width" content="1200"><meta property="og:image:height" content="630">'
          f'<meta property="og:url" content="{esc(canonical)}">')
    canon = f'<link rel="canonical" href="{esc(canonical)}">' if canonical else ''
    rss_link = (f'<link rel="alternate" type="application/rss+xml" title="{esc(B["name"])} RSS" href="{esc(SITE_URL + u("rss.xml"))}">') if SITE_URL else ''
    guide_nav = f'<a href="{u("guide/")}">설비 상식</a>' if GUIDES else ''
    area_nav = f'<a href="{u("area/")}">지역 안내</a>' if LOCALS else ''
    m3_nav = f'<a href="{u("3d/")}">3D 모형</a>'
    return f'''<!doctype html>
<html lang="ko">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>{esc(title)}</title>
<meta name="description" content="{esc(desc)}">
<meta name="robots" content="{robots}">
{canon}
{rss_link}
{(f'<link rel="alternate" hreflang="ko" href="{esc(SITE_URL + u(""))}"><link rel="alternate" hreflang="en" href="{esc(SITE_URL + u("en/"))}"><link rel="alternate" hreflang="x-default" href="{esc(SITE_URL + u(""))}">') if SITE_URL and path == '' else ''}
<meta property="og:type" content="website">
<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(desc)}">
{og}
<meta property="og:site_name" content="{esc(B['name'])}">
<meta name="twitter:card" content="summary_large_image">
<meta name="naver-site-verification" content="513c391f367bddbff12bcc71363935d685d76473">
<meta name="theme-color" content="#1F3D36">
<link rel="icon" href="{u('favicon.ico')}" sizes="48x48"><link rel="icon" href="{u('favicon-96.png')}" type="image/png" sizes="96x96"><link rel="icon" href="{u('favicon-192.png')}" type="image/png" sizes="192x192"><link rel="icon" href="{u('favicon.svg')}" type="image/svg+xml">
<link rel="apple-touch-icon" href="{u('apple-touch-icon.png')}">
<link rel="preconnect" href="https://cdn.jsdelivr.net" crossorigin>
<link rel="preload" as="style" href="https://cdn.jsdelivr.net/gh/orioncactus/pretendard@v1.3.9/dist/web/variable/pretendardvariable-dynamic-subset.min.css">
<link rel="stylesheet" href="https://cdn.jsdelivr.net/gh/orioncactus/pretendard@v1.3.9/dist/web/variable/pretendardvariable-dynamic-subset.min.css" media="print" onload="this.media='all'">
<noscript><link rel="stylesheet" href="https://cdn.jsdelivr.net/gh/orioncactus/pretendard@v1.3.9/dist/web/variable/pretendardvariable-dynamic-subset.min.css"></noscript>
<link rel="stylesheet" href="{u('assets/site.css')}?v={CSS_VER}">
{(f'<script async src="https://www.googletagmanager.com/gtag/js?id={B["ga4_id"]}"></script><script>window.dataLayer=window.dataLayer||[];function gtag(){{dataLayer.push(arguments)}}gtag("js",new Date());gtag("config","{B["ga4_id"]}");document.addEventListener("click",function(e){{var a=e.target.closest&&e.target.closest("a[href^=\'tel:\'],a[href^=\'sms:\'],a[href*=\'open.kakao.com\']");if(a){{gtag("event",a.href.indexOf("tel:")===0?"phone_click":(a.href.indexOf("kakao")>0?"kakao_click":"sms_click"),{{link_location:(a.className||"link"),page_path:location.pathname}});}}}});</script>') if B.get('ga4_id') and INDEX else ''}
<script type="application/ld+json">{ld_business()}</script>
{ld_website() if path == '' else ''}
</head>
<body{(' class="' + ' '.join(x for x in ['reading' if path.startswith('guide/') and path != 'guide/' else '', body_cls] if x) + '"') if (body_cls or (path.startswith('guide/') and path != 'guide/')) else ''}>
<a class="skip" href="#main">본문으로 건너뛰기</a>
<header class="top">
  <div class="wrap top-in">
    <a class="logo" href="{u('')}"><img class="logo-mark" src="{u('logo-120.webp')}" alt="" width="40" height="40"><span class="logo-text">{esc(B['name'])}<span>{esc(B['tagline'])}</span></span></a>
    <nav class="nav" aria-label="주 메뉴">
      <a href="{u('')}#symptoms">증상별 상담</a>
      <a href="{u('selfcheck/')}">1분 자가진단</a>
      <a href="{u('')}#equipment">탐지 장비</a>
      <a href="{u('case/')}">시공 사례</a>
      {guide_nav}
      {m3_nav}
      {area_nav}
    </nav>
    <a class="lang-sw" href="{u('en/')}" hreflang="en" lang="en" aria-label="EN, English version">EN</a>
    <a class="top-call" href="tel:{TEL}" aria-label="전화 상담 {esc(B['phone'])}">{icon('phone', 18)}<span>{esc(B['phone'])}</span></a>
    <details class="mnav">
      <summary aria-label="메뉴 열기"><span class="mnav-bars" aria-hidden="true"><i></i><i></i><i></i></span></summary>
      <nav class="mnav-panel" aria-label="모바일 메뉴">
        <a href="{u('')}#symptoms">증상별 상담</a>
        <a href="{u('selfcheck/')}">우리 집 누수 1분 자가진단</a>
        <a href="{u('')}#principles">현장 원칙</a>
        <a href="{u('')}#equipment">탐지 장비</a>
        <a href="{u('case/')}">시공 사례<span class="mnav-n">{len(CASES)}</span></a>
        {guide_nav.replace('</a>', f'<span class="mnav-n">{len(GUIDES)}</span></a>')}
        {m3_nav.replace('</a>', f'<span class="mnav-n">{len(M3D)}</span></a>')}
        {area_nav.replace('</a>', f'<span class="mnav-n">{len(LOCALS)}</span></a>')}
        <a href="{u('')}#area">출동 지역</a>
        <a href="{u('')}#faq">자주 묻는 질문</a>
      </nav>
    </details>
  </div>
</header>
<div class="lb" hidden><button class="lb-x" aria-label="닫기">×</button><button class="lb-p" aria-label="이전">‹</button><img alt=""><button class="lb-n" aria-label="다음">›</button><p class="lb-c"></p></div>
<script>document.addEventListener('DOMContentLoaded',function(){{var imgs=[].slice.call(document.querySelectorAll('.gallery img,.prose .fig img')),lb=document.querySelector('.lb'),li=lb.querySelector('img'),lc=lb.querySelector('.lb-c'),k=0;
function show(i){{k=(i+imgs.length)%imgs.length;li.src=imgs[k].currentSrc||imgs[k].src;lc.textContent=imgs[k].alt||'';lb.hidden=false;document.body.style.overflow='hidden';if(window.gtag)gtag('event','photo_view',{{page_path:location.pathname}})}}
function hide(){{lb.hidden=true;document.body.style.overflow=''}}
imgs.forEach(function(im,i){{im.style.cursor='zoom-in';im.addEventListener('click',function(){{show(i)}})}});
lb.querySelector('.lb-x').onclick=hide;lb.querySelector('.lb-p').onclick=function(e){{e.stopPropagation();show(k-1)}};lb.querySelector('.lb-n').onclick=function(e){{e.stopPropagation();show(k+1)}};
lb.addEventListener('click',function(e){{if(e.target===lb)hide()}});document.addEventListener('keydown',function(e){{if(lb.hidden)return;if(e.key==='Escape')hide();if(e.key==='ArrowLeft')show(k-1);if(e.key==='ArrowRight')show(k+1)}});
var sx=0;lb.addEventListener('touchstart',function(e){{sx=e.touches[0].clientX}},{{passive:true}});lb.addEventListener('touchend',function(e){{var d=e.changedTouches[0].clientX-sx;if(Math.abs(d)>40)show(k+(d<0?1:-1))}});
document.querySelectorAll('.vwrap').forEach(function(w){{var v=w.querySelector('video'),b=w.querySelector('.vplay');b.addEventListener('click',function(){{b.hidden=true;v.controls=true;v.play();if(window.gtag)gtag('event','video_play',{{page_path:location.pathname}})}});v.addEventListener('play',function(){{b.hidden=true}})}});
if(document.body.classList.contains('reading')){{var ly=0,dk=document.querySelector('.dock');if(dk)window.addEventListener('scroll',function(){{var y=scrollY,h=document.documentElement;var nearEnd=y+innerHeight>h.scrollHeight-900;dk.classList.toggle('dock-hide',y>ly&&y>200&&!nearEnd);ly=y}},{{passive:true}})}}
var rb=document.querySelector('.readbar i');if(rb)window.addEventListener('scroll',function(){{var h=document.documentElement;rb.style.width=Math.min(100,h.scrollTop/(h.scrollHeight-h.clientHeight)*100)+'%'}},{{passive:true}});
document.querySelectorAll('.selfcheck').forEach(function(b){{var n=+b.dataset.n,r=b.querySelector('.sc-r'),c=b.querySelector('.sc-cta');b.addEventListener('change',function(){{var m=b.querySelectorAll('input:checked').length;
r.textContent=m===0?'해당하는 항목을 눌러 보세요.':(m>=n?m+'개 해당 — 점검이 필요한 상태일 수 있어요. 사진을 문자로 보내 주시면 먼저 봐 드립니다.':m+'개 해당 — 아래 내용을 읽어 보시고, 증상이 계속되면 상담하세요.');c.hidden=m<n;if(m===n&&window.gtag)gtag('event','selfcheck_done',{{page_path:location.pathname}})}})}});
}});</script>
<script>document.querySelectorAll('.mnav-panel a').forEach(function(a){{a.addEventListener('click',function(){{a.closest('details').removeAttribute('open')}})}})</script>
<main id="main">
{body}
</main>
<footer class="foot">
  <div class="wrap">
    <p class="foot-name"><img src="{u('logo-120.webp')}" alt="" width="28" height="28">{esc(B['name'])}</p>
    <p>{' · '.join(x for x in [('대표 ' + esc(B['owner'])) if not B['owner'].startswith('[') else '', '사업자등록번호 ' + esc(B['biz_no'])] if x)}</p>
    <p>{(esc(B['address']) + ' · ') if not B['address'].startswith('[') else ''}전화 <a href="tel:{TEL}">{esc(B['phone'])}</a></p>
    <p>출동 지역: {esc(B['region'])} ({esc(' · '.join(B['areas']))} 외 {esc(' · '.join(B['areas_more']))})</p>
    {('<p>지역 안내: ' + ' · '.join(f'<a href="{u("area/" + l["slug"] + "/")}">{esc(l["title"])}</a>' for l in LOCALS) + '</p>') if LOCALS else ''}
    <p class="foot-small">© {esc(B['name'])}</p>
  </div>
</footer>
<div class="dock" role="region" aria-label="빠른 연락">
  <a class="dock-call" href="tel:{TEL}">{icon('phone', 20)}<span class="b-col"><small>24시간 전화</small><b>{esc(B['phone'])}</b></span></a>
  {('<a class="dock-kakao" href="' + esc(KAKAO) + '" target="_blank" rel="noopener">' + icon('talk', 22) + '<span>카톡</span></a>') if KAKAO else ''}
  <a class="dock-sms" href="sms:{SMS}">{icon('camera', 21)}<span>문자</span></a>
</div>
<script>(function(){{var c=document.querySelector('.hx-cta'),d=document.querySelector('.dock');if(!c||!d||!('IntersectionObserver' in window))return;new IntersectionObserver(function(e){{d.classList.toggle('dock-away',e[0].isIntersecting)}},{{rootMargin:'0px 0px -90px 0px'}}).observe(c)}})()</script>
</body>
</html>
'''


def alt_contacts(dark=False):
    """카톡 상담 + 사진 문자 (전화 버튼 아래 보조 줄)"""
    k = (f'<a class="btn btn-kakao" href="{esc(KAKAO)}" target="_blank" rel="noopener">{icon("talk", 20)}<span>카카오톡 상담</span></a>') if KAKAO else ''
    m = f'<a class="btn {"btn-line-dark" if dark else "btn-line"}" href="sms:{SMS}">{icon("camera", 19)}<span>사진 문자 보내기</span></a>'
    return f'<div class="alt-row">{k}{m}</div>'


def call_block(title, sub):
    return f'''<div class="cta">
  <div>
    <p class="cta-title">{title}</p>
    <p class="cta-sub">{sub}</p>
  </div>
  <div class="cta-actions">
    <p class="cta-cost">{COST_NOTE}</p>
    <a class="btn btn-call btn-lg" href="tel:{TEL}">{icon('phone', 22)}<span class="b-col"><small>24시간 전화 상담</small><span>{esc(B['phone'])}</span></span></a>
    {alt_contacts(True)}
  </div>
</div>'''


COST_NOTE = '비용은 현장을 확인하고 작업 전에 먼저 설명드립니다.'   # 금액·출장비는 쓰지 않는다(2026-12-03 길남)
STAMP_DAYS = 92   # 사진 위 날짜는 최근 3개월 안의 현장만(2026-11-25 길남)


def stamp_date(c):
    parts = [x for x in str(c.get('date', '')).split('-') if x]
    if len(parts) >= 3:
        import datetime
        kst = datetime.timezone(datetime.timedelta(hours=9))
        try:
            d = datetime.date(int(parts[0]), int(parts[1]), int(parts[2]))
        except ValueError:
            return ''
        if (datetime.datetime.now(kst).date() - d).days > STAMP_DAYS:
            return ''
        return f"{int(parts[1])}.{int(parts[2]):02d}"
    if len(parts) == 2:
        return ''
    return ''


def stamp(c, sub=''):
    """사진 위 현장 기록 표시: 작업한 날짜 + 동네(+ 한 줄)."""
    d = stamp_date(c)
    return (f'<span class="stamp{"" if d else " stamp-nodate"}">{f"<b>{esc(d)}</b>" if d else ""}<span>{esc(case_place(c))}</span>'
            f'{f"<i>{esc(sub)}</i>" if sub else ""}</span>')


def case_card(c, small=False, first=False):
    cover = c.get('cover') or (c['images'][0]['src'] if c['images'] else '')
    return f'''<a class="case-card" data-s="{esc(c.get('service', ''))}" data-a="{esc(AREA.get(c.get('area'), ''))}" href="{u('case/' + c['slug'] + '/')}">
  <span class="case-img">{pic(cover, '', '(min-width: 1000px) 360px, (min-width: 640px) 50vw, 150px', lazy=not first, priority=first)}{stamp(c)}</span>
  <span class="case-meta"><span class="tag">{esc(SERVICE.get(c.get('service'), ''))}</span><span>{esc(c.get('building', ''))}</span></span>
  <span class="case-title">{esc(c['title'])}</span>
</a>'''


# ---------------- home ----------------
def home():
    # ===== 2026-12 개편: 스토어형 구조(길남 확정) =====
    def guide_square(g):
        """정사각 카드용 그림: 설비 상식 썸네일(1080 정사각, 제목이 크게 들어감). 없으면 대표 그림."""
        th = f'/guides/{g["slug"]}/thumb.jpg'
        return th if os.path.exists(os.path.join(ROOT, 'static', th.lstrip('/'))) else g.get('cover', '')

    def gcard(g, tag=None):
        return (f'<li><a class="st-card st-prod" href="{u("guide/" + g["slug"] + "/")}">'
                f'<span class="st-p-img">{pic(guide_square(g), "", "(min-width: 734px) 230px, 200px")}</span>'
                f'<span class="st-p-tag">{esc(tag or GUIDE_CAT.get(g.get("category"), "설비 상식"))}</span>'
                f'<span class="st-p-t">{esc(g["title"])}</span><span class="st-go" aria-hidden="true">›</span></a></li>')

    def band(cls, t, s, dark=False):
        return (f'<section class="st-max st-px" style="margin-top:40px"><div class="st-band{" st-band-dark" if dark else ""}">'
                f'<p class="st-band-t">{t}<span>{s}</span></p><div class="st-band-a">'
                f'<a class="c {cls}-call" href="tel:{TEL}">{icon("phone", 18)}전화 상담</a>'
                f'<a class="m {cls}-sms" href="sms:{SMS}">{icon("camera", 18)}사진 문자 보내기</a></div></div></section>')

    paddles = ('<div class="st-paddles st-px"><button type="button" class="st-paddle" data-dir="-1" aria-label="이전">‹</button>'
               '<button type="button" class="st-paddle" data-dir="1" aria-label="다음">›</button></div>')
    G = {g['slug']: g for g in GUIDES}
    sym = [('천장 누수', 'downstairs-leak-responsibility', '/guides/condensation-or-leak-wall-stain/condensation-real-suwon-ceiling.jpg'),
           ('바닥에 물', 'floor-water-rising-cause', '/guides/floor-water-rising-cause/floor-real-anseong.jpg'),
           ('싱크대 막힘', 'sink-clog-grease-prevention', '/cases/2026-02-cheonan-sink-drain-scaling/sink-cabinet-inspection.jpg'),
           ('변기 막힘', 'toilet-clog-diy', '/guides/toilet-base-leak/toilet-real-flange.jpg'),
           ('수도요금 폭탄', 'water-bill-spike-leak', '/guides/water-bill-spike-leak/bill-real-pyeongtaek-meters.jpg'),
           ('하수구 냄새', 'bathroom-drain-smell', '/guides/bathroom-drain-smell/bath-real-drain-gap.jpg'),
           ('동파', 'pipe-freeze-prevention', '/guides/pipe-freeze-prevention/freeze-real-burst.jpg'),
           ('난방 이상', 'heating-pipe-leak-signs', '/guides/heating-pipe-leak-signs/heating-real-wet-floor.jpg')]
    cats_html = ''.join(f'<li><a class="st-cat" href="{u("guide/" + s + "/")}"><span class="st-cat-img">{pic(img, "", "120px")}</span><b>{esc(n)}</b></a></li>'
                        for n, s, img in sym if s in G)
    case_cards = []
    for i, c in enumerate(CASES[:6]):
        d = stamp_date(c)
        where = case_place(c) + (' ' + c['building'] if c.get('building') else '')
        lab = ' · '.join(x for x in [d, where, SERVICE.get(c.get('service'), '')] if x)
        case_cards.append(f'<li><a class="st-card st-big st-photo" href="{u("case/" + c["slug"] + "/")}">'
                          f'{pic(c.get("cover") or "", case_place(c) + " 실제 현장 사진", "(min-width: 734px) 400px, 300px", lazy=i > 1)}'
                          f'<span class="st-ov"><span class="st-lab">{esc(lab)}</span><span class="st-ct">{esc(c["title"])}</span></span></a></li>')
    case_cards.append(f'<li><a class="st-card st-big st-pad" href="{u("case/")}"><span class="st-lab" style="color:var(--sub)">현장 사례</span>'
                      f'<span class="st-ct" style="color:var(--navy)">다녀온 현장<br>{len(CASES)}곳 모두 보기</span>'
                      f'<span class="st-cd" style="color:var(--muted)">누수 · 하수구 · 난방 배관, 작업 전후 사진과 원인을 그대로 적었습니다.</span>'
                      f'<span class="st-go" aria-hidden="true">›</span></a></li>')
    equip = [('가압 테스트', '배관에 압력을 걸어 어느 배관이 새는지 숫자로 확인합니다.', '2026-11-03-cheonan-buldang-villa-hotwater-leak'),
             ('수소가스 누수탐지', '바닥 속 새는 지점을 가스 농도로 좁혀, 필요한 자리만 엽니다.', '2026-11-songtan-villa-floor-heating-leak'),
             ('열화상 카메라', '바닥을 뜯지 않고 난방 배관의 흐름과 이상 여부를 봅니다.', '2026-10-godeok-villa-heating-thermal-check'),
             ('관로탐지기', '도면 없는 건물에서도 하수구 배관이 지나가는 길을 찾습니다.', '2026-11-yeoksam-stairs-drain-locating'),
             ('담수·색소 테스트', '방수 문제인지 하수관 문제인지, 색으로 원인을 가립니다.', '2026-11-yeoksam-villa-bathroom-dye-test')]
    eq_html = ''.join(f'<li><a class="st-card st-prod" href="{u("case/" + s + "/")}"><span class="st-p-img">{pic(BY_SLUG[s]["cover"], n + " 실제 사용 현장", "(min-width: 734px) 230px, 200px")}</span>'
                      f'<span class="st-p-tag">탐지 장비</span><span class="st-p-t">{esc(n)}</span><span class="st-p-d">{esc(d)}</span><span class="st-go" aria-hidden="true">›</span></a></li>'
                      for n, d, s in equip if s in BY_SLUG)
    winter = [g for g in GUIDES if g.get('category') == 'season'][:5]
    more = [G[s] for s in ['bathroom-drain-smell', 'toilet-base-leak', 'sewer-backflow-causes', 'heating-pipe-leak-signs'] if s in G]
    valve = G.get('main-water-valve-shutoff')
    steps = [('전화·문자 상담', '증상을 말씀해 주세요. 사진을 보내 주시면 더 정확합니다.'),
             ('방문해서 원인 확인', '장비로 새는 곳, 막힌 곳을 먼저 찾습니다.'),
             ('설명드리고 작업', '확인한 원인과 작업 범위, 비용을 말씀드린 뒤 시작합니다.'),
             ('사진·영상으로 결과 공유', '작업 전후를 사진과 영상으로 보여 드립니다.')]
    steps_html = ''.join(f'<li><i>{n}</i><span><b>{esc(t)}</b><span>{esc(d)}</span></span></li>' for n, (t, d) in enumerate(steps, 1))
    faqs = [
        ('비용은 얼마나 드나요?', '탐지만 하는지, 공사와 복구까지 하는지에 따라 달라집니다. 현장을 확인한 뒤 작업 전에 먼저 설명드립니다.'),
        ('어디서 새는지 모르는데 불러도 되나요?', '네. 원인을 찾는 것부터가 저희 일입니다. 가압 테스트, 가스 탐지, 열화상, 색소 테스트 등 상황에 맞는 장비로 새는 배관과 위치를 먼저 확인합니다.'),
        ('바닥을 다 뜯어야 하나요?', '대부분 아닙니다. 새는 지점을 장비로 좁힌 뒤 그 자리만 부분적으로 열어 작업하고, 연 자리는 다시 메워 복구합니다.'),
        ('아랫집에 피해가 생겼어요.', '가입하신 보험에 일상생활배상책임 특약이 있는지 확인해 보세요. 보험 처리에는 누수 원인 확인 자료가 필요한 경우가 많아, 탐지 과정을 사진과 영상으로 남겨 드립니다.'),
        ('욕실 방수를 전부 다시 해야 하나요?', '원인이 유가 둘레나 줄눈처럼 한 부분에 있다면 그 부분만 고쳐 비용을 줄일 수 있습니다. 하수관 문제라면 방수를 해도 계속 새기 때문에, 테스트로 원인을 먼저 가립니다.'),
    ]
    faq_html = ''.join(f'<details><summary>{esc(q)}</summary><p>{esc(a)}</p></details>' for q, a in faqs)
    area_cards = ''.join(f'<li><a class="st-card st-prod st-pad" href="{u("area/" + l["slug"] + "/")}"><span class="st-lab" style="color:var(--sub)">지역 안내</span>'
                         f'<span class="st-ct" style="color:var(--navy)">{esc(l["title"])}</span>'
                         f'<span class="st-cd" style="color:var(--muted)">{esc(l.get("description") or "")}</span><span class="st-go" aria-hidden="true">›</span></a></li>' for l in LOCALS)
    exp = B.get('experience_label') or ''
    owner = '' if B['owner'].startswith('[') else B['owner']
    kakao_btn = (f'<a class="st-kakao cta-hero-kakao" href="{esc(KAKAO)}" target="_blank" rel="noopener">{icon("talk", 18)}카톡 상담</a>') if KAKAO else ''
    winter_sec = ''
    g3 = next((g for g in GUIDES if g.get('model_page') and g.get('model_loop')), None)
    card3d = ''
    if g3:
        lp = g3['model_loop']
        card3d = (f'<li><a class="st-card st-prod st-3d" href="{u("guide/" + g3["slug"] + "/")}#model-3d"><span class="st-p-img">'
                  f'<img class="st-3di" src="{u(lp.rsplit("/", 1)[0].lstrip("/") + "/hydrant-3d-card.jpg")}" alt="부동전 속을 3D로 열어 보세요: 땅속 부동전 단면 모형" width="1080" height="1080" loading="lazy" decoding="async">'
                  f'<video class="st-3dv" muted loop playsinline preload="none" aria-hidden="true">'
                  f'<source src="{u(lp.lstrip("/"))}" type="video/mp4"><source src="{u(lp.rsplit(".", 1)[0].lstrip("/") + ".webm")}" type="video/webm"></video>'
                  f'<span class="v3d-badge">3D</span></span><span class="st-p-tag">직접 만져 보는 3D</span>'
                  f'<span class="st-p-t">부동전 속을 3D로 열어 보세요</span><span class="st-p-d">핸들을 잠그면 땅속에서 물이 빠지는 원리</span><span class="st-go" aria-hidden="true">›</span></a></li>')
    if winter:
        winter_sec = (f'<section class="st-sec" id="winter"><div class="st-head st-px"><h2 class="st-h2"><span class="k">겨울 대비.</span> <span class="s">얼기 전에 읽어 두세요.</span></h2></div>'
                      f'<ul class="st-row"><li><a class="st-card st-big st-pad st-mist" href="{u("guide/pipe-freeze-prevention/")}"><span class="st-lab">겨울철 설비 상식</span>'
                      f'<span class="st-ct">동파는<br>어디부터 얼까?</span><span class="st-cd">채우고, 감싸고, 흘리기.<br>추위 오기 전에 할 일 세 가지.</span><span class="st-fill">{pic("/cases/2026-01-pyeongtaek-paengseong-shop-toilet-frozen-pipe/burst-ppc-pipe.jpg", "한파에 얼어 터진 냉수 배관", "400px")}</span><span class="st-foot">읽어 보기 &rarr;</span></a></li>'
                      + card3d + ''.join(gcard(g) for g in winter if g is not g3) + f'</ul>{paddles}</section>')
    m3_cards = ''.join(f'<li><a class="st-card st-prod" href="{u(m["page"].lstrip("/"))}"><span class="st-p-img" style="position:relative">{pic(m3_img(m), m["title"] + " 3D 모형", "(min-width: 734px) 230px, 200px")}<span class="v3d-badge">3D</span></span>'
                       f'<span class="st-p-tag">{esc(M3_CAT[m["cats"][0]])}</span><span class="st-p-t">{esc(m["title"])}</span><span class="st-p-d">{esc(m["desc"])}</span><span class="st-go" aria-hidden="true">›</span></a></li>'
                       for m in sorted((m for m in M3D if m.get('home')), key=lambda m: m['home']))
    m3_sec = (f'<section class="st-sec" id="models3d"><div class="st-head st-px"><h2 class="st-h2"><span class="k">3D로 보는 설비.</span> <span class="s">벽과 바닥 속을 돌려 보세요.</span></h2>'
              f'<a class="st-all" href="{u("3d/")}">{len(M3D)}개 모두 보기 ›</a></div><ul class="st-row">{m3_cards}</ul>{paddles}</section>')
    valve_card = ''
    if valve:
        valve_card = (f'<li><a class="st-card st-big st-oak" href="{u("guide/main-water-valve-shutoff/")}"><span class="st-pad" style="display:block"><span class="st-lab">가장 먼저 할 일</span>'
                      f'<span class="st-ct">물이 새면<br>메인 밸브부터.</span><span class="st-cd">집 유형별 위치와 잠그는 법</span></span>'
                      '<span class="st-vlist"><span><b>아파트</b>현관 옆 계량기함</span><span><b>빌라</b>계단·복도 계량기함</span><span><b>단독</b>마당 땅속 계량기함</span></span>'
                      '<span class="st-foot st-px2">읽어 보기 &rarr;</span></a></li>')
    area_sec = ''
    if LOCALS:
        area_sec = (f'<section class="st-sec" id="area"><div class="st-head st-px"><h2 class="st-h2"><span class="k">지역 안내.</span> <span class="s">평택을 중심으로 {esc(B["region"])}.</span></h2>'
                    f'<a class="st-all" href="{u("area/")}">전체 지역 ›</a></div><ul class="st-row">{area_cards}</ul></section>')
    kakao_pill = (f'<a class="st-pill" href="{esc(KAKAO)}" target="_blank" rel="noopener">카카오톡 상담 ↗</a>') if KAKAO else ''
    js = ("<script>(function(){var calm=window.matchMedia&&matchMedia('(prefers-reduced-motion: reduce)').matches;if(!calm&&'IntersectionObserver' in window)document.querySelectorAll('.st-3dv').forEach(function(v){v.addEventListener('playing',function(){v.classList.add('on')});new IntersectionObserver(function(e){if(e[0].isIntersecting){v.play().catch(function(){})}else{v.pause()}},{threshold:.25}).observe(v)});"
          "document.querySelectorAll('.st-paddle').forEach(function(b){b.addEventListener('click',function(){var r=b.closest('section').querySelector('.st-row');"
          "if(r)r.scrollBy({left:+b.dataset.dir*r.clientWidth*0.8,behavior:calm?'auto':'smooth'})})});"
          "document.querySelectorAll('.st-row').forEach(function(r){var s=r.closest('section'),ps=s&&s.querySelectorAll('.st-paddle');if(!ps||!ps.length)return;"
          "function f(){ps[0].disabled=r.scrollLeft<4;ps[1].disabled=r.scrollLeft+r.clientWidth>=r.scrollWidth-4}r.addEventListener('scroll',f,{passive:true});f()})})()</script>")

    body = f'''
<p class="st-note">{esc(B['hours'])} · 평택을 중심으로 {esc(' · '.join(B['areas'][1:]))} 등 {esc(B['region'])} 출동</p>
<section class="st-max st-px st-hero" id="top">
  <div class="st-hero-t">
    <p class="st-eyebrow">{esc(B['name'])} · 누수탐지 · 하수구 · 배관</p>
    <h1 class="st-h1">물 새는 곳, 장비로 찾아<br>필요한 곳만 고칩니다.</h1>
    <ul class="st-chips"><li>{esc(B['hours'])}</li><li>{esc(' · '.join(B['areas']))}</li><li>{esc(exp)} 대표 직접 방문</li></ul>
  </div>
  <div class="st-cta hx-cta">
    <p class="st-cta-cost">{COST_NOTE}</p>
    <a class="st-call cta-hero-call" href="tel:{TEL}">{icon('phone', 22)}{esc(B['phone'])}</a>
    <div class="st-alt">{kakao_btn}<a class="st-sms cta-hero-sms" href="sms:{SMS}">{icon('camera', 18)}사진 문자</a></div>
    <p class="st-cta-note">사진 한 장 보내 주시면 먼저 봐 드립니다.</p>
    <a class="st-quiz cta-hero-selfcheck" href="{u('selfcheck/')}"><span class="q-ic" aria-hidden="true"><svg width="22" height="22" viewBox="0 0 24 24"><circle cx="10" cy="10" r="6.5" fill="none" stroke="#1F3D36" stroke-width="2.6"/><path d="M15 15l6 6" stroke="#1F3D36" stroke-width="2.8" stroke-linecap="round"/></svg></span><span class="q-t"><small>어디서 새는지 모르겠다면?</small><b>누수 자가진단 1분 해 보기</b></span><span class="q-go" aria-hidden="true">›</span></a>
  </div>
</section>

<nav aria-label="증상별 바로가기"><ul class="st-cats st-max st-px" id="symptoms">{cats_html}</ul></nav>

<section class="st-sec" id="cases">
  <div class="st-head st-px"><h2 class="st-h2"><span class="k">최근 다녀온 현장.</span> <span class="s">사진은 전부 직접 찍었습니다.</span></h2><a class="st-all" href="{u('case/')}">{len(CASES)}곳 모두 보기 ›</a></div>
  <ul class="st-row">{''.join(case_cards)}</ul>{paddles}
</section>
{band('cta-band1', '비슷한 증상이 있으신가요?', '사진 한 장 보내 주시면 어디부터 봐야 할지 먼저 알려 드립니다.')}

<section class="st-sec" id="equipment">
  <div class="st-head st-px"><h2 class="st-h2"><span class="k">장비로 찾습니다.</span> <span class="s">짐작으로 뜯지 않습니다.</span></h2></div>
  <ul class="st-row">
    <li><div class="st-card st-big st-pad st-sage"><span class="st-lab">내집홈케어 원칙</span><span class="st-ct">다 뜯지 않습니다.</span><span class="st-cd">상황에 맞는 장비로 새는 곳을 먼저 확인하고, 필요한 곳만 고칩니다. 사진은 모두 그 장비를 실제로 쓴 현장입니다.</span><span class="st-fill">{pic('/cases/2026-11-songtan-floor-leak/gas-detector-2.jpg', '평택 송탄 빌라 바닥에서 가스 탐지기로 새는 곳을 찾는 모습', '400px')}</span></div></li>
    {eq_html}
  </ul>{paddles}
</section>
{winter_sec}
<section class="st-sec" id="guides">
  <div class="st-head st-px"><h2 class="st-h2"><span class="k">설비 상식.</span> <span class="s">부르기 전에 읽어 보세요.</span></h2><a class="st-all" href="{u('guide/')}">{len(GUIDES)}개 모두 보기 ›</a></div>
  <ul class="st-row">{valve_card}{''.join(gcard(g) for g in more)}</ul>{paddles}
</section>
{m3_sec}

<section class="st-sec" id="principles">
  <div class="st-head st-px"><h2 class="st-h2"><span class="k">대표가 직접 갑니다.</span> <span class="s">{esc(exp)}.</span></h2></div>
  <ul class="st-row">
    <li><div class="st-card st-big st-pad st-dark"><span class="st-lab" style="color:#F3F1EB">{esc((owner + ' 대표') if owner else '대표')}</span><span class="st-ct">20년 넘게 배관만 해 온<br>대표가 직접 갑니다.</span><span class="st-cd">현장 경험으로 원인을 짚고, 설명드린 대로 작업합니다.</span><span class="st-fill">{pic('/cases/2026-11-pyeongtaek-poseung-sump-jetting/jetting-truck-equipment.jpg', '차량에 실린 고압세척 장비', '400px')}</span>
      <a class="st-call cta-owner-call" href="tel:{TEL}" style="margin-top:auto;font-size:var(--t16);min-height:48px">{icon('phone', 18)}{esc(B['phone'])} 전화하기</a></div></li>
    <li class="st-stack"><div class="st-card st-small st-pad st-clay"><span class="st-lab">약속 1</span><span class="st-ct" style="font-size:var(--t20)">필요한 곳만<br>고칩니다.</span></div>
      <div class="st-card st-small st-pad st-oak"><span class="st-lab">약속 2</span><span class="st-ct" style="font-size:var(--t20)">한 일은 사진·영상으로<br>그대로 보여 드립니다.</span></div></li>
    <li><div class="st-card st-big st-pad st-grow"><span class="st-lab" style="color:var(--sub)">상담부터 마무리까지</span><span class="st-ct" style="color:var(--navy)">이렇게 진행합니다.</span><ol class="st-steps">{steps_html}</ol></div></li>
  </ul>
</section>
{area_sec}
<section class="st-sec st-max st-px" id="faq" style="max-width:1280px">
  <h2 class="st-h2" style="margin-bottom:18px"><span class="k">자주 묻는 질문.</span></h2>
  <div class="st-faq">{faq_html}</div>
</section>
{band('cta-band2', '물 새는 건 기다릴수록 피해가 커집니다.', esc(B['hours']) + ' · 평택을 중심으로 ' + esc(B['region']), dark=True)}

<section class="st-sec st-max st-px" style="max-width:1280px;padding-bottom:56px">
  <h2 class="st-h2" style="margin-bottom:18px"><span class="k">빠른 링크</span></h2>
  <div class="st-pills">
    <a class="st-pill" href="tel:{TEL}">전화 상담</a>{kakao_pill}
    <a class="st-pill" href="sms:{SMS}">사진 문자 보내기</a>
    <a class="st-pill" href="{u('case/')}">현장 사례</a>
    <a class="st-pill" href="{u('guide/')}">설비 상식</a>
    <a class="st-pill" href="{u('area/')}">지역 안내</a>
  </div>
</section>
{js}
'''
    title = f"{B['name']} | {B['areas'][0]} 누수 · 하수구 · 배관 공사"
    desc = f"{B['areas'][0]} 누수탐지, 하수구 막힘, 배관 공사. {' · '.join(B['areas'][1:])}과 {B['region']} 출동. 가압·가스·열화상 장비로 원인을 찾고 필요한 곳만 고칩니다. {B['phone']}"
    return page(title, desc, '', body, og_image='og/default.jpg', body_cls='home')


# ---------------- case list / detail ----------------
def case_list():
    def chips(key, label, pairs):
        return (f'<div class="g-chips" role="group" aria-label="{label}" data-k="{key}"><button type="button" data-v="" aria-pressed="true">{label} 전체</button>'
                + ''.join(f'<button type="button" data-v="{esc(v)}" aria-pressed="false">{esc(t)} {n}</button>' for v, t, n in pairs) + '</div>')
    svc = [(k, v, sum(1 for c in CASES if c.get('service') == k)) for k, v in SERVICE.items()]
    names = [AREA.get(c.get('area'), '') for c in CASES]
    areas = sorted(((a, a, names.count(a)) for a in set(names) if a), key=lambda x: (-x[2], x[0]))
    pick = (chips('s', '종류', [x for x in svc if x[2]]) + chips('a', '지역', areas) + '<p class="pick-n" id="pickn" aria-live="polite" hidden></p>')
    pick_js = ("<script>(function(){var f={s:'',a:''},n=document.getElementById('pickn');document.querySelectorAll('.g-chips').forEach(function(g){"
               "g.addEventListener('click',function(e){var b=e.target.closest('button');if(!b)return;f[g.dataset.k]=b.dataset.v;"
               "g.querySelectorAll('button').forEach(function(x){x.setAttribute('aria-pressed',x===b)});var k=0;"
               "document.querySelectorAll('.case-card').forEach(function(c){var ok=(!f.s||c.dataset.s===f.s)&&(!f.a||c.dataset.a===f.a);c.hidden=!ok;if(ok)k++});"
               "n.hidden=!f.s&&!f.a;n.textContent=k?k+'건을 찾았습니다.':'아직 이 조건의 사례가 없습니다. 다른 지역이나 종류를 골라 보세요.'})})})()</script>")
    body = f'''
<section class="sec page-head">
  <div class="wrap">
    <p class="eyebrow">시공 사례</p>
    <h1 class="h1">실제 현장 {len(CASES)}건</h1>
    <p class="lead">모든 사진은 저희가 직접 작업한 현장입니다.</p>
    {pick}
    <div class="case-grid">{''.join(case_card(c, first=(i == 0)) for i, c in enumerate(CASES))}</div>
    {pick_js}
  </div>
</section>
<section class="sec"><div class="wrap">{call_block('비슷한 증상이 있나요?', '사진을 문자로 보내 주시면 더 빠르게 상담해 드립니다.')}</div></section>'''
    return page(f"시공 사례 | {B['name']}", f"{' · '.join(B['areas'])} 누수탐지·하수구 막힘·배관 공사 실제 현장 {len(CASES)}건. 아랫집 누수, 바닥 물 올라옴, 변기·싱크대 막힘을 장비로 원인부터 찾아 고친 과정을 사진과 함께 보여 드립니다.", 'case/', body)


SVC_GUIDE_CATS = {'leak': ['leak', 'cost', 'heating', 'bath', 'season', 'pipe'], 'drain': ['drain', 'bath'], 'inspect': ['heating', 'leak']}


def guides_for_case(c, n=2):
    direct = [g for g in GUIDES if c['slug'] in [x.strip() for x in g.get('related_cases', '').split(',')]]
    cats = SVC_GUIDE_CATS.get(c.get('service'), [])
    more = sorted([g for g in GUIDES if g not in direct and g.get('category') in cats], key=lambda g: cats.index(g.get('category')))
    return (direct + more)[:n]


def selfcheck_html(x):
    items = [t.strip() for t in (x.get('selfcheck') or '').split('|') if t.strip()]
    if not items:
        return ''
    boxes = ''.join(f'<label class="sc-item"><input type="checkbox"><span>{esc(t)}</span></label>' for t in items)
    return (f'<div class="selfcheck" data-n="{int(x.get("selfcheck_n", 2))}"><p class="sc-t">{esc(x.get("selfcheck_title", "우리 집도 해당될까? 30초 자가진단"))}</p>{boxes}'
            f'<p class="sc-r" aria-live="polite">해당하는 항목을 눌러 보세요.</p>'
            f'<a class="btn btn-call sc-cta" href="tel:{TEL}" hidden>{icon("phone", 18)}<span>{esc(B["phone"])} 상담하기</span></a>'
            f'<p class="sc-more"><a href="{u("selfcheck/")}">원인을 더 좁혀 보고 싶다면? 우리 집 누수 1분 자가진단 →</a></p></div>')


def toc_html(md):
    hs = [l[3:].strip() for l in md.split('\n') if l.startswith('## ')]
    if len(hs) < 3:
        return ''
    return '<nav class="toc" aria-label="목차"><details><summary class="toc-t">이 글의 순서 <span>(' + str(len(hs)) + ')</span></summary><ol>' + ''.join(
        f'<li><a href="#s{i + 1}">{inline(h)}</a></li>' for i, h in enumerate(hs)) + '</ol></details></nav>'


def facts_html(c):
    """현장 글 맨 위 한눈에 보기. frontmatter facts: "증상|원인|작업" (현장 글에 있는 사실만)."""
    f = [x.strip() for x in str(c.get('facts', '')).split('|')]
    if len(f) != 3 or not all(f):
        return ''
    rows = ''.join(f'<div><dt>{k}</dt><dd>{esc(v)}</dd></div>' for k, v in zip(('증상', '원인', '작업'), f))
    return f'<dl class="facts">{rows}</dl>'


def case_page(c):
    gallery = ''.join(
        f'<figure>{pic(im["src"], im.get("alt", ""), "(min-width: 760px) 720px, 100vw")}'
        f'<figcaption>{esc(im.get("alt", ""))}</figcaption></figure>' for im in c['images'])
    video = ''
    if c.get('video'):
        vp = c['video'].rsplit('.', 1)[0] + '-poster.jpg'
        poster = u(vp) if os.path.exists(os.path.join(ROOT, 'static', vp.lstrip('/'))) else ''
        video = (f'<figure class="vidbox"><div class="vwrap"><video src="{u(c["video"])}" {("poster=" + chr(34) + poster + chr(34)) if poster else ""} playsinline preload="none"></video>'
                 f'<button class="vplay" type="button" aria-label="현장 영상 재생"></button></div>'
                 f'<figcaption>{esc(c.get("video_title") or "현장 영상")} · 눌러서 재생</figcaption></figure>')
    same = [x for x in CASES if x['slug'] != c['slug'] and x.get('service') == c.get('service')]
    related = ([x for x in same if x.get('area') == c.get('area')] + [x for x in same if x.get('area') != c.get('area')])[:3]
    if len(related) < 3:
        related += [x for x in CASES if x['slug'] != c['slug'] and x not in related][:3 - len(related)]
    cover = c.get('cover') or (c['images'][0]['src'] if c['images'] else '')
    gs = guides_for_case(c)
    guides_html = (f'<h2 class="h3">이 현장과 관련된 설비 상식</h2><div class="guide-grid">{"".join(guide_card(g) for g in gs)}</div>') if gs else ''
    i = CASES.index(c)
    newer = CASES[i - 1] if i > 0 else None
    older = CASES[i + 1] if i + 1 < len(CASES) else None
    pn = '<nav class="pn" aria-label="이전·다음 현장">' + \
        (f'<a class="pn-a" href="{u("case/" + older["slug"] + "/")}"><span>← 이전 현장</span><b>{esc(older["title"])}</b></a>' if older else '<span></span>') + \
        (f'<a class="pn-a pn-r" href="{u("case/" + newer["slug"] + "/")}"><span>다음 현장 →</span><b>{esc(newer["title"])}</b></a>' if newer else '<span></span>') + '</nav>'
    body = f'''
<div class="readbar" aria-hidden="true"><i></i></div>
<article class="sec page-head">
  <div class="wrap narrow">
    <nav class="crumb" aria-label="위치"><a href="{u('')}">홈</a> / <a href="{u('case/')}">시공 사례</a></nav>
    <p class="case-meta big"><span class="tag">{esc(SERVICE.get(c.get('service'), ''))}</span><span>{esc(case_place(c))}</span><span>{esc(c.get('building', ''))}</span><span>{esc(case_date(c))}</span></p>
    <h1 class="h1">{esc(c['title'])}</h1>
    <p class="lead">{esc(c.get('description', ''))}</p>
    <div class="cover-wrap">{pic(cover, c['title'], '(min-width: 760px) 720px, 100vw', lazy=False, cls='cover', priority=True)}{stamp(c)}</div>
    {facts_html(c)}
    <div class="mini-cta"><span>같은 증상이라면 지금 바로 상담하세요</span><a class="btn btn-call" href="tel:{TEL}">{icon('phone', 18)}<span>{esc(B['phone'])}</span></a></div>
    {video}
    <div class="prose">{md_to_html(c['body'])}</div>
    <h2 class="h3">현장 사진</h2>
    <p class="gallery-hint">사진을 누르면 크게 볼 수 있어요</p>
    <div class="gallery">{gallery}</div>
    {guides_html}
    {''.join(f'<p class="lead"><a href="{u("area/" + l["slug"] + "/")}">{esc(l["title"])} 안내 · 실제 현장 {len(local_cases(l))}건 모아 보기 →</a></p>' for l in locals_for_case(c))}
    {author_box()}
    {call_block('같은 증상으로 고민 중이신가요?', f"{esc(case_place(c))}을 비롯해 {esc(B['region'])} 출동")}
    {pn}
    <h2 class="h3">비슷한 다른 현장</h2>
    <div class="case-grid three">{''.join(case_card(x) for x in related)}</div>
  </div>
</article>
{ld_case(c)}
{ld_breadcrumb([('홈', ''), ('시공 사례', 'case/'), (c['title'], f"case/{c['slug']}/")])}'''
    og = f"og/{c['slug']}.jpg" if os.path.exists(os.path.join(ROOT, 'static/og', c['slug'] + '.jpg')) else None
    return page(f"{c['title']} | {B['name']}", c.get('description', ''), f"case/{c['slug']}/", body, og_image=og)


# ---------------- author / breadcrumb ----------------
def principles_html():
    ps = B.get('principles') or []
    if not ps:
        return ''
    cards = ''.join(f'''<li class="pr"><span class="pr-ico">{icon(p.get('icon', 'check'), 24)}</span>
  <span class="pr-t">{esc(p['t'])}</span><span class="pr-d">{esc(p['d'])}</span></li>''' for p in ps)
    return f'''<section class="sec principles" id="principles">
  <div class="wrap">
    <p class="eyebrow">내집홈케어 현장 원칙</p>
    <h2 class="h2">현장에서 꼭 지키는 세 가지</h2>
    <p class="lead">{esc(B.get('experience_label', ''))}. 모르고 뜯으면 공사가 커지기 때문에, 원인부터 찾고 필요한 만큼만 고칩니다.</p>
    <ul class="pr-grid">{cards}</ul>
  </div>
</section>'''


def author_box(call=True):
    if B['owner'].startswith('['):
        return ''
    exp = B.get('experience_label') or (f"설비 경력 {B['experience_years']}년" if B.get('experience_years') else '')
    ps = (B.get('principles') or [])[:2]
    lines = ''.join(f'<li><b>{esc(p["t"])}</b><span>{esc(p["d"])}</span></li>' for p in ps)
    return f'''<aside class="author" aria-label="글쓴이">
  <p class="author-n">대표 <b>{esc(B['owner'])}</b></p>
  <p class="au-s">{esc(B['name'])}, {esc(exp)}</p>
  <ul class="au-p">{lines}</ul>
  <p class="author-d">직접 다녀온 현장과 20년 작업 경험을 바탕으로 씁니다.</p>
  {f'<a class="btn btn-call" href="tel:{TEL}">{icon("phone", 18)}<span>{esc(B["phone"])}</span></a>' if call else ''}
</aside>'''


def ld_person():
    if B['owner'].startswith('['):
        return {'@type': 'Organization', 'name': B['name']}
    d = {'@type': 'Person', 'name': B['owner'], 'jobTitle': '대표', 'worksFor': {'@type': 'Organization', 'name': B['name']}}
    if B.get('experience_label'):
        d['description'] = B['experience_label']
    return d


def ld_breadcrumb(items):
    if not SITE_URL:
        return ''
    d = {'@context': 'https://schema.org', '@type': 'BreadcrumbList', 'itemListElement': [
        {'@type': 'ListItem', 'position': i + 1, 'name': n, 'item': SITE_URL + u(p)} for i, (n, p) in enumerate(items)]}
    return f'<script type="application/ld+json">{json.dumps(d, ensure_ascii=False)}</script>'


def ld_case(c):
    d = {'@context': 'https://schema.org', '@type': 'Article', 'headline': c['title'],
         'description': c.get('description', ''), 'inLanguage': 'ko', 'author': ld_person(),
         'publisher': {'@type': 'Organization', 'name': B['name']}}
    dt = sort_key(c)
    if not dt.endswith('-00') and '00' not in dt.split('-')[1:]:
        d['datePublished'] = dt
    if c.get('updated'):
        d['dateModified'] = c['updated']
    if c.get('cover') and SITE_URL:
        d['image'] = SITE_URL + u(c['cover'].lstrip('/'))
    return f'<script type="application/ld+json">{json.dumps(d, ensure_ascii=False)}</script>'


# ---------------- guides (설비 상식) ----------------
def guide_card(g, first=False):
    thumb = f"guides/{g['slug']}/thumb.jpg"
    img = (f'<span class="guide-img">{pic(thumb, '', '(min-width: 720px) 300px, 112px', lazy=not first, priority=first)}{"<span class=v3d-badge>3D</span>" if g.get("model_page") else ""}</span>'
           if os.path.exists(os.path.join(ROOT, 'static', thumb)) else '')
    return f'''<a class="guide-card{' has-img' if img else ''}" data-cat="{esc(g.get('category', ''))}" href="{u('guide/' + g['slug'] + '/')}">{img}
  <span class="tags">{guide_tags(g)}</span>
  <span class="guide-title">{esc(g['title'])}</span>
  <span class="guide-desc">{esc(g.get('description', ''))}</span>
</a>'''


def guides_home():
    if not GUIDES:
        return ''
    return f'''<section class="sec">
  <div class="wrap">
    <div class="sec-head">
      <div><p class="eyebrow">설비 상식</p><h2 class="h2">부르기 전에 알아 두면 좋은 것</h2></div>
      <a class="more" href="{u('guide/')}">전체 {len(GUIDES)}개 보기 {icon('arrow', 16)}</a>
    </div>
    <div class="guide-grid">{''.join(guide_card(g) for g in GUIDES[:4])}</div>
  </div>
</section>'''


def guide_list():
    cats = [(k, v, sum(1 for g in GUIDES if g.get('category') == k)) for k, v in GUIDE_CAT.items()]
    chips = ('<div class="g-chips" role="group" aria-label="주제별로 보기"><button type="button" data-c="" aria-pressed="true">전체 ' + str(len(GUIDES)) + '</button>'
             + ''.join(f'<button type="button" data-c="{esc(k)}" aria-pressed="false">{esc(v)} {n}</button>' for k, v, n in cats if n) + '</div>')
    chip_js = ("<script>document.querySelectorAll('.g-chips button').forEach(function(b){b.addEventListener('click',function(){"
               "document.querySelectorAll('.g-chips button').forEach(function(x){x.setAttribute('aria-pressed',x===b)});"
               "document.querySelectorAll('#glist .guide-card').forEach(function(c){c.hidden=!!b.dataset.c&&c.dataset.cat!==b.dataset.c})})})</script>")
    issue_html = (f'<div class="issue-box"><h2 class="h3">{ISSUE_LABEL}</h2><p class="issue-sub">요즘 뉴스 속 이야기를 우리 집 배관으로 풀어 봅니다.</p>'
                  f'<div class="guide-grid">{"".join(guide_card(g) for g in ISSUES[:4])}</div></div>'
                  f'<h2 class="h3">전체 설비 상식</h2>') if ISSUES else ''
    body = f'''
<section class="sec page-head">
  <div class="wrap">
    <p class="eyebrow">설비 상식</p>
    <h1 class="h1">누수 · 하수구 · 배관, 알아 두면 좋은 것</h1>
    <p class="lead">현장에서 자주 받는 질문을 정리했습니다.</p>
    {issue_html}
    {chips}
    <div class="guide-grid" id="glist">{''.join(guide_card(g) for g in GUIDES)}</div>
    {chip_js}
  </div>
</section>
<section class="sec"><div class="wrap">{call_block('직접 해결이 어렵다면', '사진을 문자로 보내 주시면 먼저 봐 드립니다.')}</div></section>'''
    return page(f"설비 상식 | {B['name']}", "누수·하수구 막힘·동파처럼 집에서 생기는 배관 문제, 직접 확인하는 방법과 업체를 불러야 할 때를 20년 넘게 현장을 다닌 설비 대표가 실제 사례와 함께 정리했습니다.", 'guide/', body)


def m3_img(m):
    return f"guides/3d-gallery/{m['id']}.jpg"


def models_page():
    n = {k: sum(1 for m in M3D if k in m['cats']) for k in M3_CAT}
    chips = ('<div class="g-chips" role="group" aria-label="종류별로 보기"><button type="button" data-c="" aria-pressed="true">전체 ' + str(len(M3D)) + '</button>'
             + ''.join(f'<button type="button" data-c="{esc(k)}" aria-pressed="false">{esc(v)} {n[k]}</button>' for k, v in M3_CAT.items() if n[k]) + '</div>')
    cards = ''.join(f'''<li class="m3-card" data-cats="{esc(' '.join(m['cats']))}">
  <a class="m3-open" href="{u(m['page'].lstrip('/'))}"><span class="m3-img">{pic(m3_img(m), m['title'] + ' 3D 모형', '(min-width: 960px) 290px, (min-width: 600px) 33vw, 50vw', lazy=i > 3)}<span class="v3d-badge">3D</span></span>
  <span class="m3-cat">{esc(' · '.join(M3_CAT[c] for c in m['cats']))}</span><b class="m3-t">{esc(m['title'])}</b><span class="m3-d">{esc(m['desc'])}</span></a>
  <a class="m3-more" href="{u(m['link'].lstrip('/'))}">{'현장 글 읽기' if m['link'].startswith('/case/') else '설명 글 읽기'}</a></li>''' for i, m in enumerate(M3D))
    js = ("<script>(function(){var bs=document.querySelectorAll('.g-chips button');function f(c){bs.forEach(function(x){x.setAttribute('aria-pressed',x.dataset.c===c)});"
          "document.querySelectorAll('.m3-card').forEach(function(e){e.hidden=!!c&&e.dataset.cats.split(' ').indexOf(c)<0})}"
          "bs.forEach(function(b){b.addEventListener('click',function(){f(b.dataset.c);history.replaceState(null,'',b.dataset.c?'#'+b.dataset.c:location.pathname);if(window.gtag)gtag('event','gallery3d_filter',{category:b.dataset.c||'all'})})});"
          "var h=location.hash.slice(1);if([].some.call(bs,function(b){return b.dataset.c===h}))f(h)})()</script>")
    ld = ''
    if SITE_URL:
        ld = '<script type="application/ld+json">' + json.dumps({'@context': 'https://schema.org', '@type': 'ItemList', 'name': '설비 3D 모형', 'itemListElement': [
            {'@type': 'ListItem', 'position': i + 1, 'name': m['title'], 'url': SITE_URL + u(m['page'].lstrip('/')), 'image': SITE_URL + u(m3_img(m))} for i, m in enumerate(M3D)]}, ensure_ascii=False) + '</script>'
    body = f'''
<section class="sec page-head">
  <div class="wrap">
    <nav class="crumb" aria-label="위치"><a href="{u('')}">홈</a> / 3D 모형</nav>
    <h1 class="h1">3D로 보는 우리 집 설비</h1>
    <p class="lead">벽과 바닥 속에 숨은 배관을 손가락으로 돌려 보세요. 모두 {len(M3D)}개입니다.</p>
    {chips}
    <ul class="m3-grid">{cards}</ul>
    <p class="m3-note">이해를 돕기 위한 모형입니다. 치수와 배치에는 예시가 섞여 있고, 모형마다 어디까지가 예시인지 적어 두었습니다.</p>
    {js}
  </div>
</section>
<section class="sec"><div class="wrap">{call_block('우리 집은 어떤 상태일까요?', '사진을 문자로 보내 주시면 먼저 봐 드립니다.')}</div></section>{ld_breadcrumb([('홈', ''), ('3D 모형', '3d/')])}{ld}'''
    return page(f"설비 3D 모형 {len(M3D)}개: 계량기·동파·난방·배수구 속 | {B['name']}", "수도 계량기, 부동전, 난방 분배기, 온돌 바닥, 욕실 배수구, 우수관과 오수관까지. 눈에 안 보이는 배관 속을 3D로 돌려 보며 물이 어디로 흐르고 어디서 새는지 확인하세요.", '3d/', body)


def ld_article(g):
    d = {'@context': 'https://schema.org', '@type': 'Article', 'headline': g['title'],
         'description': g.get('description', ''), 'inLanguage': 'ko',
         'author': ld_person(),
         'publisher': {'@type': 'Organization', 'name': B['name']}}
    if g.get('date'):
        d['datePublished'] = g['date']
    if g.get('updated'):
        d['dateModified'] = g['updated']
    if SITE_URL:
        d['mainEntityOfPage'] = SITE_URL + u(f"guide/{g['slug']}/")
        imgs = [SITE_URL + u(x) for x in [f"guides/{g['slug']}/thumb.jpg", g.get('cover', '')]
                if x and os.path.exists(os.path.join(ROOT, 'static', x.lstrip('/')))]
        if imgs:
            d['image'] = imgs
    return json.dumps(d, ensure_ascii=False)


V3D_JS = ("<script>document.querySelectorAll('.v3d').forEach(function(fg){var st=fg.querySelector('.v3d-stage'),bar=fg.querySelector('.v3d-bar'),orig=st.innerHTML;"
          "function open(){var h=Math.round(Math.min(760,Math.max(560,window.innerHeight*0.86)));"
          "st.innerHTML='<iframe src=\"'+fg.dataset.src+'?embed\" title=\"'+(fg.dataset.title||'3D 모형')+'\" style=\"height:'+h+'px\" loading=\"eager\"></iframe>';"
          "bar.hidden=false;fg.classList.add('on');if(window.gtag)gtag('event',fg.dataset.ev||'model3d_open',{page_path:location.pathname});"
          "fg.scrollIntoView({behavior:'smooth',block:'start'})}"
          "fg.addEventListener('click',function(e){if(e.target.closest('.v3d-btn'))open()});"
          "fg.querySelector('.v3d-close').addEventListener('click',function(){st.innerHTML=orig;bar.hidden=true;fg.classList.remove('on')})})</script>")


def viewer3d(html, g):
    """frontmatter model_page(3D 페이지 주소)·model_poster(본문 그림)가 있으면, 글 속 그림은 명칭만 보여 주는 정적 그림으로 두고
    '전체 화면에서 3D 보기' 버튼으로 3D 페이지(전체 화면)에 넘긴다. 글 안에서는 3D를 돌리지 않는다."""
    src, poster = g.get('model_page'), g.get('model_poster')
    if not src or not poster or poster not in html:
        return html
    i = html.index(poster)
    a = html.rindex('<figure class="fig">', 0, i)
    b = html.index('<figcaption>', i)
    e = html.index('</figure>', b)
    inner = html[a + len('<figure class="fig">'):b]
    ev = esc(g.get("model_event", "hydrant3d_open"))
    fig = (f'<figure class="fig v3d" id="model-3d"><div class="v3d-stage">{inner}'
           '<span class="v3d-badge">3D</span>'
           f'<a class="v3d-btn" href="{u(src.lstrip("/"))}" onclick="if(window.gtag)gtag(\'event\',\'{ev}\',{{page_path:location.pathname}})">'
           '<span class="ic" aria-hidden="true">👆</span>전체 화면에서 3D로 돌려 보기'
           f'<small>{esc(g.get("model_hint", "핸들과 꼭지를 직접 열고 잠가 보세요"))}</small></a></div>'
           f'{html[b:e]}</figure>')
    return html[:a] + fig + html[e + len('</figure>'):]


def guide_page(g):
    rel_cases = [BY_SLUG[x.strip()] for x in g.get('related_cases', '').split(',') if x.strip() in BY_SLUG]
    if not rel_cases:
        rel_cases = [c for c in CASES if c.get('service') == g.get('service')][:3]
    other = [x for x in GUIDES if x['slug'] != g['slug'] and x.get('category') == g.get('category')][:3]
    if len(other) < 3:
        other += [x for x in GUIDES if x['slug'] != g['slug'] and x not in other][:3 - len(other)]
    cover = g.get('cover', '')
    # 본문에 이미 들어간 그림이면 상단 대표 이미지로 다시 보여주지 않는다(중복·잘림 방지)
    cover_html = (pic(cover, g["title"], '(min-width: 760px) 720px, 100vw', lazy=False, cls='cover', priority=True)
                  if cover and cover not in g['body'] else '')
    cases_html = (f'<h2 class="h3">관련 시공 사례</h2><div class="case-grid three">{"".join(case_card(c) for c in rel_cases[:3])}</div>'
                  if rel_cases else '')
    # 정보글 → 평택 지역 안내(목표 검색어 페이지)로 가는 길
    main_area = next((l for l in LOCALS if l['slug'] == ('pyeongtaek-drain-clog' if g.get('service') == 'drain' else 'pyeongtaek-leak-detection')), None)
    area_html = (f'<p class="area-link"><a href="{u("area/" + main_area["slug"] + "/")}">{esc(main_area["title"])} 안내와 실제 현장 보기 ›</a></p>'
                 if main_area else '')
    other_html = (f'<h2 class="h3">다른 설비 상식</h2><div class="guide-grid">{"".join(guide_card(x) for x in other)}</div>'
                  if other else '')
    body = f'''
<div class="readbar" aria-hidden="true"><i></i></div>
<article class="sec page-head">
  <div class="wrap narrow">
    <nav class="crumb" aria-label="위치"><a href="{u('')}">홈</a> / <a href="{u('guide/')}">설비 상식</a></nav>
    <p class="case-meta big">{guide_tags(g)}</p>
    <h1 class="h1">{esc(g['title'])}</h1>
    <p class="byline">글 대표 {esc(B['owner'])} · 설비 {esc(str(B.get('experience_years') or 20))}년 · {esc(g.get('updated') or g.get('date', ''))} · 약 {max(2, round(len(re.sub(r'!?\[[^\]]*\]\([^)]*\)', '', g['body'])) / 600))}분</p>
    {news_card(g)}
    <div class="answer"><p class="answer-t">먼저 결론</p><p>{esc(g.get('description', ''))}</p></div>
    {cover_html}
    {toc_html(g['body'])}
    {'<p class="sc-jump"><a href="#selfcheck">↓ 우리 집도 해당될까? 30초 자가진단</a></p>' if g.get('selfcheck') else ''}
    <div class="prose">{viewer3d(md_to_html(g['body']), g)}</div>
    <div id="selfcheck">{selfcheck_html(g)}</div>
    {author_box(call=False)}
    {cases_html}
    {area_html}
    {call_block('혼자 해결이 어렵다면 전화 주세요', f"{esc(B['hours'])} · {esc(B['region'])} 출동")}
    {other_html}
  </div>
</article>
<script type="application/ld+json">{ld_article(g)}</script>
{ld_breadcrumb([('홈', ''), ('설비 상식', 'guide/'), (g['title'], f"guide/{g['slug']}/")])}'''
    og = f"og/{g['slug']}.jpg" if os.path.exists(os.path.join(ROOT, 'static/og', g['slug'] + '.jpg')) else None
    return page(f"{g['title']} | {B['name']}", g.get('description', ''), f"guide/{g['slug']}/", body, og_image=og)



# ---------------- 지역 × 서비스 안내 페이지 ----------------
def lst(v):
    return [x.strip() for x in (v or '').split(',') if x.strip()]


def local_cases(l, near=False):
    areas = lst(l.get('areas'))
    svcs = lst(l.get('services'))
    if l.get('cases'):  # 증상별 하위 페이지: 현장을 직접 고른다
        picked = [BY_SLUG[x] for x in lst(l['cases']) if x in BY_SLUG]
        hit = sorted(picked, key=lambda c: c.get('date', ''), reverse=True)
    else:
        hit = [c for c in CASES if c.get('area') in areas and (not svcs or c.get('service') in svcs)]
    if not near:
        return hit
    pool = [c for c in CASES if c not in hit and (not svcs or c.get('service') in svcs)]
    if l.get('near_areas'):  # 가까운 지역을 지정했으면 그 지역 현장만 (예: 아산 → 천안)
        pool = [c for c in pool if c.get('area') in lst(l['near_areas'])]
    return pool[:int(l.get('near_max', 6))]


def locals_for_case(c):
    return [l for l in LOCALS if l.get('cases') and c['slug'] in lst(l['cases'])] + \
           [l for l in LOCALS if not l.get('cases') and c.get('area') in lst(l.get('areas')) and (not lst(l.get('services')) or c.get('service') in lst(l.get('services')))]


def faq_pairs(md):
    pairs, q = [], None
    for block in re.split(r'\n\s*\n', md.strip()):
        lines = block.strip().split('\n')
        if lines[0].startswith('### '):
            q = lines[0][4:].strip()
            a = ' '.join(lines[1:]).strip()
            if a:
                pairs.append((q, a)); q = None
        elif q and not lines[0].startswith('#'):
            pairs.append((q, ' '.join(lines).strip())); q = None
    return [(q, re.sub(r'\[([^\]]+)\]\([^)]+\)', r'\1', a).replace('**', '')) for q, a in pairs]


def ld_faq(md):
    pairs = faq_pairs(md)
    if not pairs or not SITE_URL:
        return ''
    d = {'@context': 'https://schema.org', '@type': 'FAQPage', 'mainEntity': [
        {'@type': 'Question', 'name': q, 'acceptedAnswer': {'@type': 'Answer', 'text': a}} for q, a in pairs]}
    return f'<script type="application/ld+json">{json.dumps(d, ensure_ascii=False)}</script>'


def ld_service(l):
    if not SITE_URL:
        return ''
    d = {'@context': 'https://schema.org', '@type': 'Service', 'name': l['title'], 'serviceType': l.get('service_type', l['title']),
         'description': l.get('description', ''), 'url': SITE_URL + u(f"area/{l['slug']}/"),
         'areaServed': [{'@type': 'City', 'name': a} for a in lst(l.get('area_names'))],
         'provider': {'@type': 'Plumber', 'name': B['name'], 'telephone': B['phone'], 'url': SITE_URL + '/'}}
    return f'<script type="application/ld+json">{json.dumps(d, ensure_ascii=False)}</script>'


def local_page(l):
    hit = local_cases(l)
    near = local_cases(l, near=True)
    near_html = (f'<h2 class="h2" style="margin-top:40px">{esc(l.get("near_title", "다른 지역 비슷한 현장"))}</h2>'
                 f'<div class="case-grid">{"".join(case_card(c) for c in near)}</div>') if near else ''
    others = [x for x in LOCALS if x['slug'] != l['slug']]
    other_html = ('<p class="lead" style="margin-top:28px">다른 안내: ' + ' · '.join(
        f'<a href="{u("area/" + x["slug"] + "/")}">{esc(x["title"])}</a>' for x in others) + '</p>') if others else ''
    bc = ld_breadcrumb([('홈', ''), ('지역 안내', 'area/'), (l['title'], f"area/{l['slug']}/")])
    body = f'''
<section class="sec page-head">
  <div class="wrap narrow">
    <nav class="crumb" aria-label="위치"><a href="{u('')}">홈</a> / <a href="{u('area/')}">지역 안내</a></nav>
    <p class="eyebrow">{esc(l.get('eyebrow', '지역 안내'))}</p>
    <h1 class="h1">{esc(l['title'])}</h1>
    <p class="lead">{esc(l.get('lead', l.get('description', '')))}</p>
    {('<div class="summary"><p class="summary-t">한눈에 보기</p><p>' + inline(l['summary']) + '</p><p class="summary-d">' + esc(l.get('updated', '')) + ' 기준 · ' + esc(B['name']) + ' · ' + esc(B['phone']) + '</p></div>') if l.get('summary') else ''}
    {call_block(l.get('cta_title', '지금 바로 상담하세요'), l.get('cta_sub', '사진을 문자로 보내 주시면 먼저 봐 드립니다.'))}
    {selfcheck_html(l)}
    <div class="prose">{md_to_html(l['body'])}</div>
  </div>
</section>
<section class="sec">
  <div class="wrap">
    {(f'<h2 class="h2">{esc(l.get("cases_title", "실제 현장"))} {len(hit)}건</h2><div class="case-grid">' + ''.join(case_card(c) for c in hit) + '</div>') if hit else ''}
    {near_html}
    {other_html}
  </div>
</section>
<section class="sec"><div class="wrap">{call_block(l.get('cta_title', '지금 바로 상담하세요'), '24시간 상담 · 평택을 중심으로 서울·경기 전 지역과 천안·아산 출동')}</div></section>
{ld_service(l)}{ld_faq(l['body'])}{bc}'''
    return page(f"{l.get('seo_title', l['title'])} | {B['name']}", l.get('description', ''), f"area/{l['slug']}/", body)


def area_list():
    items = ''.join(f'''<a class="area-card" href="{u('area/' + l['slug'] + '/')}"><span class="area-card-t">{esc(l['title'])}</span>
<span class="area-card-d">{esc(l.get('lead', ''))}</span><span class="area-card-n">실제 현장 {len(local_cases(l))}건 →</span></a>''' for l in LOCALS)
    body = f'''
<section class="sec page-head">
  <div class="wrap">
    <nav class="crumb" aria-label="위치"><a href="{u('')}">홈</a> / 지역 안내</nav>
    <p class="eyebrow">지역 안내</p>
    <h1 class="h1">지역별 누수 · 하수구 안내</h1>
    <p class="lead">{esc(B['region'])} 출동. 지역마다 실제 현장과 함께 정리했습니다.</p>
    <div class="area-grid">{items}</div>
  </div>
</section>
<section class="sec"><div class="wrap">{call_block('우리 동네도 오시나요?', '평택을 중심으로 서울·경기 전 지역 출동 · 24시간 상담')}</div></section>
{ld_breadcrumb([('홈', ''), ('지역 안내', 'area/')])}'''
    return page(f"지역 안내 | {B['name']}", f"평택 누수탐지, 평택 하수구막힘 등 지역별 실제 현장과 해결 방법 안내. {B['region']} 출동, 24시간 상담 {B['phone']}.", 'area/', body)


# ---------------- English page (2026-11-26 길남: 평택·오산 거주 외국인·미군 가족 문의 시험) ----------------
EN_CASES = [
    ('2026-11-songtan-villa-floor-heating-leak', 'Songtan, Pyeongtaek · Villa',
     'Water coming up under the vinyl floor. We traced the leaking floor-heating pipe with hydrogen tracer gas, replaced it and restored the floor.'),
    ('2026-11-godeok-villa-heating-leak', 'Godeok, Pyeongtaek · Villa',
     'Water dripping into the unit below. We located the leaking heating pipe under the floor and repaired it.'),
    ('2026-11-pyeongtaek-poseung-school-sump-jetting', 'Poseung, Pyeongtaek · School',
     'Main drain line from the sump was blocked. Cleared it with high-pressure jetting and descaled the pipe.'),
]


def en_hero_pic():
    c = BY_SLUG.get('2026-10-godeok-villa-heating-thermal-check')
    if not c:
        return ''
    cover = c.get('cover') or (c['images'][0]['src'] if c['images'] else '')
    return (f'<figure class="en-pic"><span class="hx-main">{pic(cover, "Thermal camera image of floor-heating pipes in a Pyeongtaek villa", "(min-width: 960px) 520px, 100vw", lazy=False, priority=True)}</span>'
            '<figcaption>Thermal camera check of floor-heating pipes, Godeok, Pyeongtaek. No floor removed.</figcaption></figure>')


def en_home():
    canonical = SITE_URL + u('en/') if SITE_URL else ''
    rss_link = f'<link rel="alternate" type="application/rss+xml" title="{esc(B.get("name_en") or B["name"])} RSS" href="{esc(SITE_URL + u("rss.xml"))}">' if SITE_URL else ''
    kakao_btn = (f'<a class="btn btn-kakao btn-en-main" href="{esc(KAKAO)}" target="_blank" rel="noopener">{icon("talk", 22)}<span class="b-col"><small>Fastest for English</small><span>Message us on KakaoTalk</span></span></a>') if KAKAO else ''
    cards = []
    for slug, where, what in EN_CASES:
        c = BY_SLUG.get(slug)
        if not c:
            continue
        cover = c.get('cover') or (c['images'][0]['src'] if c['images'] else '')
        cards.append(f'''<a class="case-card" href="{u('case/' + slug + '/')}" hreflang="ko">
  <span class="case-img">{pic(cover, what, '(min-width: 1000px) 360px, (min-width: 640px) 50vw, 100vw')}</span>
  <span class="case-meta"><span>{esc(where)}</span></span>
  <span class="case-title">{esc(what)}</span>
</a>''')
    services = [
        ('drop', 'Leak detection', 'Pressure tests, hydrogen tracer gas and a thermal camera find the leak first, so we open only a small spot instead of tearing up the floor.'),
        ('floor', 'Floor heating & boiler pipes', 'Water under the floor, a boiler that keeps asking for water, or a leak into the apartment below.'),
        ('drain', 'Clogged drains & toilets', 'Sinks, toilets, floor drains and main sewer lines, including high-pressure jetting.'),
        ('toilet', 'Bathroom & pipe repair', 'Floor-drain replacement, grout and waterproofing around drains, pipe replacement.'),
    ]
    svc = ''.join(f'<li class="en-svc">{icon(i, 26)}<div><h3>{esc(t)}</h3><p>{esc(d)}</p></div></li>' for i, t, d in services)
    steps = [
        ('Send photos and your area', 'On KakaoTalk or by text. A photo of the leak or drain and the town you live in is enough to start.'),
        ('We explain what we think it is', 'Before any work, we tell you the likely cause and what the job involves.'),
        ('We find it with equipment and fix only what is needed', 'No guesswork demolition.'),
        ('You get before-and-after photos', 'So you, your landlord or housing office can see exactly what was done.'),
    ]
    st = ''.join(f'<li><b>{esc(a)}</b><span>{esc(b)}</span></li>' for a, b in steps)
    areas = 'Pyeongtaek (Songtan, Godeok, Paengseong), Osan, Cheonan, Asan, Suwon, Dongtan, Hwaseong, Yongin, Seoul (Gangnam) and the rest of Gyeonggi-do'
    ld = {'@context': 'https://schema.org', '@type': 'Plumber', 'name': B.get('name_en') or B['name'], 'alternateName': B['name'],
          'telephone': B['phone'], 'url': canonical, 'inLanguage': 'en', 'openingHours': 'Mo-Su 00:00-23:59',
          'areaServed': ['Pyeongtaek', 'Osan', 'Suwon', 'Dongtan', 'Hwaseong', 'Yongin', 'Cheonan', 'Seoul', 'Gyeonggi-do'],
          'knowsLanguage': ['ko', 'en']}
    name_en = esc(B.get('name_en') or B['name'])
    return f'''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>Plumber in Pyeongtaek &amp; Osan: Leaks, Clogged Drains, English on KakaoTalk | {name_en}</title>
<meta name="description" content="Water leak or clogged drain in Pyeongtaek or Osan? We find the exact spot before tearing up floors, then fix only what is broken. Send photos and message us in English on KakaoTalk, 24/7.">
<meta name="robots" content="{'index,follow' if INDEX else 'noindex,nofollow'}">
{f'<link rel="canonical" href="{esc(canonical)}">' if canonical else ''}
{rss_link}
{f'<link rel="alternate" hreflang="en" href="{esc(canonical)}"><link rel="alternate" hreflang="ko" href="{esc(SITE_URL + u(""))}"><link rel="alternate" hreflang="x-default" href="{esc(SITE_URL + u(""))}">' if SITE_URL else ''}
<meta property="og:type" content="website">
<meta property="og:title" content="Plumber in Pyeongtaek &amp; Osan: Leaks, Clogged Drains, English on KakaoTalk | {name_en}">
<meta property="og:description" content="Leak detection, clogged drains and pipe repair in Pyeongtaek, Osan and Gyeonggi. Message us in English.">
<meta property="og:image" content="{esc((SITE_URL or '') + u('og/default.jpg') + og_ver('og/default.jpg'))}"><meta property="og:url" content="{esc(canonical)}">
<meta name="twitter:card" content="summary_large_image">
<meta name="theme-color" content="#1F3D36">
<link rel="icon" href="{u('favicon.ico')}" sizes="48x48"><link rel="icon" href="{u('favicon-96.png')}" type="image/png" sizes="96x96"><link rel="icon" href="{u('favicon-192.png')}" type="image/png" sizes="192x192"><link rel="icon" href="{u('favicon.svg')}" type="image/svg+xml">
<link rel="apple-touch-icon" href="{u('apple-touch-icon.png')}">
<link rel="stylesheet" href="https://cdn.jsdelivr.net/gh/orioncactus/pretendard@v1.3.9/dist/web/variable/pretendardvariable-dynamic-subset.min.css">
<link rel="stylesheet" href="{u('assets/site.css')}?v={CSS_VER}">
{(f'<script async src="https://www.googletagmanager.com/gtag/js?id={B["ga4_id"]}"></script><script>window.dataLayer=window.dataLayer||[];function gtag(){{dataLayer.push(arguments)}}gtag("js",new Date());gtag("config","{B["ga4_id"]}");document.addEventListener("click",function(e){{var a=e.target.closest&&e.target.closest("a[href^=\'tel:\'],a[href^=\'sms:\'],a[href*=\'open.kakao.com\']");if(a){{gtag("event",a.href.indexOf("tel:")===0?"phone_click":(a.href.indexOf("kakao")>0?"kakao_click":"sms_click"),{{link_location:(a.className||"link"),page_path:location.pathname,lang:"en"}});}}}});</script>') if B.get('ga4_id') and INDEX else ''}
<script type="application/ld+json">{json.dumps(ld, ensure_ascii=False)}</script>
</head>
<body class="en">
<header class="top">
  <div class="wrap top-in">
    <a class="logo" href="{u('en/')}"><img class="logo-mark" src="{u('logo-120.webp')}" alt="" width="40" height="40"><span class="logo-text">{name_en}<span>Leak detection · Drains · Pipes</span></span></a>
    <a class="lang-sw" href="{u('')}" hreflang="ko" lang="ko">한국어</a>
    <a class="top-call" href="tel:{TEL}" aria-label="Call {esc(B['phone'])}">{icon('phone', 18)}<span>{esc(B['phone'])}</span></a>
  </div>
</header>
<main id="main">
<section class="hx">
  <div class="wrap hx-in">
  <div class="en-hero">
    <p class="live"><span class="dot" aria-hidden="true"></span>Pyeongtaek, Osan and all of Gyeonggi, 24/7</p>
    <h1>Leak or clogged drain? We find the cause and fix it.</h1>
    <p class="hx-sub">A local plumbing team based in Pyeongtaek with 20+ years in the trade. We work in homes and businesses across Pyeongtaek and Osan, including off-post housing near Camp Humphreys and Osan Air Base.</p>
    <div class="hx-cta">
      {kakao_btn}
      <div class="alt-row"><a class="btn btn-line-dark" href="sms:{SMS}">{icon("camera", 19)}<span>Text us photos</span></a><a class="btn btn-line-dark" href="tel:{TEL}">{icon("phone", 18)}<span>Call (Korean)</span></a></div>
    </div>
    <p class="en-lang">Our team speaks Korean. Write to us in English on KakaoTalk or by text and we will reply in English using a translator. Phone calls are in Korean.</p>
  </div>
  {en_hero_pic()}
  </div>
</section>

<section class="s2">
  <div class="wrap">
    <h2 class="h2">What we do</h2>
    <ul class="en-svcs">{svc}</ul>
  </div>
</section>

<section class="s2 s2-soft">
  <div class="wrap">
    <h2 class="h2">How it works</h2>
    <ol class="en-steps">{st}</ol>
  </div>
</section>

<section class="s2">
  <div class="wrap">
    <h2 class="h2">Recent jobs</h2>
    <p class="lead">Real jobs from the last few weeks. Full write-ups are in Korean.</p>
    <div class="case-grid">{''.join(cards)}</div>
  </div>
</section>

<section class="s2 s2-soft">
  <div class="wrap">
    <h2 class="h2">Where we go</h2>
    <p class="lead">{esc(areas)}.</p>
    <div class="cta en-cta">
      <div><p class="cta-title">Send a photo, get an answer</p><p class="cta-sub">KakaoTalk or text, in English. We reply as soon as we can, day or night.</p></div>
      <div class="cta-actions">{kakao_btn}<div class="alt-row"><a class="btn btn-line-dark" href="sms:{SMS}">{icon("camera", 19)}<span>Text us photos</span></a><a class="btn btn-line-dark" href="tel:{TEL}">{icon("phone", 18)}<span>Call (Korean)</span></a></div></div>
    </div>
  </div>
</section>
</main>
<footer class="foot">
  <div class="wrap">
    <p class="foot-name"><img src="{u('logo-120.webp')}" alt="" width="28" height="28">{name_en} ({esc(B['name'])})</p>
    <p>Business registration no. {esc(B['biz_no'])} · Phone <a href="tel:{TEL}">{esc(B['phone'])}</a></p>
    <p><a href="{u('')}" hreflang="ko" lang="ko">한국어 사이트</a></p>
  </div>
</footer>
<div class="dock" role="region" aria-label="Contact">
  <a class="dock-call" href="tel:{TEL}">{icon('phone', 20)}<span class="b-col"><small>Call (Korean)</small><b>{esc(B['phone'])}</b></span></a>
  {('<a class="dock-kakao" href="' + esc(KAKAO) + '" target="_blank" rel="noopener">' + icon('talk', 22) + '<span>Kakao</span></a>') if KAKAO else ''}
  <a class="dock-sms" href="sms:{SMS}">{icon('camera', 21)}<span>Text</span></a>
</div>
<script>(function(){{var c=document.querySelector('.hx-cta'),d=document.querySelector('.dock');if(!c||!d||!('IntersectionObserver' in window))return;new IntersectionObserver(function(e){{d.classList.toggle('dock-away',e[0].isIntersecting)}},{{rootMargin:'0px 0px -90px 0px'}}).observe(c)}})()</script>
</body>
</html>
'''


def write(path, content):
    full = os.path.join(OUT, path)
    os.makedirs(os.path.dirname(full), exist_ok=True)
    open(full, 'w', encoding='utf-8').write(content)


def rss_xml():
    """RSS 2.0 피드: 최신 현장일지·설비상식 30편 (본문 전체 content:encoded 포함)."""
    from email.utils import format_datetime
    from datetime import datetime, timezone, timedelta

    KST = timezone(timedelta(hours=9))

    def _iso(d):
        parts = [p for p in str(d or "").split("-") if p]
        return "-".join(parts) if len(parts) == 3 else ""

    def _rfc822(d):
        try:
            return format_datetime(datetime.strptime(_iso(d), "%Y-%m-%d").replace(hour=9, tzinfo=KST))
        except Exception:
            return ""

    def _cdata(s):
        return "<![CDATA[" + str(s).replace("]]>", "]]&gt;") + "]]>"

    def _abs_body(md):
        # md_to_html() 의 상대 경로(/cases/... , /v/... webp)를 절대 URL로 바꾼다
        return (md_to_html(md).replace('="/', '="' + SITE_URL + '/'))

    rows = []
    for c in CASES:
        rows.append((_iso(c.get("date")), c["title"], SITE_URL + u(f"case/{c['slug']}/"),
                     c.get("description", ""), _abs_body(c.get("body", "")), "현장일지"))
    for g in GUIDES:
        rows.append((_iso(g.get("date")), g["title"], SITE_URL + u(f"guide/{g['slug']}/"),
                     g.get("description", ""), _abs_body(g.get("body", "")),
                     GUIDE_CAT.get(g.get("category", ""), "설비 상식")))
    rows.sort(key=lambda r: r[0], reverse=True)

    items = []
    for d, title, link, desc, body, cat in rows[:30]:
        items.append(
            "<item>"
            f"<title>{esc(title)}</title>"
            f"<link>{esc(link)}</link>"
            f'<guid isPermaLink="true">{esc(link)}</guid>'
            f"<description>{_cdata(desc)}</description>"
            f"<content:encoded>{_cdata(body)}</content:encoded>"
            f"<category>{esc(cat)}</category>"
            + (f"<pubDate>{_rfc822(d)}</pubDate>" if _rfc822(d) else "")
            + "</item>"
        )
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<rss version="2.0" xmlns:content="http://purl.org/rss/1.0/modules/content/">'
        "<channel>"
        f"<title>{esc(B['name'])}</title>"
        f"<link>{esc(SITE_URL + u(''))}</link>"
        f"<description>{esc(B.get('tagline') or B['name'])}</description>"
        "<language>ko</language>"
        f"<lastBuildDate>{format_datetime(datetime.now(KST))}</lastBuildDate>"
        + "".join(items)
        + "</channel></rss>"
    )


def main():
    if os.path.exists(OUT):
        shutil.rmtree(OUT)
    shutil.copytree(os.path.join(ROOT, 'static'), OUT)
    write('index.html', home())
    write('en/index.html', en_home())
    write('case/index.html', case_list())
    for c in CASES:
        write(f"case/{c['slug']}/index.html", case_page(c))
    if LOCALS:
        write('area/index.html', area_list())
    for l in LOCALS:
        write(f"area/{l['slug']}/index.html", local_page(l))
    if GUIDES:
        write('guide/index.html', guide_list())
        for g in GUIDES:
            write(f"guide/{g['slug']}/index.html", guide_page(g))
    write('3d/index.html', models_page())
    write('404.html', page(f"페이지를 찾을 수 없습니다 | {B['name']}", '', '404.html',
                           f'<section class="sec page-head"><div class="wrap narrow"><h1 class="h1">페이지를 찾을 수 없습니다</h1>'
                           f'<p class="lead"><a href="{u("")}">홈으로 가기</a></p>{call_block("급하신가요?", "바로 전화 주세요.")}</div></section>'))
    if INDEX and SITE_URL:
        urls = [u(''), u('selfcheck/'), u('3d/'), u('en/')] + ([u('area/')] if LOCALS else []) + [u(f"area/{l['slug']}/") for l in LOCALS] + [u('case/')] + [u(f"case/{c['slug']}/") for c in CASES] + \
            ([u('guide/')] + [u(f"guide/{g['slug']}/") for g in GUIDES] if GUIDES else []) + \
            [u(m['page'].lstrip('/')) for m in M3D]   # 3D 페이지도 구글이 찾도록 사이트맵에 넣는다
        def _iso(d):
            parts = [p for p in str(d or '').split('-') if p]
            return '-'.join(parts) if len(parts) == 3 else ''
        _lp = os.path.join(ROOT, 'data/lastmod.json')   # tools/update_lastmod.py 가 만든 실제 게시·수정일
        LMD = json.load(open(_lp, encoding='utf-8')) if os.path.exists(_lp) else {}
        lm = {u(f"case/{c['slug']}/"): LMD.get(f"case/{c['slug']}") or _iso(c.get('updated') or c.get('date')) for c in CASES}
        lm.update({u(f"guide/{g['slug']}/"): LMD.get(f"guide/{g['slug']}") or _iso(g.get('updated') or g.get('date')) for g in GUIDES})
        lm[u('3d/')] = max(m['date'] for m in M3D)
        lm.update({u(m['page'].lstrip('/')): m.get('updated') or m['date'] for m in M3D})
        newest = max([v for v in lm.values() if v] or [''])
        for x in [u(''), u('selfcheck/'), u('en/'), u('case/'), u('guide/'), u('area/')]:
            lm.setdefault(x, newest)
        sm = ''.join(f'<url><loc>{esc(SITE_URL + x)}</loc>' + (f'<lastmod>{lm[x]}</lastmod>' if lm.get(x) else '') + '</url>' for x in urls)
        write('sitemap.xml', f'<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{sm}</urlset>')
        write('robots.txt', f'User-agent: *\nAllow: /\nSitemap: {SITE_URL}{u("sitemap.xml")}\n')
        write('rss.xml', rss_xml())
    else:
        write('robots.txt', 'User-agent: *\nDisallow: /\n')
    if SITE_URL:
        lines = [f"# {B['name']}", '', f"> {B['region']} 누수탐지·하수구 막힘·배관 공사 업체. 평택을 중심으로 출동하며, 가압 테스트·수소 탐지가스·열화상·색소 테스트·내시경·고압세척 장비로 원인을 찾고 필요한 곳만 고칩니다. {B['experience_label']}. 24시간 상담 {B['phone']}.", '',
                 f"- 상호: {B['name']} / 대표: {B['owner']} / 사업자등록번호: {B['biz_no']}", f"- 출동 지역: {', '.join(B['areas'] + B['areas_more'])}", f"- 네이버 블로그: {B['naver_blog']}", '',
                 '## 지역 안내'] + [f"- [{l['title']}]({SITE_URL}{u('area/' + l['slug'] + '/')}): {l.get('description', '')}" for l in LOCALS] + \
                ['', '## 실제 현장'] + [f"- [{c['title']}]({SITE_URL}{u('case/' + c['slug'] + '/')}) ({case_date(c)})" for c in CASES] + \
                ['', '## 3D 모형'] + [f"- [{m['title']}]({SITE_URL}{u(m['page'].lstrip('/'))}): {m['desc']}" for m in M3D] + \
                ['', '## 설비 상식'] + [f"- [{g['title']}]({SITE_URL}{u('guide/' + g['slug'] + '/')})" for g in GUIDES]
        write('llms.txt', '\n'.join(lines) + '\n')
    write('.nojekyll', '')
    print(f'built {len(CASES)} cases, {len(GUIDES)} guides -> {OUT} (BASE={BASE}, INDEX={INDEX})')


if __name__ == '__main__':
    main()
