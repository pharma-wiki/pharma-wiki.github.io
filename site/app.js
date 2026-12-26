'use strict';
{
// 공정서마다 정해진 책등 색. 사이트 전체에서 같은 색을 쓴다: [이름, 바탕, 글자]
const ORG={KP:['대한민국약전','#1746d1','#fff'],USP:['미국약전','#d93a22','#fff'],EP:['유럽약전','#0b8462','#fff'],BP:['영국약전','#f3b21b','#16181d'],JP:['일본약국방','#6c4bd8','#fff'],식약처:['식품의약품안전처'],MHRA:['영국 의약품규제청'],ICH:['국제의약품규제조화위원회'],EMA:['유럽의약품청'],'PIC/S':['의약품실사상호협력기구'],FDA:['미국 식품의약국'],EU:['유럽연합 집행위원회'],WHO:['세계보건기구']};
const org=p=>{const [n=p,c='#16181d',t='#fff']=ORG[p]||[];return {n,c,t}};
const TINT={vials:'#ffe3d6',flask:'#dfe9ff',chroma:'#ece6ff',blister:'#fff0c9',books:'#d8f3e9',compare:'#e4e9f2'};
const BOOKS=['KP','EP','BP','JP','USP'];
const TEAM={QC:'시험과 시험기준서',QA:'변경관리와 문서',DI:'기록과 전자시스템'};
// 기관 거르기 주소는 영문만 쓴다. 폴더 이름에 / 와 한글을 쓸 수 없어 새로고침하면 404가 났다(tools/pages.py의 SLUG와 같게)
const SLUG={'식약처':'MFDS','PIC/S':'PICS'},slug=p=>SLUG[p]||p,unslug=s=>Object.keys(SLUG).find(k=>SLUG[k]===s)||s;
const CATS={
  pharm:['공정서','공정서 개정','다섯 공정서의 개정 공지와 시행일입니다.'],
  gmp:['품질·GMP','품질·GMP 소식','식약처 지침과 해외 규제기관의 GMP 소식입니다.'],
  di:['DI','데이터 완전성','데이터 완전성과 전자 기록, AI 활용에 관한 소식과 기본 지침입니다.']};
// 새 소식이 아니라 늘 찾아보는 기본 지침
const LIB=[
  ['PIC/S','PI 041-1 GMP/GDP 환경의 데이터 관리와 완전성','2021-07-01','실사관이 데이터 관리를 어떻게 점검하는지 담은 지침','https://picscheme.org/docview/4234'],
  ['WHO','TRS 1033 Annex 4 데이터 완전성 가이드라인','2021','데이터 거버넌스와 전산시스템, 검토와 승인까지 다루는 기준','https://www.who.int/publications/m/item/annex-4-trs-1033'],
  ['FDA','데이터 완전성과 의약품 CGMP 준수 질의응답','2018-12','18개 질의응답으로 정리한 FDA의 해석','https://www.fda.gov/regulatory-information/search-fda-guidance-documents/data-integrity-and-compliance-drug-cgmp-questions-and-answers'],
  ['MHRA','GxP 데이터 완전성 지침과 정의','2018-03','GxP 전 분야에 적용하는 용어와 기대 수준','https://www.gov.uk/government/publications/guidance-on-gxp-data-integrity']];
const TPL='href="/template.xlsx" download="공정서_품목_템플릿.xlsx"';

const $=(s,r=document)=>r.querySelector(s),$$=(s,r=document)=>[...r.querySelectorAll(s)];
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const safe=u=>/^https:\/\//.test(u||'')?esc(u):'/';
const view=$('#view'),still=matchMedia('(prefers-reduced-motion:reduce)').matches;
const now=new Date(),today=new Date(now.getFullYear(),now.getMonth(),now.getDate());
const day=s=>{if(!s)return null;const [y,m=1,d=1]=s.split('-').map(Number);return new Date(y,m-1,d)};
const fmt=s=>String(s||'').replaceAll('-','.'); // 날짜는 어디서나 연도까지 쓴다
const left=s=>Math.round((day(s)-today)/864e5);
const stamp=s=>{const d=new Date(s);return s&&!isNaN(d)?new Intl.DateTimeFormat('ko-KR',{timeZone:'Asia/Seoul',year:'numeric',month:'2-digit',day:'2-digit',hour:'2-digit',minute:'2-digit',hour12:false}).format(d):''};
let N=[],ST=null,items=SAMPLE,file='',hits=[],fail='';

// ── 방문 통계 ───────────────────────────────────────
// 화면을 열 때 화면 주소, 이번 방문의 첫 화면인지, 이 브라우저에서 오늘 처음인지만 메일 프로그램에 보낸다.
// 쿠키, IP, 브라우저 정보는 보내지 않는다. 운영자는 주소 뒤에 ?count=off를 붙여 한 번 열면 자기 방문을 빼고 셀 수 있다.
// 실제 사이트에서만 센다(시험 서버에서 연 화면은 세지 않는다)
const COUNT='https://script.google.com/macros/s/AKfycbybxT5oJmC2F57moBPL0xsJ2XZY-pgOWWeenUzqs8ReTCjyCaUo5rxviTZaw18tq9E28w/exec';
const counting=(()=>{try{
  if(/[?&]count=off\b/.test(location.search))localStorage.setItem('pw-nocount','1');
  if(/[?&]count=on\b/.test(location.search))localStorage.removeItem('pw-nocount');
  return location.hostname==='pharma-wiki.github.io'&&!localStorage.getItem('pw-nocount')&&!!navigator.sendBeacon;
}catch{return false}})();
function hit(){
  if(!counting)return;
  try{
    const d=new Date().toLocaleDateString('sv',{timeZone:'Asia/Seoul'}),u=localStorage.getItem('pw-day')!==d,v=!sessionStorage.getItem('pw-visit');
    localStorage.setItem('pw-day',d);sessionStorage.setItem('pw-visit','1');
    navigator.sendBeacon(COUNT,JSON.stringify({act:'hit',p:location.pathname.slice(0,150),v:v?1:0,u:u?1:0}));
  }catch{} // 세지 못해도 화면에는 영향이 없다
}

// ── 조각들 ───────────────────────────────────────────
const spine=p=>{const o=org(p);return `<span class="spine" style="--c:${o.c};--t:${o.t}" title="${esc(o.n)}">${esc(p)}</span>`};
const ahead=n=>!!n.eff&&left(n.eff)>0;
const open=n=>['행정예고','의견모집'].includes(n.kind); // 아직 확정되지 않은 개정
const posted=n=>esc(n.postedNote||fmt(n.posted)+' 게시');
const dd=n=>!n.eff?'':left(n.eff)>0?`D-${left(n.eff)}`:left(n.eff)?'시행 중':'오늘 시행';
const when=n=>n.eff?`<span class="when ${ahead(n)?'hot':''}"><time>${fmt(n.eff)}</time> 시행${n.est?' 추정':''} <b>${dd(n)}</b></span>`:`<span class="when">${posted(n)}${open(n)?` <b>${esc(n.kind)}</b>`:''}</span>`;
const fresh=n=>!n.postedNote&&left(n.posted)>=-7&&left(n.posted)<=0?'<i class="new">새 글</i>':'';
const mineTag=n=>file&&hits.some(h=>h.n===n&&h.t!=='all')?'<i class="my">내 품목</i>':'';
const cat=c=>N.filter(n=>n.cat===c);
const link=n=>`/n/${encodeURIComponent(n.id)}`;
const pic=n=>TINT[n.topic]?n.topic:n.cat==='공정서'?'books':n.cat==='DI'?'chroma':'compare';
const img=(name,lazy=true)=>`<img src="/img/${name}.webp" alt="" width="1440" height="1080"${lazy?' loading="lazy"':''}>`;
const art=n=>`<span class="art" style="--b:${TINT[pic(n)]}">${img(pic(n))}</span>`;
const soon=()=>N.filter(ahead).sort((a,b)=>a.eff.localeCompare(b.eff)||!!a.est-!!b.est);
const empty=t=>`<p class="empty">${esc(t)}</p>`;
const source=n=>`<a class="btn" href="${safe(n.url)}" target="_blank" rel="noopener">원문 보기</a>`;
const WAIT='요약을 준비하고 있습니다. 그동안은 원문에서 확인해 주세요.';
const ai='<p class="ai">AI 요약이며 판단은 원문 기준입니다.</p>';

const row=n=>`<li><a class="row" href="${link(n)}">${art(n)}<span class="rb"><span class="rt">${spine(n.ph)}<span class="kind">${esc(n.kind)}</span>${fresh(n)}${mineTag(n)}</span><b>${esc(n.title)}</b><span class="rs">${esc(n.sum||WAIT)}</span></span><span class="rd">${when(n)}${n.eff?`<small>${posted(n)}</small>`:''}${n.chg.length?'<span class="has">변경대비표 있음</span>':''}</span></a></li>`;
const todo=(t,title='부서별로 확인할 일')=>{const k=Object.keys(TEAM).filter(x=>t?.[x]);return k.length?`<div class="todo"><h4>${title}</h4><dl>${k.map(x=>`<div><dt>${x}<small>${TEAM[x]}</small></dt><dd>${esc(t[x])}</dd></div>`).join('')}</dl></div>`:''};
const pair=(c,n)=>{const[o,w]=n.kind==='실사관 글'?['지적된 관행','기대하는 수준']:['기존','변경'];return `<div class="two"><div class="o"><h4>${o}</h4><p>${c.a?esc(c.a):'<span class="dim">공개 자료에 이전 내용이 없습니다. 원문에서 확인해 주세요.</span>'}</p></div><div class="n"><h4>${w}</h4><p>${esc(c.b)}</p></div></div>`};
const about=(n,h='h3')=>`<div class="about">${spine(n.ph)}<div><${h}>${esc(n.title)}</${h}><p>${esc(org(n.ph).n)}, ${posted(n)}${n.eff?`, ${when(n)}`:''}</p></div></div>`;
const changeTable=n=>n.chg.length?`<div class="ctable">${n.chg.map(c=>`<section><h3>${esc(c.k)}</h3>${pair(c,n)}${todo(c.todo,'할 일')}</section>`).join('')}</div>`:`<p class="note">공개된 공지에 바뀐 문구가 나와 있지 않아, 확인할 ${n.items.length?'품목과 항목':'항목'}만 정리했습니다.</p>`;
const itemTable=n=>`<div class="scroll"><table><thead><tr><th>품목</th><th>바뀌는 항목</th></tr></thead><tbody>${n.items.map(m=>`<tr><td><b>${esc(m[1]||m[0])}</b>${m[1]&&m[0]?`<small>${esc(m[0])}</small>`:''}</td><td>${esc(m[2]||'원문 확인')}</td></tr>`).join('')}</tbody></table></div>`;
const bullets=a=>`<ul class="dots">${a.map(g=>`<li>${esc(g)}</li>`).join('')}</ul>`;

// ── 첫 화면 배너 ──────────────────────────────────────
// 공정서마다 규칙으로 고른다: 60일 안에 시행 → 30일 안에 게시 → 가장 최근. 수집될 때마다 저절로 바뀐다
function headline(p){
  const a=N.filter(n=>n.ph===p&&n.cat==='공정서');
  const rich=n=>(n.head?2:0)+(n.chg.length?2:0)+(n.items.length?1:0);
  const recent=l=>l.sort((x,y)=>y.posted.localeCompare(x.posted)||rich(y)-rich(x))[0];
  return a.filter(n=>ahead(n)&&left(n.eff)<=60).sort((x,y)=>x.eff.localeCompare(y.eff)||rich(y)-rich(x))[0]
    ||recent(a.filter(n=>n.kind!=='행정예고'&&left(n.posted)>=-30))||recent(a);
}
let timer=0;
function hero(root){
  const L=BOOKS.map(headline).filter(Boolean);
  if(!L.length){root.hidden=true;return}
  const order=n=>ahead(n)?left(n.eff):999,H=[92,106,84,100,90];
  let i=L.indexOf([...L].sort((a,b)=>order(a)-order(b))[0]),run=!still;
  $('.shelf',root).innerHTML=L.map((n,k)=>{const o=org(n.ph);return `<button type="button" class="bk" role="tab" style="--c:${o.c};--t:${o.t};--k:${o.t==='#fff'?o.c:'#16181d'};--h:${H[k]}px"><b>${n.ph}</b><small>${o.n}</small><span>소식 ${N.filter(x=>x.ph===n.ph).length}건</span></button>`}).join('');
  const bk=$$('.bk',root),play=$('.play',root);
  const show=k=>{
    i=k;const n=L[i],o=org(n.ph);
    root.style.setProperty('--bg',o.c);root.style.setProperty('--fg',o.t);
    bk.forEach((b,x)=>b.setAttribute('aria-selected',x===i));
    $('.say',root).innerHTML=`<h1>${esc(n.head||n.short||n.title)}</h1><p>${esc(n.sum||n.title)}</p><div class="act"><a href="${link(n)}">${n.chg.length?'무엇이 바뀌나 보기':'자세히 보기'}</a>${when(n)}</div>`;
    $('.pic',root).innerHTML=img(pic(n),false);
  };
  const label=()=>play.textContent=run?'자동 넘김 멈추기':'자동 넘김 켜기';
  show(i);label();
  $('.shelf',root).onclick=e=>{const b=e.target.closest('.bk');if(b){run=false;label();show(bk.indexOf(b))}};
  play.onclick=()=>{run=!run;label();if(run)show((i+1)%L.length)};
  timer=setInterval(()=>{if(run&&!document.hidden&&!root.matches(':hover')&&!root.contains(document.activeElement))show((i+1)%L.length)},7000);
}

// 홈의 변경대비표. 소식을 고르고, 그 안의 항목을 고른다
function compare(root){
  const L=N.filter(n=>n.chg.some(c=>c.a)&&n.kind!=='행정예고').sort((a,b)=>open(a)-open(b)||(b.cat==='공정서')-(a.cat==='공정서')||b.posted.localeCompare(a.posted)).slice(0,4);
  if(!L.length){root.innerHTML=empty('아직 정리된 변경대비표가 없습니다.');return}
  let a=0,b=0;
  const draw=()=>{
    const n=L[a],C=n.chg.slice(0,6),c=C[b];
    root.innerHTML=`<div class="pick" role="tablist" aria-label="소식 고르기">${L.map((x,i)=>`<button type="button" role="tab" data-a="${i}" aria-selected="${i===a}">${spine(x.ph)}<span>${esc(x.short||x.title)}</span></button>`).join('')}</div>
      <div class="cmp">${about(n)}<nav role="tablist" aria-label="바뀐 항목">${C.map((x,i)=>`<button type="button" role="tab" data-b="${i}" aria-selected="${i===b}">${esc(x.k)}</button>`).join('')}</nav>
      <div class="body">${pair(c,n)}${todo(Object.keys(c.todo||{}).length?c.todo:n.todo)}<p class="ai">AI 요약이며 판단은 원문 기준입니다. <a href="/changes/${encodeURIComponent(n.id)}">변경대비표 전체 ${n.chg.length}줄 보기</a></p></div></div>`;
  };
  draw();
  root.onclick=e=>{
    const t=e.target.closest('button');if(!t)return;
    if(t.dataset.a){a=+t.dataset.a;b=0}else b=+t.dataset.b;
    draw();$(t.dataset.a?`[data-a="${a}"]`:`[data-b="${b}"]`,root).focus({preventScroll:true});
  };
}

// 시행 달력: 이번 달부터 열두 달을 알약 포장처럼
function calendar(root){
  const ms=[...Array(12)].map((_,i)=>new Date(today.getFullYear(),today.getMonth()+i,1));
  const at=m=>N.filter(n=>n.eff&&day(n.eff).getFullYear()===m.getFullYear()&&day(n.eff).getMonth()===m.getMonth()).sort((a,b)=>a.eff.localeCompare(b.eff));
  const first=ms.findIndex(m=>at(m).some(ahead)),any=ms.findIndex(m=>at(m).length);
  if(any<0){root.innerHTML=empty('앞으로 열두 달 안에 시행일이 정해진 개정이 없습니다.');return}
  const name=m=>`${m.getFullYear()}.${String(m.getMonth()+1).padStart(2,'0')}`;
  root.innerHTML=`<div class="foil">${ms.map((m,i)=>{const h=at(m);return h.length?`<button type="button" class="pk on" data-i="${i}" style="--c:${org(h[0].ph).c}"><i><em>${h.length}건</em></i>${name(m)}</button>`:`<div class="pk"><i></i>${name(m)}</div>`}).join('')}</div><div class="due" aria-live="polite"></div>`;
  const show=i=>{
    $$('.pk.on',root).forEach(b=>b.setAttribute('aria-pressed',+b.dataset.i===i));
    $('.due',root).innerHTML=at(ms[i]).map(n=>`<a href="${link(n)}">${spine(n.ph)}<b>${esc(n.title)}</b>${when(n)}</a>`).join('');
  };
  show(first<0?any:first);
  root.onclick=e=>{const b=e.target.closest('.pk.on');if(b)show(+b.dataset.i)};
}

// 개정 흐름(시간축). 공정서마다 한 줄: 점은 공지, 막대는 공지일부터 시행일까지, 붉은 세로선은 오늘.
// 품질·GMP는 시행일이 있는 소식만 아래에 줄을 따로 만든다. 색은 시행 전이거나 30일 안에 나온 소식에만 칠한다.
// 예전 공정서 개정 레이더의 시간축(old-main 가지)을 다시 만든 것. 외부 라이브러리 없이 SVG로 그린다
let ro=null;
const tw=s=>[...s].reduce((w,c)=>w+(/[가-힣]/.test(c)?13.2:/[A-Z0-9·]/.test(c)?8.4:6.8),0); // 글자 폭 어림
const cut=(s,k=16)=>[...s].length>k?[...s].slice(0,k-1).join('')+'…':s;
function timeline(root){
  let span=6,marks=[],pick=null,first=true;
  const mine=n=>!!file&&hits.some(h=>h.n===n&&h.t!=='all');
  const bar=n=>!!n.eff&&n.eff>n.posted;
  root.innerHTML=`<div class="tlbar"><div class="seg" role="group" aria-label="보는 기간">${[[6,'6개월 전부터'],[12,'1년 전부터']].map(([m,t])=>`<button type="button" data-m="${m}" aria-pressed="${m===span}">${t}</button>`).join('')}</div>
    <ul class="key"><li><i class="kd"></i>공지</li><li><i class="kb"></i>공지일부터 시행일까지</li><li><i class="ke"></i>시행일 추정</li><li><i class="kg"></i>지난 소식</li>${file?'<li><i class="km">내 품목</i>올린 품목에 해당</li>':''}</ul></div>
    <div class="tl"><div class="tlab" aria-hidden="true"></div><div class="tsc"><svg role="group" aria-label="공정서별 개정 흐름"></svg><div class="tip" hidden></div></div></div>
    <p class="tlhint">점이나 막대를 누르면 아래에 소식이 열립니다.</p><div class="due" aria-live="polite" hidden></div>`;
  const sc=$('.tsc',root),svg=$('svg',root),lab=$('.tlab',root),tip=$('.tip',root),due=$('.due',root);
  const draw=()=>{
    const W=Math.max(sc.clientWidth,720),P=20,rowH=28,top=34;
    const t0=new Date(today.getFullYear(),today.getMonth()-span,1);
    const t1=new Date(Math.max(+today+120*864e5,...N.filter(n=>n.eff).map(n=>+day(n.eff)))+45*864e5);
    const x=d=>P+Math.max(0,Math.min(1,(d-t0)/(t1-t0)))*(W-2*P);
    const inside=n=>day(n.posted)>=t0||!!n.eff&&day(n.eff)>=t0;
    const gmp=[...new Set(N.filter(n=>n.cat!=='공정서'&&n.eff&&inside(n)).map(n=>n.ph))];
    const lanes=[...BOOKS.map(p=>({p,ns:N.filter(n=>n.ph===p&&n.cat==='공정서'&&inside(n))})),
      ...gmp.map(p=>({p,g:1,ns:N.filter(n=>n.ph===p&&n.cat!=='공정서'&&n.eff&&inside(n))}))];
    let y=top,bg='',L='';marks=[];
    lanes.forEach((ln,li)=>{
      if(ln.g&&!lanes[li-1].g){y+=28;L+=`<b class="tg" style="top:${y-22}px">품질·GMP</b>`}
      const ms=ln.ns.filter(bar).map(n=>({ns:[n],a:x(day(n.posted)),b:x(day(n.eff)),bar:1})),dots=[];
      // 날짜가 붙어 있어 겹치는 공지는 숫자가 적힌 점 하나로 묶는다
      ln.ns.filter(n=>!bar(n)).sort((p,q)=>p.posted.localeCompare(q.posted)).forEach(n=>{const a=x(day(n.posted)),l=dots[dots.length-1];if(l&&a-l.a<12)l.ns.push(n);else dots.push({ns:[n],a,b:a})});
      const rows=[];
      [...ms,...dots].sort((p,q)=>p.a-q.a).forEach(m=>{
        const n=m.ns[0],k=m.ns.length;
        m.lab=k>1?(m.ns.every(z=>z.kind===n.kind)?`${n.kind} ${k}건`:`${cut(n.short||n.title,11)} 외 ${k-1}건`):cut(n.short||n.title);
        if(m.bar&&ahead(n))m.lab+=` · D-${left(n.eff)}`;
        m.my=m.ns.some(mine);m.hot=m.bar?ahead(n):m.ns.some(z=>left(z.posted)>=-30);
        m.w=tw(m.lab)+(m.my?52:0);
        m.flip=m.b+14+m.w>W-6; // 오른쪽 끝에 닿으면 글자를 왼쪽에 붙인다
        m.s=m.flip?Math.min(m.a,m.b)-14-m.w:Math.min(m.a,m.b)-10;m.e=m.flip?Math.max(m.a,m.b)+10:m.b+14+m.w;
        let r=rows.findIndex(z=>z<m.s-6);if(r<0){r=rows.length;rows.push(0)}rows[r]=m.e;
        m.y=y+7+r*rowH+rowH/2;marks.push(m);
      });
      const h=Math.max(1,rows.length)*rowH+14;
      bg+=`<rect x="0" y="${y}" width="${W}" height="${h}" class="ln${li%2?'':' z'}"/>`;
      L+=`<span style="top:${y+h/2-12}px">${spine(ln.p)}</span>`;
      y+=h;
    });
    const H=y+30,months=[];
    for(let d=new Date(t0);d<=t1;d=new Date(d.getFullYear(),d.getMonth()+1,1))months.push(d);
    const step=Math.ceil(66/((W-2*P)/months.length));
    let g=months.map((d,i)=>{const X=x(d);return `<line x1="${X}" x2="${X}" y1="${top}" y2="${y}" class="gl${d.getMonth()?'':' yr'}"/>${i%step||X+58>W?'':`<text x="${X+4}" y="${y+19}" class="ax">${d.getFullYear()}.${String(d.getMonth()+1).padStart(2,'0')}</text>`}`}).join('');
    const T=x(today);
    g+=`<line x1="${T}" x2="${T}" y1="${top-8}" y2="${y}" class="now"/><text x="${T}" y="${top-14}" text-anchor="middle" class="nowt">오늘</text>`;
    const mk=marks.map((m,i)=>{
      const n=m.ns[0],o=org(n.ph),c=m.hot?o.c:'#a3a9b5',Y=m.y;
      let s=`<g class="m${m.hot?'':' old'}${pick&&m.ns.some(z=>z.id===pick)?' sel':''}" tabindex="0" role="button" data-i="${i}" aria-label="${esc(m.ns.map(z=>`${z.ph} ${z.title}, ${fmt(z.posted)} 게시${z.eff?`, ${fmt(z.eff)} 시행${z.est?' 추정':''}`:''}`).join('. '))}">`;
      s+=`<rect class="hit" x="${m.s-4}" y="${Y-rowH/2+1}" width="${m.e-m.s+8}" height="${rowH-2}" rx="7"/>`;
      if(m.bar){
        s+=`<line x1="${m.a}" x2="${m.b}" y1="${Y}" y2="${Y}" stroke="${c}" class="bar${n.est?' est':''}"/>`;
        if(day(n.posted)>=t0)s+=`<circle cx="${m.a}" cy="${Y}" r="5" class="dot" stroke="${c}"/>`;
        s+=`<path d="M${m.b} ${Y-8}l8 8-8 8-8-8z" fill="${c}" class="dia"/>`;
      }else s+=m.ns.length>1?`<circle cx="${m.a}" cy="${Y}" r="10" fill="${c}" class="cl"/><text x="${m.a}" y="${Y+4}" text-anchor="middle" class="cln" fill="${m.hot?o.t:'#16181d'}">${m.ns.length}</text>`:`<circle cx="${m.a}" cy="${Y}" r="5.5" class="dot" stroke="${c}"/>`;
      let tx=m.flip?Math.min(m.a,m.b)-14:m.b+14;
      if(m.my){const bx=m.flip?tx-46:tx;s+=`<rect x="${bx}" y="${Y-10}" width="46" height="20" rx="4" class="myb"/><text x="${bx+23}" y="${Y+4}" text-anchor="middle" class="myt">내 품목</text>`;tx+=m.flip?-52:52}
      return s+`<text x="${tx}" y="${Y+4.5}" text-anchor="${m.flip?'end':'start'}" class="lb">${esc(m.lab)}</text></g>`;
    }).join('');
    svg.setAttribute('width',W);svg.setAttribute('height',H);svg.setAttribute('viewBox',`0 0 ${W} ${H}`);
    svg.innerHTML=bg+g+mk;lab.innerHTML=L;lab.style.height=H+'px';tip.hidden=true;
    if(first&&W>sc.clientWidth)sc.scrollLeft=T-sc.clientWidth*.35; // 좁은 화면에서는 오늘 근처부터 보이게
    first=false;
  };
  const at=e=>marks[+e.target.closest?.('.m')?.dataset.i];
  const show=m=>{
    tip.innerHTML=m.ns.slice(0,3).map(z=>`<p>${spine(z.ph)} ${esc(z.kind)}${mine(z)?' · 내 품목':''}<b>${esc(z.title)}</b><span>${fmt(z.posted)} 게시${z.eff?` · ${fmt(z.eff)} 시행${z.est?' 추정':''}${ahead(z)?` (D-${left(z.eff)})`:''}`:''}</span></p>`).join('')+(m.ns.length>3?`<p>외 ${m.ns.length-3}건</p>`:'');
    tip.hidden=false;
    const W=+svg.getAttribute('width'),H=+svg.getAttribute('height'),w=tip.offsetWidth,h=tip.offsetHeight;
    tip.style.left=Math.max(6,Math.min(Math.min(m.a,m.b)-12,W-w-6))+'px';
    tip.style.top=(m.y+18+h<H?m.y+18:Math.max(4,m.y-18-h))+'px';
  };
  const choose=m=>{
    pick=m.ns[0].id;
    $$('.m',svg).forEach(x=>x.classList.toggle('sel',x.dataset.i===String(marks.indexOf(m))));
    due.hidden=false;
    due.innerHTML=m.ns.map(n=>`<a href="${link(n)}">${spine(n.ph)}<b>${esc(n.title)}</b>${mineTag(n)}${when(n)}</a>`).join('');
  };
  sc.onpointermove=e=>{const m=at(e);if(m)show(m);else tip.hidden=true};
  sc.onpointerleave=()=>tip.hidden=true;
  sc.addEventListener('focusin',e=>{const m=at(e);if(m)show(m)});
  sc.addEventListener('focusout',()=>tip.hidden=true);
  sc.onclick=e=>{const m=at(e);if(m)choose(m)};
  sc.onkeydown=e=>{const m=at(e);if(m&&(e.key==='Enter'||e.key===' ')){e.preventDefault();choose(m)}};
  $('.seg',root).onclick=e=>{const b=e.target.closest('button');if(!b)return;span=+b.dataset.m;$$('button',b.parentNode).forEach(x=>x.setAttribute('aria-pressed',x===b));first=true;draw()};
  let w0=-1;
  ro?.disconnect();
  ro=new ResizeObserver(()=>{if(sc.clientWidth!==w0){w0=sc.clientWidth;draw()}});
  ro.observe(sc);
}

// ── 화면 ─────────────────────────────────────────────
const pages={
  home(){
    const s=soon();
    view.innerHTML=`<section class="stage"><div class="w hero"><div class="say"></div><div class="pic"></div><div class="shelf" role="tablist" aria-label="공정서 고르기"></div><button type="button" class="play"></button></div></section>
    <section class="w top">
      <div class="side"><a class="brief" href="/pharm">${img('blister')}<span><b>시행을 앞둔 개정 ${s.length}건</b>${s[0]?`가장 가까운 시행일 ${fmt(s[0].eff)}`:'시행일이 정해지면 알려 드립니다'}</span></a>
      <a class="mini" href="/changes">변경대비표 모아보기${img('compare')}</a>
      <a class="lnk" ${TPL}><span class="spine" style="--c:#0b8462;--t:#fff">XLSX</span>품목 양식 내려받기</a>
      <a class="lnk" href="/weekly"><span class="spine" style="--c:#1746d1;--t:#fff">MAIL</span>월요일마다 메일로 받기</a>
      <a class="lnk" href="/guide.html"><span class="spine" style="--c:#16181d;--t:#fff">HELP</span>처음이신가요? 이용 안내</a></div>
      <div class="mid"><div class="tabs" role="tablist" aria-label="소식 종류"></div><div class="rail"></div><button type="button" class="nx" aria-label="다음 소식 보기">›</button></div>
    </section>
    <section class="w sec"><div class="sh"><h2>개정 흐름 한눈에 보기</h2></div><div id="tline"></div></section>
    <section class="w sec"><div class="sh"><h2>시행일이 정해진 개정</h2><a href="/pharm">시행 달력 보기</a></div>${s.length?`<div class="cards">${s.slice(0,4).map(n=>`<a class="tile" href="${link(n)}" style="--c:${org(n.ph).c}"><span class="in">${spine(n.ph)}<b>${esc(n.title)}</b></span>${art(n)}<span class="ft">${when(n)}</span></a>`).join('')}</div>`:empty('시행 예정인 개정이 없습니다.')}</section>
    <section class="w sec"><div class="sh"><h2>무엇이 어떻게 바뀌었나</h2><a href="/changes">변경대비표 전체 보기</a></div><div id="cmp"></div></section>
    <section class="w sec"><div class="sh"><h2>분야별 새 소식</h2></div><div class="lists">${Object.entries(CATS).map(([k,[c]])=>`<div><h3><a href="/${k}">${c}<span>더보기</span></a></h3><ul>${cat(c).slice(0,6).map(n=>`<li><a href="${link(n)}" title="${esc(n.title)}">${spine(n.ph)}<b>${esc(n.title)}</b><time>${fmt(n.posted)}</time></a></li>`).join('')||`<li>${empty('아직 소식이 없습니다.')}</li>`}</ul></div>`).join('')}</div></section>
    <section class="w sec"><div class="mineb"><div><h2>품목 엑셀을 올리면<br>걸리는 개정만 골라 드립니다</h2><p>파일은 이 브라우저 안에서만 읽고 어떤 서버로도 보내지 않습니다.</p><a class="btn white" href="/mine">엑셀 올리기</a><a class="btn ghost" ${TPL}>양식 받기</a></div>${img('vials')}</div></section>`;
    hero($('.stage'));timeline($('#tline'));compare($('#cmp'));
    const T={'곧 시행':s,'최신 개정':cat('공정서'),'품질·GMP':cat('품질·GMP'),'DI':cat('DI')},tabs=$('.tabs'),rail=$('.rail');
    tabs.innerHTML=Object.keys(T).map(k=>`<button type="button" role="tab">${k}</button>`).join('');
    const show=k=>{
      $$('button',tabs).forEach(b=>b.setAttribute('aria-selected',b.textContent===k));rail.scrollLeft=0;
      rail.innerHTML=T[k].slice(0,10).map((n,i)=>`<a href="${link(n)}" style="animation-delay:${i*45}ms"><span class="rt">${spine(n.ph)}${fresh(n)}${mineTag(n)}</span><b>${esc(n.title)}</b><span class="rs">${esc(n.sum||WAIT)}</span>${when(n)}</a>`).join('')||empty('아직 소식이 없습니다.');
    };
    show(s.length?'곧 시행':'최신 개정');
    tabs.onclick=e=>{const b=e.target.closest('button');if(b)show(b.textContent)};
    $('.nx').onclick=()=>{const end=rail.scrollLeft+rail.clientWidth>=rail.scrollWidth-8;rail.scrollTo({left:end?0:rail.scrollLeft+rail.clientWidth*.8,behavior:still?'auto':'smooth'})};
  },
  list(key,f){
    const [c,h,d]=CATS[key],all=cat(c),orgs=[...new Set([...BOOKS,...all.map(n=>n.ph)])].filter(p=>all.some(n=>n.ph===p));
    if(!orgs.includes(f))f='';
    view.innerHTML=`<div class="w page"><header class="ph"><h1>${h}</h1><p>${d}</p></header>
      ${key==='pharm'?'<section id="cal" aria-label="시행 달력"></section>':''}
      <nav class="chips" aria-label="출처 고르기"><a href="/${key}"${f?'':' aria-current="true"'}>전체 ${all.length}</a>${orgs.map(p=>`<a href="/${key}/${encodeURIComponent(slug(p))}"${f===p?' aria-current="true"':''}>${spine(p)} ${org(p).n} ${all.filter(n=>n.ph===p).length}</a>`).join('')}</nav>
      <ul class="rows">${all.filter(n=>!f||n.ph===f).map(row).join('')||`<li>${empty('아직 소식이 없습니다.')}</li>`}</ul>
      ${key==='di'?`<section class="sec"><div class="sh"><h2>늘 찾아보는 기본 지침</h2></div><div class="lib">${LIB.map(([p,t,y,s,u])=>`<a href="${u}" target="_blank" rel="noopener">${spine(p)}<b>${t}</b><span>${s}</span><time>${fmt(y)} 발행</time></a>`).join('')}</div></section>`:''}</div>`;
    if(key==='pharm')calendar($('#cal'));
    return h;
  },
  changes(id){
    const L=N.filter(n=>n.chg.length||n.items.length||n.gen.length),n=L.find(x=>x.id===id)||L.find(x=>x.chg.some(c=>c.a))||L[0];
    if(!n){view.innerHTML=`<div class="w page"><h1>변경대비표</h1>${empty('아직 정리된 변경대비표가 없습니다.')}</div>`;return '변경대비표'}
    view.innerHTML=`<div class="w page"><header class="ph"><h1>변경대비표</h1><p>소식을 고르면 무엇이 어떻게 바뀌는지, 어느 부서가 무엇을 확인해야 하는지 볼 수 있습니다.</p></header>
      <div class="split"><nav class="idx" aria-label="소식 고르기">${L.map(x=>`<a href="/changes/${encodeURIComponent(x.id)}"${x===n?' aria-current="true"':''}>${spine(x.ph)}<span><b>${esc(x.short||x.title)}</b><time>${x.eff?`${fmt(x.eff)} 시행`:posted(x)}</time></span></a>`).join('')}</nav>
      <article class="doc">${about(n,'h2')}${changeTable(n)}${todo(n.todo,'이 소식 전체에서 부서별로 확인할 일')}
      ${n.gen.length?`<h3>일반시험법과 총칙</h3>${bullets(n.gen)}`:''}${n.items.length?`<h3>바뀌는 품목 ${n.items.length}개</h3>${itemTable(n)}`:''}${ai}
      <p class="acts">${source(n)}<a class="btn line" href="${link(n)}">소식 자세히 보기</a></p></article></div></div>`;
    return '변경대비표';
  },
  notice(id){
    const n=N.find(x=>x.id===id);if(!n)return pages.lost();
    const [key,[name]]=Object.entries(CATS).find(([,v])=>v[0]===n.cat)||['',['홈']],mine=file?hits.filter(h=>h.n===n):[];
    view.innerHTML=`<div class="w page"><a class="back" href="/${key}">‹ ${name}</a>
      <header class="cover" style="--b:${TINT[pic(n)]}"><div><span class="rt">${spine(n.ph)}<span class="kind">${esc(n.kind)}</span>${fresh(n)}${mineTag(n)}</span><h1>${esc(n.title)}</h1></div>${img(pic(n),false)}</header>
      <div class="split r"><article class="doc"><p class="sum">${esc(n.sum||WAIT)}</p>${n.partial?'<p class="ai">원문 분량이 많아 일부는 요약에 넣지 못했습니다.</p>':''}
      ${n.chg.length?`<h2>무엇이 바뀌나</h2>${changeTable(n)}`:''}${todo(n.todo)}
      ${n.gen.length?`<h2>일반시험법과 총칙 변경</h2>${bullets(n.gen)}`:''}
      ${n.items.length?`<h2>바뀌는 품목 ${n.items.length}개</h2>${itemTable(n)}`:''}${n.sum?ai:''}</article>
      <aside class="fact"><dl><dt>기관</dt><dd>${esc(org(n.ph).n)}</dd><dt>게시일</dt><dd>${esc(n.postedNote||fmt(n.posted))}</dd>${n.cat==='공정서'?`<dt>시행일</dt><dd>${n.eff?`${fmt(n.eff)}${n.est?' (추정)':''} <b>${dd(n)}</b>`:open(n)?'정해지지 않음':'원문 확인'}</dd>`:''}</dl>${mine.length?`<p class="hitn"><b>내 품목 ${new Set(mine.map(h=>h.it)).size}개</b>가 걸립니다. <a href="/mine">확인하기</a></p>`:''}${source(n)}</aside></div></div>`;
    return n.title;
  },
  mine(){
    const real=hits.filter(h=>h.t!=='all'),G=new Map();
    hits.forEach(h=>{if(!G.has(h.n))G.set(h.n,[]);G.get(h.n).push(h)});
    const rank=a=>a.some(h=>h.t==='direct')?0:a.some(h=>h.t==='weak')?1:2;
    const groups=[...G].sort((a,b)=>rank(a[1])-rank(b[1])||ahead(b[0])-ahead(a[0])||b[0].posted.localeCompare(a[0].posted));
    const used=new Set(items.flatMap(it=>{const f=PHS.filter(p=>it.ph[p]);return f.length?f:PHS})),gen=N.filter(n=>n.gen.length&&used.has(n.ph));
    const line=h=>`<tr><td><b>${esc(label(h.it))}</b><small>${esc([h.it.code,h.it.ko?h.it.en:''].filter(Boolean).join(' '))}</small></td><td><span class="t-${h.t}">${h.t==='direct'?'이름 일치':'같은 성분'}</span></td><td>${esc(h.m[2]||'원문 확인')}${h.t==='weak'?`<small>공지된 품목: ${esc(h.m[1]||h.m[0])}</small>`:''}</td></tr>`;
    const block=([n,hs])=>{
      const r=hs.filter(h=>h.t!=='all').sort((a,b)=>(a.t==='weak')-(b.t==='weak')),al=hs.filter(h=>h.t==='all');
      return `<section class="grp"><a href="${link(n)}">${about(n)}</a>${r.length?`<div class="scroll"><table><thead><tr><th>내 품목</th><th>구분</th><th>바뀌는 항목</th></tr></thead><tbody>${r.map(line).join('')}</tbody></table></div>`:''}${al.length?`<details><summary><b>${n.ph} 품목 ${al.length}개 전체 점검</b> ${esc(n.all)}</summary><p class="names">${al.map(h=>esc(label(h.it))).join(', ')}</p></details>`:''}</section>`;
    };
    view.innerHTML=`<div class="w page"><header class="ph"><h1>내 품목</h1><p>엑셀을 올리면 품목에 걸리는 개정만 골라 드립니다. 파일은 이 브라우저 안에서만 읽고 어떤 서버로도 보내지 않으며, 새로고침하면 지워집니다.</p></header>
      <div class="split"><div class="up"><label class="dropz" id="dz"><input type="file" id="file" accept=".xlsx,.xls,.csv">${img('blister',false)}<b>엑셀 파일을 끌어 놓거나 눌러서 선택</b></label><p class="err" id="err" role="alert" hidden></p><a class="btn line full" ${TPL}>품목 양식 내려받기</a>${file?'<button type="button" class="btn line full" id="reset">올린 품목 지우기</button>':''}
      <details><summary>양식 작성 방법</summary><ul class="dots"><li>영문명은 USP, EP, BP, JP 소식과 대조합니다.</li><li>국문 품목명은 KP 소식과 대조합니다. 회사 제품명이 아니라 공정서 이름(예: 도베실산칼슘정)을 적습니다.</li><li>자사 제품명은 결과에 보여 주기만 합니다. 원료는 비워 두고, 같은 공정서 품목을 쓰는 제품이 여럿이면 쉼표로 나눠 적습니다.</li><li>적용하는 공정서 칸에 O를 적습니다.</li><li>Besylate와 Besilate처럼 다른 표기는 영문 이표기에 적습니다.</li></ul></details></div>
      <div class="doc"><p class="sum" id="state">${file?`<b>${esc(file)}</b>의 품목 ${items.length}개를 대조했습니다.`:`아래는 <b>예시 품목 ${items.length}개</b>로 대조한 결과입니다.`} 바뀌는 품목에 걸리는 것은 <b>소식 ${new Set(real.map(h=>h.n)).size}건, 내 품목 ${new Set(real.map(h=>h.it)).size}개</b>입니다.</p>
      ${groups.map(block).join('')||empty('걸리는 개정이 없습니다. 영문명이 공정서 표제와 같은지, 공정서 칸에 O가 있는지 확인해 주세요.')}
      ${gen.length?`<h2>함께 확인할 일반시험법</h2><p>여러 품목에 한꺼번에 걸리는 변경입니다. 이 시험법을 쓰는 품목이 있는지 확인하세요.</p>${gen.map(n=>`<details class="gen"><summary>${spine(n.ph)} <b>${esc(n.short||n.title)}</b> ${n.gen.length}건</summary>${bullets(n.gen)}</details>`).join('')}`:''}
      <p class="ai">대조 결과는 1차 선별용이며 적용 여부는 공정서 원문으로 판단합니다.</p></div></div></div>`;
    const dz=$('#dz'),err=$('#err');
    const take=async f=>{
      if(!f)return;
      try{items=await readItems(f);file=f.name;hits=matchItems(items,N);render()}
      catch(e){err.hidden=false;err.textContent=e.message||'파일을 읽지 못했습니다.'}
    };
    $('#file').onchange=e=>take(e.target.files[0]);
    ['dragenter','dragover'].forEach(t=>dz.addEventListener(t,e=>{e.preventDefault();dz.classList.add('on')}));
    ['dragleave','drop'].forEach(t=>dz.addEventListener(t,e=>{e.preventDefault();dz.classList.remove('on')}));
    dz.addEventListener('drop',e=>take(e.dataTransfer.files[0]));
    if(file)$('#reset').onclick=()=>{items=SAMPLE;file='';hits=matchItems(items,N);render()};
    return '내 품목';
  },
  mail(to){
    const week=N.filter(n=>!n.postedNote&&left(n.posted)>=-7&&left(n.posted)<=0),L=(week.length?week:N).slice(0,3);
    view.innerHTML=`<div class="w page"><div class="join"><div><h1>새 소식을<br>월요일 아침에 보내 드립니다</h1>
      <p class="sum">공정서 개정과 국내외 품질 소식을 짧게 요약해 보냅니다. 새 소식이 없는 주에는 보내지 않고, 메일 아래쪽에서 언제든 수신을 거부할 수 있습니다.</p>
      <a class="btn" href="/mail.html">메일 주소 등록하기</a>
      <p class="ai">신청한 뒤 받은 확인 메일의 단추를 눌러야 구독이 시작됩니다. 회사 네트워크에서 신청이 안 되면 휴대폰으로 해 주세요.</p></div>
      <div class="letter" aria-label="메일 예시"><p><b>파마위키</b><span>메일은 이렇게 갑니다</span></p>${L.map(n=>`<a href="${link(n)}">${spine(n.ph)}<b>${esc(n.title)}</b><span class="rs">${esc(n.sum||WAIT)}</span>${when(n)}</a>`).join('')}</div></div>
      <section class="sec doc" id="privacy"><h2>개인정보 안내</h2><div class="scroll"><table><tbody>
      <tr><th scope="row">모으는 정보</th><td>메일 주소. 그 밖에 신청하고 확인한 시각을 함께 남깁니다.</td></tr>
      <tr><th scope="row">쓰는 곳</th><td>확인 메일과 주간 메일 발송에만 씁니다. 다른 곳에 제공하지 않습니다.</td></tr>
      <tr><th scope="row">보관 기간</th><td>수신을 거부하면 명단에서 바로 지웁니다. 확인하지 않은 신청은 7일 뒤 지웁니다.</td></tr>
      <tr><th scope="row">보관하는 곳</th><td>파마위키 운영자의 구글 계정에 있는 비공개 문서입니다. Google LLC의 서비스라 국외 서버에 저장될 수 있습니다.</td></tr>
      <tr><th scope="row">열람과 삭제 요청</th><td>파마위키 운영자, pharmawiki.news@gmail.com</td></tr></tbody></table></div>
      <p class="note">내 품목에 올린 엑셀 파일은 메일과 관계가 없으며, 브라우저 밖으로 나가지 않습니다. 사이트 방문 수는 화면 주소만 세며 개인 정보는 남기지 않습니다.</p></section></div>`;
    if(to==='privacy')requestAnimationFrame(()=>$('#privacy')?.scrollIntoView());
    return '주간 메일 받기';
  },
  status(){
    const state=s=>s.mode!=='auto'?'자동 수집 준비 중':s.error?`<b class="bad">실패</b> ${esc(plain(s.error))}`:!s.last_attempt?'첫 수집 전':stale(s)?'<b class="bad">중단 의심</b>':'정상';
    view.innerHTML=`<div class="w page"><header class="ph"><h1>수집 현황</h1><p>출처마다 마지막으로 확인한 시각과 실패 여부를 그대로 보여 드립니다.</p></header>${warnings().map(m=>`<p class="err">${esc(m)}</p>`).join('')}
      <div class="scroll"><table class="stt"><thead><tr><th>기관</th><th>출처</th><th>분야</th><th>방식</th><th>마지막 확인</th><th>상태</th></tr></thead><tbody>${(ST?.sources||[]).map(s=>`<tr><td>${spine(s.ph)}</td><td><a href="${safe(s.url)}" target="_blank" rel="noopener">${esc(s.name)}</a></td><td>${esc(s.cat||'')}</td><td>${s.mode==='auto'?'하루 네 번 자동':'손으로 정리'}</td><td>${s.mode==='auto'?stamp(s.last_success)||'아직 없음':fmt(s.last_success)}</td><td>${state(s)}</td></tr>`).join('')}</tbody></table></div>
      ${ST?.summary?.pending?`<p>요약을 기다리는 소식이 ${+ST.summary.pending}건 있습니다. 다음 수집 때 이어서 요약합니다.</p>`:''}${why()}</div>`;
    return '수집 현황';
  },
  // 이용 안내는 따라 하기 설명서(guide.html)로 옮겼다. 예전 /help 링크는 그리로 보낸다
  help(){
    location.replace('/guide.html');
    return '이용 안내';
  },
  sources(){
    const row=r=>`<tr>${r.map((x,i)=>i?`<td>${x}</td>`:`<th scope="row">${x}</th>`).join('')}</tr>`;
    // 실제 수집 범위와 어긋나지 않게, 수집기를 바꾸면 이 표도 고친다
    const scope=[['KP','행정예고와 확정 고시. 첨부된 신구 대비표에서 품목과 일반시험법을 뽑습니다.','제목에 대한민국약전이나 기준 및 시험방법이 없는 고시는 고르지 않습니다.'],
      ['JP','원안 의견모집 품목, 제정과 추보 고시, 시행통지, 정오표. 일본어 품목명은 영문 표제로 바꿉니다.','제정과 추보 고시는 바뀌는 품목이 수백 개라 전체 점검으로도 알립니다. 사전에 없는 품목명은 AI 번역이라고 표시합니다.'],
      ['EP','EDQM 공식 메일에 실린 새 판, Pharmeuropa, CEP 소식','모노그래프별 개정 목록은 EDQM 사이트가 자동 접속을 막아 읽지 못합니다. 품목 목록이 없는 개정 소식은 전체 점검으로 표시합니다.'],
      ['USP','USP 공식 메일에 실린 Revision Bulletin, IRA, 정오표, 개정 예고','메일에 실리지 않은 개정은 잡히지 않습니다. 품목 목록이 없는 개정 소식은 전체 점검으로 표시합니다.'],
      ['BP','연간 신판(손으로 정리)','개정 품목 목록이 공개되지 않아 신판마다 전체 점검으로 알립니다.']];
    const src=[['KP','식약처 제개정고시, 입법/행정예고','식약처 RSS에서 대한민국약전과 기준 및 시험방법 글을 골라 첨부 문서까지 읽습니다.'],
      ['식약처','공무원지침서, 민원인안내서','식약처 RSS에서 품질, GMP, 데이터 완전성 글을 고릅니다.'],
      ['JP','PMDA 일본약국방 원안 의견모집 현황','공개 PDF 표를 읽어 그달 의견모집에 새로 오른 품목을 모읍니다. 일본어 품목명은 영문 표제로 바꿔 씁니다.'],
      ['JP','PMDA 일본약국방 시행통지, 정오표','개정판별 통지 표에서 제정과 추보 고시, 시행통지, 정오표, 작성기본방침을 고르고 원문 PDF를 읽습니다. 새 개정판 페이지가 생기면 따라갑니다.'],
      ['EP','EDQM 공식 소식 메일','EDQM 사이트가 프로그램 접속을 막아 두어, 파마위키 계정으로 구독한 공식 메일을 읽습니다. 메일이 오는 때에 맞춰 올라옵니다.'],
      ['USP','USP 공식 소식 메일','EP와 같은 방법입니다.'],
      ['BP','영국약전 연간 신판 공지','개정 품목 목록이 공개되지 않아, 신판이 나올 때 손으로 정리합니다.'],
      ['ICH','ICH 뉴스','공식 RSS에서 품질(Q) 가이드라인과 총회 결과를 고릅니다. 임상, 비임상 소식은 싣지 않습니다.'],
      ['EMA','과학 가이드라인, GMP 실사, 의견수렴','공식 RSS에서 GMP와 품질 문서를 고르고 원문 PDF를 읽습니다. 동물약, 임상 문서는 싣지 않습니다.'],
      ['PIC/S','PIC/S 소식','공식 RSS에서 GMP Guide 개정과 권고문을 고릅니다.'],
      ['FDA','미국 관보(Federal Register)의 FDA 공고','FDA 사이트가 프로그램 접속을 막아 두어, FDA가 가이던스를 낼 때마다 싣는 관보 공고를 공개 API로 읽습니다. 의약품 품질, CGMP, CMC, 데이터 완전성 가이던스와 CGMP 규정 개정만 고르고, 의료기기, 동물약, 식품, 임상 공고는 싣지 않습니다. 경고장(Warning Letter)은 FDA 사이트에만 있어 가져오지 못합니다.'],
      ['EU','EU GMP 가이드(EudraLex Volume 4)','유럽연합 집행위원회의 GMP 가이드 문서 목록을 읽어 장(Chapter)이나 부속서(Annex)의 새 파일이 올라오면 원문 PDF를 요약합니다. 목록에 날짜가 없어 게시일은 파마위키가 처음 찾은 날입니다.'],
      ['MHRA','MHRA 실사관 블로그','공식 RSS에서 GMP와 데이터 완전성 글을 고릅니다.']];
    view.innerHTML=`<div class="w page doc help"><header class="ph"><h1>출처 및 근거</h1>
      <p>파마위키가 소식을 어디서 어떤 방법으로 가져오고, 요약과 대조 결과를 어떻게 만드는지 적었습니다. 사용법은 <a href="/guide.html">이용 안내</a>에서 따라 해 볼 수 있습니다.</p></header>
      <h2>소식을 가져오는 곳</h2>
      <p>정해진 공개 출처만 읽습니다. 하루 네 번 확인하도록 예약해 두어 보통 반나절 안에 올라오며, GitHub 사정으로 가끔 한두 번 건너뛸 수 있습니다. 이미 본 글은 다시 요약하지 않고, 새 글이나 내용이 바뀐 글만 요약합니다.</p>
      <div class="scroll"><table><thead><tr><th>기관</th><th>가져오는 곳과 방법</th></tr></thead><tbody>${src.map(([a,b,c])=>row([spine(a),`<b>${esc(b)}</b><br>${esc(c)}`])).join('')}</tbody></table></div>
      <p>출처마다 마지막으로 확인한 시각과 실패 여부는 <a href="/status">수집 현황</a>에서 볼 수 있습니다. 수집이 실패하면 화면 위쪽에도 알림이 뜹니다.</p>
      <h2 id="scope">공정서별로 잡히는 범위</h2>
      <p>모든 개정이 품목 단위로 잡히지는 않습니다. 공정서마다 공개하는 자료가 달라 아래처럼 차이가 있습니다. 바뀌는 품목 목록을 알 수 없는 개정은 <b>전체 점검</b>으로 표시해, 내 품목 대조에서 조용히 빠지지 않게 합니다.</p>
      <div class="scroll"><table><thead><tr><th>공정서</th><th>자동으로 잡히는 것</th><th>잡히지 않는 것과 대신 하는 일</th></tr></thead><tbody>${scope.map(([a,b,c])=>row([spine(a),esc(b),esc(c)])).join('')}</tbody></table></div>
      <h2>요약을 만드는 방법</h2><ul>
      <li>AI(Google Gemini)가 원문을 읽고 한국어 요약, 변경대비표, 부서별 할 일을 씁니다.</li>
      <li>요약에 원문에 없는 날짜, 수치, 품목이 들어가면 자동 검사에서 버리고 제목과 원문 링크만 싣습니다.</li>
      <li>품목명은 원문 표기를 그대로 둡니다. 내 품목 대조의 정확도가 여기에 달려 있기 때문입니다.</li>
      <li>공정서 본문은 싣지 않습니다. <b>AI 요약이며 판단은 원문 기준</b>입니다. 각 소식의 원문 링크로 꼭 확인해 주세요.</li></ul>
      <h2>검색창</h2><ul>
      <li>소식 제목, 요약, 품목명(영문과 국문), 시험법과 일반시험법, 변경대비표 항목, 기관 이름에서 찾습니다.</li>
      <li>예: <b>Metformin</b>, <b>잔류용매</b>, <b>안정성</b>, <b>PIC/S</b></li>
      <li>원문 PDF 전체를 뒤지지는 않습니다. 원문에만 있는 낱말은 찾지 못할 수 있습니다.</li>
      <li>결과는 위아래 화살표로 고르고 Enter로 엽니다.</li></ul>
      <h2>내 품목 대조</h2><ul>
      <li><a ${TPL}>품목 양식</a>을 내려받아 품목명(영문, 국문)을 채워 <a href="/mine">내 품목</a>에 올립니다.</li>
      <li>이름이 같은 품목, 같은 성분의 다른 제형, 품목 목록이 공개되지 않아 전체 점검이 필요한 개정으로 나눠 보여 줍니다.</li>
      <li>올린 파일은 이 브라우저 안에서만 읽고 어떤 서버로도 보내지 않습니다.</li></ul>
      <h2>주간 메일</h2><p>새 소식이 있는 주 월요일 아침에 요약을 보내 드립니다. <a href="/weekly">주간 메일</a>에서 신청하고, 메일 아래쪽에서 언제든 수신을 거부할 수 있습니다.</p>
      <h2>방문 통계와 개인정보</h2><ul>
      <li>방문 수를 세려고 화면을 열 때 화면 주소와, 그 방문의 첫 화면인지, 오늘 처음 온 것인지만 보냅니다. 쿠키, IP, 브라우저 정보는 남기지 않습니다.</li>
      <li>주간 메일 신청 정보는 <a href="/weekly/privacy">개인정보 안내</a>에 적었습니다.</li></ul>
      <p>틀린 내용이나 필요한 기능은 아래쪽 <b>제작자 정보</b>에서 메일로 알려 주세요.</p></div>`;
    return '출처 및 근거';
  },
  lost(){
    view.innerHTML='<div class="w page"><h1>찾는 화면이 없습니다</h1><p>주소가 바뀌었거나 지워진 소식입니다.</p><p><a class="btn" href="/">홈으로 가기</a></p></div>';
    return '찾는 화면이 없습니다';
  }
};

// 수집 현황 아래에 붙이는 '출처를 고른 이유'. 출처를 더하거나 빼면 여기도 고친다
const WHY=[
  ['식약처','KP','제개정고시, 행정예고','대한민국약전은 식약처 고시로 개정되므로 법적 효력이 생기는 원 출처입니다. 행정예고 단계에서 미리 알 수 있고 신구 대비표가 붙어 있습니다.'],
  ['식약처','식약처','공무원지침서, 민원인안내서','국내 GMP 실사와 허가 심사에서 실제로 쓰는 해석 기준입니다.'],
  ['일본 PMDA','JP','원안 의견모집 현황, 시행통지와 정오표','일본약국방 원안은 PMDA가 만들고 후생노동성이 고시합니다. 의견모집 목록으로 바뀔 품목을 미리 알고, 시행통지와 정오표로 확정된 개정을 확인합니다.'],
  ['EDQM','EP','공식 소식 메일','유럽약전을 발행하는 곳입니다. 새 판 발행과 시행일, Pharmeuropa(의견수렴), CEP 소식이 여기서 나옵니다.'],
  ['USP','USP','공식 소식 메일','USP-NF를 발행하는 곳입니다. Revision Bulletin, IRA, 개정 예고(Notice of Intent) 같은 공식 개정 공지가 여기서 나옵니다.'],
  ['영국약전위원회','BP','연간 신판 공지','영국약전은 매년 8월에 새 판이 나와 다음 해 1월 시행됩니다. 개정 품목 목록이 공개되지 않아 신판 때 전체 점검을 알립니다.'],
  ['ICH','ICH','ICH 뉴스','국제 가이드라인의 원 발행처입니다. 식약처가 2016년 ICH 정회원이 되어 ICH 가이드라인(특히 품질 Q 시리즈)이 국내 규정에 반영됩니다.'],
  ['유럽의약품청','EMA','과학 가이드라인, GMP 실사, 의견수렴','EU GMP 가이드와 부속서(Annex) 개정을 내는 곳입니다. 부속서는 PIC/S와 함께 개정되고, ICH 가이드라인의 EU 시행일도 여기서 나옵니다.'],
  ['PIC/S','PIC/S','PIC/S 소식','식약처가 2014년에 가입한 GMP 실사 국제기구입니다. 국내 GMP 기준이 PIC/S GMP 가이드와 같은 수준으로 운영되므로 가이드 개정이 국내 기준 변화의 예고가 됩니다.'],
  ['미국 FDA','FDA','관보에 실린 가이던스와 규정 공고','미국에 수출하거나 FDA 실사를 받는 곳의 기준입니다. 국내 업체도 FDA 가이던스를 품질 시스템의 참고 기준으로 많이 씁니다. 관보는 FDA가 가이던스를 낼 때마다 공식 공고를 싣는 곳입니다.'],
  ['유럽연합 집행위원회','EU','EU GMP 가이드(EudraLex Volume 4)','EU GMP 가이드의 장과 부속서 원문을 확정해 싣는 곳입니다. PIC/S GMP 가이드와 내용이 거의 같아, 개정되면 국내 GMP 기준에도 곧 반영됩니다.'],
  ['영국 MHRA','MHRA','실사관 블로그','실사관이 직접 쓰는 지적 사례와 기대 수준입니다. 널리 쓰이는 GxP 데이터 완전성 지침을 낸 곳이라 DI 분야의 기준점입니다.']];
const why=()=>`<section class="sec doc help"><h2>출처를 고른 이유</h2>
  <p>품질 업무에 실제로 영향을 주는 기준을 만드는 곳의 공식 자료만 고릅니다. 다른 곳이 옮겨 적은 뉴스가 아니라 원래 발행처에서 바로 가져옵니다.</p>
  <ul><li><b>원 발행처</b>: 그 기준을 직접 만들거나 고치는 기관</li><li><b>국내 업무에 영향</b>: 식약처 규정에 반영되거나 수출과 원료 품질에 쓰이는 기준</li>
  <li><b>공개 자료</b>: 유료 구독 본문이나 로그인이 필요한 자료는 쓰지 않음</li><li><b>미리 알 수 있음</b>: 확정 공지뿐 아니라 의견수렴과 예고 단계부터 받아 대비할 시간을 벌 수 있는 곳</li></ul>
  <div class="scroll"><table><thead><tr><th>기관</th><th>가져오는 것과 고른 이유</th></tr></thead><tbody>${WHY.map(([o,p,f,r])=>`<tr><th scope="row">${spine(p)}</th><td><b>${esc(o)} · ${esc(f)}</b><br>${esc(r)}</td></tr>`).join('')}</tbody></table></div>
  <p>FDA 지적 사례와 지침은 앞으로 넣을 예정입니다. 지금은 DI 메뉴에 FDA와 WHO의 데이터 완전성 기본 지침을 함께 걸어 두었습니다.</p></section>`;

// ── 수집 실패 알림 ────────────────────────────────────
// 실패 기록이 없어도 이틀 넘게 성공하지 못했으면 수집이 멈춘 것으로 본다
const stale=s=>s.last_attempt&&(!s.last_success||Date.now()-new Date(s.last_success)>48*36e5);
// status.json의 오류는 프로그램이 남긴 말이라, 화면에는 알아듣기 쉬운 말로 바꿔 보인다. 원래 말은 status.json과 실행 기록에 남는다
function plain(e){
  const [,k,m]=String(e||'').match(/^(\w+): ([\s\S]*)$/)||[,'',String(e||'')],h=m.match(/HTTP Error (\d+)/);
  if(m.startsWith('첨부 처리 실패'))return '첨부 파일을 읽지 못했습니다';
  if(h)return `서버가 오류를 돌려줬습니다(HTTP ${h[1]})`;
  if(/^(URLError|TimeoutError|Connection\w*Error|RemoteDisconnected|OSError)$/.test(k))return '서버에 접속하지 못했습니다';
  return /[가-힣]/.test(m)?m:'내용을 읽지 못했습니다';
}
function warnings(){
  const m=[];
  if(fail)m.push(fail);
  if(!ST)m.push('수집 상태 파일을 읽지 못했습니다. 소식이 최신이 아닐 수 있습니다.');
  (ST?.sources||[]).filter(s=>s.mode==='auto').forEach(s=>{if(s.error)m.push(`${s.name}: ${plain(s.error)}. ${s.last_success?`마지막 확인 ${stamp(s.last_success)}`:'아직 확인한 적 없음'}`);else if(stale(s))m.push(`${s.name}: 이틀 넘게 수집되지 않았습니다.`)});
  if(ST?.summary?.error)m.push('AI 요약을 만들지 못했습니다. 다음 수집 때 다시 시도합니다.');
  return m;
}
function strip(){
  const w=warnings(),s=soon()[0],a=$('#stripLink'),t=$('#stripText');
  if(w.length){t.textContent=w.length>1?`${w[0]} 외 ${w.length-1}건`:w[0];a.textContent='수집 현황 보기';a.href='/status';$('#strip').classList.add('bad')}
  else if(s&&left(s.eff)<=60){t.textContent=`${fmt(s.eff)} 시행, ${s.short||s.title} (D-${left(s.eff)})`;a.textContent='확인하기';a.href=link(s)}
  else return;
  $('#strip').hidden=false;
}

// ── 화면 이동 ─────────────────────────────────────────
const pos=new Map();
let last=null,viaLink=false;
// 주소는 /pharm, /n/<id> 같은 진짜 경로다. 배포할 때 주소마다 같은 화면을 만들어 둔다(tools/pages.py)
const here=()=>location.pathname.replace(/\/+$/,'')||'/';
const parts=()=>here().slice(1).split('/').map(x=>{try{return decodeURIComponent(x)}catch{return x}});
function render(){
  clearInterval(timer);ro?.disconnect();ro=null;
  const [p='',a='']=parts();
  const t=!p?pages.home():CATS[p]?pages.list(p,unslug(a)):p==='changes'?pages.changes(a):p==='n'?pages.notice(a):p==='mine'?pages.mine():p==='weekly'?pages.mail(a):p==='status'?pages.status():p==='sources'?pages.sources():p==='help'?pages.help():pages.lost();
  document.title=t?`${t} | 파마위키`:'파마위키 | 공정서와 제약 품질 소식';
  const c=N.find(n=>n.id===a)?.cat,on=p==='n'?Object.keys(CATS).find(k=>CATS[k][0]===c)||'n':p;
  $$('#gnb a').forEach(x=>x.getAttribute('href')==='/'+on?x.setAttribute('aria-current','page'):x.removeAttribute('aria-current'));
  const m=$('#gnb [aria-current]');if(m)$('#gnb').scrollLeft=m.offsetLeft-80; // 좁은 화면에서 지금 메뉴가 가려지지 않게
}
function go(){
  // 링크로 왔으면 맨 위, 뒤로 가기로 왔으면 보던 자리. 같은 메뉴 안에서 거르기만 바꾸면 그대로 둔다
  const [p]=parts(),same=p===last&&(p==='changes'||!!CATS[p]),y=viaLink?(same?scrollY:0):pos.get(here())||0;
  viaLink=false;last=p;
  const work=()=>{render();scrollTo({top:y,behavior:'instant'})};
  hit();
  // 빠르게 연달아 넘기면 앞의 전환 효과가 취소되는데, 그건 오류가 아니다
  if(document.startViewTransition&&!still&&!same)document.startViewTransition(work).ready.catch(()=>{});else work();
}
function nav(u){
  const to=u.replace(/\/+$/,'')||'/';
  if(to===here()){scrollTo({top:0,behavior:still?'auto':'smooth'});return}
  pos.set(here(),scrollY);viaLink=true;history.pushState(null,'',to);go();
}
document.addEventListener('click',e=>{
  // 사이트 안 화면 이동만 가로챈다. 파일(양식, mail.html), 새 창, Ctrl 클릭은 브라우저에 맡긴다
  const a=e.target.closest('a[href^="/"]');
  if(a&&!a.target&&!a.hasAttribute('download')&&!/\.\w+$/.test(a.pathname)&&!e.ctrlKey&&!e.metaKey&&!e.shiftKey&&!e.altKey&&!e.button){e.preventDefault();$('#drop').hidden=true;nav(a.pathname)}
  const o=e.target.closest('[data-open]');if(o)$('#'+o.dataset.open).showModal();
  if(e.target.matches('dialog')||e.target.closest('[data-close]'))e.target.closest('dialog').close();
  if(!e.target.closest('.search'))$('#drop').hidden=true;
});
addEventListener('popstate',go);
history.scrollRestoration='manual'; // 보던 자리는 go()가 되돌린다
// 예전 주소(/#/n/...)로 들어오면 새 주소로 바꾼다. 메일과 공유된 링크에 남아 있다.
// GitHub Pages가 /pharm을 /pharm/으로 바꿔 여는 것도 여기서 정리한다.
// 주간 메일 안내는 /weekly다. /mail은 GitHub Pages가 mail.html(신청 양식)로 연결한다
function tidy(){
  const old=/^#\//.test(location.hash),p=old?location.hash.slice(1).replace(/^\/mail(?=\/|$)/,'/weekly'):location.pathname;
  // 예전 기관 주소(/gmp/PIC%2FS, /gmp/식약처)는 영문 주소로 바꾼다
  const to=(p.replace(/\/+$/,'')||'/').replace(/^(\/[^/]+\/)([^/]+)$/,(s,a,b)=>{if(!CATS[a.slice(1,-1)])return s;let d=b;try{d=decodeURIComponent(b)}catch{}return SLUG[d]?a+SLUG[d]:s})+(old?'':location.hash);
  if(to!==location.pathname+location.hash)history.replaceState(null,'',to);
}
tidy();
addEventListener('hashchange',()=>{if(/^#\//.test(location.hash)){tidy();go()}});
$('.skip').onclick=e=>{e.preventDefault();view.focus()};
$('#stripClose').onclick=()=>$('#strip').hidden=true;

// ── 검색: 제목, 요약, 품목명, 시험법에서 찾는다 ─────────
const q=$('#q'),drop=$('#drop');
function find(){
  const t=q.value.trim().toLowerCase(),k=norm(t);
  if(!t){drop.hidden=true;return []}
  const r=N.map(n=>{
    const m=k.length>1&&n.items.find(i=>i.slice(0,2).some(x=>norm(x).includes(k)));
    const s=[n.title,n.short,n.ph,org(n.ph).n,n.kind,...n.gen,...n.chg.map(c=>c.k)].join(' ').toLowerCase();
    return m||s.includes(t)?{n,w:2,m}:(n.sum||'').toLowerCase().includes(t)?{n,w:1}:null;
  }).filter(Boolean).sort((a,b)=>b.w-a.w||b.n.posted.localeCompare(a.n.posted)).slice(0,8);
  drop.hidden=false;
  drop.innerHTML=r.map(({n,m})=>`<a href="${link(n)}">${spine(n.ph)}<span><b>${esc(n.title)}</b>${m?`<small>${esc(m[1]||m[0])}: ${esc(m[2]||'원문 확인')}</small>`:''}</span><time>${fmt(n.posted)}</time></a>`).join('')||'<p>찾는 소식이 없습니다. 성분명이나 시험법 이름으로 찾아보세요.</p>';
  return r;
}
q.oninput=q.onfocus=find;
q.onkeydown=e=>{if(e.key==='Escape')drop.hidden=true;if(e.key==='ArrowDown'){e.preventDefault();$('a',drop)?.focus()}};
drop.onkeydown=e=>{
  const a=document.activeElement;
  if(e.key==='ArrowDown'){e.preventDefault();a.nextElementSibling?.focus()}
  if(e.key==='ArrowUp'){e.preventDefault();(a.previousElementSibling||q).focus()}
  if(e.key==='Escape'){q.focus();drop.hidden=true}
};
$('#searchForm').onsubmit=e=>{e.preventDefault();const r=find();if(r[0]){drop.hidden=true;q.blur();nav(link(r[0].n))}};

// 메일 주소는 긁어 가는 프로그램을 피하려고 화면에서 조립한다
const mail=['didandcl','naver.com'].join('@');
$('#mkMail').textContent=mail;
$('#mkSend').href=`mailto:${mail}?subject=${encodeURIComponent('파마위키 의견')}`;
// 버전과 업데이트 이력(site/versions.json, 최신이 맨 앞). 못 읽어도 다른 화면에는 영향이 없다
const vdate=s=>{const [y,m,d]=s.split('-').map(Number);return `${y}년 ${m}월 ${d}일`};
const vlist=v=>`<ul>${v.items.map(t=>`<li>${esc(t)}</li>`).join('')}</ul>`;
const showVer=V=>{
  if(!Array.isArray(V)||!V.length){$('#mkV').textContent='확인하지 못함';return}
  const [c,...old]=V;
  $('#mkV').textContent=`${c.v} (${vdate(c.date)})`;
  $('#ftVer').textContent=`버전 ${c.v} · ${vdate(c.date)}`;$('#ftVer').hidden=false;
  $('#mkVer').innerHTML=`<h3>${old.length?'이번 업데이트':'처음 공개한 기능'}</h3>${vlist(c)}${old.length?`<details><summary>지난 업데이트 ${old.length}건</summary>${old.map(v=>`<h4>${esc(v.v)} <span>${vdate(v.date)}</span></h4>${vlist(v)}`).join('')}</details>`:''}`;
  $('#mkVer').hidden=false;
};
$('#mkCopy').onclick=async e=>{try{await navigator.clipboard.writeText(mail);e.target.textContent='복사했습니다'}catch{e.target.textContent='위 주소를 직접 복사해 주세요'}};

// 머리의 오늘 날짜와 마지막으로 소식을 확인한 시각(한국 시간). 자정을 넘기면 날짜를 바꾼다
const KST=o=>new Intl.DateTimeFormat('ko-KR',{timeZone:'Asia/Seoul',...o});
const ymd=d=>d.toLocaleDateString('sv',{timeZone:'Asia/Seoul'});
function clock(){
  const d=new Date(),t=$('#todayD');
  t.textContent=KST({year:'numeric',month:'long',day:'numeric',weekday:'long'}).format(d);t.dateTime=ymd(d);
  const c=(ST?.sources||[]).filter(s=>s.mode==='auto').map(s=>s.last_success).filter(Boolean).sort().pop(),e=c&&new Date(c);
  if(!e||isNaN(e))return;
  $('#todayC').textContent=`${ymd(e)===ymd(d)?'오늘':fmt(ymd(e))} ${KST({hour:'2-digit',minute:'2-digit',hourCycle:'h23'}).format(e)} 소식 확인`;
  $('#todayC').hidden=false;
}
clock();setInterval(clock,6e4);

const get=async f=>{const r=await fetch(f,{cache:'no-cache'});if(!r.ok)throw new Error(`${f} ${r.status}`);return r.json()};
(async()=>{
  const [n,s,v]=await Promise.allSettled([get('/data/notices.json'),get('/data/status.json'),get('/versions.json')]);
  showVer(v.status==='fulfilled'?v.value:null);
  if(s.status==='fulfilled')ST=s.value;
  clock();
  if(n.status==='fulfilled')N=n.value.map(x=>({...x,cat:x.cat||'공정서',items:x.items||[],gen:x.gen||[],chg:x.chg||[]})).sort((a,b)=>b.posted.localeCompare(a.posted));
  else fail='소식 데이터를 불러오지 못했습니다. 새로고침 후 다시 시도해 주세요.';
  hits=matchItems(items,N);strip();last=parts()[0];
  if(fail)view.innerHTML=`<div class="w page"><h1>소식을 불러오지 못했습니다</h1><p>잠시 뒤 새로고침해 주세요.</p></div>`;
  else render();
  hit();
})();
}
