'use strict';
{
// 신청을 받는 곳(구글 Apps Script). 코드는 mailer/Code.gs
const API='https://script.google.com/macros/s/AKfycbybxT5oJmC2F57moBPL0xsJ2XZY-pgOWWeenUzqs8ReTCjyCaUo5rxviTZaw18tq9E28w/exec';
const ACT={
  join:['주간 메일을 받으시겠습니까?','아래 단추를 누르면 구독이 시작됩니다.','구독 시작하기'],
  stop:['수신을 거부하시겠습니까?','아래 단추를 누르면 메일 주소를 명단에서 바로 지웁니다.','수신 거부하기']};
const $=s=>document.querySelector(s),q=new URLSearchParams(location.search),act=q.get('a'),key=q.get('k'),r=$('#r');

async function send(box,btn,body){
  btn.disabled=true;r.className='';r.textContent='처리하고 있습니다. 10초쯤 걸릴 수 있습니다.';
  let x;
  try{
    // 로그인 정보를 보내지 않아야 구글 계정을 여러 개 쓰는 브라우저에서도 된다. 형식을 text/plain으로 해야 사전 확인 요청이 생기지 않는다
    const a=await fetch(API,{method:'POST',credentials:'omit',headers:{'Content-Type':'text/plain;charset=utf-8'},body:JSON.stringify(body),signal:AbortSignal.timeout(45000)});
    x=await a.json();
    if(typeof x.msg!=='string')throw new Error('형식 오류');
  }catch{x={ok:false,msg:'연결하지 못했습니다. 잠시 뒤 다시 눌러 주세요. 회사 네트워크에서 막혔을 수 있으니 계속 안 되면 휴대폰으로 해 주세요.'}}
  r.textContent=x.msg;r.className=x.ok?'ok':'no';btn.disabled=false;box.hidden=x.ok;
}

if(Object.hasOwn(ACT,act||'')&&key){
  const s=$('#act'),b=s.querySelector('button');
  [s.querySelector('h1').textContent,s.querySelector('p').textContent,b.textContent]=ACT[act];
  s.hidden=false;b.onclick=()=>send(s,b,{act,key});
}else{
  $('#form').hidden=false;
  $('#f').onsubmit=e=>{e.preventDefault();send($('#form'),$('#f button'),{act:'subscribe',mail:$('#m').value,agree:$('#a').checked})};
}
}
