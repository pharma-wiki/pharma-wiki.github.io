// 품목 대조 시험: node --test tools/match.test.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import vm from 'node:vm';

const ctx = {};
vm.createContext(ctx);
vm.runInContext(readFileSync(new URL('../site/match.js', import.meta.url), 'utf8') + '\nthis.M={matchItems,parseRows,kstem,label};', ctx);
const { matchItems, parseRows, kstem, label } = ctx.M;

const kp = (items, all) => ({ id: 'k1', ph: 'KP', items, ...(all ? { all } : {}) });
const it = (o) => ({ code: '', ko: '', en: '', alias: '', pr: '', ph: { KP: 1 }, ...o });
const one = (item, n) => Array.from(matchItems([item], [n]), h => h.t);

test('국문 같은 성분: 제형과 염을 떼고 비교한다', () => {
  assert.equal(kstem('도베실산칼슘정'), '도베실산');
  assert.equal(kstem('도베실산칼슘 수화물'), '도베실산');
  assert.equal(kstem('세포티암헥세틸염산염정'), '세포티암헥세틸');
  assert.equal(kstem('시타글립틴인산염수화물'), '시타글립틴');
  assert.equal(kstem('아목시실린캡슐'), '아목시실린');
  assert.equal(kstem('세파졸린나트륨주사'), '세파졸린');
});

test('원료 품목이 같은 성분의 정제 개정에 걸린다', () => {
  const n = kp([['', '도베실산칼슘정', '용출시험 개정']]);
  assert.deepEqual(one(it({ ko: '도베실산칼슘' }), n), ['weak']);
  assert.deepEqual(one(it({ ko: '도베실산칼슘정' }), n), ['direct']);
});

test('짧은 이름은 같은 성분으로 묶지 않는다', () => {
  // 염화나트륨, 염화칼륨은 염을 떼면 '염화'만 남는다
  assert.deepEqual(one(it({ ko: '염화나트륨' }), kp([['', '염화칼륨', '순도시험']])), []);
});

test('다른 성분은 걸리지 않는다', () => {
  assert.deepEqual(one(it({ ko: '암로디핀베실산염' }), kp([['', '도베실산칼슘정', 'x']])), []);
});

test('자사 제품명 칸은 대조에 쓰지 않고 표시만 한다', () => {
  const n = kp([['', '도베실산칼슘정', 'x']]);
  assert.deepEqual(one(it({ ko: '도베실산칼슘정', pr: '가나정, 다라정' }), n), ['direct']);
  assert.deepEqual(one(it({ ko: '가나정' }), n), []);
});

test('표시 이름: 제품명이 있으면 공정서 이름을 괄호로 붙인다', () => {
  assert.equal(label(it({ ko: '도베실산칼슘정', pr: '가나정, 다라정' })), '가나정, 다라정 (도베실산칼슘정)');
  assert.equal(label(it({ ko: '도베실산칼슘' })), '도베실산칼슘');
  assert.equal(label(it({ en: 'Calcium Dobesilate', pr: '가나정' })), '가나정 (Calcium Dobesilate)');
});

test('양식: 자사 제품명 칸을 읽고, 없는 예전 양식도 읽는다', () => {
  const now = parseRows([
    ['품목코드', '품목명(국문)', '자사 제품명(선택)', '영문명', 'USP', 'EP', 'BP', 'KP', 'JP', '영문 이표기(선택)'],
    ['A-1', '도베실산칼슘정', '가나정, 다라정', 'Calcium Dobesilate Tablets', '', 'O', '', 'O', '', ''],
    ['A-2', '도베실산칼슘', '', 'Calcium Dobesilate', '', 'O', '', 'O', '', ''],
  ]);
  assert.equal(now[0].pr, '가나정, 다라정');
  assert.equal(now[0].ko, '도베실산칼슘정');
  assert.equal(now[0].en, 'Calcium Dobesilate Tablets');
  assert.equal(now[1].pr, '');
  assert.ok(now[0].ph.KP && now[0].ph.EP && !now[0].ph.USP);
  const old = parseRows([
    ['품목코드', '품목명(국문)', '영문명', 'USP', 'EP', 'BP', 'KP', 'JP', '영문 이표기(선택)', '비고(선택)'],
    ['B-1', '암로디핀베실산염', 'Amlodipine Besylate', 'O', '', '', 'O', '', 'Amlodipine Besilate', ''],
  ]);
  assert.equal(old[0].ko, '암로디핀베실산염');
  assert.equal(old[0].en, 'Amlodipine Besylate');
  assert.equal(old[0].pr, '');
});

test('전체 점검 공지는 그대로 동작한다', () => {
  assert.deepEqual(one(it({ ko: '가나다라' }), kp([], 'KP 전체')), ['all']);
});
