/* 파마위키 주간 메일. pharmawiki.news@gmail.com 계정의 Apps Script에서 돈다.
   이 파일에는 비밀값이 없다. 신청자 명단은 그 계정의 비공개 구글 시트에만 있다.

   신청 화면은 사이트의 mail.html이고, 여기서는 doPost로 받은 요청만 처리한다.
   구글이 만들어 주는 화면은 구글 계정을 여러 개 로그인한 브라우저에서 열리지 않아 쓰지 않는다.
   setup, sample, daily는 본인이나 예약 실행인지 먼저 확인한다.
   EDQM과 USP가 이 계정으로 보낸 소식 메일을 사이트 수집기에 넘기는 일도 한다(feed_).
   그 열쇠는 이 계정의 스크립트 속성 FEED_KEY와 저장소 Secrets의 MAIL_FEED_KEY에만 둔다.
   사이트 방문 수도 센다(hit_). 화면 주소와 첫 화면 여부만 받고, 매일 아침 '일별 방문' 탭에 정리한다. */

const SITE = 'https://pharma-wiki.github.io/';
const CONTACT = 'pharmawiki.news@gmail.com';
const NOTIFY = ['didandcl', 'naver.com'].join('@'); // 긁어 가는 프로그램을 피해 나눠 적는다. 발송이 실패하면 알릴 곳
const TZ = 'Asia/Seoul';
const RESERVE = 15;        // 하루 100명 한도에서 확인 메일 몫으로 남겨 둘 수
const CONFIRM_MAX = 30;    // 하루에 보낼 확인 메일 상한. 장난 신청이 한도를 다 쓰지 못하게 한다
const CONFIRM_EACH = 3;    // 한 주소에 보낼 확인 메일 상한
const FAIL_MAX = 3;        // 한 호를 이만큼 실패한 주소는 그 호를 건너뛴다. 다음 호가 막히지 않게 한다
const KEEP_DAYS = 7;       // 확인하지 않은 신청을 보관하는 날 수
const DETAIL = 10;         // 요약까지 싣는 소식 수. 넘으면 제목만 싣는다
const LATE = 45;           // 게시된 지 이보다 오래된 글은 새로 모았어도 보내지 않는다
const RUN_MS = 270000;     // 구글의 6분 제한 전에 멈추고 다음 날 이어 보낸다
const WAITING = '대기', ACTIVE = '구독';
const HEAD = ['메일', '상태', '신청 일시', '확인 일시', '마지막으로 보낸 호', '확인 메일 수', '마지막 확인 메일', '열쇠'];
const C = { mail: 0, state: 1, asked: 2, joined: 3, issue: 4, tries: 5, tried: 6, key: 7 };

// ── 처음 한 번, 편집기에서 직접 실행 ─────────────────────
function setup() {
  ownerOnly_();
  const p = props_();
  if (!p.getProperty('SHEET')) {
    const ss = SpreadsheetApp.create('파마위키 메일 신청자');
    const a = ss.getSheets()[0];
    a.setName('신청자'); a.appendRow(HEAD); a.setFrozenRows(1);
    ss.insertSheet('보낸 소식').appendRow(['소식', '호']);
    ss.insertSheet('기록').appendRow(['일시', '내용']);
    p.setProperty('SHEET', ss.getId());
  }
  if (!p.getProperty('ISSUE')) {
    // 이미 올라와 있던 소식은 보낸 것으로 적어, 첫 메일에 옛 소식이 쏟아지지 않게 한다
    const old = notices_().filter(n => age_(n.posted) > 7).map(n => [n.id, '시작 전']);
    if (old.length) append_('보낸 소식', old);
    p.setProperty('ISSUE', JSON.stringify({ id: week_(), ids: [] }));
  }
  ScriptApp.getProjectTriggers().forEach(t => ScriptApp.deleteTrigger(t));
  ScriptApp.newTrigger('daily').timeBased().everyDays(1).atHour(8).inTimezone(TZ).create();
  log_('준비 완료');
  console.log('준비가 끝났습니다. 신청자 시트: https://docs.google.com/spreadsheets/d/' + p.getProperty('SHEET'));
}

// 최근 소식으로 만든 견본을 운영자에게만 보낸다
function sample() {
  ownerOnly_();
  const L = notices_().sort((a, b) => b.posted.localeCompare(a.posted)).slice(0, 4);
  const m = letter_(L, SITE);
  MailApp.sendEmail({ to: NOTIFY, subject: '(견본) ' + m.subject, body: m.text, htmlBody: m.html, name: '파마위키' });
  console.log('견본을 ' + NOTIFY + '로 보냈습니다.');
}

// ── 매일 아침 8시대 ──────────────────────────────────────
// 월요일에 그 주 메일을 만들어 보내고, 하루 한도를 넘긴 사람에게는 다음 날 이어서 보낸다.
// 월요일에 실패하면 같은 주 다음 날 다시 만든다.
function daily(e) {
  if (!byTrigger_(e)) ownerOnly_();
  try { tally_(); } catch (x) { log_('방문 수 정리 실패: ' + x.message); } // 방문 정리가 실패해도 메일은 보낸다
  try {
    cleanup_();
    let is = issue_();
    if (is.id !== week_() && !pending_(is).length) is = build_();
    if (is.ids.length) send_(is);
  } catch (x) {
    log_('실패: ' + x.message);
    alert_('주간 메일 작업이 실패했습니다.\n\n' + x.message + '\n\n내일 아침에 다시 시도합니다.');
  }
}

function build_() {
  const id = week_(), sent = new Set(rows_('보낸 소식').map(r => r[0]));
  const fresh = notices_().filter(n => !sent.has(n.id));
  // 요약을 아직 못 받은 새 글은 일주일까지 기다렸다가 싣는다
  const ready = fresh.filter(n => n.sum || age_(n.collected || n.posted) > 7);
  const L = sort_(ready.filter(n => age_(n.posted) <= LATE));
  const is = { id, ids: L.map(n => n.id) };
  if (ready.length) append_('보낸 소식', ready.map(n => [n.id, id]));
  props_().setProperty('ISSUE', JSON.stringify(is));
  log_(L.length ? `${id} 새 소식 ${L.length}건` : `${id} 새 소식이 없어 보내지 않음`);
  return is;
}

function send_(is) {
  const todo = pending_(is);
  if (!todo.length) return;
  const by = new Map(notices_().map(n => [n.id, n]));
  const L = is.ids.map(i => by.get(i)).filter(Boolean);
  if (!L.length) throw new Error('보낼 소식을 사이트 데이터에서 찾지 못했습니다.');
  const s = sheet_('신청자'), start = Date.now(), bad = [], fails = is.fails || {};
  let room = MailApp.getRemainingDailyQuota() - RESERVE, ok = 0;
  for (const i of todo) {
    if (room <= 0 || Date.now() - start > RUN_MS) break;
    // 보내는 사이에 수신 거부한 사람이 있을 수 있어 줄을 다시 읽는다
    const r = s.getRange(i, 1, 1, HEAD.length).getValues()[0];
    if (r[C.state] !== ACTIVE || r[C.issue] === is.id) continue;
    const cell = s.getRange(i, C.issue + 1);
    cell.setValue(is.id); SpreadsheetApp.flush(); // 먼저 적어야 중간에 끊겨도 두 번 가지 않는다
    try {
      const m = letter_(L, link_('stop', r[C.key]));
      MailApp.sendEmail({ to: r[C.mail], subject: m.subject, body: m.text, htmlBody: m.html, name: '파마위키' });
      ok++; room--;
    } catch (x) {
      bad.push(x.message.replace(/\S+@\S+/g, '(주소)'));
      fails[r[C.key]] = (fails[r[C.key]] || 0) + 1;
      if (fails[r[C.key]] < FAIL_MAX) cell.setValue(r[C.issue]);
    }
  }
  if (bad.length) props_().setProperty('ISSUE', JSON.stringify({ ...is, fails }));
  const rest = pending_(is).length;
  log_(`${is.id} ${ok}명 발송, 실패 ${bad.length}명, 남은 사람 ${rest}명`);
  if (bad.length) alert_(`${ok}명에게 보냈고 ${bad.length}명은 실패했습니다.\n\n${[...new Set(bad)].join('\n')}\n\n같은 주소에는 ${FAIL_MAX}번까지 시도하고, 그래도 안 되면 이번 호는 건너뜁니다.`);
}

// 확인하지 않은 오래된 신청과, 수신 거부로 비운 줄을 지운다
function cleanup_() {
  const lock = LockService.getScriptLock(); lock.waitLock(20000);
  try {
    const s = sheet_('신청자'), v = rows_('신청자');
    for (let i = v.length - 1; i >= 0; i--) {
      const r = v[i];
      if (!r[C.mail] || (r[C.state] === WAITING && age_(r[C.asked]) > KEEP_DAYS)) s.deleteRow(i + 2);
    }
    SpreadsheetApp.flush();
  } finally { lock.releaseLock(); }
}

// ── 사이트에서 온 신청, 확인, 수신 거부 ──────────────────
// 메일 속 링크를 여는 것만으로는 요청이 오지 않는다. 회사 메일 보안 프로그램이 링크를 미리 열어 보기 때문에,
// 열린 화면에서 단추를 눌러야 요청이 온다
function doPost(e) {
  let q = null;
  try { q = JSON.parse(e.postData.contents); } catch (x) { /* 아래에서 거절한다 */ }
  const r = !q ? { ok: false, msg: '요청이 올바르지 않습니다.' } : q.act === 'subscribe' ? subscribe_(q.mail, q.agree)
    : q.act === 'feed' ? feed_(q.key) : q.act === 'hit' ? hit_(q) : finish_(q.act, q.key);
  return ContentService.createTextOutput(JSON.stringify(r)).setMimeType(ContentService.MimeType.JSON);
}

function doGet() { return ContentService.createTextOutput('파마위키 주간 메일은 ' + SITE + 'mail.html 에서 신청할 수 있습니다.'); }

// 이미 구독 중인지는 화면에 알려 주지 않는다. 남의 주소를 넣어 구독 여부를 알아낼 수 있기 때문이다
function subscribe_(mail, agree) {
  const DONE = { ok: true, msg: '확인 메일을 보냈습니다. 메일 안의 단추를 눌러야 구독이 시작됩니다. 10분이 지나도 오지 않으면 스팸함을 확인해 주세요. 이미 구독 중인 주소에는 다시 보내지 않습니다.' };
  mail = String(mail || '').trim().toLowerCase();
  if (agree !== true) return { ok: false, msg: '개인정보 수집과 이용에 동의해야 신청할 수 있습니다.' };
  if (mail.length > 100 || !/^[a-z0-9][a-z0-9._%+-]*@[a-z0-9-]+(\.[a-z0-9-]+)+$/.test(mail)) return { ok: false, msg: '메일 주소를 다시 확인해 주세요.' };
  const lock = LockService.getScriptLock();
  if (!lock.tryLock(10000)) return { ok: false, msg: '신청이 몰려 있습니다. 잠시 뒤 다시 눌러 주세요.' };
  try {
    const s = sheet_('신청자'), v = rows_('신청자'), now = new Date();
    const i = v.findIndex(r => r[C.mail] === mail), r = v[i];
    if (r && r[C.state] === ACTIVE) return DONE;
    if (r && (r[C.tries] >= CONFIRM_EACH || now - new Date(r[C.tried]) < 600000)) return DONE;
    const p = props_(), d = day_(now), [cd, cn] = (p.getProperty('CONFIRM') || '').split(' '), n = cd === d ? +cn : 0;
    if (n >= CONFIRM_MAX || MailApp.getRemainingDailyQuota() < 1) return { ok: false, msg: '오늘 받을 수 있는 신청이 모두 찼습니다. 내일 다시 신청해 주세요.' };
    const key = r ? r[C.key] : Utilities.getUuid(), m = confirm_(link_('join', key));
    MailApp.sendEmail({ to: mail, subject: m.subject, body: m.text, htmlBody: m.html, name: '파마위키' });
    p.setProperty('CONFIRM', d + ' ' + (n + 1));
    if (r) s.getRange(i + 2, C.tries + 1, 1, 2).setValues([[r[C.tries] + 1, now]]);
    else s.appendRow([mail, WAITING, now, '', '', 1, now, key]);
    SpreadsheetApp.flush();
    return DONE;
  } catch (x) {
    log_('신청 처리 실패: ' + x.message);
    return { ok: false, msg: '확인 메일을 보내지 못했습니다. 잠시 뒤 다시 신청해 주세요.' };
  } finally { lock.releaseLock(); }
}

function finish_(act, key) {
  if (!/^[0-9a-f-]{36}$/.test(String(key)) || !['join', 'stop'].includes(act)) return { ok: false, msg: '주소가 올바르지 않습니다.' };
  const lock = LockService.getScriptLock();
  if (!lock.tryLock(10000)) return { ok: false, msg: '잠시 뒤 다시 눌러 주세요.' };
  try {
    const s = sheet_('신청자'), v = rows_('신청자'), i = v.findIndex(r => r[C.key] === key);
    if (act === 'stop') {
      // 발송 중에 줄 번호가 밀리지 않도록 내용만 비우고, 빈 줄은 다음 날 아침에 지운다
      if (i >= 0) { s.getRange(i + 2, 1, 1, HEAD.length).setValues([HEAD.map(() => '')]); SpreadsheetApp.flush(); }
      return { ok: true, msg: '수신을 거부했습니다. 메일 주소를 명단에서 지웠습니다.' };
    }
    if (i < 0) return { ok: false, msg: '신청한 지 7일이 지났거나 이미 지워진 신청입니다. 다시 신청해 주세요.' };
    if (v[i][C.state] !== ACTIVE) {
      // 이번 주 메일이 이미 나갔으면 다음 주부터 받는다
      s.getRange(i + 2, C.joined + 1, 1, 2).setValues([[new Date(), issue_().id]]);
      s.getRange(i + 2, C.state + 1).setValue(ACTIVE);
      SpreadsheetApp.flush();
    }
    return { ok: true, msg: '구독을 시작했습니다. 새 소식이 있는 주 월요일 아침에 보내 드립니다.' };
  } finally { lock.releaseLock(); }
}

// ── 메일 내용 ────────────────────────────────────────────
const ORG = { KP: ['대한민국약전', '#1746d1'], USP: ['미국약전', '#b3260f'], EP: ['유럽약전', '#08674a'], BP: ['영국약전', '#7a5200'], JP: ['일본약국방', '#5a3cc0'], 식약처: ['식품의약품안전처', '#16181d'], MHRA: ['영국 의약품규제청', '#16181d'],
  ICH: ['국제의약품규제조화위원회', '#16181d'], EMA: ['유럽의약품청', '#16181d'], 'PIC/S': ['의약품실사상호협력기구', '#16181d'], FDA: ['미국 식품의약국', '#16181d'],
  EU: ['유럽연합 집행위원회', '#16181d'], WHO: ['세계보건기구', '#16181d'] }; // 사이트(site/app.js)의 ORG와 같은 기관을 둔다
const FONT = "font-family:'Malgun Gothic','Apple SD Gothic Neo',sans-serif;";

function letter_(L, stop) {
  const d = long_(new Date()), top = L.slice(0, DETAIL), more = L.slice(DETAIL);
  const name = n => (ORG[n.ph] || [n.ph])[0], color = n => (ORG[n.ph] || ['', '#16181d'])[1];
  const dates = n => `${n.postedNote || long_(n.posted) + ' 게시'}${n.eff ? `, ${long_(n.eff)} 시행${n.est ? ' 추정' : ''}` : ''}`;
  const sum = n => n.sum || '요약을 준비하지 못했습니다. 원문에서 확인해 주세요.';
  const t = top[0].title, subject = `[파마위키] ${t.length > 42 ? t.slice(0, 41) + '…' : t}${L.length > 1 ? ` 외 ${L.length - 1}건` : ''} (${d})`;
  const html = `<div style="${FONT}max-width:600px;margin:0 auto;padding:24px 20px;color:#16181d;font-size:15px;line-height:1.7;word-break:keep-all">
<p style="margin:0;font-size:22px;font-weight:bold;color:#1746d1">파마위키</p>
<p style="margin:4px 0 20px">${d}까지 새로 모은 소식 ${L.length}건입니다. 제목을 누르면 자세한 내용을 볼 수 있습니다.</p>
${top.map(n => `<div style="border-top:1px solid #dfe3ea;padding:18px 0">
<p style="margin:0;font-size:13px;font-weight:bold;color:${color(n)}">${esc_(name(n))} <span style="font-weight:normal;color:#5b616e">${esc_(n.kind)}</span></p>
<p style="margin:4px 0 6px;font-size:17px;line-height:1.45;font-weight:bold"><a href="${esc_(page_(n))}" style="color:#16181d">${esc_(n.title)}</a></p>
<p style="margin:0 0 6px">${esc_(sum(n))}</p>
<p style="margin:0;font-size:13px;color:#5b616e">${esc_(dates(n))}</p></div>`).join('\n')}
${more.length ? `<div style="border-top:1px solid #dfe3ea;padding:18px 0"><p style="margin:0 0 6px;font-weight:bold">그 밖의 소식 ${more.length}건</p>${more.map(n => `<p style="margin:0 0 4px"><a href="${esc_(page_(n))}" style="color:#1746d1">${esc_(n.title)}</a></p>`).join('')}</div>` : ''}
<p style="margin:8px 0 24px"><a href="${SITE}" style="display:inline-block;background:#1746d1;color:#ffffff;padding:11px 20px;border-radius:8px;text-decoration:none;font-weight:bold">파마위키에서 모두 보기</a></p>
<p style="border-top:1px solid #dfe3ea;margin:0;padding-top:14px;font-size:13px;color:#5b616e">AI 요약이며 판단은 원문 기준입니다.<br>파마위키에서 주간 메일을 신청하신 분께 보냅니다. <a href="${esc_(stop)}" style="color:#5b616e">수신 거부</a><br>문의 ${CONTACT}</p></div>`;
  const text = [`파마위키, ${d}까지 새로 모은 소식 ${L.length}건`, ...top.map(n => `[${name(n)}] ${n.title}\n${sum(n)}\n${dates(n)}\n${page_(n)}`),
    ...(more.length ? ['그 밖의 소식\n' + more.map(n => `${n.title}\n${page_(n)}`).join('\n')] : []),
    `AI 요약이며 판단은 원문 기준입니다.\n수신 거부: ${stop}\n문의: ${CONTACT}`].join('\n\n');
  return { subject, html, text };
}

function confirm_(u) {
  return {
    subject: '[파마위키] 주간 메일 신청을 확인해 주세요',
    html: `<div style="${FONT}max-width:600px;margin:0 auto;padding:24px 20px;color:#16181d;font-size:15px;line-height:1.7;word-break:keep-all">
<p style="margin:0;font-size:22px;font-weight:bold;color:#1746d1">파마위키</p>
<p>이 주소로 주간 메일 신청이 들어왔습니다. 본인이 신청했다면 아래 단추를 눌러 주세요.</p>
<p style="margin:20px 0"><a href="${esc_(u)}" style="display:inline-block;background:#1746d1;color:#ffffff;padding:11px 20px;border-radius:8px;text-decoration:none;font-weight:bold">신청 확인하기</a></p>
<p style="font-size:13px;color:#5b616e">신청하지 않았다면 이 메일을 지우시면 됩니다. 확인하지 않은 주소는 7일 뒤 지웁니다.<br>문의 ${CONTACT}</p></div>`,
    text: `이 주소로 파마위키 주간 메일 신청이 들어왔습니다.\n본인이 신청했다면 아래 주소를 열어 확인해 주세요.\n\n${u}\n\n신청하지 않았다면 이 메일을 지우시면 됩니다. 확인하지 않은 주소는 7일 뒤 지웁니다.\n문의: ${CONTACT}`
  };
}

// ── 공통 ─────────────────────────────────────────────────
// ── 수집기에 넘기는 공정서 소식 메일 ────────────────────
// EDQM과 USP 사이트는 프로그램 접속을 막아 두어, 이 계정으로 구독한 소식 메일을 사이트 수집기가 가져간다.
// 수신 거부, 설정 링크처럼 이 계정에만 통하는 링크와 이 계정 주소는 지우고 넘긴다. 신청자 명단과는 관계없다.
const FEED_FROM = ['edqm.eu', 'usp.org', 'uspnf.com'];
const FEED_DAYS = 150, FEED_MAX = 40;
const PRIVATE = /unsubscribe|preference|opt-?out|manage|profile|web ?version|in (your )?browser|forward|subscri|privacy|%40|@/i;
const TRACK = /^(utm_\w+|mkt_tok|_hsenc|_hsmi|mc_cid|mc_eid)$/i;

function feed_(key) {
  const want = props_().getProperty('FEED_KEY');
  if (!want || String(key || '') !== want) return { ok: false, msg: '권한이 없습니다.' };
  const mails = [];
  GmailApp.search(`from:(${FEED_FROM.join(' OR ')}) newer_than:${FEED_DAYS}d`, 0, FEED_MAX).forEach(t => t.getMessages().forEach(m => {
    const from = ((m.getFrom().match(/<([^>]+)>/) || [])[1] || m.getFrom()).trim().toLowerCase();
    if (!FEED_FROM.some(d => from.endsWith('@' + d) || from.endsWith('.' + d))) return; // 검색은 글자만 맞춰 보므로 보낸 곳을 다시 확인한다
    mails.push({ id: m.getId(), from, subject: m.getSubject(), date: m.getDate().toISOString(), text: plain_(m.getPlainBody()), links: links_(m.getBody()) });
  }));
  return { ok: true, mails };
}
function ours_(host) { host = host.toLowerCase(); return FEED_FROM.some(d => host === d || host.endsWith('.' + d)); }
function plain_(s) {
  return String(s || '').replace(/<?https?:\/\/[^\s>]+>?/g, '').split(CONTACT).join('')
    .replace(/[ \t\u00a0]+/g, ' ').replace(/ *\n */g, '\n').replace(/\n{3,}/g, '\n\n').trim().slice(0, 30000);
}
function links_(html) {
  const out = [], seen = {};
  String(html || '').replace(/<a\b[^>]*href=["']([^"']+)["'][^>]*>([\s\S]*?)<\/a>/gi, (_, href, inner) => {
    const text = inner.replace(/<[^>]+>/g, ' ').replace(/&nbsp;/g, ' ').replace(/&amp;/g, '&').replace(/\s+/g, ' ').trim();
    const m = href.replace(/&amp;/g, '&').match(/^https:\/\/([^\/?#]+)([^?#]*)(?:\?([^#]*))?/i);
    if (!m || !text || !ours_(m[1]) || PRIVATE.test(text) || PRIVATE.test(href)) return;
    const q = (m[3] || '').split('&').filter(p => p && !TRACK.test(p.split('=')[0]));
    const url = 'https://' + m[1].toLowerCase() + m[2] + (q.length ? '?' + q.join('&') : '');
    if (!seen[url]) { seen[url] = 1; out.push({ text: text.slice(0, 200), url }); }
  });
  return out.slice(0, 60);
}

// ── 방문 통계 ────────────────────────────────────────────
// 사이트가 화면을 열 때 화면 주소, 이번 방문의 첫 화면인지, 그 브라우저에서 오늘 처음인지만 보낸다.
// 쿠키, IP, 브라우저 정보는 받지 않는다. 날마다 아침에 전날 기록을 '일별 방문' 탭에 합치고 원래 기록은 지운다.
const HIT_MAX = 300;       // 1분에 받는 방문 기록 상한. 장난으로 시트가 넘치지 않게 한다
const RAW = '방문 기록', DAILY = '일별 방문';
const RAW_HEAD = ['일시', '화면', '방문 시작', '오늘 첫 방문'], DAILY_HEAD = ['날짜', '방문자', '방문', '페이지 보기', '많이 본 화면'];

function hit_(q) {
  const p = String(q.p || '');
  if (!/^\/[A-Za-z0-9_\-\/%.]{0,150}$/.test(p)) return { ok: false };
  const c = CacheService.getScriptCache(), k = 'hit' + Math.floor(Date.now() / 60000), n = +(c.get(k) || 0);
  if (n >= HIT_MAX) return { ok: false };
  c.put(k, String(n + 1), 120);
  const lock = LockService.getScriptLock();
  if (!lock.tryLock(5000)) return { ok: false };
  try { book_(RAW, RAW_HEAD).appendRow([new Date(), p, q.v === 1 ? 1 : 0, q.u === 1 ? 1 : 0]); } finally { lock.releaseLock(); }
  return { ok: true };
}

function tally_() {
  const raw = book_(RAW, RAW_HEAD), v = raw.getDataRange().getValues().slice(1), today = day_(new Date());
  let k = v.findIndex(r => day_(r[0]) >= today);
  if (k < 0) k = v.length;
  if (!k) return;
  const by = {}, name = x => { try { return decodeURIComponent(x); } catch (e) { return x; } };
  v.slice(0, k).forEach(r => {
    const d = day_(r[0]), o = by[d] || (by[d] = { u: 0, v: 0, n: 0, p: {} }); // Apps Script는 논리 대입(??= 같은) 문법을 읽지 못한다
    o.u += +r[3] || 0; o.v += +r[2] || 0; o.n++; o.p[r[1]] = (o.p[r[1]] || 0) + 1;
  });
  const out = book_(DAILY, DAILY_HEAD);
  Object.keys(by).sort().forEach(d => {
    const o = by[d], top = Object.entries(o.p).sort((a, b) => b[1] - a[1]).slice(0, 5).map(([x, n]) => `${name(x)} ${n}`).join(', ');
    out.appendRow([d, o.u, o.v, o.n, top]);
  });
  raw.deleteRows(2, k);
}

function book_(name, head) {
  const ss = SpreadsheetApp.openById(props_().getProperty('SHEET'));
  let s = ss.getSheetByName(name);
  if (!s) { s = ss.insertSheet(name); s.appendRow(head); s.setFrozenRows(1); }
  return s;
}

function props_() { return PropertiesService.getScriptProperties(); }
function sheet_(name) { return SpreadsheetApp.openById(props_().getProperty('SHEET')).getSheetByName(name); }
function rows_(name) { return sheet_(name).getDataRange().getValues().slice(1); }
function append_(name, v) { const s = sheet_(name); s.getRange(s.getLastRow() + 1, 1, v.length, v[0].length).setValues(v); }
function log_(t) { sheet_('기록').appendRow([new Date(), t]); }
function issue_() { return JSON.parse(props_().getProperty('ISSUE')); }
// 이번 호를 아직 받지 않은 구독자의 줄 번호
function pending_(is) { return is.ids.length ? rows_('신청자').map((r, i) => r[C.state] === ACTIVE && r[C.issue] !== is.id ? i + 2 : 0).filter(Boolean) : []; }
function day_(d) { return Utilities.formatDate(new Date(d), TZ, 'yyyy-MM-dd'); }
function week_() { const n = new Date(), w = +Utilities.formatDate(n, TZ, 'u'); return 'W' + day_(n.getTime() - (w - 1) * 864e5); } // 그 주 월요일
function age_(d) { return Math.round((Date.parse(day_(new Date())) - Date.parse(day_(d))) / 864e5); }
function long_(d) { const [y, m, k] = (typeof d === 'string' ? d : day_(d)).split('-'); return `${+y}년${m ? ` ${+m}월` : ''}${k ? ` ${+k}일` : ''}`; }
function esc_(s) { return String(s == null ? '' : s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]); }
function sort_(L) { const o = ['공정서', '품질·GMP', 'DI']; return L.sort((a, b) => o.indexOf(a.cat) - o.indexOf(b.cat) || b.posted.localeCompare(a.posted)); }
function page_(n) { return SITE + 'n/' + encodeURIComponent(n.id); }
function link_(act, key) { return `${SITE}mail.html?a=${act}&k=${key}`; }
function notices_() {
  const r = UrlFetchApp.fetch(SITE + 'data/notices.json?t=' + Date.now(), { muteHttpExceptions: true });
  if (r.getResponseCode() !== 200) throw new Error('소식 데이터를 받지 못했습니다. 응답 ' + r.getResponseCode());
  const L = JSON.parse(r.getContentText());
  if (!Array.isArray(L) || !L.length) throw new Error('소식 데이터가 비어 있습니다.');
  return L;
}
function alert_(t) { try { MailApp.sendEmail({ to: NOTIFY, subject: '[파마위키 운영] 확인이 필요합니다', body: t, name: '파마위키' }); } catch (x) { console.error(x.message); } }
function byTrigger_(e) { return !!(e && e.triggerUid) && ScriptApp.getProjectTriggers().some(t => t.getUniqueId() === String(e.triggerUid)); }
function ownerOnly_() { const a = Session.getActiveUser().getEmail(); if (!a || a !== Session.getEffectiveUser().getEmail()) throw new Error('권한이 없습니다.'); }
