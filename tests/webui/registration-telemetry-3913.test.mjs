// TASK-3913 (ADR-429): remote telemetry on means registered. Turning it on registers first; a gateway that has it on registers by
// itself at the next visit, also after an earlier no, and the page says so once; the registration switch is locked meanwhile.
// With telemetry off the own choice counts, and off stays off.
// Real v2.html/v2.js in headless Chrome, a fake gateway and a fake server. All values are invented.
// Run: node --test tests/webui/registration-telemetry-3913.test.mjs (OTGW_DATA_DIR = an older data folder shows it red)
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { startPage, sleep, CHROME } from './lib/page-harness.mjs';

const MB = 1024 * 1024, b = (v) => ({ value: v, type: 'b' });
const FAST = `(() => { const st = window.setTimeout; window.setTimeout = (f, ms, ...a) => st(f, ms === 10000 ? 1500 : ms === 35000 ? 2000 : ms === 20000 ? 1000 : ms, ...a); })();`;
function gateway(over = {}) {
  const g = Object.assign({ share: 'never', reported: '', tel: false, telAsked: true, onboarded: true, telStatus: 200, server: 201, ask: false, posts: [] }, over);
  g.api = (m, p, search, body) => {
    if (p.endsWith('/v2/health')) return { health: { otcommandinterface: 'OT-Direct', wifirssi: -60, remote_telemetry: { id: 'abcdefg234', psram: true,
      optin: g.tel ? 1 : g.telAsked ? 0 : 2, consent_ver: g.tel ? 1 : 0, ask: g.ask, enabled: g.tel, svc: 0, capturing: false } } };
    if (p.endsWith('/v2/device/info')) return { device: { fwversion: '2.0.0-beta.900+abc1234', hardware_type: 'otgw32', hardwaremode: 'OT-Direct', networkmode: 'WiFi',
      ethernetpresent: true, flash_size: 16 * MB, psram_size: 8 * MB - 4096, efuse_psram_cap: 1, chip_model: 'ESP32-S3R8' } };
    if (!p.endsWith('/v2/settings')) return undefined;
    if (m === 'POST') {
      const q = JSON.parse(body); g.posts.push(Object.assign({ at: Date.now() }, q));
      if (q.name === 'remotetelemetry') { if (g.telStatus !== 200) return { __status: g.telStatus, error: 'refused' }; g.tel = q.value; g.telAsked = true; }
      if (q.name === 'statistics') g.share = q.value ? 'on' : 'off';
      if (q.name === 'statisticsreported') g.reported = q.value;
      if (q.name === 'ui_onboarded') g.onboarded = true;
      return {};
    }
    const loc = (v) => ({ value: v, type: 'f' });
    return { settings: { ledblink: b(true), hostname: { value: 'otgw', type: 's', maxlen: 32 }, ui_onboarded: b(g.onboarded), sat_onboarded: b(true), satenabled: b(false), mqttenable: b(false), satsource: { value: 1, type: 'i' },
      locationlat: loc(52.1567), locationlon: loc(5.3812), satweatherlat: loc(52.1567), satweatherlon: loc(5.3812), ui_locationoptout: b(false),
      updatecheck: b(false), updatecheckasked: b(true), remotetelemetry: b(g.tel), remotetelemetryasked: b(g.telAsked), remotetelemetrypsram: b(true),
      statistics: b(g.share === 'on'), statisticsasked: b(g.share !== 'never'), statisticsreported: { value: g.reported, type: 'r', maxlen: 32 } } };
  };
  return g;
}
const reports = (h) => h.collected.filter((r) => r.method === 'POST');
const named = (g, n) => g.posts.filter((q) => q.name === n);
const field = (rec, k) => (new RegExp('name="' + k + '"\\r\\n\\r\\n([\\s\\S]*?)\\r\\n--').exec(rec.body) || [])[1];
async function waitFor(fn, ms = 15000) { const t0 = Date.now(); while (Date.now() - t0 < ms) { if (fn()) return true; await sleep(100); } return !!fn(); }
async function withPage(over, fn) {
  const g = gateway(over), h = await startPage({ api: g.api, collector: () => g.server, beforeScript: FAST });
  try { await fn(h, g); assert.deepEqual(h.exceptions, []); } finally { await h.close(); }
}
const NOTE = `(document.getElementById('regNote') || {}).textContent || ''`;
const CARD = `(function () { var s = document.getElementById('regSwitch'), c = document.getElementById('setcard-reg'); return s && { on: s.checked, off: s.disabled, text: c.textContent, status: document.getElementById('regStatus').textContent }; })()`;
const click = (h, sel) => h.evalJs(`document.querySelector(${JSON.stringify(sel)}).click()`);
async function openSystem(h) {
  assert.ok(await h.until(`!!document.querySelector('.connsum')`));
  await h.evalJs(`document.querySelector('button.seg[data-page="settings"]').click()`);
  assert.ok(await h.until(`document.querySelectorAll('#setRail .rail-item').length > 0`, 40000));
  await h.evalJs(`document.querySelector('#setRail .rail-item[data-cat="system"]').click()`);
  assert.ok(await h.until(`!!document.getElementById('regSwitch') && !!document.getElementById('rtelSwitch')`, 20000), 'both cards are shown');
}
async function telemetryOn(h) {
  await click(h, '#rtelSwitch');
  assert.ok(await h.until(`!!document.getElementById('rtelConsentYes')`, 5000), 'the consent text comes first');
  assert.match(await h.evalJs(`document.querySelector('.rtel-modal').textContent`), /also registers your gateway/, 'said before the choice');
  await click(h, '#rtelConsentYes');
}

test('remote telemetry on means registered (ADR-429)', { skip: !CHROME && 'no Chrome' }, async (t) => {
  for (const share of ['never', 'off']) await t.test(`A1 telemetry was on, registration ${share}: one report by itself, one message, no question`, () => withPage({ tel: true, share }, async (h, g) => {
    assert.ok(await waitFor(() => reports(h).length === 1), 'registered without a click');
    assert.equal(field(reports(h)[0], 'consent'), 'yes');
    assert.ok(await h.until(`/has been registered/.test(${NOTE})`, 5000), 'the message');
    assert.match(await h.evalJs(NOTE), /rounded to about 11 km[\s\S]*turn off remote telemetry/);
    assert.ok(await waitFor(() => g.reported === '2.0.0-beta.900'), 'stored on the gateway');
    assert.deepEqual(named(g, 'statistics'), [], 'the own choice is not changed');
    await h.send('Page.reload'); await sleep(4500);
    assert.match(await h.evalJs(NOTE), /has been registered/, 'it stays until OK');
    assert.equal(await h.evalJs(`!!document.getElementById('regAsk')`), false, 'no question');
    await click(h, '#regNote button');
    g.reported = '2.0.0-beta.800'; await h.evalJs(`localStorage.removeItem('otgw-reg-accepted')`);   // as after a firmware update
    await h.send('Page.reload');
    assert.ok(await waitFor(() => reports(h).length === 2), 'again after an update'); await sleep(1000);
    assert.equal(await h.evalJs(NOTE), '', 'the message comes once');
  }));
  await t.test('A2 telemetry off, active registration opt-out: nothing is sent or asked', () => withPage({ share: 'off' }, async (h, g) => {
    await sleep(6000);
    assert.deepEqual(h.collected, []); assert.deepEqual(g.posts, []); assert.equal(await h.evalJs(NOTE), '');
    assert.equal(await h.evalJs(`!!document.getElementById('regAsk')`), false, 'an active opt-out suppresses the ask');
  }));
  await t.test('B1 on in Settings: registered first, then telemetry; the switch is locked, and off gives the own choice back', () => withPage({ share: 'off' }, async (h, g) => {
    await openSystem(h); assert.equal((await h.evalJs(CARD)).off, false);
    await telemetryOn(h);
    assert.ok(await waitFor(() => named(g, 'remotetelemetry').length === 1), 'telemetry is turned on');
    assert.equal(reports(h).length, 1, 'one report'); assert.equal(field(reports(h)[0], 'consent'), 'yes');
    assert.ok(reports(h)[0].at <= named(g, 'remotetelemetry')[0].at, 'the registration went first');
    assert.ok(await h.until(`/Registered with/.test((document.getElementById('regStatus') || {}).textContent)`), 'status');
    let c = await h.evalJs(CARD); assert.deepEqual([c.on, c.off], [true, true], 'on and locked'); assert.match(c.text, /Always on while remote telemetry is on/);
    assert.equal(await h.evalJs(NOTE), '', 'no message: the user was told before');
    assert.ok(await h.until(`!document.getElementById('rtelSwitch').disabled`)); await click(h, '#rtelSwitch');
    assert.ok(await h.until(`!document.getElementById('regSwitch').disabled`), 'unlocked');
    c = await h.evalJs(CARD); assert.equal(c.on, false, 'the own choice is back'); assert.match(c.status, /No new reports are sent/);
    assert.deepEqual(named(g, 'statistics'), []);
  }));
  await t.test('B2 the server does not take it: telemetry goes on, the card says that the browser keeps trying', () => withPage({ share: 'off', server: 500 }, async (h, g) => {
    await openSystem(h); await telemetryOn(h);
    assert.ok(await waitFor(() => named(g, 'remotetelemetry').length === 1), 'telemetry is turned on'); assert.ok(reports(h).length >= 1, 'it was tried first');
    assert.ok(await h.until(`/keeps trying/.test((document.getElementById('regStatus') || {}).textContent)`), 'status'); assert.equal(g.reported, '');
  }));
  await t.test('B3 the gateway refuses telemetry: the page says that only the registration worked, and the own choice counts again', () => withPage({ share: 'off', telStatus: 409 }, async (h, g) => {
    await openSystem(h); await telemetryOn(h);
    assert.ok(await h.until(`/is registered, but remote telemetry could not/.test((document.querySelector('#setcard-rtel .sim-err') || {}).textContent)`), 'message');
    const c = await h.evalJs(CARD); assert.deepEqual([c.on, c.off], [false, false]); assert.equal(g.tel, false);
    assert.ok(await waitFor(() => reports(h).length === 2, 20000), 'a second report puts the answer about telemetry right');
    assert.deepEqual(reports(h).map((r) => field(r, 'consent')), ['yes', 'no']); await sleep(3000);
    assert.equal(reports(h).length, 2, 'and then it stops: the own choice is off');
  }));
  await t.test('B3b the same without an answer to the registration question: the correction is sent, nothing after it, and no answer is stored', () => withPage({ share: 'never', telStatus: 409 }, async (h, g) => {
    await openSystem(h); await telemetryOn(h);
    assert.ok(await waitFor(() => reports(h).length === 2, 20000), 'a second report puts the answer about telemetry right');
    assert.deepEqual(reports(h).map((r) => field(r, 'consent')), ['yes', 'no']); await sleep(3000);
    assert.equal(reports(h).length, 2, 'and then it stops: nobody agreed'); assert.deepEqual(named(g, 'statistics'), []);
  }));
  await t.test('B4 registered before with telemetry off: a Yes sends the new answer', () => withPage({ share: 'on', reported: '2.0.0-beta.900' }, async (h, g) => {
    await openSystem(h); await sleep(3000); assert.deepEqual(h.collected, [], 'this version was registered already');
    await telemetryOn(h);
    assert.ok(await waitFor(() => named(g, 'remotetelemetry').length === 1), 'telemetry is turned on');
    assert.deepEqual(reports(h).map((r) => field(r, 'consent')), ['yes']); assert.ok(reports(h)[0].at <= named(g, 'remotetelemetry')[0].at);
    await sleep(3000); assert.equal(reports(h).length, 1, 'once');
  }));
  await t.test('B5 Yes in Settings and Yes to the question at the top while the first is under way: one request, and the switch works again', () => withPage({ telAsked: false, ask: true, server: 'silent' }, async (h, g) => {
    await openSystem(h); assert.ok(await h.until(`!!document.querySelector('#telAsk .acts')`), 'the question');
    await telemetryOn(h); await sleep(1000); assert.equal(g.tel, false, 'the first Yes still waits');
    await h.evalJs(`document.querySelector('#telAsk .acts').lastChild.click()`);
    assert.ok(await waitFor(() => g.tel === true), 'telemetry is turned on'); await sleep(1500);
    assert.equal(named(g, 'remotetelemetry').length, 1, 'one request');
    assert.ok(await h.until(`(function () { var s = document.getElementById('rtelSwitch'); return s.checked && !s.disabled; })()`, 15000), 'the switch is free again');
  }));
  await t.test('C1 Yes to the question at the top of the page registers first', () => withPage({ telAsked: false, ask: true }, async (h, g) => {
    assert.ok(await h.until(`!!document.querySelector('#telAsk .acts')`), 'the question'); assert.match(await h.evalJs(`document.getElementById('telAskPop').textContent`), /also registers your gateway/);
    await h.evalJs(`document.querySelector('#telAsk .acts').lastChild.click()`);
    assert.ok(await waitFor(() => named(g, 'remotetelemetry').length === 1)); assert.equal(reports(h).length, 1);
    assert.ok(reports(h)[0].at <= named(g, 'remotetelemetry')[0].at);
  }));
  for (const yes of [true, false]) await t.test(`D1 the wizard, telemetry ${yes ? 'yes: the step is locked and the report goes first' : 'no: the own choice off is kept'}`, () => withPage({ onboarded: false, telAsked: false }, async (h, g) => {
    const act = async (a) => { assert.ok(await h.until(`!!document.querySelector('[data-act="${a}"]')`), a); await click(h, `[data-act="${a}"]`); };
    await act('begin'); await act('to-mqtt'); await act('loc-keep'); await act('finish');
    assert.ok(await h.until(`!!document.getElementById('telRegLine')`, 5000), 'said before the choice');
    await act(yes ? 'tel-yes' : 'tel-no'); await act('finish-tel');
    assert.ok(await h.until(`!!document.getElementById('onbRegTitle')`), 'the registration step');
    assert.equal(await h.evalJs(`!!document.querySelector('#onbBack [data-act="reg-yes"]')`), !yes, 'a choice only without telemetry');
    await act(yes ? 'finish-reg' : 'reg-no'); await act('go');
    assert.equal(g.tel, yes);
    if (yes) {
      assert.equal(reports(h).length, 1); assert.ok(reports(h)[0].at <= named(g, 'remotetelemetry')[0].at); assert.deepEqual(named(g, 'statistics'), [], 'no choice was made, none is stored');
    } else { await sleep(4000); assert.deepEqual(h.collected, []); assert.equal(g.share, 'off'); }
  }));
});
