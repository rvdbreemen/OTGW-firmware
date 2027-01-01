// TASK-4006: the list "Active gateway overrides" on Monitor > Statistics follows the gateway while the tab is open, and an error
// answer is not "No active gateway overrides". It was read once, when the tab opened, and any error emptied it.
//
// Runs the REAL functions cut out of data/v2.js with a small stand-in for the document, no browser. The browser test is
// statistics-overrides-4006.test.mjs. Point OTGW_V2_JS at an older v2.js to see it red.
//
// Run: node --test tests/webui/statistics-overrides-rule-4006.test.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';

const V2JS = process.env.OTGW_V2_JS || new URL('../../src/OTGW-firmware/data/v2.js', import.meta.url);
const SRC = fs.readFileSync(V2JS, 'utf8').replace(/\r\n/g, '\n');
const cut = (re) => (SRC.match(re) || [''])[0];   // '' when an older page does not have it: the test then fails on what the page shows
const fn = (name) => cut(new RegExp('^  function ' + name + '\\([^]*?(?:^  \\}$|\\}$(?=\\n  (?:function|var|//)))', 'm'));
const row = (id, value) => ({ id, label: 'L' + id, friendly: 'Name ' + id, kind: 'substituted', value, age_s: 2 });

// answer.now: what the gateway gives for the list, { status, rows } or 'gone' for a broken connection.
function page(answer, { iface = 'PIC', open = true } = {}) {
  const asked = [];
  const p = new Function('answer', 'asked', 'OPEN', `
    function el() { var e = { children: [], style: {}, className: '', own: '', appendChild: function (c) { e.children.push(c); return c; } };
      Object.defineProperty(e, 'textContent', { get: function () { return e.own + e.children.map(function (c) { return c.textContent; }).join(' '); }, set: function (s) { e.own = s; e.children = []; } }); return e; }
    var lists = { ovStatList: el(), boilerUnsupList: el() }, document = { getElementById: function (id) { return lists[id] || null; }, createElement: el };
    var APIGW = '/api/', sat = {}, OTMSG = [];
    function t(k, p) { return p ? k + JSON.stringify(p) : k; }
    function fetchWithRetry(url) {
      asked.push(url); var a = answer.now;
      if (url.indexOf('boiler-support') >= 0) a = { status: 200, rows: [] };
      if (a === 'gone') return Promise.reject(new Error('gone'));
      return Promise.resolve({ ok: a.status === 200, status: a.status, json: function () { return Promise.resolve({ overrides: a.rows }); } });
    }
    function isMonitorVisible(id) { return OPEN && id === 'mstats'; }
    function updateCnOvr() {} function scheduleRender() {} function ovrOwnText() { return ''; } function ovrFmt(id, v) { return String(v); } function ovrName(o) { return o.name; }
    ${cut(/^  var OVR_ACTIVE_S = \d+;/m)}\n${cut(/^  var OVR_HOME = \{[^]*?\};/m)}\n${cut(/^  var OVR_ZERO_IS_NONE = [^\n]*;/m)}\n${cut(/^  var ovrRows = [^\n]*/m)}
    ${['statMuted', 'statRow', 'f88', 'otdHex', 'normPicOvr', 'normOtdOvr', 'ovrView', 'ovrNow', 'ovrMeta', 'fetchOverrides', 'renderStatsOvr', 'fetchStatsPanels'].map(fn).join('\n')}
    return { openTab: fetchStatsPanels, poll: fetchOverrides, text: function () { return lists.ovStatList.textContent; }, asked: asked };`)(answer, asked, open);
  const settle = () => new Promise((r) => setTimeout(r, 20));
  return { asked, text: p.text, poll: async () => { p.poll(iface); await settle(); }, openTab: async () => { p.openTab(); await settle(); } };
}
const list = (...rows) => ({ status: 200, rows });
const NONE = /overrides_none/;

test('the list follows the gateway while the tab is open: an override that comes, changes and ends', async () => {
  const a = { now: list() }, p = page(a);
  await p.poll(); await p.openTab();
  assert.match(p.text(), NONE);
  a.now = list(row(1, 42), row(14, 35)); await p.poll();
  assert.match(p.text(), /Name 1\b[^]*42[^]*Name 14\b[^]*35/, 'the overrides came after the tab was opened');
  a.now = list(row(1, 55)); await p.poll();
  assert.match(p.text(), /55/); assert.doesNotMatch(p.text(), /Name 14\b/);
  a.now = list(); await p.poll();
  assert.match(p.text(), NONE, 'an ended override goes away');
});

test('an error answer keeps the rows, on the poll and when the tab is opened again', async () => {
  for (const bad of [{ status: 503 }, { status: 500 }, { status: 404 }, 'gone']) {
    const a = { now: list(row(1, 42)) }, p = page(a), what = JSON.stringify(bad);
    await p.poll(); await p.openTab();
    assert.match(p.text(), /Name 1\b/, what);
    a.now = bad; await p.poll();
    assert.match(p.text(), /Name 1\b/, 'poll ' + what);
    await p.openTab();
    assert.match(p.text(), /Name 1\b/, 'opened again ' + what); assert.doesNotMatch(p.text(), NONE, what);
  }
});

test('before the first list it says that it is checking, not that there are none', async () => {
  const a = { now: { status: 503 } }, p = page(a);
  await p.openTab();
  assert.match(p.text(), /conn_checking/); assert.doesNotMatch(p.text(), NONE);
  await p.poll();
  assert.doesNotMatch(p.text(), NONE, 'an error does not make it known');
  a.now = list(); await p.poll();
  assert.match(p.text(), NONE, 'an empty list does');
});

test('before the board is known the list of the other kind of board is not asked for', async () => {
  const p = page({ now: list() }, { iface: 'OT-Direct' });
  await p.openTab();
  assert.deepEqual(p.asked.filter((u) => /overrides/.test(u)), []);
  await p.poll(); await p.openTab();
  assert.deepEqual(p.asked.filter((u) => /overrides/.test(u)), ['/api/v2/otdirect/overrides', '/api/v2/otdirect/overrides']);
});

test('a closed tab is not drawn by the poll', async () => {
  const p = page({ now: list(row(1, 42)) }, { open: false });
  await p.poll();
  assert.equal(p.text(), '');
});
