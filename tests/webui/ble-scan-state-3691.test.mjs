// TASK-3691 (ADR-365 point 5): the Bluetooth card says why a search does not run, and never "Scanning" for a search that does not run.
//   S1  too little memory: a line and a red message that say it, no "Scanning"
//   S2  Bluetooth did not start: a line that says to restart
//   S3  a search that starts: first "starting", "Scanning" only once it runs
//   S4  switched off on a board with PSRAM: a line, and Rescan cannot be pressed
//   S5  no sensor chosen: a line when the list holds sensors; an empty list says "Press Rescan" itself
//   S6  the request is lost: after 10 s Rescan can be pressed again
//   S7  firmware without scan_state: as before, "Scanning" after Rescan and no line
//   S8  the texts in nl, de and el on the page; it in its pack (it comes from the website)
// Real v2.html/v2.js in headless Chrome against a fake device, synthetic data.
//
// Run: node --test tests/webui/ble-scan-state-3691.test.mjs
// Old-vs-fix: OTGW_DATA_DIR=<an older copy of data/> shows S1 to S6 and S8 red; S7 guards what stays. OTGW_SHOT=<prefix> saves screenshots.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { startPage, CHROME, sleep } from './lib/page-harness.mjs';
import { packAsset } from './lib/sat-rail-fixture.mjs';

const skip = !CHROME && 'no Chrome';
const B = (value) => ({ value, type: 'b' });
const SENSOR = { mac: 'A4:C1:38:00:00:01', name: '', temp: 20.5, hum: 45, valid: true };
const pack = (l) => JSON.parse(fs.readFileSync(new URL(`../../i18n/${l}.json`, import.meta.url), 'utf8')).values;
const TOAST = `(function(){ var t = document.getElementById('toast'); return t && t.classList.contains('show') ? (t.classList.contains('err') ? 'ERR:' : '') + t.textContent : ''; })()`;
// records every message that was shown, so a short one is not missed
const BEFORE = (lang) => `try { localStorage.setItem('otgw.lang', '${lang}'); } catch (e) {} window.__toasts = [];
  document.addEventListener('DOMContentLoaded', function () { var t = document.getElementById('toast'); if (!t) return;
    new MutationObserver(function () { if (t.classList.contains('show')) window.__toasts.push(t.textContent); }).observe(t, { attributes: true, childList: true, characterData: true, subtree: true }); });`;

// onRescan(dev): what the gateway does with a search; dev.state undefined = firmware without the field
async function using({ state, sensors = [], psram = 1, lang = 'en', onRescan = () => {} }, fn) {
  const dev = { state, asked: 0, polls: 0 };
  const h = await startPage({ asset: packAsset, beforeScript: BEFORE(lang), api: (m, p) => {
    if (p.endsWith('/v2/settings')) return { hostname: { value: 'otgw-test', type: 's', maxlen: 32 }, satbleenable: B(dev.state !== 'off'), satbleriskack: B(true),
      ui_onboarded: B(true), sat_onboarded: B(true), ui_locationoptout: B(true), updatecheckasked: B(true) };
    if (p.endsWith('/v2/sat/ble/rescan')) { dev.asked++; return onRescan(dev) || { status: 'ok' }; }
    if (p.endsWith('/v2/sat/ble/discovery')) {
      dev.polls++;
      return { psram, ble_enable: dev.state !== 'off', populated_slots: sensors.length, max_slots: 8, sensors, ...(dev.state === undefined ? {} : { scan_state: dev.state, scanning: dev.state === 'running' }) };
    }
    return undefined;
  } });
  try {
    assert.ok(await h.until(`!!document.querySelector('.connsum')`, 40000), 'the page started');
    await h.evalJs(`document.querySelector('button.seg[data-page="settings"]').click()`);
    assert.ok(await h.until(`!!document.querySelector('#setRail .rail-item[data-cat="sensors"]')`, 20000), 'the settings rail');
    await h.evalJs(`document.querySelector('#setRail .rail-item[data-cat="sensors"]').click()`);
    assert.ok(await h.until(`!!document.getElementById('setcard-ble')`, 20000), 'the Bluetooth card');
    await sleep(500);
    await fn(h, dev);
    assert.deepEqual(h.exceptions, []);
  } finally { await h.close(); }
}
const run = (name, opts, fn) => test(name, { skip, timeout: 120000 }, () => using(opts, fn));
const BTN = `[].filter.call(document.querySelectorAll('#setcard-ble button.tbtn'), function (b) { return /🔄|⏳/.test(b.textContent); })[0]`;
const press = (h) => h.evalJs(`${BTN}.click()`);
// innerText: only what the user can see
const card = (h) => h.evalJs(`document.getElementById('setcard-ble').innerText`);
const disabled = (h) => h.evalJs(`${BTN}.disabled`);
const toasts = (h) => h.evalJs(`window.__toasts.join(' | ')`);
const says = async (h, re, ms = 12000) => { const ok = await h.until(`${re}.test(document.getElementById('setcard-ble').innerText)`, ms); assert.ok(ok, re + ' on the card: ' + await card(h)); };
const shot = async (h, n) => { if (process.env.OTGW_SHOT) await h.shot(process.env.OTGW_SHOT + '-' + n + '.png'); };

run('S1 too little memory: the card says it, and never "Scanning"', { state: 'idle', onRescan: (d) => { d.state = 'low_memory'; } }, async (h, dev) => {
  await press(h);
  await says(h, /too little free memory/);
  assert.equal(dev.asked, 1);
  assert.match(await h.evalJs(TOAST), /^ERR:.*too little free memory/);
  assert.doesNotMatch(await toasts(h), /Scanning/);
  assert.doesNotMatch(await card(h), /Scanning|\d{5}|kB|No BLE sensors discovered/, 'no "Scanning", no number, no advice that does not help');
  assert.equal(await disabled(h), false, 'Rescan can be pressed again');
  await shot(h, 'low-memory');
  dev.state = 'running';   // a later try of the gateway
  assert.ok(await h.until(`!/too little free memory/.test(document.getElementById('setcard-ble').innerText)`, 12000), 'the line goes when the search runs');
});

run('S2 Bluetooth did not start: restart the gateway', { state: 'idle', onRescan: (d) => { d.state = 'failed'; } }, async (h) => {
  await press(h);
  await says(h, /Bluetooth did not start\. Restart the gateway/);
  assert.doesNotMatch(await toasts(h), /Scanning/);
  await shot(h, 'failed');
});

run('S3 the search starts: "starting" first, "Scanning" only when it runs', { state: 'idle', onRescan: (d) => { d.state = 'starting'; } }, async (h, dev) => {
  await press(h);
  await says(h, /search is starting/, 2000);
  assert.equal(await disabled(h), true, 'not twice');
  const n = dev.polls;
  for (let i = 0; i < 100 && dev.polls < n + 2; i++) await sleep(100);
  assert.doesNotMatch(await toasts(h), /Scanning/, 'not running yet');
  dev.state = 'running';
  assert.ok(await h.until(`/Scanning for BLE sensors/.test(window.__toasts.join(' '))`, 12000), 'now it scans');
  assert.doesNotMatch(await card(h), /search is starting/);
  assert.equal(await disabled(h), false);
});

run('S3 switched on without a press: Rescan opens again when the search runs', { state: 'off', sensors: [SENSOR] }, async (h, dev) => {
  await says(h, /BLE is switched off/);
  dev.state = 'starting';
  await says(h, /search is starting/);
  assert.equal(await disabled(h), true);
  dev.state = 'running';
  assert.ok(await h.until(`!/search is starting/.test(document.getElementById('setcard-ble').innerText)`, 12000), 'it runs');
  assert.equal(await disabled(h), false);
});

run('S4 switched off: a line, and Rescan cannot be pressed', { state: 'off', sensors: [SENSOR] }, async (h) => {
  await says(h, /BLE is switched off/);
  assert.equal(await disabled(h), true);
  await shot(h, 'off');
});

run('S4 without PSRAM only the line about PSRAM', { state: 'off', psram: 0 }, async (h) => {
  await says(h, /needs PSRAM/);
  assert.doesNotMatch(await card(h), /switched off/);
  assert.equal(await disabled(h), true);
});

run('S5 no sensor chosen, sensors in the list: the card says that it does not search', { state: 'idle', sensors: [SENSOR] }, async (h) => {
  await says(h, /not searching, because no sensor is chosen/);
  assert.equal(await disabled(h), false);
});

run('S5 no sensor chosen, empty list: only "Press Rescan"', { state: 'idle' }, async (h) => {
  assert.match(await card(h), /Press Rescan and put a sensor in range/);
  assert.doesNotMatch(await card(h), /not searching/);
});

run('S6 the request is lost: Rescan can be pressed again after 10 s', { state: 'idle', onRescan: () => ({ __status: 503 }) }, async (h, dev) => {
  await press(h);
  await says(h, /search is starting/, 2000);
  assert.ok(await h.until(`!${BTN}.disabled`, 14000), 'open again');
  assert.doesNotMatch(await card(h), /search is starting/);
  assert.doesNotMatch(await toasts(h), /Scanning/);
  assert.equal(dev.asked, 1);
});

run('S7 firmware without scan_state: as before', {}, async (h, dev) => {
  await press(h);
  assert.ok(await h.until(`/Scanning for BLE sensors/.test(window.__toasts.join(' '))`, 5000));
  assert.equal(dev.asked, 1);
  assert.match(await card(h), /Press Rescan and put a sensor in range/);
  assert.ok(await h.until(`!${BTN}.disabled`, 8000), 'open again after 3 s');
});

const KEYS = ['starting', 'idle', 'low_memory', 'failed', 'off'].map((k) => 'ble_state_' + k);
for (const l of ['nl', 'de', 'el']) run('S8 in ' + l, { state: 'low_memory', lang: l }, async (h) => {
  const want = pack(l).ble_state_low_memory;
  assert.ok(want, 'in the pack');
  assert.ok(await h.until(`document.getElementById('setcard-ble').innerText.indexOf(${JSON.stringify(want)}) >= 0`, 12000), await card(h));
});
test('S8 every pack has the five texts', () => {
  for (const l of ['nl', 'de', 'el', 'it']) for (const k of KEYS) assert.ok(pack(l)[k], l + ' ' + k);
});
