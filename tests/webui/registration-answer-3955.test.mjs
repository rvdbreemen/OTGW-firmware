// TASK-3955 (Robert 2026-12-30: "C, en blijven vragen tot iemand echt reageert"), replaces the default-on rule of TASK-3941.
// Only a stored yes registers a gateway. No answer (the card closed, or left alone) sends nothing, also after a reload and an
// upgrade, and the question stays until this gateway has an answer: green = yes, grey = no. The card opens by itself once per
// browser session. Settings on and off keep working, and a yes to remote telemetry still registers (ADR-429).
// Real v2.html/v2.js in headless Chrome, a fake gateway and a fake server. All values are invented.
// Run: node --test tests/webui/registration-answer-3955.test.mjs (OTGW_DATA_DIR = old data/ shows it red)
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { startPage, sleep, CHROME } from './lib/page-harness.mjs';

const MB = 1024 * 1024, b = (v) => ({ value: v, type: 'b' });
const FW = '2.0.0-beta.900';
const FAST = `(() => { const st = window.setTimeout; window.setTimeout = (f, ms, ...a) => st(f, ms === 35000 ? 2000 : ms === 20000 ? 1000 : ms === 10000 ? 1500 : ms, ...a); })();`;

function gateway(over = {}) {
  const g = Object.assign({ share: 'never', reported: '', keys: true, onboarded: true, psram: true, id: 'abcdefg234', posts: [], server: 201 }, over);
  g.api = (m, p, search, body) => {
    if (p.endsWith('/v2/health')) return { health: { otcommandinterface: 'OT-Direct', wifirssi: -60, remote_telemetry: { id: g.id, psram: g.psram, optin: 2, consent_ver: 0, ask: false } } };
    if (p.endsWith('/v2/device/info')) return { device: { hostname: 'otgw', fwversion: (g.fw || FW) + '+abc1234', hardware_type: 'otgw32', hardwaremode: 'OT-Direct', networkmode: 'WiFi',
      ethernetpresent: true, flash_size: 16 * MB, psram_size: g.psram ? 8 * MB - 4096 : 0, efuse_psram_cap: g.psram ? 1 : 0, chip_model: 'ESP32-S3R8' } };
    if (!p.endsWith('/v2/settings')) return undefined;
    if (m === 'POST') {
      const j = JSON.parse(body); g.posts.push(j);
      if (j.name === 'statistics' && j.source) g.share = j.value ? 'on' : 'off';
      if (j.name === 'statisticsreported' && j.source) g.reported = j.value;
      return {};
    }
    const s = { ui_onboarded: b(g.onboarded), satenabled: b(false), sat_onboarded: b(true), mqttenable: b(false), satsource: { value: 1, type: 'i' },
      locationlat: { value: 52.1567, type: 'f' }, locationlon: { value: 5.3812, type: 'f' }, satweatherlat: { value: 52.1567, type: 'f' }, satweatherlon: { value: 5.3812, type: 'f' },
      ui_locationoptout: b(false), updatecheck: b(false), updatecheckasked: b(true), ledblink: b(true), hostname: { value: 'otgw', type: 's', maxlen: 32 } };
    if (g.keys) Object.assign(s, { statistics: b(g.share !== 'off'), statisticsasked: b(g.share !== 'never'), statisticsreported: { value: g.reported, type: 'r', maxlen: 32 } });
    return { settings: s };
  };
  return g;
}
const reports = (h) => h.collected.filter((r) => r.method === 'POST');
const field = (rec, k) => (new RegExp('name="' + k + '"\\r\\n\\r\\n([\\s\\S]*?)\\r\\n--').exec(rec.body) || [])[1];
const CHIP = `!!document.getElementById('regAsk')`;
const click = (h, sel) => h.evalJs(`document.querySelector(${JSON.stringify(sel)}).click()`);
async function waitFor(fn, ms = 15000) { const t0 = Date.now(); while (Date.now() - t0 < ms) { if (fn()) return true; await sleep(100); } return !!fn(); }
async function open(over, script = FAST) { const g = gateway(over), h = await startPage({ api: g.api, collector: () => g.server, beforeScript: script }); return { g, h }; }

const OPEN = `(function () { var p = document.getElementById('regAskPop'); return !!p && !p.hidden; })()`;
const YES = '#regAskPop [data-act="reg-yes"]', NO = '#regAskPop [data-act="reg-no"]';
const OLD = '2.0.0-beta.800', answers = (g) => g.posts.filter((p) => p.name === 'statistics');

test('only a stored yes registers (TASK-3955)', { skip: !CHROME && 'no Chrome' }, async (t) => {
  for (const [name, over] of [['never registered', { reported: '' }], ['registered by 2.0.1 without an answer', { reported: OLD }], ['no PSRAM', { reported: OLD, psram: false }]]) {
    await t.test('U1 no answer, ' + name + ': the card opens by itself and nothing is sent, also after closing, a reload and an upgrade', async () => {
      const { g, h } = await open(over);
      try {
        assert.ok(await h.until(OPEN, 12000), 'the card opens by itself');
        await h.evalJs(`document.querySelector('main, body').click()`);
        assert.equal(await h.evalJs(OPEN), true, 'a click elsewhere does not close a card that opened by itself');
        await click(h, '#regAskPop [data-act="reg-close"]');
        assert.equal(await h.evalJs(OPEN), false); assert.equal(await h.evalJs(CHIP), true, 'the question stays in the header');
        g.fw = '2.0.0-beta.901';
        await h.send('Page.reload');
        await sleep(1000);
        assert.ok(await h.until(CHIP, 12000), 'the question is back after a reload');
        assert.equal(await h.evalJs(OPEN), false, 'same browser session: it does not open by itself again');
        await sleep(3000);
        assert.deepEqual(reports(h), [], 'nothing reached the server');
        assert.deepEqual(answers(g), [], 'no answer is stored'); assert.equal(g.reported, over.reported);
        await h.evalJs(`sessionStorage.clear()`); await h.send('Page.reload'); await sleep(1000);
        assert.ok(await h.until(OPEN, 12000), 'a new session: it opens by itself again');
        assert.deepEqual(h.exceptions, []);
      } finally { await h.close(); }
    });
  }
  await t.test('U2 green: yes is stored, one report, no question any more; the next version registers by itself', async () => {
    const { g, h } = await open({ reported: OLD });
    try {
      assert.ok(await h.until(OPEN, 12000)); assert.deepEqual(reports(h), [], 'nothing before the click');
      await click(h, YES);
      assert.ok(await waitFor(() => g.reported === FW)); assert.deepEqual(answers(g), [{ name: 'statistics', value: true, source: 'card' }]);
      assert.equal(reports(h).length, 1); assert.equal(field(reports(h)[0], 'fw'), FW);
      g.fw = '2.0.0-beta.901'; await h.send('Page.reload');
      assert.ok(await waitFor(() => g.reported === '2.0.0-beta.901'), 'the upgrade registers');
      await sleep(2500); assert.equal(reports(h).length, 2); assert.equal(await h.evalJs(CHIP), false);
    } finally { await h.close(); }
  });
  await t.test('U3 grey: no is stored, nothing is sent and the question does not come back, also after an upgrade', async () => {
    const { g, h } = await open({ reported: OLD });
    try {
      assert.ok(await h.until(OPEN, 12000)); await click(h, NO);
      assert.ok(await waitFor(() => g.share === 'off')); assert.deepEqual(answers(g), [{ name: 'statistics', value: false, source: 'card' }]);
      g.fw = '2.0.0-beta.901'; await h.evalJs(`sessionStorage.clear()`); await h.send('Page.reload'); await sleep(6000);
      assert.equal(await h.evalJs(CHIP), false); assert.deepEqual(reports(h), []); assert.equal(g.reported, OLD);
    } finally { await h.close(); }
  });
  await t.test('U8 the old browser mark of TASK-3941 does not hide the question', async () => {
    const { h } = await open({ reported: OLD }, FAST + `try { localStorage.setItem('otgw-reg-ask', '1'); } catch (e) {}`);
    try { assert.ok(await h.until(OPEN, 12000)); assert.deepEqual(reports(h), []); } finally { await h.close(); }
  });
  await t.test('U9 the card does not open while the user types', async () => {
    const { h } = await open({ reported: OLD }, FAST);
    try {
      await h.evalJs(`(function () { var i = document.createElement('input'); i.id = 'typing'; document.body.appendChild(i); i.focus(); })()`);
      await sleep(5000); assert.equal(await h.evalJs(OPEN), false); assert.equal(await h.evalJs('document.activeElement.id'), 'typing');
      await h.evalJs(`document.getElementById('typing').blur()`); assert.ok(await h.until(OPEN, 8000), 'it opens afterwards');
    } finally { await h.close(); }
  });
  await t.test('U4 a stored opt-out suppresses registration and the ask', async () => {
    const { g, h } = await open({ share: 'off', reported: '2.0.0-beta.800' });
    try {
      await sleep(4500);
      assert.deepEqual(reports(h), []);
      assert.equal(g.reported, '2.0.0-beta.800');
      assert.equal(await h.evalJs(CHIP), false);
    } finally { await h.close(); }
  });
  await t.test('U7 no-PSRAM stored opt-out suppresses; Settings on resumes', async () => {
    const { g, h } = await open({ share: 'off', reported: '2.0.0-beta.800', psram: false });
    try {
      await sleep(4000);
      assert.deepEqual(reports(h), []);
      assert.equal(await h.evalJs(CHIP), false);
      assert.ok(await h.until(`!!document.querySelector('.connsum')`, 20000));
      await h.evalJs(`document.querySelector('button.seg[data-page="settings"]').click()`);
      assert.ok(await h.until(`document.querySelectorAll('#setRail .rail-item').length > 0`, 20000));
      await h.evalJs(`document.querySelector('#setRail .rail-item[data-cat="system"]').click()`);
      assert.ok(await h.until(`!!document.getElementById('regSwitch')`, 20000));
      await h.evalJs(`document.getElementById('regSwitch').click()`);
      assert.ok(await waitFor(() => reports(h).length === 1, 12000), 'Settings on resumes on no-PSRAM');
      assert.equal(field(reports(h)[0], 'consent'), 'not_possible');
    } finally { await h.close(); }
  });
  await t.test('U5 Settings on again resumes registration for the running release', async () => {
    const { g, h } = await open({ share: 'off', reported: FW });
    try {
      assert.ok(await h.until(`!!document.querySelector('.connsum')`, 20000));
      await h.evalJs(`document.querySelector('button.seg[data-page="settings"]').click()`);
      assert.ok(await h.until(`document.querySelectorAll('#setRail .rail-item').length > 0`, 20000));
      await h.evalJs(`document.querySelector('#setRail .rail-item[data-cat="system"]').click()`);
      assert.ok(await h.until(`!!document.getElementById('regSwitch')`, 20000), 'registration card shown for opt-out');
      await h.evalJs(`document.getElementById('regSwitch').click()`);
      assert.ok(await waitFor(() => reports(h).length === 1, 12000), 'turning it on registers');
      assert.equal(field(reports(h)[0], 'fw'), FW);
      assert.ok(await waitFor(() => g.reported === FW), 'reported stored');
    } finally { await h.close(); }
  });
});
