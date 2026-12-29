// TASK-3941 (Robert 2026-12-29 ~22:35): registration is on by default; an upgraded never-asked unit registers by
// itself without a click. The opt-out dialog is shown once ever per unit/browser; doing nothing or accepting the
// default is consent now and on every later firmware upgrade. Only an active opt-out (dialog or Settings, stored as
// share=off) suppresses registration; Settings on again resumes it.
// Real v2.html/v2.js in headless Chrome, a fake gateway and a fake server. All values are invented.
// Run: node --test tests/webui/registration-default-3941.test.mjs (OTGW_DATA_DIR = old data/ shows it red)
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { startPage, sleep, CHROME } from './lib/page-harness.mjs';

const MB = 1024 * 1024, b = (v) => ({ value: v, type: 'b' });
const FW = '2.0.0-beta.900';
const FAST = `(() => { const st = window.setTimeout; window.setTimeout = (f, ms, ...a) => st(f, ms === 35000 ? 2000 : ms === 20000 ? 1000 : ms === 10000 ? 1500 : ms, ...a); })();`;
const SLOW_REPORT = `(() => { const st = window.setTimeout; window.setTimeout = (f, ms, ...a) => st(f, ms === 35000 ? 1000 : ms === 20000 ? 1000 : ms === 10000 ? 3000 : ms, ...a); })();`;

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

test('registration default-on and once-ever opt-out (TASK-3941)', { skip: !CHROME && 'no Chrome' }, async (t) => {
  await t.test('U1 upgraded never-asked unit registers without a click; the ask shows once and does not return after reload', async () => {
    const { g, h } = await open({ share: 'never', reported: '2.0.0-beta.800' });
    try {
      assert.ok(await waitFor(() => reports(h).length === 1, 12000), 'automatic registration after upgrade');
      assert.equal(field(reports(h)[0], 'fw'), FW);
      assert.ok(await waitFor(() => g.reported === FW), 'stored as reported');
      assert.ok(await h.until(CHIP, 6000), 'the opt-out ask is shown once');
      await h.send('Page.reload');
      await sleep(3500);
      assert.equal(reports(h).length, 1, 'already registered for this version: nothing more');
      assert.equal(await h.evalJs(CHIP), false, 'ask is once ever, not again after reload');
    } finally { await h.close(); }
  });
  await t.test('U2 doing nothing is consent: the next firmware version registers by itself, with no second ask', async () => {
    const { g, h } = await open({ share: 'never', reported: '2.0.0-beta.800' });
    try {
      assert.ok(await waitFor(() => g.reported === FW), 'current version registered with no click');
      assert.ok(await h.until(CHIP, 6000), 'ask shown once');
      g.fw = '2.0.0-beta.901';
      await h.send('Page.reload');
      assert.ok(await waitFor(() => reports(h).length === 2, 12000), 'next version registers automatically');
      assert.equal(field(reports(h)[1], 'fw'), '2.0.0-beta.901');
      assert.ok(await waitFor(() => g.reported === '2.0.0-beta.901'), 'next reported stored');
      await sleep(2500);
      assert.equal(await h.evalJs(CHIP), false, 'the ask is once ever, never per release');
    } finally { await h.close(); }
  });
  await t.test('U3 an active opt-out in the dialog suppresses registration and the ask', async () => {
    const { g, h } = await open({ share: 'never', reported: '2.0.0-beta.800' }, SLOW_REPORT);
    try {
      assert.ok(await h.until(CHIP, 5000), 'the ask is shown');
      await click(h, '#regAsk > button');
      await click(h, '#regAskPop [data-act="reg-toggle"]');
      await click(h, '#regAskPop [data-act="reg-ok"]');
      assert.ok(await waitFor(() => g.share === 'off'), 'off is stored');
      await sleep(4500);
      assert.deepEqual(reports(h), [], 'an active opt-out suppresses the registration');
      assert.equal(g.reported, '2.0.0-beta.800', 'reported stays old');
      await h.send('Page.reload'); await sleep(2500);
      assert.equal(await h.evalJs(CHIP), false, 'opt-out suppresses the ask too');
      assert.deepEqual(reports(h), [], 'still nothing after reload');
    } finally { await h.close(); }
  });
  await t.test('U4 a stored opt-out suppresses registration and the ask', async () => {
    const { g, h } = await open({ share: 'off', reported: '2.0.0-beta.800' });
    try {
      await sleep(4500);
      assert.deepEqual(reports(h), []);
      assert.equal(g.reported, '2.0.0-beta.800');
      assert.equal(await h.evalJs(CHIP), false);
      assert.equal(await h.evalJs(`localStorage.getItem('otgw-reg-ask')`), null);
    } finally { await h.close(); }
  });
  await t.test('U6 no-PSRAM board: same default-on, once-ever ask, opt-out and per-upgrade registration; no telemetry card', async () => {
    const { g, h } = await open({ share: 'never', reported: '2.0.0-beta.800', psram: false });
    try {
      assert.ok(await waitFor(() => reports(h).length === 1, 12000), 'no-PSRAM unit registers by itself');
      assert.equal(field(reports(h)[0], 'psram_mb'), '0');
      assert.equal(field(reports(h)[0], 'consent'), 'not_possible');
      assert.ok(await waitFor(() => g.reported === FW), 'current version stored');
      assert.ok(await h.until(CHIP, 6000), 'opt-out ask shown on no-PSRAM');
      g.fw = '2.0.0-beta.901';
      await h.send('Page.reload');
      assert.ok(await waitFor(() => reports(h).length === 2, 12000), 'next version registers on no-PSRAM');
      assert.equal(field(reports(h)[1], 'fw'), '2.0.0-beta.901');
      await sleep(2000);
      assert.equal(await h.evalJs(CHIP), false, 'ask is once ever on no-PSRAM too');
      assert.ok(await h.until(`!!document.querySelector('.connsum')`, 20000));
      await h.evalJs(`document.querySelector('button.seg[data-page="settings"]').click()`);
      assert.ok(await h.until(`document.querySelectorAll('#setRail .rail-item').length > 0`, 20000));
      await h.evalJs(`document.querySelector('#setRail .rail-item[data-cat="system"]').click()`);
      assert.ok(await h.until(`!!document.getElementById('setcard-reg')`, 20000), 'registration card alone');
      assert.equal(await h.evalJs(`!!document.getElementById('setcard-rtel')`), false, 'no remote telemetry card on no-PSRAM');
      assert.equal(await h.evalJs(`!!document.getElementById('rtelSwitch')`), false, 'no telemetry switch on no-PSRAM');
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
