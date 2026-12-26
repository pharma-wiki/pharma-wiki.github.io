// 수집 실패를 쉬운 말로 바꾸는지 시험: node --test tools/warn.test.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import vm from 'node:vm';

const app = readFileSync(new URL('../site/app.js', import.meta.url), 'utf8');
const src = app.match(/^const stamp=.*$/m)[0] + '\n' + app.match(/^\/\/ ── 수집 실패 알림[\s\S]*?(?=^function strip)/m)[0];
const run = (ST, code) => vm.runInNewContext(`const fmt=s=>String(s||'').replaceAll('-','.');var fail='',ST=${JSON.stringify(ST)};${src}\n${code}`, { Intl, Date });
const plain = e => run({}, `plain(${JSON.stringify(e)})`);

test('접속 실패는 영문 오류 대신 한국어로 알린다', () => {
  for (const e of ['URLError: <urlopen error timed out>', 'URLError: <urlopen error [Errno 101] Network is unreachable>',
    'URLError: <urlopen error 이번 실행에서 앞서 www.mfds.go.kr 접속이 되지 않아 다시 시도하지 않음>', 'TimeoutError: The read operation timed out', 'ConnectionResetError: [Errno 104] Connection reset by peer'])
    assert.equal(plain(e), '서버에 접속하지 못했습니다');
});

test('HTTP 오류는 번호를, 우리가 적은 한국어 이유는 그대로 보인다', () => {
  assert.equal(plain('HTTPError: HTTP Error 503: Service Unavailable'), '서버가 오류를 돌려줬습니다(HTTP 503)');
  assert.equal(plain('ValueError: RSS에서 글을 하나도 찾지 못했습니다'), 'RSS에서 글을 하나도 찾지 못했습니다');
  assert.equal(plain('RuntimeError: 첨부 처리 실패 (대한민국약전) URLError: <urlopen error timed out>'), '첨부 파일을 읽지 못했습니다');
  assert.equal(plain("KeyError: 'title'"), '내용을 읽지 못했습니다');
});

test('경고에 마지막 확인 시각이 연도까지 붙는다', () => {
  const s = { mode: 'auto', name: '식약처 제개정고시', last_attempt: '2026-12-25T19:44:05+09:00', last_success: '2026-12-25T05:41:39+09:00', error: 'URLError: <urlopen error timed out>' };
  const [a] = run({ sources: [s] }, 'warnings()');
  assert.match(a, /^식약처 제개정고시: 서버에 접속하지 못했습니다\. 마지막 확인 2026.*12.*25.*05:41/);
  const [b] = run({ sources: [{ ...s, last_success: null }] }, 'warnings()');
  assert.equal(b, '식약처 제개정고시: 서버에 접속하지 못했습니다. 아직 확인한 적 없음');
  const [c] = run({ sources: [], summary: { error: 'Error code: 503 - {}' } }, 'warnings()');
  assert.doesNotMatch(c, /Error/);
});
