// TASK-3730 guard: the web part of boiler minimum power (spec_task3730_boiler_power_2026-12-23.md): the "In use" line with its
// four sources, the minimum-above-maximum warning, the range check of the wizard step and what Finish writes.
//
// Runs the REAL helper block of data/v2.js. OTGW_V2_JS=<older v2.js> shows it red (the block is not there).
//
// Run: node --test tests/webui/sat-boiler-power-3730.test.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.join(HERE, '..', '..');
const SRC = fs.readFileSync(process.env.OTGW_V2_JS || path.join(ROOT, 'src', 'OTGW-firmware', 'data', 'v2.js'), 'utf8');

function helpers() {
  const a = SRC.indexOf('// ---------- TASK-3730 boiler power helpers'), b = SRC.indexOf('// ---------- end TASK-3730 helpers', a);
  assert.ok(a >= 0 && b > a, 'TASK-3730 helper block not found in v2.js');
  return new Function('t', SRC.slice(a, b) + '\nreturn { kw: satKwParse, inUse: satPwrInUse, minHigh: satPwrMinHigh, check: satOnbBoilerCheck, prefill: satOnbBoilerPrefill, writes: satOnbBoilerWrites, adopt: satOnbBoilerAdopt, restart: satOnbBoilerRestart };')(
    (k, v) => k + (v ? ' ' + JSON.stringify(v) : ''));
}
const status = (o) => Object.assign({ boiler_capacity: 24, boiler_min_power: 0, power_max_kw: 35, power_max_source: 'boiler', power_min_kw: 8.75, power_min_source: 'boiler' }, o);

test('the line names value and source for all four source cases', () => {
  const h = helpers();
  assert.equal(h.inUse('max', status({ power_max_source: 'setting', power_max_kw: 28 })), 'sat.pwr_in_use {"value":"28.0","source":"sat.pwr_src_setting"}');
  assert.equal(h.inUse('max', status({})), 'sat.pwr_in_use {"value":"35.0","source":"sat.pwr_src_boiler"}');
  assert.equal(h.inUse('max', status({ power_max_source: 'estimate', power_max_kw: 24 })), 'sat.pwr_in_use {"value":"24.0","source":"sat.pwr_src_default"}');
  assert.equal(h.inUse('min', status({ power_min_source: 'estimate', power_min_kw: 4.8 })), 'sat.pwr_in_use {"value":"4.8","source":"sat.pwr_src_estimate"}');
});

test('no status is a dash, an older firmware without the fields gives no line', () => {
  const h = helpers();
  assert.equal(h.inUse('max', null), 'sat.pwr_in_use_none {"value":"—"}');
  assert.equal(h.inUse('max', { boiler_capacity: 24 }), null);
});

test('a comma is a decimal point; text is not a number', () => {
  const h = helpers();
  assert.equal(h.kw(' 8,5 '), 8.5); assert.equal(h.kw('24'), 24);
  for (const bad of ['', 'abc', '8,5,1', '-3', '1e3']) assert.ok(Number.isNaN(h.kw(bad)), bad);
});

test('the warning shows only when the minimum is above the maximum in use', () => {
  const h = helpers();
  assert.equal(h.minHigh('36', status({})), true);
  assert.equal(h.minHigh('35', status({})), false, 'equal is allowed (on/off boiler)');
  assert.equal(h.minHigh('36', null), false);
});

const step = (o) => Object.assign({ pmax: '', pmaxUnk: true, pmin: '', pminUnk: true, stored: { max: 24, min: 0 }, touched: {} }, o);

test('range: maximum 1 to 100, minimum 0.1 to 100, an empty box counts as unknown, min above max only warns', () => {
  const h = helpers();
  assert.equal(h.check(step({})).ok, true);
  assert.equal(h.check(step({ pmaxUnk: false, pmax: '' })).ok, true);
  assert.deepEqual(h.check(step({ pmaxUnk: false, pmax: '101' })), { ok: false, maxBad: true, minBad: false, warn: false });
  assert.deepEqual(h.check(step({ pminUnk: false, pmin: '0' })), { ok: false, maxBad: false, minBad: true, warn: false });
  assert.deepEqual(h.check(step({ pmaxUnk: false, pmax: '10', pminUnk: false, pmin: '12' })), { ok: true, maxBad: false, minBad: false, warn: true });
});

test('a stored value fills the box, an unfilled one ticks it', () => {
  const h = helpers();
  assert.deepEqual(h.prefill(status({})), { pmax: '', pmaxUnk: true, pmin: '', pminUnk: true, stored: { max: 24, min: 0 } });
  assert.deepEqual(h.prefill(status({ boiler_capacity: 28, boiler_min_power: 6.5 })), { pmax: '28', pmaxUnk: false, pmin: '6.5', pminUnk: false, stored: { max: 28, min: 6.5 } });
});

test('Finish writes only what differs from the stored value', () => {
  const h = helpers();
  assert.deepEqual(h.writes(step({})), [['satboilerminpower', '4.8']], 'both unknown: the maximum stays 24, the minimum becomes 20 % of it (TASK-3783)');
  assert.deepEqual(h.writes(step({ stored: { max: 24, min: 4.8 } })), [], 'nothing differs: nothing written');
  assert.deepEqual(h.writes(step({ pmaxUnk: false, pmax: '28', pminUnk: false, pmin: '6,5' })), [['satboilercapacity', '28'], ['satboilerminpower', '6.5']]);
  assert.deepEqual(h.writes(step({ stored: { max: 28, min: 6.5 }, touched: { max: true, min: true } })), [['satboilercapacity', '24'], ['satboilerminpower', '4.8']], 'ticking replaces an old value');
  assert.deepEqual(h.writes(step({ stored: null })), [], 'status never answered and nothing touched: do not overwrite');
  assert.deepEqual(h.writes(step({ stored: null, pmaxUnk: false, pmax: '30', touched: { max: true } })), [['satboilercapacity', '30']], 'the field nobody touched stays as the device has it');
  assert.deepEqual(h.writes(step({ stored: { max: 28 } })), [['satboilercapacity', '24']], 'only the maximum known: the minimum is left alone');
});

test('a float of the status answer is read at one decimal: no false warning, no 28.299999 in the box', () => {
  const h = helpers();
  assert.equal(h.minHigh('28,3', status({ power_max_kw: 28.299999 })), false);
  assert.deepEqual(h.prefill(status({ boiler_capacity: 28.299999, boiler_min_power: 6.599999 })), { pmax: '28.3', pmaxUnk: false, pmin: '6.6', pminUnk: false, stored: { max: 28.3, min: 6.6 } });
});

test('with the maximum unknown the wizard warns against what the boiler reports, else 24', () => {
  const h = helpers();
  assert.equal(h.check(step({ pminUnk: false, pmin: '25', pwrStatus: { power_max_boiler_kw: 20 } })).warn, true);
  assert.equal(h.check(step({ pminUnk: false, pmin: '19', pwrStatus: { power_max_boiler_kw: 20 } })).warn, false);
  assert.equal(h.check(step({ pminUnk: false, pmin: '25' })).warn, true);
});

test('a late status answer fills only the box nobody touched', () => {
  const h = helpers();
  const s = step({ stored: null, pmaxUnk: false, pmax: '30', touched: { max: true } });
  h.adopt(s, h.prefill(status({ boiler_capacity: 28, boiler_min_power: 6.5 })));
  assert.deepEqual([s.pmax, s.pmin, s.pminUnk, s.stored], ['30', '6.5', false, { max: 28, min: 6.5 }]);
  assert.deepEqual(h.writes(s), [['satboilercapacity', '30']]);
});

test('what was saved in this session wins over an older status answer', () => {
  const h = helpers();
  const s = step({ stored: { max: 30 }, pmaxUnk: false, pmax: '30' });
  h.adopt(s, h.prefill(status({ boiler_capacity: 24 })));
  assert.equal(s.pmax, '30'); assert.equal(s.stored.max, 30);
  assert.deepEqual(h.writes(s), [['satboilerminpower', '6']], 'the maximum is not written again; the unknown minimum is 20 % of it (TASK-3783)');
});

test('Start over shows the stored values and writes nothing by itself', () => {
  const h = helpers();
  const s = step({ stored: { max: 28, min: 6.5 }, pmaxUnk: false, pmax: '99', touched: { max: true } });
  h.restart(s);
  assert.deepEqual([s.pmax, s.pmaxUnk, s.pmin, s.pminUnk, s.touched], ['28', false, '6.5', false, {}]);
  assert.deepEqual(h.writes(s), []);
  const n = step({ stored: null }); h.restart(n);
  assert.deepEqual([n.pmax, n.pmaxUnk, h.writes(n)], ['', true, []]);
});

// ---------- TASK-3783: MsgID 15 wins (TASK-3784) ----------
const reports = (max, min) => ({ power_max_boiler_kw: max, power_min_boiler_kw: min });

test('3783: a value that the boiler reports is not written and not checked, whatever is in the box', () => {
  const h = helpers();
  const typed = { pmaxUnk: false, pmax: '999', pminUnk: false, pmin: 'abc', touched: { max: true, min: true } };
  assert.deepEqual(h.writes(step({ ...typed, pwrStatus: reports(35, 8.75) })), []);
  assert.deepEqual(h.check(step({ ...typed, pwrStatus: reports(35, 8.75) })), { ok: true, maxBad: false, minBad: false, warn: false });
  assert.deepEqual(h.writes(step({ pmaxUnk: false, pmax: '28', pminUnk: false, pmin: '6', pwrStatus: reports(35, 0) })), [['satboilerminpower', '6']], 'per value: only the maximum is reported');
  assert.deepEqual(h.writes(step({ pmaxUnk: false, pmax: '28', pminUnk: false, pmin: '6', pwrStatus: reports(0, 8.75) })), [['satboilercapacity', '28']], 'per value: only the minimum is reported');
});

test('3783: an unknown minimum is 20 % of the maximum: the reported one, else the typed one, else 24', () => {
  const h = helpers();
  const min = (o) => h.writes(step(o)).filter((w) => w[0] === 'satboilerminpower');
  assert.deepEqual(min({ pmaxUnk: false, pmax: '30', pwrStatus: reports(35, 0) }), [['satboilerminpower', '7']], 'reported before typed');
  assert.deepEqual(min({ pmaxUnk: false, pmax: '28,4', pwrStatus: reports(0, 0) }), [['satboilerminpower', '5.7']], 'typed, one decimal');
  assert.deepEqual(min({}), [['satboilerminpower', '4.8']], 'neither: 24');
  assert.deepEqual(min({ pmaxUnk: false, pmax: '30', stored: null }), [], 'status never answered and the box not touched: do not overwrite');
});

test('3783: the warning uses the reported maximum before a typed one', () => {
  const h = helpers();
  assert.equal(h.check(step({ pmaxUnk: false, pmax: '30', pminUnk: false, pmin: '25', pwrStatus: reports(20, 0) })).warn, true, '25 is above the reported 20');
  assert.equal(h.check(step({ pmaxUnk: false, pmax: '10', pminUnk: false, pmin: '12', pwrStatus: reports(20, 0) })).warn, false, 'the typed 10 does not count');
});
