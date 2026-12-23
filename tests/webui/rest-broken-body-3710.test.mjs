// TASK-3710 AC4 (web part): a read whose 200 answer breaks off, or arrives cut or empty, is asked again; an action never is.
// The real ADR-184 queue and the real fetchWithRetry of v2.js, against a local HTTP server that breaks answers on purpose.
// No Chrome: the fetch here is Node's, so how a given browser reports a broken body is NOT proven by this file.
// Valid JSON with a part missing in the middle cannot be seen by the page at all; only the firmware can stop that one.
// Run: node --test tests/webui/rest-broken-body-3710.test.mjs
// Old-vs-fix: OTGW_DATA_DIR=<an older copy of data/>.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import http from 'node:http';
import path from 'node:path';

const HERE = path.dirname(new URL(import.meta.url).pathname.replace(/^\/([A-Za-z]:)/, '$1'));
const DATA = process.env.OTGW_DATA_DIR || path.join(HERE, '..', '..', 'src', 'OTGW-firmware', 'data');
const SRC = fs.readFileSync(path.join(DATA, 'v2.js'), 'utf8').replace(/\r/g, '');

function slice(from, to) {
  const a = SRC.indexOf(from);
  assert.ok(a >= 0, 'found in v2.js: ' + from);
  return SRC.slice(a, SRC.indexOf(to, a) + to.length);
}
const QUEUE = slice("(function () {\n  'use strict';\n  if (window.__otgwApiQueue)", '\n})();');
const RETRY = slice('  function fetchWithRetry(', '\n  }\n');

const JSONH = { 'content-type': 'application/json' };
const BODY = JSON.stringify({ a: 1, b: 'x'.repeat(2000) });
const ANSWERS = {
  good: (res) => { res.writeHead(200, JSONH); res.end(BODY); },
  // a valid HTTP answer whose JSON is cut: the length matches what was written (AsyncResponseStream after a short write)
  cut: (res) => { res.writeHead(200, { ...JSONH, 'content-length': 40 }); res.end(BODY.slice(0, 40)); },
  empty: (res) => { res.writeHead(200, { ...JSONH, 'content-length': 0 }); res.end(); },
  // the connection drops inside the body: chunked without its end, or fewer bytes than announced
  chunked: (res) => { res.writeHead(200, JSONH); res.write(BODY.slice(0, 40), () => res.socket.destroy()); },
  short: (res) => { res.writeHead(200, { ...JSONH, 'content-length': BODY.length }); res.write(BODY.slice(0, 40), () => res.socket.destroy()); },
  stall: (res) => { res.writeHead(200, JSONH); res.write(BODY.slice(0, 40)); setTimeout(() => res.end(), 1500); },
  busy: (res) => { res.writeHead(503); res.end(); },
  s404: (res) => { res.writeHead(404); res.end(); },
  s429: (res) => { res.writeHead(429); res.end(); },
  s500: (res) => { res.writeHead(500); res.end(); },
  text: (res) => { res.writeHead(200, { 'content-type': 'text/plain' }); res.end('not json'); },
};

// plan: the answers in order; the last one repeats
async function rig(plan, fn) {
  const seen = { hits: 0, open: 0, maxOpen: 0 };
  const server = http.createServer((req, res) => {
    const kind = plan[Math.min(seen.hits, plan.length - 1)];
    seen.hits++; seen.open++; seen.maxOpen = Math.max(seen.maxOpen, seen.open);
    res.on('close', () => { seen.open--; });
    setTimeout(() => ANSWERS[kind](res), 5);
  });
  await new Promise((r) => server.listen(0, '127.0.0.1', r));
  const origin = `http://127.0.0.1:${server.address().port}`;
  const window = { fetch: (u, o) => fetch(u, o), location: { href: origin + '/', origin, pathname: '/' } };
  new Function('window', QUEUE)(window);
  const fetchWithRetry = new Function('fetch', RETRY + '\n  return fetchWithRetry;')(window.fetch);
  const get = (opts, tries = 3) => fetchWithRetry(origin + '/api/v2/x', opts, tries, 5);
  try { await fn({ get, seen, queue: window.__otgwApiQueue }); }
  finally { server.closeAllConnections(); await new Promise((r) => server.close(r)); }
}

for (const bad of ['cut', 'empty', 'chunked', 'short']) {
  test(`a read with a ${bad} answer is asked again and then reads`, { timeout: 20000 }, async () => {
    await rig([bad, 'good'], async ({ get, seen }) => {
      const r = await get();
      assert.deepEqual(await r.json(), JSON.parse(BODY));
      assert.equal(seen.hits, 2);
    });
  });
}

test('an answer that stays broken stops after the tries and still fails for the caller', { timeout: 20000 }, async () => {
  await rig(['chunked'], async ({ get, seen }) => {
    await assert.rejects(get(undefined, 2).then((r) => r.json()));
    assert.equal(seen.hits, 2);
  });
});

test('one try means one request, whatever the answer', { timeout: 20000 }, async () => {
  await rig(['cut', 'good'], async ({ get, seen }) => {
    await assert.rejects(get(undefined, 1).then((r) => r.json()));
    assert.equal(seen.hits, 1);
  });
});

for (const bad of ['busy', 'chunked', 'cut']) {
  test(`a POST is sent once (${bad} answer)`, { timeout: 20000 }, async () => {
    await rig([bad, 'good'], async ({ get, seen }) => {
      await get({ method: 'POST', body: '{}' }).then((r) => r.text()).catch(() => {});
      assert.equal(seen.hits, 1);
    });
  });
}

for (const code of ['s404', 's429', 's500', 'text']) {
  test(`${code}: one request`, { timeout: 20000 }, async () => {
    await rig([code, 'good'], async ({ get, seen }) => { await get(); assert.equal(seen.hits, 1); });
  });
}

test('a read the caller aborts is not asked again', { timeout: 20000 }, async () => {
  await rig(['stall', 'good'], async ({ get, seen }) => {
    const ac = new AbortController();
    setTimeout(() => ac.abort(), 100);
    await assert.rejects(get({ signal: ac.signal }).then((r) => r.json()));
    await new Promise((r) => setTimeout(r, 100));
    assert.equal(seen.hits, 1);
  });
});

test('a retry adds no call in flight: with a limit of 1 the device never sees 2', { timeout: 20000 }, async () => {
  await rig(['chunked', 'cut', 'good'], async ({ get, seen, queue }) => {
    queue.setLimit(1);
    const all = await Promise.all([get(), get(), get()].map((p) => p.then((r) => r.json())));
    assert.equal(all.length, 3);
    assert.equal(seen.maxOpen, 1);
    assert.equal(queue.inFlight(), 0);
  });
});

// Every plain fetch() read that is left, with why. A new read uses fetchWithRetry or is listed here.
test('the reads that do not use fetchWithRetry are the listed ones', () => {
  const PLAIN = {
    'v2/device/time': 2,          // periodic: the next tick asks again
    'v2/health': 1,               // the 15 s health poll
    'v2/sat/status': 1,           // the 30 s status poll
    'v2/sat/weather': 1,          // the 60 s weather poll
    'v2/otgw/otmonitor': 1,       // the fast value poll
    'v2/sat/ble/discovery': 2,    // the 4 s BLE poll, and the 25 s discovery poll with its own retry
    'v2/sensors': 1,              // the 25 s discovery poll with its own retry
    'v2/device/info': 1,          // the onboarding broker test, its own loop
    'v2/pic/flash-status': 1,     // the flash progress poll
    'v2/pic/update-check': 2,     // own retry counter; the second starts a recheck on the device
    'v2/pic/settings': 1,         // a board without a PIC answers 503 by design
    'v2/filesystem/files': 1,     // ?delete= is an action
    'v2/otgw/ot-support': 1,      // asked once (TASK-3489 AC9): each request stalls the device main loop
  };
  const found = {};
  const lines = SRC.split('\n');
  lines.forEach((l, i) => {
    const m = l.match(/(?<![\w.])fetch\(APIGW \+ '(v2\/[^'?]+)/);
    if (!m || /method: *'(POST|PUT|DELETE)'/.test(l + (lines[i + 1] || ''))) return;
    found[m[1]] = (found[m[1]] || 0) + 1;
  });
  assert.deepEqual(found, PLAIN);
});

// ot-support is asked once: a failure shows the error note and waits for the user, it is not asked again by itself.
for (const [name, answer] of [['503', () => Promise.resolve({ ok: false, status: 503, json: () => Promise.resolve({}) })],
                              ['cut body', () => Promise.resolve({ ok: true, status: 200, json: () => Promise.reject(new SyntaxError('cut')) })]]) {
  test(`ot-support is asked once after a ${name}, shows the error, and asks again when the user does`, async () => {
    const fn = slice('  function fetchOtSupport(', '\n  }\n');
    const note = { hidden: true };
    let calls = 0, fail = true;
    const fetchStub = () => { calls++; return fail ? answer() : Promise.resolve({ ok: true, status: 200, json: () => Promise.resolve({ msgids: [] }) }); };
    const api = new Function('fetch', 'document', 'APIGW',
      'var otSup = {}, otSupLastMs = 0, otSupInflight = false, otSupLoaded = false; function isMonitorVisible() { return false; } function renderSupport() {}\n' +
      'var fetchWithRetry = function () { throw new Error("ot-support must not use the retry"); };\n' +
      fn + '\n  return fetchOtSupport;')(fetchStub, { getElementById: (id) => (id === 'supLoadErr' ? note : null) }, '/api/');
    api(); await new Promise((r) => setTimeout(r, 1500));
    assert.equal(calls, 1, 'one request, nothing after it by itself');
    assert.equal(note.hidden, false, 'the error note shows');
    fail = false; api(); await new Promise((r) => setTimeout(r, 20));
    assert.equal(calls, 2, 'the next user action asks again');
    assert.equal(note.hidden, true, 'the note goes when the data arrived');
  });
}
