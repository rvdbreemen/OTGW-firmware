// TASK-3914 and TASK-3915 (GitHub #746, #747): Monitor > Connection in a browser. The first attempt of the live link says
// "Connecting" and is no issue; on OT-Direct a silent boiler is not connected while the thermostat talks.
// Real v2.html/v2.js in headless Chrome with a fake gateway and a fake WebSocket. OTGW_SHOTS=<dir> saves a picture per case.
// Run: node --test tests/webui/connection-states-3914.test.mjs (OTGW_DATA_DIR = an older data folder shows it red)
import { test } from 'node:test';
import assert from 'node:assert/strict';
import path from 'node:path';
import { startPage, sleep, CHROME } from './lib/page-harness.mjs';

const WS = (mode) => `window.WebSocket = function () { var s = this; s.readyState = 0; s.close = function () {}; s.send = function () {};
  if ('${mode}' !== 'hang') setTimeout(function () { s.readyState = '${mode}' === 'open' ? 1 : 3; var f = '${mode}' === 'open' ? s.onopen : s.onclose; if (f) f({}); }, 50); };`;
const b = (v) => ({ value: v, type: 'b' });
const api = (health) => (m, p) => {
  if (p.endsWith('/v2/health')) return { health: Object.assign({ otcommandinterface: 'OT-Direct', wifirssi: -55, networkmode: 'WiFi', mqttconnected: true, otgwconnected: true,
    thermostatconnected: true, boilerconnected: true, thermostat_age_s: 1, boiler_age_s: 1 }, health) };
  if (p.endsWith('/v2/device/info')) return { device: { fwversion: '2.0.0-beta.900+abc1234', hardware_type: 'otgw32', hardwaremode: 'OT-Direct', otdmode: 'gateway', networkmode: 'WiFi' } };
  if (p.endsWith('/v2/settings')) return { settings: { ui_onboarded: b(true), sat_onboarded: b(true), mqttenable: b(true), updatecheck: b(false), updatecheckasked: b(true) } };
  return undefined;
};
const row = (h, key) => h.evalJs(`(function () { var r = [].filter.call(document.querySelectorAll('.connrow'), function (x) { return x.querySelector('.nm').textContent.indexOf(CONNNAME) >= 0; })[0]; return r ? r.className + ' | ' + r.textContent : ''; })()`.replace('CONNNAME', JSON.stringify(key)));
async function look(name, ws, health, fn) {
  const h = await startPage({ api: api(health), beforeScript: WS(ws) });
  try {
    assert.ok(await h.until(`!!document.querySelector('.connsum')`, 20000)); await h.evalJs(`document.querySelector('.connsum').click()`);
    assert.ok(await h.until(`document.querySelectorAll('.connrow').length > 4`, 20000)); await sleep(1500);
    if (process.env.OTGW_SHOTS) await h.shot(path.join(process.env.OTGW_SHOTS, name + '.png'));
    await fn(h, await h.evalJs(`document.querySelector('.connsum').textContent`)); assert.deepEqual(h.exceptions, []);
  } finally { await h.close(); }
}
test('Monitor > Connection', { skip: !CHROME && 'no Chrome' }, async (t) => {
  await t.test('the first attempt of the live link: connecting, no issue', () => look('live-link-connecting', 'hang', {}, async (h, strip) => {
    assert.match(await row(h, 'Live link'), /st-unknown .*Connecting/); assert.doesNotMatch(strip, /issue|All systems/); assert.match(strip, /checking/);
    assert.equal(await h.evalJs(`document.getElementById('hdrStatus').classList.contains('down')`), false);
  }));
  await t.test('the attempt fails: disconnected, one issue', () => look('live-link-down', 'fail', {}, async (h, strip) => {
    assert.match(await row(h, 'Live link'), /st-down/); assert.match(strip, /1 connection issue/);
  }));
  await t.test('OT-Direct, silent boiler, talking thermostat: the boiler is not connected, the thermostat is', () => look('boiler-silent', 'open', { boilerconnected: false, boiler_age_s: 45 }, async (h, strip) => {
    assert.match(await row(h, 'Boiler'), /st-down/); assert.match(await row(h, 'Thermostat'), /st-ok/); assert.match(strip, /1 connection issue/);
  }));
});
