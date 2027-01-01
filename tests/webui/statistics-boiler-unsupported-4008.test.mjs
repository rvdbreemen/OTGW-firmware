// TASK-4008: Monitor > Statistics, "Boiler unsupported messages": an error answer is not "None: boiler supports all observed messages".
// It keeps the rows shown; before the first list the answer is unknown.
//
// Runs the REAL functions cut out of data/v2.js with a small stand-in for the document, no browser. Point OTGW_V2_JS at an older
// v2.js to see it red.
//
// Run: node --test tests/webui/statistics-boiler-unsupported-4008.test.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';

const V2JS = process.env.OTGW_V2_JS || new URL('../../src/OTGW-firmware/data/v2.js', import.meta.url);
const SRC = fs.readFileSync(V2JS, 'utf8').replace(/\r\n/g, '\n');
const cut = (re) => (SRC.match(re) || [''])[0];
const fn = (name) => cut(new RegExp('^  function ' + name + '\\([^]*?(?:^  \\}$|\\}$(?=\\n  (?:function|var|//)))', 'm'));

// answer.now: { status, body } or 'gone' for a broken connection.
function page(answer) {
  const p = new Function('answer', `
    function el() { var e = { children: [], style: {}, className: '', own: '', appendChild: function (c) { e.children.push(c); return c; } };
      Object.defineProperty(e, 'textContent', { get: function () { return e.own + e.children.map(function (c) { return c.textContent; }).join(' '); }, set: function (s) { e.own = s; e.children = []; } }); return e; }
    var list = el(), document = { getElementById: function (id) { return id === 'boilerUnsupList' ? list : null; }, createElement: el };
    var APIGW = '/api/', i18nAgain = {}, ovrIface = null, lang = 'en';
    function t(k, p) { return lang + ':' + (p ? k + JSON.stringify(p) : k); }
    function renderStatsOvr() {} function fetchOverrides() {}
    function fetchWithRetry() {
      var a = answer.now;
      if (a === 'gone') return Promise.reject(new Error('gone'));
      return Promise.resolve({ ok: a.status === 200, status: a.status, json: function () { return a.body === undefined ? Promise.reject(new Error('no JSON')) : Promise.resolve(a.body); } });
    }
    ${cut(/^  var boilerUnsup = [^\n]*/m)}
    ${['statMuted', 'statRow', 'fetchStatsPanels'].map(fn).join('\n')}
    return { open: fetchStatsPanels, text: function () { return list.textContent; }, language: function (l) { lang = l; i18nAgain.boilerUnsup(); } };`)(answer);
  return { text: p.text, language: p.language, open: async () => { p.open(); await new Promise((r) => setTimeout(r, 20)); } };
}
const list = (read, write) => ({ status: 200, body: { unsupported_read: read, unsupported_write: write } });
const ROW = { id: 33, label: 'Texhaust', friendly: 'Exhaust temperature' };
const NONE = /boiler_unsupported_none/;
const BAD = [{ status: 503, body: {} }, { status: 500, body: {} }, { status: 404, body: {} }, { status: 200 }, { status: 200, body: {} }, 'gone'];

test('an error before the first list says unknown, not that the boiler supports everything', async () => {
  for (const bad of BAD) {
    const p = page({ now: bad });
    await p.open();
    assert.match(p.text(), /sensors\.unknown/, JSON.stringify(bad)); assert.doesNotMatch(p.text(), NONE, JSON.stringify(bad));
  }
});

test('an error after a list keeps the rows', async () => {
  for (const bad of BAD) {
    const a = { now: list([ROW], []) }, p = page(a);
    await p.open();
    a.now = bad; await p.open();
    assert.match(p.text(), /Exhaust temperature/, JSON.stringify(bad)); assert.doesNotMatch(p.text(), NONE, JSON.stringify(bad));
  }
});

test('an error after an empty list keeps saying None', async () => {
  const a = { now: list([], []) }, p = page(a);
  await p.open(); a.now = BAD[0]; await p.open();
  assert.match(p.text(), NONE);
});

test('an empty list says None, and the next good answer replaces the rows', async () => {
  const a = { now: BAD[0] }, p = page(a);
  await p.open();
  a.now = list([ROW], [{ id: 1, label: 'TSet', friendly: '' }]); await p.open();
  assert.match(p.text(), /Exhaust temperature[^]*mode_read[^]*TSet[^]*mode_write/); assert.doesNotMatch(p.text(), /sensors\.unknown/);
  a.now = list([], []); await p.open();
  assert.match(p.text(), NONE); assert.doesNotMatch(p.text(), /Exhaust/);
});

test('a language change draws the same state again, also after an error', async () => {
  const a = { now: BAD[0] }, p = page(a);
  await p.open(); p.language('nl');
  assert.match(p.text(), /^nl:sensors\.unknown$/);
  a.now = list([ROW], []); await p.open(); p.language('de');
  assert.match(p.text(), /de:sensors\.msgid_title/);
});
