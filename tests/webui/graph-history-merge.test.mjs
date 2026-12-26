// TASK-1296 guard: the Monitor > Graph merges the device history
// (GET /api/v2/graph/history) into the live samples by slot time.
//
// Runs the REAL shipped mergeGraphHistory(), cut out of data/v2.js by brace matching
// and evaluated with GSLOT / GHIST_MAX as v2.js defines them. The old v2.js has no such
// function, so extraction fails there: point OTGW_V2_JS at an older copy of v2.js
// (git show HEAD:... > file) to see it red.
//
// Timestamp convention under test: a device slot is stamped at the START of its interval,
// like a live record: x = now - newest_age_ms - (count - i) * interval, snapped to GSLOT.
//
// Not covered: the fetch/state handling in loadGraphHistory() and the browser rendering
// (bench check with a screenshot), and the device side (tests/test_graph_history.cpp).
//
// Run: node --test tests/webui/graph-history-merge.test.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const V2JS = process.env.OTGW_V2_JS || path.join(HERE, '..', '..', 'src', 'OTGW-firmware', 'data', 'v2.js');
const SRC = fs.readFileSync(V2JS, 'utf8');

function extractFunction(src, name) {
  const start = src.indexOf('function ' + name + '(');
  if (start < 0) throw new Error(name + ' not found in ' + V2JS);
  let i = src.indexOf('{', start), depth = 0;
  for (; i < src.length; i++) {
    const c = src[i];
    if (c === "'" || c === '"' || c === '`') {
      for (i++; i < src.length && src[i] !== c; i++) if (src[i] === '\\') i++;
    } else if (c === '/' && src[i + 1] === '/') {
      i = src.indexOf('\n', i);
    } else if (c === '/' && src[i + 1] === '*') {
      i = src.indexOf('*/', i) + 1;
    } else if (c === '{') depth++;
    else if (c === '}' && --depth === 0) return src.slice(start, i + 1);
  }
  throw new Error('unbalanced braces in ' + name);
}

const GSLOT = 5000;
const GHIST_MAX = 86400000 / GSLOT;
// GBREAK_MS is read from v2.js itself, so the seam test follows the shipped value.
const m = SRC.match(/\bGBREAK_MS\s*=\s*(\d+)/);
const GBREAK_MS = m ? Number(m[1]) : undefined;
// TASK-1963: the merge trims by time through graphTrim() (7 d device records, 24 h live records).
const GHIST_LIVE_MS = 86400000, GHIST_SPAN_MS = 7 * 86400000;
const merge = new Function('GSLOT', 'GHIST_MAX', 'GHIST_LIVE_MS', 'GHIST_SPAN_MS', 'GBREAK_MS',
  extractFunction(SRC, 'graphTrim') + '\n' + extractFunction(SRC, 'mergeGraphHistory') + '\n' +
  (SRC.includes('function graphFillEmpty(') ? extractFunction(SRC, 'graphFillEmpty') : '') + '\nreturn mergeGraphHistory;')(GSLOT, GHIST_MAX, GHIST_LIVE_MS, GHIST_SPAN_MS, GBREAK_MS);

const NOW = 1_800_000_000_000;   // a multiple of 5000
const IV = 120000;

function col(n, f) { const a = []; for (let i = 0; i < n; i++) a.push(f(i)); return a; }
// n slots, 120 s apart, newest slot ENDED 30 s ago. Every column has distinct per-slot values.
function body(n, over) {
  return Object.assign({
    interval_s: 120, newest_age_ms: 30000, count: n, scale: 10,
    flow: col(n, i => 600 + i), ret: col(n, i => 300 + 2 * i), chSet: col(n, i => 700 + 3 * i),
    roomSet: col(n, i => 200 + 4 * i), room: col(n, i => 190 + 5 * i), outside: col(n, i => -50 + 7 * i),
    mod: col(n, i => 10 + i), flame: col(n, i => i % 2), dhw_on: col(n, i => (i % 3 === 0 ? 1 : 0)), ch: col(n, i => (i % 2 === 0 ? 1 : 0))
  }, over || {});
}
function live(t, extra) { return Object.assign({ t: t, flow: 55, ret: 30, chSet: 70, roomSet: 20, room: 19.5, outside: 3, mod: 10, flame: 0, dhw_on: 0, ch: 1, d: null }, extra || {}); }
function assertSortedUnique(a) {
  for (let i = 1; i < a.length; i++) assert.ok(a[i].t > a[i - 1].t, 'sorted ascending, unique t at ' + i);
}
const floor5 = x => x - x % GSLOT;

test('empty live history: slots are stamped at the START of their interval', () => {
  const r = merge([], body(5), NOW);
  assert.equal(r.length, 5);
  assertSortedUnique(r);
  assert.equal(r[4].t, NOW - 30000 - IV, 'newest slot ended 30 s ago, started 150 s ago');
  assert.equal(r[0].t, NOW - 30000 - 5 * IV);
});

test('all ten fields map from their own column, scaled, flags 0/1, d null', () => {
  const r = merge([], body(4), NOW);
  const s = r[2];   // i = 2
  assert.equal(s.flow, 60.2);
  assert.equal(s.ret, 30.4);
  assert.equal(s.chSet, 70.6);
  assert.equal(s.roomSet, 20.8);
  assert.equal(s.room, 20);
  assert.equal(s.outside, -3.6);
  assert.equal(s.mod, 12);
  assert.equal(s.flame, 0);
  assert.equal(s.dhw_on, 0);
  assert.equal(s.ch, 1);
  assert.equal(s.d, null);
  assert.equal(r[3].flame, 1);
  assert.equal(r[3].dhw_on, 1);
  assert.equal(r[3].ch, 0);
  assert.equal(r[1].mod, 11);
});

test('scale 100 divides by 100', () => {
  const r = merge([], body(2, { scale: 100, flow: [6550, 6612] }), NOW);
  assert.equal(r[0].flow, 65.5);
  assert.equal(r[1].flow, 66.12);
});

test('null stays null, also for mod; a slot with some data is kept', () => {
  const j = body(3, { flow: [null, 600, null], mod: [null, 7, null], outside: [null, null, null] });
  const r = merge([], j, NOW);
  assert.equal(r.length, 3);
  assert.equal(r[0].flow, null);
  assert.equal(r[1].flow, 60);
  assert.equal(r[0].mod, null);
  assert.equal(r[1].mod, 7);
  assert.equal(r[2].outside, null);
});

test('a non-grid newest_age_ms is floored to the 5 s grid', () => {
  const r = merge([], body(3, { newest_age_ms: 31234 }), NOW);
  const x2 = NOW - 31234 - IV;
  assert.equal(r[2].t, floor5(x2));
  assert.notEqual(x2 % GSLOT, 0, 'the raw start is off-grid, so the floor matters');
  assert.equal(r[1].t, floor5(x2 - IV));
  assert.equal(r[0].t, floor5(x2 - 2 * IV));
});

test('a device slot that snaps exactly onto a live t: live wins, t stays unique', () => {
  const tSlot = NOW - 30000 - IV;                 // where the newest device slot starts
  const hist = [live(tSlot, { flow: 99 })];
  const r = merge(hist, body(3), NOW);
  assertSortedUnique(r);
  assert.equal(r.filter(s => s.t === tSlot).length, 1);
  assert.equal(r.find(s => s.t === tSlot).flow, 99);
  assert.equal(r.length, 3, 'two older device slots plus the live record');
});

test('a device slot is dropped when any live record falls inside its interval', () => {
  const tNewest = NOW - 30000 - IV;
  const hist = [live(tNewest + 60000)];            // inside the newest slot
  const r = merge(hist, body(3), NOW);
  assertSortedUnique(r);
  assert.equal(r.length, 3);
  assert.equal(r[2].t, tNewest + 60000);
  assert.ok(!r.some(s => s.h && s.t === tNewest), 'overlapped device slot is gone');
  assert.ok(r[0].h && r[1].h && !r[2].h);
});

test('device records carry span = interval in ms; live records have none', () => {
  const r = merge([live(NOW)], body(2), NOW);
  assert.ok(r.filter(s => s.h).every(s => s.span === IV));
  assert.equal(r.find(s => !s.h).span, undefined);
  const r30 = merge([], body(2, { interval_s: 30, newest_age_ms: 0 }), NOW);
  assert.ok(r30.every(s => s.span === 30000));
});

test('120 s slots: the history-to-live seam (end of the last device slot to the first live record) never exceeds GBREAK_MS', () => {
  // Live records every 5 s from page load P to NOW; sweep P and newest_age_ms over the slot.
  // renderGraph breaks where next.t - (prev.t + prev.span) > GBREAK_MS, so that is the measure.
  let worst = 0, cases = 0;
  for (let age = 0; age < IV; age += GSLOT) {
    for (let back = 5000; back <= 600000; back += GSLOT) {
      const P = NOW - back, hist = [];
      for (let t = P; t <= NOW; t += GSLOT) hist.push(live(t));
      const r = merge(hist, body(30, { newest_age_ms: age }), NOW);
      const firstLive = r.findIndex(s => !s.h);
      if (firstLive > 0) worst = Math.max(worst, r[firstLive].t - (r[firstLive - 1].t + r[firstLive - 1].span));
      cases++;
    }
  }
  assert.ok(cases > 1000);
  assert.ok(worst < GBREAK_MS, 'worst seam ' + worst + ' ms must stay under GBREAK_MS ' + GBREAK_MS);
});

test('a hole inside the live range is filled from the device history', () => {
  // live records every 5 s except a hole of ~10 minutes
  const hole0 = NOW - 1800000, hole1 = NOW - 1200000;
  const hist = [];
  for (let t = NOW - 3600000; t < hole0; t += GSLOT) hist.push(live(t));
  for (let t = hole1; t <= NOW; t += GSLOT) hist.push(live(t));
  const before = hist.length;
  const r = merge(hist, body(30, { newest_age_ms: 0 }), NOW);
  assertSortedUnique(r);
  const filled = r.filter(s => s.h && s.t >= hole0 && s.t < hole1);
  assert.ok(filled.length >= 4 && filled.length <= 6, 'about 600 s / 120 s slots land in the hole, got ' + filled.length);
  assert.ok(r.length > before);
  assert.equal(r.filter(s => !s.h).length, before, 'live records untouched');
});

test('pure gap slots (all null, no flag) are dropped; a flag-only slot is kept', () => {
  const nul = n => col(n, () => null);
  const j = body(4, {
    flow: nul(4), ret: nul(4), chSet: nul(4), roomSet: nul(4), room: nul(4), outside: nul(4), mod: nul(4),
    flame: [0, 1, 0, 0], dhw_on: [0, 0, 0, 0], ch: [0, 0, 0, 0]
  });
  const r = merge([], j, NOW);
  assert.equal(r.length, 1);
  assert.equal(r[0].flame, 1);
  assert.equal(r[0].t, floor5(NOW - 30000 - 3 * IV));
});

test('a reload replaces the earlier history instead of duplicating it', () => {
  const live1 = [live(NOW - 20000), live(NOW - 15000)];
  const first = merge(live1, body(10), NOW);
  const again = merge(first, body(10, { newest_age_ms: 30000 }), NOW + 600000 + 25000 - 0);
  assertSortedUnique(again);
  assert.equal(again.filter(s => !s.h).length, 2);
  // TASK-1306: earlier history older than the new response is kept, the overlap is replaced: no two history
  // records overlap by more than one 5 s slot (request jitter).
  const h = again.filter(s => s.h);
  for (let i = 1; i < h.length; i++) assert.ok(h[i].t >= h[i - 1].t + h[i - 1].span - GSLOT, 'history records overlap at ' + i);
  const tFirst = NOW + 625000 - 30000 - 10 * IV;
  const fresh = h.filter(s => s.t >= floor5(tFirst));
  assert.ok(fresh.length > 0);
  // TASK-3854: a part of a slot at the edge of a hole (shorter than IV) starts at the end of the live record, not on the grid
  for (const s of fresh.filter((x) => x.span === IV)) assert.equal((s.t - floor5(tFirst)) % IV, 0, 'the overlap comes from the new response only: ' + s.t);
  assert.ok(h.length > fresh.length, 'history older than the new response is kept');
});

test('TASK-1306: history from before a device reboot survives the next reload', () => {
  const live1 = [live(NOW - 20000), live(NOW - 15000)];
  const first = merge(live1, body(10), NOW);
  const before = first.filter(s => s.h).map(s => s.t);
  // the device rebooted: 10 minutes later its ring holds only 3 slots, all after the first load
  const again = merge(first, body(3), NOW + 600000);
  assertSortedUnique(again);
  const after = again.filter(s => s.h).map(s => s.t);
  for (const t of before) assert.ok(after.includes(t), 'pre-reboot history slot ' + t + ' was dropped');
  assert.equal(after.length, before.length + 3);
  assert.equal(again.filter(s => !s.h).length, 2);
});

test('result is trimmed by time: live records older than 24 h and device records older than 7 d go (TASK-1963)', () => {
  const old = merge([], body(4, { newest_age_ms: 8 * 86400000 }), NOW);   // a device response 8 days old
  assert.equal(old.length, 0, 'device records older than 7 days are dropped');
  const hist = [live(NOW - 25 * 3600000), live(NOW - 3600000), live(NOW)];
  const r = merge(hist, body(120, { newest_age_ms: 10000 }), NOW);
  assert.ok(!r.some(s => !s.h && s.t === NOW - 25 * 3600000), 'a live record older than 24 h is dropped');
  assert.ok(r.some(s => !s.h && s.t === NOW - 3600000), 'a live record within 24 h is kept');
  assert.equal(r[r.length - 1].t, NOW, 'newest live record kept');
  assertSortedUnique(r);
});

test('does not mutate its inputs', () => {
  const hist = [live(NOW - 200000)];
  const snapshot = JSON.stringify(hist);
  const j = body(4);
  const jsnap = JSON.stringify(j);
  merge(hist, j, NOW);
  assert.equal(JSON.stringify(hist), snapshot);
  assert.equal(JSON.stringify(j), jsnap);
});

test('malformed or empty payloads return the history unchanged', () => {
  const hist = [live(NOW)];
  const bad = [
    null, undefined, 'x', 5, {}, body(0),
    body(3, { count: '3' }),
    body(3, { interval_s: 0 }),
    body(3, { scale: 0 }),
    body(3, { newest_age_ms: -1 }),
    body(3, { newest_age_ms: 'a' }),
    body(3, { flow: [1, 2] }),
    body(3, { flame: null }),
    body(3, { mod: 'abc' })
  ];
  for (const j of bad) assert.equal(merge(hist, j, NOW), hist);
});

test('count 0 from a device that has no slot yet leaves the history alone', () => {
  const hist = [];
  assert.equal(merge(hist, body(0, { newest_age_ms: 0 }), NOW), hist);
});

test('interval_s 30 (no-PSRAM ring): slots are 30 s apart, stamped at their start', () => {
  const r = merge([], body(6, { interval_s: 30, newest_age_ms: 12000 }), NOW);
  assert.equal(r.length, 6);
  assertSortedUnique(r);
  assert.equal(r[5].t, floor5(NOW - 12000 - 30000));
  assert.equal(r[0].t, floor5(NOW - 12000 - 6 * 30000));
  assert.equal(r[5].t - r[4].t, 30000);
});

test('interval_s 30: the covered-by-live window is 30 s wide', () => {
  const tNewest = floor5(NOW - 12000 - 30000);                       // newest slot covers [tNewest, tNewest + 30 s)
  const inside = merge([live(tNewest + 25000)], body(4, { interval_s: 30, newest_age_ms: 12000 }), NOW);
  assert.ok(!inside.some(s => s.h && s.t === tNewest), 'live record inside the slot drops it');
  const outside = merge([live(tNewest + 30000)], body(4, { interval_s: 30, newest_age_ms: 12000 }), NOW);
  assert.ok(outside.some(s => s.h && s.t === tNewest), 'live record just after the slot keeps it');
  assertSortedUnique(inside);
  assertSortedUnique(outside);
});

// TASK-1578: the device stores a room dropout as a null room; the merge marks it as the TASK-1546 interruption.
test('a null room in a window that has room readings is a dropout (roomX)', () => {
  const r = merge([], body(6, { room: [190, 191, null, null, 192, null] }), NOW);
  assert.deepEqual(r.map(x => x.roomX || 0), [0, 0, 1, 1, 0, 1]);
  assert.equal(r[2].room, null);
  assert.equal(r[0].room, 19);
});

test('a window where the room never reported has no dropout (no roomX)', () => {
  const r = merge([], body(4, { room: [null, null, null, null] }), NOW);
  assert.equal(r.length, 4);
  assert.ok(r.every(x => !x.roomX));
});

// TASK-3854: a page that could not ask, or slept.
const T0 = 1_800_000_000_000 - (1_800_000_000_000 % 600000);
const dev = (n, iv, extra) => { const c = (v) => Array.from({ length: n }, () => v); return Object.assign({ interval_s: iv, newest_age_ms: 0, count: n, scale: 10,
  flow: c(444), ret: c(333), chSet: c(450), roomSet: c(190), room: c(188), outside: c(77), mod: c(30), flame: c(0), dhw_on: c(0), ch: c(0), satTarget: c(199), satRoom: c(188) }, extra); };
const own = (t, extra) => Object.assign({ t, flow: 50, ret: 35, chSet: 45, roomSet: 19, room: 20, outside: 8, mod: 0, satTarget: 21, satRoom: 20, flame: 1, dhw_on: 0, ch: 1, roomX: 0, satX: 0 }, extra);
const longest = (rows) => Math.max(...rows.slice(1).map((r, i) => r.t - (rows[i].t + (rows[i].span || 0))));

test('TASK-3854: empty values of a live point come from the device; its own values, dropouts and on/off lanes stay', () => {
  const live = [own(T0 - 100000, { satTarget: null, satRoom: null }), own(T0 - 95000, { room: null, roomX: 1, satRoom: null, satX: 1 }), own(T0 - 90000)];
  const kept = JSON.stringify(live), m = merge(live, dev(1, 120), T0);
  const at = (t) => m.find((r) => r.t === t);
  assert.equal(at(T0 - 100000).satTarget, 19.9); assert.equal(at(T0 - 100000).satRoom, 18.8);
  assert.deepEqual([at(T0 - 100000).flow, at(T0 - 100000).mod, at(T0 - 100000).flame], [50, 0, 1], 'own values, 0 included');
  assert.equal(at(T0 - 95000).room, null, 'room dropout'); assert.equal(at(T0 - 95000).satRoom, null, 'SAT room dropout');
  assert.deepEqual(at(T0 - 90000), live[2]);
  assert.equal(JSON.stringify(live), kept, 'the input is not changed');
});

for (const [iv, sleep] of [[120, 230], [600, 1190], [600, 1495], [30, 200]]) {
  test('TASK-3854: a page asleep for ' + sleep + ' s has no hole left with device slots of ' + iv + ' s', () => {
    const a = T0 - 3600000 + 5000, live = [];
    for (let t = a - 600000; t <= a; t += 5000) live.push(own(t));
    for (let t = a + sleep * 1000; t < T0; t += 5000) live.push(own(t));
    const m = merge(live, dev(Math.round(7200 / iv), iv), T0), part = m.filter((r) => r.t >= a - 600000);
    assert.ok(longest(part) <= 10000, 'longest hole ' + longest(part) / 1000 + ' s');
    assert.ok(m.every((r, i) => !i || r.t > m[i - 1].t), 'ascending, one record per time');
    assert.equal(m.filter((r) => !r.h).length, live.length, 'every own point is there');
    assert.equal(merge(m, dev(Math.round(7200 / iv), iv), T0).length, m.length, 'a second load adds nothing');
  });
}
