// TASK-3986 (ADR-439): the confirmation timeout on the SAT page: why SAT is off with a button to switch it on, the wait after a restart, the setting,
// and the warning at the setting when the gateway sees no thermostat.
// The real page in a real browser against a simulated gateway; the firmware side is tests/test_sat_confirm_*_3986.py.
// OTGW_DATA_DIR=<dir> runs it against another tree (old-vs-new).
// Run: node --test tests/webui/sat-confirm-timeout-3986.test.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { startPage } from './lib/page-harness.mjs';
import { makeSettings, device, openSat, clickTopic, SATVIEW_SETTINGS } from './lib/sat-rail-fixture.mjs';

const ON = { enabled: true, active: true, target_temp: 20, room_temp: 20, confirm_timeout_min: 5, confirm_state: 'ok', confirm_remaining_s: 200, stop_reason: '' };
const EXPIRED = Object.assign({}, ON, { enabled: false, active: false, confirm_state: 'expired', confirm_remaining_s: 0, stop_reason: 'confirmation_missing' });
const WAITING = Object.assign({}, ON, { active: false, confirm_state: 'waiting' });
const TOP = `(function () { var s = document.getElementById('satStateSub'); var b = s.querySelector('button');
  return JSON.stringify({ pill: document.getElementById('satPill').textContent, big: document.getElementById('satStatusBig').textContent,
    sub: s.hidden ? '' : s.textContent, button: b ? b.textContent : null }); })()`;
const top = async (h) => JSON.parse(await h.evalJs(TOP));

async function satPage(sat) {
  const ref = { sat, posts: [] };
  const h = await startPage({
    api: (m, p, s, body) => {
      if (p.endsWith('/v2/sat/status')) return ref.sat;
      if (p.endsWith('/v2/sat/enable') && m === 'POST') { ref.posts.push(String(body)); ref.sat = ON; return {}; }
      if (p.endsWith('/v2/settings') && m === 'GET') return { settings: makeSettings() };
      return undefined;
    },
  });
  await h.evalJs(`document.querySelector('.seg[data-page="sat"]').click()`);
  return { h, ref };
}

test('after the stop the page says why SAT is off, and its button switches SAT on', async () => {
  const { h, ref } = await satPage(EXPIRED);
  try {
    assert.ok(await h.until(`!document.getElementById('satStateSub').hidden`, 12000), 'the reason is visible');
    const s = await top(h);
    assert.equal(s.pill, 'Stopped');
    assert.match(s.big, /no confirmation/);
    assert.match(s.sub, /thermostat is in control/);
    assert.equal(s.button, 'Switch SAT on');
    assert.ok(await h.until(`!document.getElementById('satHistEmpty').hidden`, 12000));
    assert.equal(await h.evalJs(`document.getElementById('satHistEmpty').textContent`), 'No control data: SAT is off.');   // not "paused": SAT does not go on by itself
    await h.evalJs(`(function () { var b = document.querySelector('#satStateSub button'); b.click(); b.click(); })()`);   // a double click may not switch SAT off again
    assert.ok(await h.until(`document.getElementById('satStateSub').hidden`, 12000), 'the reason goes when SAT is on');
    assert.deepEqual(ref.posts, ['1']);
  } finally { await h.close(); }
});

test('after a restart the page says that SAT waits for the confirmation', async () => {
  const { h } = await satPage(WAITING);
  try {
    assert.ok(await h.until(`/confirmation/.test(document.getElementById('satStateSub').textContent)`, 12000));
    const s = await top(h);
    assert.equal(s.pill, 'Waiting');
    assert.match(s.big, /confirmation/);
    assert.equal(s.button, null);
  } finally { await h.close(); }
});

test('SAT switched off by hand, and a firmware without the fields, say nothing about a confirmation', async () => {
  const old = Object.assign({}, EXPIRED); for (const k of Object.keys(old)) if (/^confirm_|^stop_reason/.test(k)) delete old[k];
  for (const sat of [Object.assign({}, EXPIRED, { confirm_state: 'inactive', stop_reason: '' }), old]) {
    const { h } = await satPage(sat);
    try {
      assert.ok(await h.until(`document.getElementById('satRoom').textContent !== '—'`, 12000));
      const s = await top(h);
      assert.equal(s.big, 'SAT is off');
      assert.equal(s.sub, '');
    } finally { await h.close(); }
  }
});

async function settingsPage(value, health) {
  const ref = { settings: makeSettings({ add: { satconfirmtimeout: { value: String(value), type: 'i', min: 0, max: 240 } } }),
    extra: (m, p) => (p.endsWith('/v2/health') ? { health: Object.assign({ status: 'UP', otcommandinterface: 'PIC', boilerconnected: true, otgwconnected: true }, health) } : undefined) };
  const h = await startPage({ beforeScript: SATVIEW_SETTINGS, api: device(ref) });
  await openSat(h);
  await clickTopic(h, 'thermostat');
  assert.ok(await h.until(`!!document.querySelector('#satSetL4 .srow[data-key="satmqttfallback"]')`, 12000));
  return h;
}
const ROW = `(function () { var r = document.querySelector('#satSetL4 .srow[data-key="satconfirmtimeout"]'); return r && r.offsetParent ? r.textContent : ''; })()`;   // offsetParent: only a row that is on the screen

test('the setting has a row, with a warning when it is on and the gateway sees no thermostat', async () => {
  for (const [value, connected, warns] of [[5, false, true], [5, true, false], [0, false, false]]) {
    const h = await settingsPage(value, { thermostatconnected: connected });
    try {
      assert.match(await h.evalJs(ROW), /Confirmation timeout/);
      if (warns) assert.ok(await h.until(`/no thermostat/.test(${ROW})`, 12000), 'the warning shows');
      else { await h.until(`/no thermostat/.test(${ROW})`, 4000); assert.doesNotMatch(await h.evalJs(ROW), /no thermostat/); }
    } finally { await h.close(); }
  }
});
