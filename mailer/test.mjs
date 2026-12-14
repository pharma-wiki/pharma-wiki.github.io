// 구글 서비스를 흉내 내어 Code.gs를 그대로 돌려 본다. 실행: node --test mailer/test.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import vm from 'node:vm';
import fs from 'node:fs';
const OWNER = ['didandcl', 'naver.com'].join('@');
const code = fs.readFileSync(new URL('./Code.gs', import.meta.url), 'utf8');

function world({ at = '2026-12-12T15:00:00+09:00', quota = 100 } = {}) {
  const w = { now: Date.parse(at), quota, mails: [], owner: true, web: 200, failTo: new Set(), props: new Map(), sheets: new Map(), triggers: [] };
  w.data = [
    { id: 'old', ph: 'EP', cat: '공정서', kind: '공지', title: '옛 소식', posted: '2026-09-04', sum: '옛 요약', collected: '2026-12-10T00:00:00+09:00' },
    { id: 'kp1', ph: 'KP', cat: '공정서', kind: '확정', title: '고시 <1>', posted: '2026-12-08', eff: '2026-12-08', sum: '요약 & 하나', collected: '2026-12-11T00:00:00+09:00' }];
  class D extends Date { constructor(...a) { if (a.length) super(...a); else super(w.now); } static now() { return w.now; } }
  const sheet = () => {
    const v = [], me = {
      v, setName: n => { for (const [k, s] of w.sheets) if (s === me) w.sheets.delete(k); w.sheets.set(n, me); }, setFrozenRows() {}, appendRow: r => void v.push([...r]), getLastRow: () => v.length,
      getDataRange: () => ({ getValues: () => v.map(r => [...r]) }), deleteRow: i => void v.splice(i - 1, 1), deleteRows: (i, n) => void v.splice(i - 1, n),
      getRange: (r, c, h = 1, k = 1) => ({
        getValues: () => v.slice(r - 1, r - 1 + h).map(x => x.slice(c - 1, c - 1 + k)),
        setValues: a => a.forEach((x, i) => { v[r - 1 + i] ??= []; x.forEach((y, j) => { v[r - 1 + i][c - 1 + j] = y; }); }),
        setValue: y => { v[r - 1][c - 1] = y; } }) };
    return me;
  };
  const ss = { getId: () => 'SID', getSheets: () => [...w.sheets.values()], insertSheet: n => { const s = sheet(); w.sheets.set(n, s); return s; }, getSheetByName: n => w.sheets.get(n) };
  let uid = 0;
  const g = vm.createContext({
    console: { log() {}, error() {} }, Date: D,
    SpreadsheetApp: { create: () => { w.sheets.set('시트1', sheet()); return ss; }, openById: () => ss, flush() {} },
    PropertiesService: { getScriptProperties: () => ({ getProperty: k => w.props.get(k) ?? null, setProperty: (k, v) => void w.props.set(k, v) }) },
    CacheService: { getScriptCache: () => { const c = w.cache ??= new Map(); return { get: k => c.get(k) ?? null, put: (k, x) => void c.set(k, x) }; } },
    LockService: { getScriptLock: () => ({ waitLock() {}, tryLock: () => true, releaseLock() {} }) },
    MailApp: { getRemainingDailyQuota: () => w.quota, sendEmail: m => { if (w.failTo.has(m.to)) throw new Error('Invalid email: ' + m.to); if (w.quota < 1) throw new Error('한도 초과'); w.quota--; w.mails.push(m); w.onMail?.(m); } },
    ScriptApp: { getProjectTriggers: () => [...w.triggers], deleteTrigger: t => { w.triggers = w.triggers.filter(x => x !== t); },
      newTrigger: fn => { const t = { fn, getUniqueId: () => 'trigger-1' }, b = new Proxy({}, { get: (_, k) => k === 'create' ? () => void w.triggers.push(t) : () => b }); return b; } },
    Session: { getActiveUser: () => ({ getEmail: () => w.owner ? 'o@x' : '' }), getEffectiveUser: () => ({ getEmail: () => 'o@x' }) },
    GmailApp: { search: (q, start, max) => { w.query = [q, start, max]; return (w.inbox || []).map(m => ({ getMessages: () => [m] })); } },
    UrlFetchApp: { fetch: () => ({ getResponseCode: () => w.web, getContentText: () => JSON.stringify(w.data) }) },
    ContentService: { MimeType: { JSON: 'json' }, createTextOutput: s => { const o = { s, setMimeType: () => o }; return o; } },
    Utilities: { getUuid: () => `00000000-0000-4000-8000-${String(++uid).padStart(12, '0')}`,
      formatDate: (d, _tz, f) => { const k = new Date(d.getTime() + 9 * 36e5); return f === 'u' ? String(k.getUTCDay() || 7) : k.toISOString().slice(0, 10); } } });
  vm.runInContext(code, g);
  w.g = g; w.people = () => w.sheets.get('신청자').v.slice(1); w.log = () => w.sheets.get('기록').v.slice(1).map(r => r[1]);
  w.key = m => w.people().find(r => r[0] === m)[7];
  w.join = m => { const r = g.subscribe_(m, true); assert.ok(r.ok, r.msg); assert.ok(g.finish_('join', w.key(m)).ok); };
  w.to = t => { w.now = Date.parse(t + 'T08:20:00+09:00'); w.quota = quota; w.mails = []; g.daily({ triggerUid: 'trigger-1' }); return w.mails.map(m => m.to); };
  w.post = q => JSON.parse(g.doPost({ postData: { contents: typeof q === 'string' ? q : JSON.stringify(q) } }).s);
  g.setup();
  return w;
}
const many = (w, n) => { const s = w.sheets.get('신청자'); for (let i = 0; i < n; i++) s.v.push([`u${i}@a.kr`, '구독', new Date(w.now), new Date(w.now), 'W2026-12-07', 1, new Date(w.now), `10000000-0000-4000-8000-${String(i).padStart(12, '0')}`]); };

test('확인해야 구독되고, 월요일에 새 소식만 한 번 간다', () => {
  const w = world(); w.join('a@b.kr'); w.g.subscribe_('wait@b.kr', true);
  assert.deepEqual(w.to('2026-12-13'), [], '일요일에는 보내지 않는다');
  assert.deepEqual(w.to('2026-12-14'), ['a@b.kr']);
  const m = w.mails[0];
  assert.match(m.subject, /고시 <1> \(2026년 12월 14일\)/); assert.ok(!m.htmlBody.includes('옛 소식'));
  assert.ok(m.htmlBody.includes('고시 &lt;1&gt;') && m.htmlBody.includes('요약 &amp; 하나') && m.htmlBody.includes('AI 요약이며 판단은 원문 기준'));
  assert.ok(m.body.includes('a=stop&k=' + w.key('a@b.kr')) && m.htmlBody.includes('수신 거부'));
  assert.deepEqual(w.to('2026-12-14'), [], '같은 날 다시 돌아도 또 가지 않는다');
  assert.deepEqual(w.to('2026-12-15'), []); assert.deepEqual(w.to('2026-12-21'), [], '새 소식이 없으면 보내지 않는다');
  assert.equal(w.log().filter(t => t.includes('새 소식이 없어')).length, 1);
});

test('한도를 넘으면 다음 날 이어 보내고, 빠지거나 겹치지 않는다', () => {
  const w = world(); many(w, 200); const got = [];
  for (const d of ['14', '15', '16', '17']) got.push(w.to('2026-12-' + d));
  assert.deepEqual(got.map(x => x.length), [85, 85, 30, 0]);
  assert.equal(new Set(got.flat()).size, 200);
});

test('앞 호가 덜 나갔으면 마저 보낸 뒤 새 호를 만든다', () => {
  const w = world({ quota: 25 }); many(w, 75); let n = 0;
  for (const d of ['14', '15', '16', '17', '18', '19', '20']) n += w.to('2026-12-' + d).length;
  assert.equal(n, 70);
  w.data.push({ ...w.data[1], id: 'kp2', title: '다음 소식', posted: '2026-12-20' });
  w.to('2026-12-21'); assert.equal(w.mails.length, 5); assert.ok(w.mails.every(m => m.subject.includes('고시')));
  w.to('2026-12-22'); assert.equal(w.mails.length, 10); assert.ok(w.mails.every(m => m.subject.includes('다음 소식')));
});

test('월요일에 데이터를 못 받으면 알리고 다음 날 다시 보낸다', () => {
  const w = world(); w.join('a@b.kr'); w.web = 503;
  assert.deepEqual(w.to('2026-12-14'), [OWNER]);
  w.web = 200; assert.deepEqual(w.to('2026-12-15'), ['a@b.kr']);
});

test('한 사람이 실패해도 나머지는 가고, 실패한 사람은 다음 날 다시 보낸다', () => {
  const w = world(); ['a@b.kr', 'bad@b.kr', 'c@b.kr'].forEach(w.join); w.failTo.add('bad@b.kr');
  assert.deepEqual(w.to('2026-12-14'), ['a@b.kr', 'c@b.kr', OWNER]);
  assert.ok(!w.mails.at(-1).body.includes('bad@b.kr'), '알림에 주소를 적지 않는다');
  w.failTo.clear(); assert.deepEqual(w.to('2026-12-15'), ['bad@b.kr']);
});

test('계속 실패하는 주소가 있어도 다음 호가 막히지 않는다', () => {
  const w = world(); ['a@b.kr', 'bad@b.kr'].forEach(w.join); w.failTo.add('bad@b.kr');
  for (const d of ['14', '15', '16']) assert.ok(w.to('2026-12-' + d).includes(OWNER));
  assert.deepEqual(w.to('2026-12-17'), []);
  w.data.push({ ...w.data[1], id: 'kp2', title: '다음 소식', posted: '2026-12-20' });
  assert.deepEqual(w.to('2026-12-21'), ['a@b.kr', OWNER]);
});

test('수신 거부하면 주소가 바로 지워지고, 발송 중이어도 줄이 밀리지 않는다', () => {
  const w = world(); ['a@b.kr', 'b@b.kr', 'c@b.kr'].forEach(w.join); const kb = w.key('b@b.kr');
  w.onMail = m => { if (m.to === 'a@b.kr') w.g.finish_('stop', kb); };
  assert.deepEqual(w.to('2026-12-14'), ['a@b.kr', 'c@b.kr']);
  assert.ok(!JSON.stringify(w.people()).includes('b@b.kr'));
  w.onMail = null; w.to('2026-12-15'); assert.equal(w.people().length, 2);
  assert.ok(w.g.finish_('stop', kb).ok, '두 번 눌러도 오류가 아니다'); assert.equal(w.g.finish_('join', kb).ok, false);
});

test('사이트에서 온 요청으로 신청, 확인, 수신 거부가 된다', () => {
  const w = world(); assert.ok(w.post({ act: 'subscribe', mail: 'a@b.kr', agree: true }).ok); const key = w.key('a@b.kr');
  assert.ok(w.mails[0].body.includes('https://pharma-wiki.github.io/mail.html?a=join&k=' + key));
  w.g.doGet({ parameter: { a: 'join', k: key } }); assert.equal(w.people()[0][1], '대기', '링크를 여는 것만으로는 바뀌지 않는다');
  assert.ok(w.post({ act: 'join', key }).ok); assert.equal(w.people()[0][1], '구독');
  assert.ok(w.post({ act: 'stop', key }).ok); assert.equal(w.people()[0][0], '');
});

test('이상한 요청은 거절하고 오류를 내지 않는다', () => {
  const w = world();
  for (const q of ['', '{', 'null', '[]', '1', {}, { act: 'setup' }, { act: 'join' }, { act: 'stop', key: '<script>' }, { act: 'subscribe' }, { act: 'subscribe', mail: ['a@b.kr'], agree: 1 }]) assert.equal(w.post(q).ok, false, JSON.stringify(q));
  assert.equal(JSON.parse(w.g.doPost().s).ok, false); assert.equal(w.mails.length, 0); assert.equal(w.people().length, 0);
});

test('잘못된 신청과 장난 신청을 막는다', () => {
  const w = world(), n = () => w.mails.length;
  for (const m of ['', 'abc', 'a@b', 'a@b.kr,c@d.kr', '=1+1@b.kr', '+a@b.kr', 'a b@c.kr', 'a@b.kr\nBcc: c@d.kr', null, { x: 1 }]) assert.equal(w.g.subscribe_(m, true).ok, false, String(m));
  assert.equal(w.g.subscribe_('a@b.kr', false).ok, false); assert.equal(w.g.subscribe_('a@b.kr', 'true').ok, false); assert.equal(n(), 0);
  w.g.subscribe_('A@b.kr ', true); w.g.subscribe_('a@b.kr', true); assert.equal(n(), 1, '10분 안에는 다시 보내지 않는다');
  for (let i = 0; i < 5; i++) { w.now += 700000; w.g.subscribe_('a@b.kr', true); } assert.equal(n(), 3, '한 주소에 세 번까지');
  for (let i = 0; i < 40; i++) w.g.subscribe_(`x${i}@b.kr`, true);
  assert.equal(n(), 30, '하루 상한');
});

test('이미 구독 중인지 화면으로 알 수 없다', () => {
  const w = world(); w.join('a@b.kr'); const a = w.g.subscribe_('a@b.kr', true), b = w.g.subscribe_('new@b.kr', true);
  assert.deepEqual({ ...a }, { ...b }); assert.equal(w.mails.length, 2);
});

test('확인하지 않은 신청은 7일 뒤 지운다', () => {
  const w = world(); w.g.subscribe_('a@b.kr', true);
  w.to('2026-12-19'); assert.equal(w.people().length, 1); w.to('2026-12-20'); assert.equal(w.people().length, 0);
});

test('방문자는 운영자 기능을 부를 수 없다', () => {
  const w = world(); w.owner = false;
  for (const f of ['setup', 'sample', 'daily']) assert.throws(() => w.g[f]({ triggerUid: 'guess' }), /권한/);
  // _로 끝나지 않는 함수는 밖에서 불릴 수 있으므로, 새로 생기면 여기서 걸리게 한다
  assert.deepEqual([...code.matchAll(/^function (\w+)\(/gm)].map(m => m[1]).filter(n => !n.endsWith('_')).sort(), ['daily', 'doGet', 'doPost', 'sample', 'setup']);
});

test('요약이 없는 새 글은 기다렸다 싣고, 오래된 글은 싣지 않는다', () => {
  const w = world(); w.join('a@b.kr');
  w.data.push({ ...w.data[1], id: 'late', title: '늦게 모은 옛 글', posted: '2026-01-02' }, { ...w.data[1], id: 'nosum', title: '요약 없는 글', sum: '', posted: '2026-12-13', collected: '2026-12-13T09:00:00+09:00' });
  w.to('2026-12-14'); assert.ok(!/늦게 모은|요약 없는/.test(w.mails[0].body));
  w.to('2026-12-21'); assert.match(w.mails[0].subject, /요약 없는 글/); assert.ok(!w.mails[0].body.includes('늦게 모은'));
});

test('소식이 많으면 열 건까지만 요약하고 나머지는 제목만 싣는다', () => {
  const w = world(); w.join('a@b.kr'); for (let i = 0; i < 14; i++) w.data.push({ ...w.data[1], id: 'm' + i, title: '글' + i, sum: '요약입니다', posted: '2026-12-13' });
  w.to('2026-12-14'); assert.ok(w.mails[0].htmlBody.includes('그 밖의 소식 5건')); assert.equal(w.mails[0].htmlBody.split('요약입니다').length - 1, 10);
});

test('준비를 다시 실행해도 명단과 예약이 겹치지 않는다', () => {
  const w = world(); w.join('a@b.kr'); w.g.setup(); assert.equal(w.people().length, 1); assert.equal(w.triggers.length, 1);
});

const mail = (id, from, subject, plain, html = '') => ({ getId: () => id, getFrom: () => from, getSubject: () => subject,
  getDate: () => new Date('2026-12-10T09:00:00Z'), getPlainBody: () => plain, getBody: () => html });

test('수집기에는 열쇠가 맞을 때만 EDQM과 USP 메일을 넘기고, 이 계정에만 통하는 링크는 지운다', () => {
  const w = world();
  w.inbox = [
    mail('m1', 'EDQM <newsletter@edqm.eu>', 'EDQM Newsletter December 2026',
      'Ph. Eur. Issue 13.4 is out <https://www.edqm.eu/en/news/x?utm_source=nl&id=7>\nSent to pharmawiki.news@gmail.com\n\n\n\nBye',
      '<a href="https://www.edqm.eu/en/news/x?utm_source=nl&amp;id=7">Issue&nbsp;13.4</a>' +
      '<a href="https://www.edqm.eu/unsubscribe?u=SECRET">Unsubscribe</a><a href="https://www.edqm.eu/p?e=pharmawiki.news%40gmail.com">Read</a>' +
      '<a href="https://evil.example.com/x">Other</a><a href="https://go.usp.org/l/1?mkt_tok=SECRET">Manage your preferences</a>'),
    mail('m2', 'USP <usp@mail.usp.org>', 'Revision Bulletin posted', 'Revision Bulletin: Metformin Tablets <https://www.uspnf.com/rb?mkt_tok=SECRET>',
      '<a href="https://www.uspnf.com/rb?mkt_tok=SECRET">Metformin Tablets</a>'),
    mail('m3', 'Someone <a@fake-edqm.eu.example.com>', 'Spoof', 'x')];
  assert.deepEqual(w.post({ act: 'feed', key: 'k' }), { ok: false, msg: '권한이 없습니다.' }, '열쇠를 정하기 전에는 아무것도 주지 않는다');
  w.props.set('FEED_KEY', 'right-key-0123456789');
  assert.equal(w.post({ act: 'feed', key: 'wrong' }).ok, false);
  const r = w.post({ act: 'feed', key: 'right-key-0123456789' });
  assert.ok(r.ok); assert.match(w.query[0], /from:\(edqm\.eu OR usp\.org OR uspnf\.com\) newer_than:150d/);
  assert.deepEqual(r.mails.map(m => [m.id, m.from]), [['m1', 'newsletter@edqm.eu'], ['m2', 'usp@mail.usp.org']]);
  const [ep, usp] = r.mails;
  assert.equal(ep.text, 'Ph. Eur. Issue 13.4 is out\nSent to\n\nBye');
  assert.deepEqual(ep.links, [{ text: 'Issue 13.4', url: 'https://www.edqm.eu/en/news/x?id=7' }]);
  assert.deepEqual(usp.links, [{ text: 'Metformin Tablets', url: 'https://www.uspnf.com/rb' }]);
  assert.ok(!JSON.stringify(r).includes('SECRET') && !JSON.stringify(r).includes('pharmawiki.news'));
  assert.equal(ep.date, '2026-12-10T09:00:00.000Z'); assert.equal(ep.subject, 'EDQM Newsletter December 2026');
});

test('방문 기록은 화면 주소와 첫 화면 여부만 받고, 다음 날 아침 일별로 정리한다', () => {
  const w = world({ at: '2026-12-13T10:00:00+09:00' });
  assert.ok(w.post({ act: 'hit', p: '/gmp', v: 1, u: 1 }).ok);
  assert.ok(w.post({ act: 'hit', p: '/n/ema_x', v: 0, u: 0 }).ok);
  w.now = Date.parse('2026-12-13T23:00:00+09:00'); assert.ok(w.post({ act: 'hit', p: '/gmp', v: 1, u: 0 }).ok);
  for (const p of ['https://evil.kr/', '/<script>', '', 'gmp', '/' + 'a'.repeat(200)]) assert.equal(w.post({ act: 'hit', p, v: 1 }).ok, false, p);
  const raw = w.sheets.get('방문 기록').v;
  assert.deepEqual(raw[0], ['일시', '화면', '방문 시작', '오늘 첫 방문']);
  assert.equal(raw.length, 4); assert.deepEqual(raw[1].slice(1), ['/gmp', 1, 1]);
  assert.ok(raw.every(r => r.length === 4), '화면 주소와 표시 두 개 말고는 남기지 않는다');
  w.now = Date.parse('2026-12-14T00:30:00+09:00'); w.post({ act: 'hit', p: '/', v: 1, u: 1 });
  w.to('2026-12-14');
  assert.deepEqual(w.sheets.get('일별 방문').v, [['날짜', '방문자', '방문', '페이지 보기', '많이 본 화면'], ['2026-12-13', 1, 2, 3, '/gmp 2, /n/ema_x 1']]);
  assert.equal(w.sheets.get('방문 기록').v.length, 2, '오늘 기록은 남긴다');
  w.to('2026-12-14'); assert.equal(w.sheets.get('일별 방문').v.length, 2, '두 번 돌아도 겹치지 않는다');
});

test('1분에 300건이 넘는 방문 기록은 버린다', () => {
  const w = world();
  for (let i = 0; i < 305; i++) w.post({ act: 'hit', p: '/' });
  assert.equal(w.sheets.get('방문 기록').v.length, 301);
  w.now += 60000; assert.ok(w.post({ act: 'hit', p: '/' }).ok, '다음 1분에는 다시 받는다');
});

test('Apps Script가 읽지 못하는 새 문법을 쓰지 않는다', () => {
  // 2026-12-13: ??= 때문에 붙여 넣은 뒤 구문 오류가 났다. node는 읽어서 다른 시험으로는 잡히지 않는다
  const bare = code.replace(/\/\/.*$/gm, '').replace(/\/\*[\s\S]*?\*\//g, '');
  assert.ok(!/\?\?=|\|\|=|&&=/.test(bare), '논리 대입 문법(??=, ||=, &&=)이 있습니다');
});

test('사이트에 있는 기관은 메일에도 한글 이름이 있다', () => {
  const keys = src => Object.keys(vm.runInNewContext('(' + src.match(/const ORG\s*=\s*(\{.*?\});/s)[1] + ')'));
  const site = keys(fs.readFileSync(new URL('../site/app.js', import.meta.url), 'utf8'));
  const mail = keys(code);
  assert.deepEqual(site.filter(k => !mail.includes(k)), []);
});
