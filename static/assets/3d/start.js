// 내집홈케어 3D 시작 관문 (2026-12-26 길남 승인)
// 그래픽 성능이 충분한 기기: 바로 3D 시작. 그래픽카드 없이 그리는 기기: 대표 그림을 먼저 보여 주고 단추를 누르면 시작.
// 3D(WebGL)를 못 쓰는 기기(구글봇 포함): 대표 그림과 설명 글만. 판단은 기기 성능으로만 하고, 누구인지(UA)는 보지 않는다.
// 주소에 ?still 이나 ?run 이 있으면 바로 시작(그림 뽑기·점검 도구용).
(function(){
 var D=document,src=D.getElementById('m3src'),ld=D.getElementById('loading'),q=new URLSearchParams(location.search);
 function run(){D.body.classList.remove('m3-wait');var s=D.createElement('script');s.type='module';s.textContent=src.textContent;D.body.appendChild(s);}
 function level(){ // 2 바로, 1 눌러서, 0 못 씀
  try{var g=null,c=D.createElement('canvas');g=c.getContext('webgl2')||c.getContext('webgl');if(!g)return 0;
   var i=g.getExtension('WEBGL_debug_renderer_info'),n=String(i?g.getParameter(i.UNMASKED_RENDERER_WEBGL):g.getParameter(g.RENDERER));
   var x=g.getExtension('WEBGL_lose_context');if(x)x.loseContext();
   return /swiftshader|llvmpipe|softpipe|software|basic render/i.test(n)?1:2;}catch(e){return 0;}}
 if(q.has('still')||q.has('run')){run();return;}
 var L=level();if(L===2){run();return;}
 var m=D.querySelector('meta[property="og:image"]'),t=D.querySelector('meta[property="og:title"]'),st=D.createElement('style');
 st.textContent='.m3-wait .ctrl,.m3-wait .views,.m3-wait .legend,.m3-wait .state:empty,.m3-wait .stage>:not(.loading){display:none!important}.m3-wait .stage{touch-action:auto}body.m3-wait .stage.stage{height:auto!important;min-height:0!important}.m3-wait .loading{position:static;flex-direction:column;gap:0;background:#EAE6DC}.m3-wait .loading::before{display:none}.m3-poster{display:block;width:100%;height:auto;max-height:70vh;object-fit:contain}.m3-go{pointer-events:auto;position:relative;z-index:1;display:flex;flex-direction:column;align-items:center;gap:10px;padding:14px 12px;text-align:center}.m3-go button{flex:none;background:#A8472A;border:0;color:#fff;font-size:17px;font-weight:800;padding:13px 24px;border-radius:999px;box-shadow:0 4px 14px rgba(0,0,0,.25)}.m3-go span{background:rgba(255,255,255,.94);color:#1E2723;font-size:13.5px;font-weight:700;padding:6px 12px;border-radius:9px}';
 D.head.appendChild(st);D.body.classList.add('m3-wait');var old=ld.innerHTML;ld.innerHTML='';
 if(m){var p=new Image();p.className='m3-poster';p.alt=t?t.content:'3D 모형 그림';p.src=new URL(m.content).pathname;ld.appendChild(p);}
 var b=D.createElement('div');b.className='m3-go';ld.appendChild(b);
 if(L===1){b.innerHTML='<span>이 기기에서는 3D가 느릴 수 있어 그림을 먼저 보여 드려요</span><button type="button">▶ 3D로 돌려 보기</button>';b.lastChild.onclick=function(){ld.innerHTML=old;run();};}
 else b.innerHTML='<span>이 기기에서는 3D 대신 그림으로 보여 드려요</span>';
})();
