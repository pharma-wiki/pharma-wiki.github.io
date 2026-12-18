// 연말 장식 날짜 시험: node --test tools/xmas.test.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import vm from 'node:vm';

const ctx = {};
vm.createContext(ctx);
vm.runInContext(readFileSync(new URL('../site/xmas.js', import.meta.url), 'utf8') + '\nthis.X={xmasLabel};', ctx);
const { xmasLabel } = ctx.X;
const kst = s => new Date(`${s}+09:00`);

test('한국 시간으로 12월 18일부터 31일까지만 켠다', () => {
  assert.equal(xmasLabel(kst('2026-12-17T23:59:00')), null);
  assert.equal(xmasLabel(kst('2026-12-18T00:00:00')), '크리스마스까지 7일');
  assert.equal(xmasLabel(kst('2026-12-31T23:59:00')), '새해까지 1일');
  assert.equal(xmasLabel(kst('2027-01-01T00:00:00')), null);
  assert.equal(xmasLabel(kst('2027-12-20T12:00:00')), null);
});

test('크리스마스 전, 당일, 뒤의 문구', () => {
  assert.equal(xmasLabel(kst('2026-12-24T09:00:00')), '크리스마스까지 1일');
  assert.equal(xmasLabel(kst('2026-12-25T09:00:00')), '메리 크리스마스');
  assert.equal(xmasLabel(kst('2026-12-26T09:00:00')), '새해까지 6일');
});

test('컴퓨터 시간대가 달라도 한국 날짜로 본다', () => {
  // 미국 동부 12월 17일 저녁 = 한국 12월 18일 아침
  assert.equal(xmasLabel(new Date('2026-12-17T19:00:00-05:00')), '크리스마스까지 7일');
});
