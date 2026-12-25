// 내집홈케어 3D 화면 규칙 v2 공용 코드 (2026-12-25): 위 상태 단추·설명 한 줄, 아래 순서 바, 휴대폰 바텀 시트, 현장 사진 카드, 고른 부품으로 카메라 이동.
// 공용 틀(naejip-ops/templates/3d)이 아닌, 따로 만든 3D 페이지가 쓴다.
export function v2ui(o){
 const {THREE,stage,camera,controls,HOME,STILL}=o;
 const all=()=>typeof o.L==='function'?o.L():o.L;
 const key=o.key||(x=>x.id), name=o.name||(x=>typeof x.k==='function'?x.k():x.k);
 const infoEl=document.getElementById('info'), infoBody=document.getElementById('infoBody');
 const el=(t,c,h)=>{const e=document.createElement(t);e.className=c;if(h!=null)e.innerHTML=h;stage.appendChild(e);return e;};
 const ST=o.states||[];
 const pill=el('div','states'+(ST.length>3?' many':'')),cap=el('div','stcap'),ph=el('button','stphoto','<img alt=""><span></span>'),bar=el('div','steps','<button aria-label="이전 부품">‹</button><div class="st"></div><button aria-label="다음 부품">›</button>');
 const box=document.createElement('div');box.className='photobox';box.hidden=true;box.innerHTML='<img alt=""><p></p>';document.body.appendChild(box);box.onclick=()=>{box.hidden=true;};
 const [prev,txt,next]=bar.children;pill.hidden=!ST.length;
 const bs=ST.map(s=>{const b=document.createElement('button');b.textContent=s.label;if(s.cls)b.classList.add(s.cls);b.onclick=()=>{s.set();api.sync();if(s.view)o.flyTo(s.view[0],s.view[1],'state');o.ev&&o.ev('model3d_state',{label:s.label});};pill.appendChild(b);return b;});
 let sel=null,off=0,sig='';
 const list=()=>all().filter(x=>(!x.on||x.on())&&!(o.LITE&&x.lite));
 const mob=()=>stage.clientWidth<560;
 const val=v=>typeof v==='function'?v():v;
 const steps=()=>{const a=list(),i=a.findIndex(x=>key(x)===sel);txt.innerHTML=i<0?`<small>${a.length}개 부품</small>1번부터 보기`:`<small>${i+1}/${a.length}</small>${name(a[i])}`;prev.disabled=i<=0;next.disabled=i>=0&&i>=a.length-1;};
 const go=d=>{const a=list();if(!a.length)return;let i=a.findIndex(x=>key(x)===sel);i=i<0?0:Math.max(0,Math.min(a.length-1,i+d));if(key(a[i])!==sel)o.select(a[i]);};
 prev.onclick=()=>go(-1);next.onclick=()=>go(1);txt.onclick=()=>{if(!sel)go(0);else infoEl.classList.toggle('mini');};
 const api={
  list,
  renumber(){const L=all();L.forEach(x=>{x.n='';});list().forEach((x,i)=>{x.n=i+1;});L.forEach(x=>{if(x.pin)x.pin.textContent=x.n;});},
  sync(){if(STILL)return;let act=null;ST.forEach((s,i)=>{const on=!!s.on();bs[i].classList.toggle('on',on);if(on)act=s;});
   const c=val(act&&act.cap)||val(o.cap);cap.hidden=!c;if(c)cap.textContent=c;cap.className='stcap'+(act&&act.cls?' '+act.cls:'');
   const f=(act&&act.photo)||o.photo;ph.hidden=!f;if(f){ph.querySelector('img').src=f.src;ph.querySelector('img').alt=f.cap;ph.querySelector('span').textContent=f.label;ph.onclick=()=>{box.querySelector('img').src=f.src;box.querySelector('img').alt=f.cap;box.querySelector('p').textContent=f.cap;box.hidden=false;};}
   steps();},
  sel(x){if(STILL)return;sel=key(x);infoEl.classList.remove('mini');steps();if(o.noFly)return;
   if(x.view){o.flyTo(x.view[0],x.view[1],'focus');return;}
   const t=x.p().clone(),dir=camera.position.clone().sub(controls.target).normalize(),hd=HOME.pos.distanceTo(HOME.tgt);
   const d=Math.max(controls.minDistance*1.2,(o.focus||hd*.55)*(mob()?1.05:1));o.flyTo(t.clone().add(dir.multiplyScalar(d)),t,'focus');},
  shown(x){infoEl.scrollTop=0;const f=(o.infoPhoto||{})[key(x)];if(f&&!infoBody.querySelector('.vph')){const u=infoBody.querySelector('ul');if(u)u.insertAdjacentHTML('beforeend',`<li class="vph"><img src="${f.src}" alt="${f.cap}">${f.cap}</li>`);}
   const h=infoBody.querySelector('h3');if(h)h.onclick=()=>{if(mob())infoEl.classList.toggle('mini');};},
  close(){sel=null;infoEl.classList.remove('mini');steps();},
  frame(){if(STILL)return;const w=stage.clientWidth,h=stage.clientHeight,m=mob();
   const want=m&&infoEl.classList.contains('show')&&!infoEl.classList.contains('mini')?Math.round(infoEl.offsetHeight*.5):0;
   if(want!==off){off=want;if(want)camera.setViewOffset(w,h,0,want,w,h);else camera.clearViewOffset();}
   const a=list(),s=a.map(key).join();if(s!==sig){const first=!sig;sig=s;if(!first){o.relabel&&o.relabel();steps();}}
   // 서로 겹치는 번호는 하나만 보이고, 가까이 가면 나타난다(깜빡이지 않게 여유를 둠)
   const done=[];const lim=m?30:24;[...a].sort((x,y)=>(key(y)===sel)-(key(x)===sel)).forEach(x=>{if(!x.pin||x.sx==null)return;const cr=x.pin.classList.contains('crowd');const near=done.some(d=>Math.hypot(d.sx-x.sx,d.sy-x.sy)<(cr?lim+6:lim));x.pin.classList.toggle('crowd',near);if(!near&&x.vis)done.push(x);});},
  resized(){off=-1;}
 };
 if(STILL){[pill,cap,ph,bar].forEach(e=>e.remove());}
 new ResizeObserver(()=>{off=-1;}).observe(stage);
 return api;
}
