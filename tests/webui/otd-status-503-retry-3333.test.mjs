// TASK-3333: at page load the device can refuse a request that starts next to a running one (503, ADR-300 memory rule, bench .76,
// 2.0.0-beta.580). device/info and sensors/labels retry through fetchWithRetry; fetchOtdStatus used a bare fetch and kept the
// OT-Direct status rows empty until the next /health poll (15 s). The status read now retries a 503 like the other startup calls.
//
// Drives the REAL v2.html/v2.js in headless Chrome against a fake device. OTGW_DATA_DIR=<older data dir> shows it red.
//   1. otdirect/status answers 503 (Retry-After 1) once, then 200: the rows fill from the retry, without a later poll.
//   2. otdirect/status answers 503 every time: the page stays quiet (no exception, rows unchanged), and stops after 3 tries.
//
// Run: node --test tests/webui/otd-status-503-retry-3333.test.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { startPage, CHROME, sleep } from './lib/page-harness.mjs';

const skip = !CHROME && 'no Chrome';

function fakeDevice(statusAnswers) {
  const device = { hostname: 'otgw', otdirectavailable: true, otcommandinterface: 'OT-Direct', otdmode: 'gateway', otdbypass: false };
  const health = { otcommandinterface: 'OT-Direct', otgwconnected: true, wifirssi: -60 };
  let n = 0;
  const seen = [];
  const api = (method, p) => {
    if (p.endsWith('/v2/device/info')) return { device };
    if (p.endsWith('/v2/health')) return { health };
    if (p.endsWith('/v2/otdirect/overrides')) return { overrides: [] };
    if (p.endsWith('/v2/otdirect/status')) {
      const a = statusAnswers[Math.min(n, statusAnswers.length - 1)]; n++; seen.push(a);
      return a === 503 ? { __status: 503 } : { otdirect_status: { mode: 'gateway' } };
    }
    return undefined;
  };
  return { api, count: () => n, seen };
}

const rows = (h) => h.evalJs(`(document.getElementById('otdStatusRows') || {}).textContent || ''`);

test('otdirect/status 503 once then 200: the status rows fill from the retry, not from the next poll', { skip }, async () => {
  const dev = fakeDevice([503, 200]);
  const h = await startPage({ api: dev.api });
  try {
    assert.ok(await h.until(`!!document.querySelector('.connsum')`, 40000), 'v2.js started');
    // the first health answer starts the status read; the 15 s poll cannot have run within this window
    const filled = await h.until(`((document.getElementById('otdStatusRows') || {}).textContent || '').toUpperCase().indexOf('GATEWAY') >= 0`, 8000);
    assert.ok(dev.count() >= 2, 'the status read was repeated after the 503: ' + dev.seen.join(','));
    assert.ok(filled, 'the OT-Direct status rows are filled (got: ' + JSON.stringify((await rows(h)).slice(0, 80)) + ', answers: ' + dev.seen.join(',') + ')');
    assert.deepEqual(h.exceptions, []);
  } finally { await h.close(); }
});

test('otdirect/status 503 every time: no exception, rows stay empty, at most 3 tries in the first poll', { skip }, async () => {
  const dev = fakeDevice([503]);
  const h = await startPage({ api: dev.api });
  try {
    assert.ok(await h.until(`!!document.querySelector('.connsum')`, 40000), 'v2.js started');
    await sleep(5000);   // 3 tries take 0 + 0.4 + 0.8 s of backoff; the 15 s poll is outside this window
    assert.equal(dev.count(), 3, 'three tries then quiet: ' + dev.seen.join(','));
    assert.equal((await rows(h)).trim(), '', 'rows unchanged');
    assert.deepEqual(h.exceptions, []);
  } finally { await h.close(); }
});
