// 품목 엑셀 해석과 공정서 소식 대조. 모두 이 브라우저 안에서만 한다.
const PHS=['USP','EP','BP','KP','JP'];
const SAMPLE=[
['예시-01','암로디핀베실산염','Amlodipine Besylate',{USP:1,EP:1,KP:1,JP:1},'Amlodipine Besilate'],
['예시-02','카르베딜롤','Carvedilol',{USP:1,EP:1},''],
['예시-03','트리메토프림','Trimethoprim',{EP:1,BP:1},''],
['예시-04','농글리세린','Glycerin',{USP:1,EP:1},'Glycerol'],
['예시-05','리도카인','Lidocaine',{JP:1,KP:1},''],
['예시-06','메트로니다졸정','Metronidazole Tablets',{JP:1},''],
['예시-07','시타글립틴인산염수화물','Sitagliptin Phosphate',{USP:1,JP:1},''],
['예시-08','다파글리플로진정','Dapagliflozin Tablets',{USP:1},'','예시A정, 예시B정'],
['예시-09','세포티암헥세틸염산염정','Cefotiam Hexetil Hydrochloride Tablets',{KP:1},''],
['예시-10','반코마이신염산염','Vancomycin Hydrochloride',{USP:1,EP:1},'']
].map(r=>({code:r[0],ko:r[1],en:r[2],ph:r[3],alias:r[4],pr:r[5]||''}));
// 공정서마다 다른 철자. 새로 찾으면 여기에 더한다
const SYN=[[/besylate/g,'besilate'],[/mesylate/g,'mesilate'],[/tosylate/g,'tosilate'],[/sulphate/g,'sulfate'],[/\bhcl\b/g,'hydrochloride'],[/glycerin\b/g,'glycerol'],[/\bod tablets/g,'orally disintegrating tablets']];
const base=s=>{let t=String(s||'').normalize('NFKC').toLowerCase();SYN.forEach(([a,b])=>t=t.replace(a,b));return t};
const norm=s=>base(s).replace(/\(.*?\)/g,'').replace(/[^a-z0-9가-힣]/g,'');
const DROP=new Set('tablets tablet capsules capsule injection for oral suspension solution orally disintegrating extended-release delayed-release granules cream ointment compounded hydrate monohydrate dihydrate trihydrate sesquihydrate hemihydrate anhydrous hydrochloride phosphate sodium potassium calcium besilate maleate sulfate mesilate succinate citrate acetate fumarate bromide chloride tartrate and b'.split(' '));
const stem=s=>base(s).replace(/\(.*?\)/g,' ').split(/[^a-z0-9-]+/).filter(w=>w&&!DROP.has(w)).join('');
// 국문 같은 성분: 끝의 제형과 염, 수화물을 뗀다. 3글자보다 짧으면 쓰지 않는다(염화나트륨→염화)
const KFORM=/(필름코팅정|구강붕해정|서방정|장용정|츄어블정|발포정|분산정|정|연질캡슐|경질캡슐|서방캡슐|장용캡슐|캡슐|주사액|주사|주|건조시럽|시럽|현탁액|점안액|점이액|외용액|내용액|과립|세립|연고|크림|좌제)$/;
const KSALT=/(일수화물|이수화물|삼수화물|수화물|무수물|베실산염|메실산염|토실산염|염산염|인산염|황산염|말레산염|숙신산염|시트르산염|아세트산염|푸마르산염|타르타르산염|브롬화수소산염|나트륨|칼륨|칼슘)/g;
const kstem=s=>norm(s).replace(/[^가-힣]/g,'').replace(KFORM,'').replace(KSALT,'');
// 결과에 보일 이름. 자사 제품명이 있으면 공정서 이름을 괄호로 붙인다
const label=it=>{const b=it.ko||it.en;return it.pr?`${it.pr} (${b})`:b};

// t: direct 이름 일치, weak 같은 성분, all 품목 목록이 공개되지 않아 전체 점검
function matchItems(items,notices){
  const hits=[];
  items.forEach(it=>{
    const any=!PHS.some(p=>it.ph[p]);
    const names=[it.en,...String(it.alias||'').split(/[,;\n]/)].map(x=>x.trim()).filter(Boolean);
    const nn=new Set(names.map(norm)),ss=new Set(names.map(stem).filter(x=>x.length>=4)),nk=norm(it.ko),ks=kstem(it.ko);
    notices.forEach(n=>{
      if(!PHS.includes(n.ph)||(!any&&!it.ph[n.ph]))return;
      let best=null;
      n.items.forEach(m=>{
        const e=norm(m[0]),k=m[1]?norm(m[1]):'';
        const t=(e&&nn.has(e))||(k&&nk&&k===nk)?'direct':ss.has(stem(m[0]))||(k&&ks.length>=3&&kstem(m[1])===ks)?'weak':null;
        if(t&&(!best||(t==='direct'&&best.t!=='direct')))best={t,m};
      });
      if(best)hits.push({it,n,t:best.t,m:best.m});
      else if(n.all&&it.ph[n.ph])hits.push({it,n,t:'all',m:null});
    });
  });
  return hits;
}

const truthy=v=>{const t=String(v??'').trim().toUpperCase();return t!==''&&!['X','N','NO','-','0','아니오','해당없음'].includes(t)};
function parseRows(rows){
  const hi=rows.findIndex(r=>r.some(c=>String(c).includes('영문')));
  if(hi<0)throw new Error('영문명 열을 찾지 못했습니다. 템플릿 머리글을 지우지 마세요.');
  const h=rows[hi].map(c=>String(c).replace(/\s/g,'')),f=t=>h.findIndex(t);
  const ci={code:f(c=>c.includes('코드')),ko:f(c=>c.includes('품목명')||c.includes('국문')),pr:f(c=>c.includes('제품명')),en:f(c=>c.includes('영문')&&!c.includes('이표기')),al:f(c=>c.includes('이표기'))};
  const pc={};PHS.forEach(p=>pc[p]=h.findIndex(c=>c.toUpperCase()===p||c.toUpperCase().startsWith(p+'(')));
  const out=[];
  rows.slice(hi+1).forEach(r=>{
    const g=i=>i>=0?String(r[i]??'').trim():'';
    const it={code:g(ci.code),ko:g(ci.ko),pr:g(ci.pr),en:g(ci.en),alias:g(ci.al),ph:{}};
    if((!it.en&&!it.ko)||it.code.startsWith('예시'))return;
    PHS.forEach(p=>{if(pc[p]>=0&&truthy(r[pc[p]]))it.ph[p]=1});
    out.push(it);
  });
  if(!out.length)throw new Error('읽을 품목이 없습니다. 4행부터 품목을 입력했는지 확인해 주세요.');
  return out;
}
async function readItems(file){
  if(!window.XLSX)throw new Error('엑셀 해석 도구를 불러오지 못했습니다. 새로고침 후 다시 시도해 주세요.');
  const wb=XLSX.read(new Uint8Array(await file.arrayBuffer()),{type:'array'});
  const sh=wb.Sheets['품목목록']||wb.Sheets[wb.SheetNames[0]];
  return parseRows(XLSX.utils.sheet_to_json(sh,{header:1,defval:''}));
}
