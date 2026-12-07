// TASK-3323: the Monitor > Graph loads the device history (GET /api/v2/graph/history) once, when the Graph tab opens.
// When the device answers 503 (busy, low heap) three times in a row, fetchWithRetry gives up, loadGraphHistory goes back to
// 'idle' and nothing asks again until the tab is opened again: the graph stays on its empty default axis (10-90 C) although
// the device holds the history. These tests run the real v2.html/v2.js/v2.css in headless Chrome against a fake device with
// synthetic values.
//
//  A. one 503, then 200            -> drawn (already works: fetchWithRetry covers it)
//  B. three 503 in a row, then 200 -> drawn after the UI asks again by itself (before: stays empty for ever)
//  C. 404 (older firmware)         -> exactly one request, never retried
//  D. 503 for ever                 -> asks again a bounded number of times, then stops (no hammering of a busy device)
//  E. 200 with an empty history    -> exactly one request, no retry timer (a fresh unit has nothing yet)
//
// "Drawn" = the y axis of the temperature strip no longer shows the empty default (90 C) and the SAT target path has points.
// OTGW_DATA_DIR=<older data dir> runs the old code (red). OTGW_SHOT_DIR=<dir> saves screenshots.
// Run: node --test tests/webui/graph-history-retry-3323.test.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { startPage, CHROME, sleep } from './lib/page-harness.mjs';

const skip = !CHROME && 'no Chrome';
const shotDir = process.env.OTGW_SHOT_DIR;
const N = 9;
const col = (v) => Array.from({ length: N }, () => v);
const HIST = { interval_s: 120, newest_age_ms: 5000, count: N, scale: 10, flow: col(null), ret: col(null), chSet: col(null), roomSet: col(null),
  room: col(null), outside: col(53), satTarget: col(198), satRoom: [200, 199, 197, 197, 196, 196, 196, 196, 196], mod: col(null),
  flame: col(0), dhw_on: col(0), ch: col(0) };
const EMPTY = { interval_s: 120, newest_age_ms: 5000, count: 0, scale: 10 };
const SAT = { enabled: true, active: true, target_temp: 19.8, room_temp: 19.6, room_temp_source: 'simulation', heating_source: 1, heating_source_detected: 1 };

async function run(name, answer, waitMs, check) {
  const reqs = [];
  const t0 = Date.now();
  const h = await startPage({ width: 1400, height: 900, api: (m, p) => {
    if (p.includes('/v2/graph/history')) { reqs.push(Date.now() - t0); return answer(reqs.length); }
    if (p.endsWith('/v2/sat/status')) return SAT;
    return undefined;
  } });
  try {
    await h.until(`!!document.querySelector('.seg[data-page="monitor"]')`);
    await h.evalJs(`document.querySelector('.seg[data-page="monitor"]').click()`);
    await h.evalJs(`document.querySelector('.subtab[data-tab="mgraph"]').click()`);
    await sleep(waitMs);
    const state = JSON.parse(await h.evalJs(`JSON.stringify({ hi: document.getElementById('gAxHi').textContent,
      satPts: ((document.querySelector('#gstrip [data-k="satTarget"]') || {}).getAttribute ? (document.querySelector('#gstrip [data-k="satTarget"]').getAttribute('points') || document.querySelector('#gstrip [data-k="satTarget"]').getAttribute('d') || '') : '').length })`));
    const exc = h.exceptions.slice();
    if (shotDir) { fs.mkdirSync(shotDir, { recursive: true }); await h.shot(shotDir + '/graph-' + name + '.png').catch(() => {}); }
    console.log('RESULT ' + name + ' requests=' + reqs.length + ' at=[' + reqs.join(',') + '] ms, axis hi=' + state.hi + ', satTarget path length=' + state.satPts + ', exceptions=' + exc.length);
    assert.equal(exc.length, 0, 'page exceptions: ' + exc.join(' | '));
    check(state, reqs);
  } finally { await h.close(); }
}
const drawn = (s) => s.hi !== '90°C' && s.satPts > 0;

test('A: one 503 then 200 is drawn', { skip, timeout: 90000 }, () =>
  run('A', (n) => n <= 1 ? { __status: 503 } : HIST, 6000, (s, r) => { assert.ok(drawn(s), 'not drawn: ' + JSON.stringify(s)); assert.equal(r.length, 2); }));

test('B: three 503 in a row then 200 is drawn without the user doing anything', { skip, timeout: 90000 }, () =>
  run('B', (n) => n <= 3 ? { __status: 503 } : HIST, 12000, (s, r) => { assert.ok(drawn(s), 'graph stays empty after 12 s: ' + JSON.stringify(s) + ' requests ' + r.length); assert.ok(r.length >= 4); }));

test('C: 404 is asked once, never again', { skip, timeout: 90000 }, () =>
  run('C', () => ({ __status: 404 }), 12000, (s, r) => { assert.equal(r.length, 1, 'requests: ' + r.length); assert.equal(s.hi, '90°C'); }));

test('D: 503 for ever is retried a bounded number of times', { skip, timeout: 150000 }, () =>
  run('D', () => ({ __status: 503 }), 60000, (s, r) => {
    // each attempt is 3 requests inside fetchWithRetry; at most 1 + 5 attempts in all
    assert.ok(r.length >= 6, 'no retry at all: ' + r.length + ' requests');
    assert.ok(r.length <= 18, 'a busy device is hammered: ' + r.length + ' requests in 60 s');
    assert.equal(s.hi, '90°C');
  }));

test('E: an empty history is asked once, no retry timer', { skip, timeout: 90000 }, () =>
  run('E', () => EMPTY, 12000, (s, r) => { assert.equal(r.length, 1, 'requests: ' + r.length); }));
