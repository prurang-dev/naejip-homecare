"""AI 실사 단면 이미지에 한글 설명을 얹는 공통 도구 (모든 이미지 같은 스타일).
글자 크기는 AGENT.md 규칙 30(1200px 기준 제목 48px·본문 34px 이상)을 2048px 원본에 맞춘 값. 라벨은 8자 안팎으로 짧게, 자세한 설명은 캡션·본문에.
사용: python3 tools/label_cutaway.py spec.json  (spec: {"src","out","items":[...]}, 좌표는 원본 픽셀)
item 종류:
  tag    {x,y,title,sub?,color:"navy|orange",anchor:"l|r|c"}
  badge  {x,y,text,color}                 원 안 글자(A·B·1·2)
  line   {x1,y1,x2,y2,dashed?}            흰 선 (깊이 경계 등)
  text   {x,y,text}                       외곽선 글자
  bracket{x1,x2,y,color}                  구간 표시
"""
import json,sys
from PIL import Image,ImageDraw,ImageFont
FONT='/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc'
COL={'navy':(31,61,54,232),'orange':(168,71,42,236)}  # 브랜드 B(2026-12): 포레스트 그린·테라코타
F=lambda s:ImageFont.truetype(FONT,s)
OUT_W=1200
CAPTION='내집홈케어 · AI 단면 이미지'

def render(spec):
    im=Image.open(spec['src']).convert('RGB'); W,H=im.size; k=W/2048
    d=ImageDraw.Draw(im,'RGBA')
    for it in spec['items']:
        t=it['type']; c=COL.get(it.get('color','navy'))
        if t=='tag':
            f=F(int(84*k)); fs=F(int(60*k)); pad=int(30*k)
            w=max(d.textlength(it['title'],font=f), d.textlength(it.get('sub',''),font=fs))+2*pad
            h=int(120*k)+(int(78*k) if it.get('sub') else 0)
            x=it['x']*k; y=it['y']*k
            if it.get('anchor')=='r': x-=w
            if it.get('anchor')=='c': x-=w/2
            d.rounded_rectangle([x,y,x+w,y+h],int(20*k),fill=c)
            d.text((x+pad,y+6*k),it['title'],font=f,fill=(255,255,255))
            if it.get('sub'): d.text((x+pad,y+116*k),it['sub'],font=fs,fill=(232,236,245))
        elif t=='badge':
            r=52*k; x=it['x']*k; y=it['y']*k
            d.ellipse([x-r,y-r,x+r,y+r],fill=c,outline=(255,255,255),width=int(4*k))
            f=F(int(66*k)); tw=d.textlength(it['text'],font=f)
            d.text((x-tw/2,y-r*0.85),it['text'],font=f,fill=(255,255,255))
        elif t=='line':
            d.line([it['x1']*k,it['y1']*k,it['x2']*k,it['y2']*k],fill=(255,255,255,210),width=int(4*k))
        elif t=='text':
            d.text((it['x']*k,it['y']*k),it['text'],font=F(int(it.get('size',60)*k)),fill=(255,255,255),stroke_width=int(4*k),stroke_fill=(20,30,50))
        elif t=='bracket':
            y=it['y']*k; x1=it['x1']*k; x2=it['x2']*k; cc=c[:3]+(255,)
            d.line([x1,y-14*k,x1,y,x2,y,x2,y-14*k],fill=cc,width=int(6*k))
    f=F(int(24*k)); tw=d.textlength(CAPTION,font=f)
    d.text((W-tw-20*k,H-42*k),CAPTION,font=f,fill=(255,255,255,230),stroke_width=int(3*k),stroke_fill=(0,0,0))
    im=im.resize((OUT_W,int(H*OUT_W/W)),Image.LANCZOS)
    im.save(spec['out'],quality=82,optimize=True)

if __name__=='__main__':
    for s in json.load(open(sys.argv[1])): render(s)
