// ADR-300 guard (amends ADR-184): the page's /api/ queue starts at 2 requests in flight and takes the number the device reports as
// rest_max_inflight in /api/v2/health (an integer 1..8), once, where the page first sees a health answer (fetchConn). A firmware without
// the field keeps 2. Invalid values (0, 9, "4", null, 2.5, NaN, undefined) are ignored.
//
// Runs the REAL code of data/v2.js: the queue (first IIFE, cut out and run around a native-fetch stub whose requests stay open until the
// test completes them, so "in flight" is counted by the queue itself) and applyRestLimit() (cut out by name, run against that queue).
// Source checks pin the call site: one call, right after healthSeen is first set.
// Point OTGW_V2_JS at an older copy (git show origin/dev:src/OTGW-firmware/data/v2.js > file) to see it red.
//
// Run: node --test tests/webui/api-queue-limit-adr300.test.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const V2JS = process.env.OTGW_V2_JS || path.join(HERE, '..', '..', 'src', 'OTGW-firmware', 'data', 'v2.js');
const SRC = fs.readFileSync(V2JS, 'utf8');

function apiQueue(src) {
  const a = src.indexOf('(function () {');
  const b = src.indexOf('})();', a);
  const q = src.slice(a, b + 5);
  if (q.indexOf('__otgwApiQueue') < 0) throw new Error('ADR-184 queue IIFE not found in ' + V2JS);
  return q;
}
function applyFn() {
  const a = SRC.indexOf('function applyRestLimit(');
  assert.ok(a >= 0, 'applyRestLimit not found in ' + V2JS);
  const f = a;
  let i = SRC.indexOf('{', f), depth = 0;
  for (; i < SRC.length; i++) { if (SRC[i] === '{') depth++; else if (SRC[i] === '}' && --depth === 0) break; }
  return SRC.slice(a, i + 1);
}

const flush = async () => { for (let i = 0; i < 20; i++) await new Promise((r) => setImmediate(r)); };
const resp = (status = 200) => ({ ok: status < 300, status, clone() { return this; }, arrayBuffer: () => Promise.resolve(new ArrayBuffer(0)) });

function page() {
  const open = [];
  const nativeFetch = (url) => new Promise((resolve) => { open.push({ url: '' + url, resolve }); });
  const window = { fetch: nativeFetch, location: { href: 'http://otgw.local/', pathname: '/', origin: 'http://otgw.local' } };
  window.fetch.bind = () => nativeFetch;
  new Function('window', 'URL', apiQueue(SRC))(window, URL);
  const q = window.__otgwApiQueue;
  const applyRestLimit = new Function('window', applyFn() + '\nreturn applyRestLimit;')(window);
  const finishAll = async () => { while (open.length) { open.shift().resolve(resp()); await flush(); } };
  const finishOne = async () => { open.shift().resolve(resp()); await flush(); };
  return { window, q, open, applyRestLimit, finishAll, finishOne };
}
const fire = (p, n) => { for (let i = 0; i < n; i++) p.window.fetch('/api/v2/thing' + i); };

test('starts at 2: six requests, two in flight, four waiting', async () => {
  const p = page();
  assert.equal(p.q.limit(), 2);
  fire(p, 6); await flush();
  assert.equal(p.q.inFlight(), 2);
  assert.equal(p.q.waiting(), 4);
  await p.finishAll();
});

test('a health answer with rest_max_inflight 4 sets the limit: at most 4 in flight', async () => {
  const p = page();
  p.applyRestLimit({ status: 'OK', rest_max_inflight: 4 });
  assert.equal(p.q.limit(), 4);
  fire(p, 9); await flush();
  assert.equal(p.q.inFlight(), 4);
  assert.equal(p.q.waiting(), 5);
  await p.finishAll();
});

test('an answer without the field (older firmware) keeps 2; a later answer with the field is followed', () => {
  const p = page();
  p.applyRestLimit({ status: 'OK' });
  assert.equal(p.q.limit(), 2);
  p.applyRestLimit({ rest_max_inflight: 4 });
  assert.equal(p.q.limit(), 4);
});

test('ADR-300 B2: every answer is followed, the device reports what its memory allows now: 4, then 1, then 4 again', async () => {
  const p = page();
  p.applyRestLimit({ rest_max_inflight: 4 });
  assert.equal(p.q.limit(), 4);
  fire(p, 6); await flush();
  assert.equal(p.q.inFlight(), 4);
  p.applyRestLimit({ rest_max_inflight: 1 });   // lowering takes effect as running slots free
  assert.equal(p.q.limit(), 1);
  assert.equal(p.q.inFlight(), 4);
  await p.finishOne(); await p.finishOne(); await p.finishOne(); await flush();
  assert.equal(p.q.inFlight(), 1);   // 4 running, 3 done: one still runs, nothing new starts while it fills the limit of 1
  p.applyRestLimit({ rest_max_inflight: 4 });
  assert.equal(p.q.limit(), 4);
  await p.finishAll();
});

test('an invalid later answer keeps the limit the last valid answer set', () => {
  const p = page();
  p.applyRestLimit({ rest_max_inflight: 3 });
  p.applyRestLimit({ rest_max_inflight: 9 });
  p.applyRestLimit({ rest_max_inflight: '4' });
  assert.equal(p.q.limit(), 3);
});

test('invalid rest_max_inflight values leave 2: 0, 9, "4", null, 2.5, NaN', () => {
  for (const bad of [0, 9, '4', null, 2.5, NaN, -1, true]) {
    const p = page();
    p.applyRestLimit({ rest_max_inflight: bad });
    assert.equal(p.q.limit(), 2, 'reported ' + String(bad));
  }
});

test('setLimit ignores anything but an integer 1..8', () => {
  const p = page();
  for (const bad of [0, 9, '4', null, undefined, 2.5, NaN, -1, true, {}]) {
    assert.equal(p.q.setLimit(bad), false, 'setLimit(' + String(bad) + ')');
    assert.equal(p.q.limit(), 2, 'limit after setLimit(' + String(bad) + ')');
  }
  for (const good of [1, 8, 4]) assert.equal(p.q.setLimit(good), true);
});

test('raising the limit starts waiting requests at once; lowering waits for free slots', async () => {
  const p = page();
  fire(p, 8); await flush();
  assert.equal(p.q.inFlight(), 2);
  p.q.setLimit(5); await flush();
  assert.equal(p.q.inFlight(), 5);
  assert.equal(p.q.waiting(), 3);
  p.q.setLimit(1); await flush();
  assert.equal(p.q.inFlight(), 5, 'lowering does not abort running requests');
  for (let i = 0; i < 4; i++) await p.finishOne();
  assert.equal(p.q.inFlight(), 1);
  assert.equal(p.q.waiting(), 3);
  await p.finishOne();
  assert.equal(p.q.inFlight(), 1, 'the next one starts when the last slot frees');
  assert.equal(p.q.waiting(), 2);
  await p.finishAll();
});

test('call site: applyRestLimit(h) is called once, right after healthSeen is first set in fetchConn', () => {
  assert.equal((SRC.match(/function applyRestLimit\(/g) || []).length, 1, 'one definition');
  assert.equal((SRC.match(/applyRestLimit\(h\);/g) || []).length, 1, 'exactly one call');
  assert.match(SRC, /healthSeen = true;\s*\n\s*applyRestLimit\(h\);/, 'the call must follow healthSeen = true');
});
