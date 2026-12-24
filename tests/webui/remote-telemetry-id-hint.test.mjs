// TASK-3010 guard: the telemetry ID shows under the remote telemetry setting even when no health poll has reached the page.
//
// Bench .63 (2026-11-22, beta.429, otgw-bench-tester): /api/v2/health reported the ID, but the settings row's #telIdHint
// stayed an empty span with class "hidden": the ID is filled by the 15 s health poll (fetchConn -> applyTelBadge), and a
// page that builds the row before a poll has run (a hidden tab does not poll; the first poll comes 400 ms after load)
// never got it. showTelId() now asks /api/v2/health once itself when it has no ID.
//
// Runs the REAL code cut out of data/v2.js (the two variables, showTelId, telBadgeState, applyTelBadge) against a small
// DOM stub and a fetch stub. Built-in English of I18N_EN. Point OTGW_V2_JS at an older copy
// (git show HEAD:src/OTGW-firmware/data/v2.js > file) to see it red: case a never fetches and the span stays hidden.
//
// Not covered: a real browser tab with document.hidden; the bench check on the unit does that.
//
// Run: node --test tests/webui/remote-telemetry-id-hint.test.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { i18nEn } from './lib/i18n-en.mjs';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const DATA = path.join(HERE, '..', '..', 'src', 'OTGW-firmware', 'data');
const V2JS = process.env.OTGW_V2_JS || path.join(DATA, 'v2.js');
const SRC = fs.readFileSync(V2JS, 'utf8').replace(/\r\n/g, '\n');
const { t } = i18nEn(SRC);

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
function extractLine(src, startsWith) {
  const a = src.indexOf(startsWith);
  if (a < 0) throw new Error(startsWith + ' not found in ' + V2JS);
  return src.slice(a, src.indexOf('\n', a));
}

const ID = 'k3x7qd2m4a';
function makeSpan() {
  const classes = new Set(['shint', 'hidden']);
  return { id: 'telIdHint', textContent: '', classList: { toggle: (c, on) => { if (on) classes.add(c); else classes.delete(c); }, contains: (c) => classes.has(c) } };
}
// responses: array of { ok, body } or 'reject', consumed one per fetch call
function sandbox(responses) {
  const span = makeSpan(); const calls = [];
  const doc = { getElementById: (id) => (id === 'telIdHint' ? span : null) };
  const fetchStub = (url) => {
    calls.push(url);
    const r = responses.shift();
    if (r === 'reject') return Promise.reject(new Error('network'));
    return Promise.resolve({ ok: r.ok, status: r.ok ? 200 : 503, json: () => Promise.resolve(r.body) });
  };
  // older copies (OTGW_V2_JS) have no telIdAsked: declare it so the old code runs and fails on behaviour, not on setup
  const asked = SRC.includes('  var telIdAsked = false;') ? extractLine(SRC, '  var telIdAsked = false;') : 'var telIdAsked = false;';
  const body = [extractLine(SRC, "  var telId = '';"), asked,
    extractLine(SRC, '  var TEL_BADGE = '), extractFunction(SRC, 'showTelId'), extractFunction(SRC, 'telBadgeState'),
    extractFunction(SRC, 'applyTelBadge')].join('\n') + '\nreturn { showTelId: showTelId, applyTelBadge: applyTelBadge };';
  const api = new Function('document', 'fetch', 'APIGW', 't', 'var fetchWithRetry = function (u, o) { return fetch(u, o); };\n' + body)(doc, fetchStub, '/api/', t);
  return { api, span, calls };
}
const flush = () => new Promise((r) => setTimeout(r, 0));
const health = (id) => ({ ok: true, body: { health: { remote_telemetry: { optin: 0, svc: 4, id } } } });

test('a: the row is built before any poll: one health request fills and shows the ID', async () => {
  const { api, span, calls } = sandbox([health(ID)]);
  api.showTelId();
  await flush(); await flush();
  assert.equal(calls.length, 1, 'one GET');
  assert.equal(calls[0], '/api/v2/health');
  assert.ok(span.textContent.includes(ID), 'the hint text carries the ID: ' + span.textContent);
  assert.equal(span.classList.contains('hidden'), false, 'the span is shown');
});

test('b: a board without an ID (no PSRAM) stays hidden and asks only once', async () => {
  const { api, span, calls } = sandbox([health(''), health('')]);
  api.showTelId(); await flush(); await flush();
  api.showTelId(); await flush(); await flush();
  assert.equal(calls.length, 1, 'the empty answer is final for this page load');
  assert.equal(span.textContent, '');
  assert.equal(span.classList.contains('hidden'), true);
});

test('c: a failed or 503 answer does not use up the one attempt', async () => {
  const { api, span, calls } = sandbox(['reject', { ok: false, body: null }, health(ID)]);
  api.showTelId(); await flush(); await flush();
  api.showTelId(); await flush(); await flush();
  api.showTelId(); await flush(); await flush();
  assert.equal(calls.length, 3, 'asked again after the network error and after the 503');
  assert.ok(span.textContent.includes(ID), 'the third answer shows the ID');
});

test('d: the poll got there first: no extra request, the ID shows', async () => {
  const { api, span, calls } = sandbox([]);
  api.applyTelBadge({ remote_telemetry: { optin: 0, svc: 4, id: ID } });
  await flush();
  assert.equal(calls.length, 0, 'no extra GET when the poll already delivered the ID');
  assert.ok(span.textContent.includes(ID));
  assert.equal(span.classList.contains('hidden'), false);
});
