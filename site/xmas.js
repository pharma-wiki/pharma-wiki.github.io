// 연말 장식: 한국 시간 2026년 12월 18일부터 31일까지만 켠다. 1월 1일에는 다시 배포하지 않아도 꺼진다.
// 끝난 뒤 지우려면 이 파일, index.html의 스크립트 한 줄, app.css의 '연말 장식' 묶음을 지우고
// deploy.yml과 점검도구/build.sh의 ?v= 개수를 3으로 되돌린다.
function xmasLabel(d){
  const [y,m,day]=d.toLocaleDateString('sv',{timeZone:'Asia/Seoul'}).split('-').map(Number);
  if(y!==2026||m!==12||day<18)return null;
  if(day<25)return `크리스마스까지 ${25-day}일`;
  if(day===25)return '메리 크리스마스';
  return `새해까지 ${32-day}일`;
}

(()=>{
  if(typeof document==='undefined'||!xmasLabel(new Date()))return;
  const html=document.documentElement,$=s=>document.querySelector(s);
  html.classList.add('xmas');

  // 머리의 날짜 아래 문구. 자정을 넘기면 바꾸고, 기간이 끝나면 장식을 걷는다
  const tag=Object.assign(document.createElement('span'),{className:'xm-day'});
  $('#todayD').after(tag);
  const tick=()=>{const t=xmasLabel(new Date());if(!t){html.classList.remove('xmas');document.querySelectorAll('.xm-day,.xm-snow,.xm-hi,.xm-toggle').forEach(e=>e.remove());return}tag.textContent=t};

  // 눈. 화면을 누르는 데 방해되지 않고, 움직임 줄이기를 켠 사람에게는 내리지 않는다
  const snow=Object.assign(document.createElement('div'),{className:'xm-snow'});snow.setAttribute('aria-hidden','true');
  const still=matchMedia('(prefers-reduced-motion: reduce)').matches;
  const off=()=>{try{return localStorage.getItem('pw-snow')==='off'}catch{return false}};
  for(let i=0;i<28;i++){
    const f=document.createElement('i'),r=Math.random;
    f.style.cssText=`--x:${(r()*100).toFixed(1)}vw;--s:${(3+r()*4).toFixed(1)}px;--o:${(.35+r()*.45).toFixed(2)};--d:${(14+r()*14).toFixed(1)}s;--w:${(r()*60-30).toFixed(0)}px;animation-delay:-${(r()*28).toFixed(1)}s`;
    snow.append(f);
  }
  snow.hidden=off();
  if(!still)document.body.append(snow);
  tick();setInterval(tick,6e4);

  // 바닥글: 인사 한 줄과 눈 끄기 버튼
  const hi=Object.assign(document.createElement('p'),{className:'xm-hi',textContent:'파마위키가 즐거운 성탄과 새해를 빕니다.'});
  $('footer .w>div').prepend(hi);
  if(still)return;
  const b=Object.assign(document.createElement('button'),{type:'button',className:'xm-toggle'});
  const label=()=>b.textContent=snow.hidden?'눈 내리기':'눈 끄기';
  b.onclick=()=>{snow.hidden=!snow.hidden;try{localStorage.setItem('pw-snow',snow.hidden?'off':'on')}catch{}label()};
  label();$('.fb').prepend(b);
})();
