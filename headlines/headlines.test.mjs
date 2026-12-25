import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { percent, rate, says, spot } from './headlines.js';
import { page } from './build.mjs';

const read = (p) => readFileSync(new URL(p, import.meta.url), 'utf8').replaceAll('\r\n', '\n');
const results = JSON.parse(read('results.json')), pairs = JSON.parse(read('pairs.json'));

test('habits are spotted in a headline', () => {
  assert.deepEqual(spot("Why did she quit? You'll never guess!").sort(), ['exclaim', 'gloom', 'how', 'person', 'question', 'you']);
  assert.deepEqual(spot('5 of these are free').sort(), ['number', 'this']);
  assert.deepEqual(spot('Somehow the shed burned'), []);
});

test('small gaps are called no difference', () => {
  assert.equal(says(-1.4), 'made hardly any difference');
  assert.equal(says(10.4), 'got 10% more clicks');
  assert.equal(says(-13.0), 'got 13% fewer clicks');
  assert.equal(percent(rate(['x', 3030, 52])), '1.7%');
});

test('every pair in the game has a clear, honest winner', () => {
  assert.ok(pairs.length >= 40);
  for (const { won, lost } of pairs) {
    assert.ok(rate(won) > rate(lost));
    const p = (won[2] + lost[2]) / (won[1] + lost[1]), z = (rate(won) - rate(lost)) / Math.sqrt(p * (1 - p) * (1 / won[1] + 1 / lost[1]));
    assert.ok(z > 3, won[0]);
  }
});

test('the page only calls a habit good or bad when luck is ruled out', () => {
  for (const [k, h] of Object.entries(results.habits)) if (Math.abs(h.lift) >= 2) assert.ok(h.low * h.high > 0, k);
  assert.ok(results.curse.delivered < results.curse.promised * 0.6);
});

test('the committed page is current', () => assert.equal(read('index.html'), page()));
