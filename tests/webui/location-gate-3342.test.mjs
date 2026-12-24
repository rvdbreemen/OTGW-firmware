// TASK-3342 (ADR-336 decisions 4 and 5; UX review of 2026-12-22, M1 to M10): remote telemetry needs a location. Switching it on
// (card switch, header chip, wizard) asks for the location first; while it is on the opt-out is not offered; telemetry without a
// location asks at the next visit; the wizard always has a location step; failures say what is really known.
//
// Real v2.html/v2.js/v2.css in headless Chrome against a fake device (lib/sat-rail-fixture.mjs, synthetic data). The two place
// services are answered by the page itself: nothing leaves this machine.
//
// Run: node --test tests/webui/location-gate-3342.test.mjs
// Old-vs-fix: OTGW_DATA_DIR=<an older copy of data/> shows it red.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { startPage, CHROME, sleep } from './lib/page-harness.mjs';
import { makeSettings, device, packAsset } from './lib/sat-rail-fixture.mjs';

const skip = !CHROME && 'no Chrome';
const S = (value, type) => ({ value, type });
const zeroPlace = () => ({ satweatherlat: S('0', 'f'), satweatherlon: S('0', 'f') });   // new objects per page: the fake writes into them
const EXT = `(function(){ var real = window.fetch.bind(window); window.fetch = function (u, i) { var s = '' + u;
  if (s.indexOf('get.geojs.io') >= 0) return Promise.reject(new TypeError('blocked'));
  if (s.indexOf('geocoding-api.open-meteo.com') >= 0) return Promise.resolve(new Response(JSON.stringify({ results: [
    { name: 'Teststad', admin1: 'A', country: 'Netherlands', latitude: 52.09, longitude: 5.12 },
    { name: 'Teststad', admin1: 'B', country: 'Belgium', latitude: 50.85, longitude: 4.35 },
    { name: 'Teststad', admin1: 'C', country: 'Germany', latitude: 51.0, longitude: 7.0 }] }), { status: 200 }));
  return real(u, i); }; })();`;

async function page({ noSettings = false, zero = true, optout = false, tel = false, psram = true, ask = false, onboarded = true, sat = true, fail = null, width = 1280 } = {}) {
  const add = { ...(zero ? zeroPlace() : {}), ui_locationoptout: S(optout ? 'true' : 'false', 'b'), remotetelemetry: S(tel ? 'true' : 'false', 'b'),
    remotetelemetryasked: S(ask ? 'false' : 'true', 'b'), remotetelemetrypsram: S(psram ? 'true' : 'false', 'b'),
    ui_onboarded: S(onboarded ? 'true' : 'false', 'b'), updatecheck: S('false', 'b'), updatecheckasked: S('true', 'b'), satenabled: S(sat ? 'true' : 'false', 'b') };
  const ref = { refused: [], noSettings, optin: tel ? 1 : 0, settings: makeSettings({ add }), extra: (m, p, s, body) => {
    if (ref.noSettings && m === 'GET' && p.endsWith('/v2/settings')) return { __status: 503 };
    if (p.endsWith('/v2/health')) return { health: { otcommandinterface: 'PIC', otgwconnected: true, wifirssi: -60,
      remote_telemetry: { ask, optin: ref.optin, psram, id: '', state: ref.optin ? 'connected' : 'off' } } };
    if (fail && m === 'POST' && p.endsWith('/v2/settings') && fail(JSON.parse(body))) { ref.refused.push(JSON.parse(body).name); return { __status: 500 }; }
    if (m === 'POST' && p.endsWith('/v2/settings') && JSON.parse(body).name === 'remotetelemetry') ref.optin = JSON.parse(body).value ? 1 : 0;
    return undefined;
  } };
  const h = await startPage({ api: device(ref), asset: packAsset, width, height: 900, beforeScript: EXT });
  return { h, ref };
}
const run = (name, fn) => test(name, { skip, timeout: 120000 }, fn);
async function using(opts, fn) {
  const { h, ref } = await page(opts);
  try { await fn(h, ref); assert.deepEqual(h.exceptions, [], 'no page exception'); } finally { await h.close(); }
}
const posts = (ref) => ref.posts.map((b) => JSON.parse(b));
const q = (h, sel) => h.evalJs(`!!document.querySelector(${JSON.stringify(sel)})`);
const click = async (h, sel) => assert.equal(await h.evalJs(`(function(){ var e = document.querySelector(${JSON.stringify(sel)}); if (!e) return false; e.click(); return true; })()`), true, 'click ' + sel);
const text = (h, sel) => h.evalJs(`(function(){ var e = document.querySelector(${JSON.stringify(sel)}); return e ? e.innerText : null; })()`);
const STATE = `(function(){ return JSON.stringify({ dialogs: [].map.call(document.querySelectorAll('#locDlg, #rtelBackdrop, #onbBack'), function (e) { return e.id; }),
  loc: [].map.call(document.querySelectorAll('#locDlg button, #onbLocHost button, #locDlg .loc-looking, #onbLocHost .loc-looking'), function (b) { return (b.getAttribute('data-loc') || b.className) + ':' + b.textContent.slice(0, 30); }) }); })()`;
const wait = async (h, sel, msg) => { const ok = await h.until(`!!document.querySelector(${JSON.stringify(sel)})`, 20000); assert.ok(ok, (msg || sel) + (ok ? '' : ' | page: ' + await h.evalJs(STATE) + ' | posts: ' + h.log.slice(-6).join(' ; '))); };
const gone = async (h, sel, msg) => assert.ok(await h.until(`!document.querySelector(${JSON.stringify(sel)})`, 20000), msg || 'gone ' + sel);
async function typeSave(h, lat = '52.09', lon = '5.12') {
  await wait(h, '#locDlg [data-loc="tab"][data-tab="type"], #onbLocHost [data-loc="tab"][data-tab="type"]', 'the location form');
  await click(h, '[data-loc="tab"][data-tab="type"]');
  await h.evalJs(`(function(){ [['locLat', ${JSON.stringify(lat)}], ['locLon', ${JSON.stringify(lon)}]].forEach(function (x) { var e = document.getElementById(x[0]); e.value = x[1]; e.dispatchEvent(new Event('input', { bubbles: true })); }); })()`);
  await click(h, '[data-loc="use-coords"]');
}
async function openCard(h) {
  await wait(h, '.connsum');
  await h.evalJs(`document.querySelector('.seg[data-page="settings"]').click()`);
  await wait(h, '#setRail .rail-item[data-cat="system"]');
  await click(h, '#setRail .rail-item[data-cat="system"]');
  await wait(h, '#rtelSwitch', 'the telemetry card');
}
async function dismissLoadDialog(h) {   // a 0,0 unit asks at page load: close it, the test starts from the card
  await wait(h, '#locDlg');
  await click(h, '#locDlg [data-loc="later"]');
  await gone(h, '#locDlg');
}

run('M1 card: without a location the switch opens the location dialog first; Not now keeps telemetry off and posts nothing', () => using({}, async (h, ref) => {
  await openCard(h);
  if (await q(h, '#locDlg')) await dismissLoadDialog(h);
  assert.match(await text(h, '#setcard-rtel'), /Needs a location/);
  await click(h, '#rtelSwitch');
  await wait(h, '#locDlg', 'the location dialog, before any consent');
  assert.equal(await q(h, '#rtelBackdrop'), false, 'no consent dialog yet');
  assert.match(await text(h, '#locDlg'), /Remote telemetry needs a location/);
  assert.equal(await q(h, '#locDlg [data-loc="optout"]'), false, 'no opt-out in this dialog');
  await click(h, '#locDlg [data-loc="later"]');
  await gone(h, '#locDlg');
  assert.ok(await h.until(`/still off/.test((document.getElementById('setcard-rtel') || {}).innerText || '')`, 8000), 'the card says why it is still off');
  assert.equal(await h.evalJs(`document.getElementById('rtelSwitch').checked`), false);
  assert.deepEqual(posts(ref).filter((b) => b.name === 'remotetelemetry'), []);
}));

run('M1 card: a saved location leads to the consent dialog, and only Yes posts', () => using({}, async (h, ref) => {
  await openCard(h);
  if (await q(h, '#locDlg')) await dismissLoadDialog(h);
  await click(h, '#rtelSwitch');
  await typeSave(h);
  await wait(h, '#rtelBackdrop', 'the consent dialog after the save');
  assert.deepEqual(posts(ref).filter((b) => b.name === 'remotetelemetry'), [], 'nothing posted before the answer');
  await click(h, '#rtelConsentYes');
  for (let i = 0; i < 50 && !posts(ref).some((b) => b.name === 'remotetelemetry'); i++) await sleep(100);
  const names = posts(ref).map((b) => b.name);
  assert.ok(names.indexOf('satweatherlon') >= 0 && names.indexOf('remotetelemetry') > names.indexOf('satweatherlon'), 'location first: ' + names);
}));

run('M1 header chip: Yes without a location opens the location dialog first', () => using({ ask: true }, async (h, ref) => {
  await wait(h, '.connsum');
  if (await h.until(`!!document.getElementById('locDlg')`, 4000)) await dismissLoadDialog(h);
  await wait(h, '#telAsk .tel-q', 'the question chip');
  await click(h, '#telAsk .tel-q');
  await h.evalJs(`[].filter.call(document.querySelectorAll('#telAskPop .acts button'), function (b) { return /^Yes/.test(b.textContent); })[0].click()`);
  await wait(h, '#locDlg', 'the location dialog');
  assert.deepEqual(posts(ref).filter((b) => b.name === 'remotetelemetry'), []);
  await typeSave(h);
  assert.ok(await h.until(`!document.getElementById('locDlg') && getComputedStyle(document.getElementById('telAskPop')).display !== 'none'`, 15000), 'the question is open again after the save');
  assert.match(await h.evalJs(`document.activeElement.textContent`), /^No/, 'focus on No');
  assert.deepEqual(posts(ref).filter((b) => b.name === 'remotetelemetry'), [], 'nothing posted before the answer');
  await h.evalJs(`[].filter.call(document.querySelectorAll('#telAskPop .acts button'), function (b) { return /^Yes/.test(b.textContent); })[0].click()`);
  for (let i = 0; i < 80 && !posts(ref).some((b) => b.name === 'remotetelemetry'); i++) await sleep(100);
  const names = posts(ref).map((b) => b.name);
  assert.ok(names.indexOf('remotetelemetry') > names.indexOf('satweatherlon') && names.indexOf('satweatherlon') >= 0, 'location first: ' + names);
}));

// ux diff-read of 60860a3d0: health can answer before the settings do, or the settings never arrive. Consent must not be possible then.
run('M1 header chip: no consent while the settings have not arrived', () => using({ ask: true, noSettings: true }, async (h, ref) => {
  await wait(h, '.connsum');
  if (await h.until(`!!document.querySelector('#telAsk .tel-q')`, 15000)) {   // a chip here is the defect: answer it
    await click(h, '#telAsk .tel-q');
    await h.evalJs(`[].filter.call(document.querySelectorAll('#telAskPop .acts button'), function (b) { return /^Yes/.test(b.textContent); })[0].click()`);
    await sleep(1500);
  }
  assert.deepEqual(posts(ref).filter((b) => b.name === 'remotetelemetry'), [], 'consent posted without knowing the location');
  assert.equal(await q(h, '#telAsk'), false, 'no question chip before the settings arrived');
}));

run('M1 card: Escape right after a successful save still leads to the consent dialog', () => using({}, async (h) => {
  await openCard(h);
  if (await q(h, '#locDlg')) await dismissLoadDialog(h);
  await click(h, '#rtelSwitch');
  await typeSave(h);
  await wait(h, '#locDlg .loc-ok', 'saved');
  await h.evalJs(`document.getElementById('locDlg').dispatchEvent(new Event('cancel', { cancelable: true }))`);
  await wait(h, '#rtelBackdrop', 'the consent dialog');
  assert.doesNotMatch(await text(h, '#setcard-rtel'), /still off/);
}));

run('M2 and M3: while telemetry is on the opt-out is not offered; the confirm text says the saved place is removed', () => using({ zero: false, tel: true }, async (h) => {
  await openCard(h);
  await click(h, '#setcard-location .loc-rowbtn');
  await wait(h, '#locDlg [data-loc="later"]');
  assert.equal(await q(h, '#locDlg [data-loc="optout"]'), false, 'no opt-out while telemetry is on');
  assert.match(await text(h, '#locDlg'), /Not available while remote telemetry is on/);
  assert.equal(await text(h, '#locDlg [data-loc="later"]'), 'Cancel', 'a set location: the quiet exit is Cancel');
}));

run('M3: the opt-out question names the removal and the new path; without PSRAM no location text names telemetry', () => using({ zero: false, psram: false }, async (h) => {
  await openCard_noRtel(h);
  await click(h, '#setcard-location .loc-rowbtn');
  await wait(h, '#locDlg [data-loc="optout"]');
  assert.doesNotMatch(await text(h, '#locDlg'), /telemetry/i, 'dialog');
  await click(h, '#locDlg [data-loc="optout"]');
  const t = await text(h, '#locDlg');
  assert.match(t, /saved earlier is removed/); assert.match(t, /Settings > System > Location/); assert.doesNotMatch(t, /telemetry/i);
  assert.doesNotMatch(await text(h, '#setcard-location'), /telemetry/i, 'card');
}));
async function openCard_noRtel(h) {
  await wait(h, '.connsum');
  await h.evalJs(`document.querySelector('.seg[data-page="settings"]').click()`);
  await wait(h, '#setRail .rail-item[data-cat="system"]');
  await click(h, '#setRail .rail-item[data-cat="system"]');
  await wait(h, '#setcard-location .loc-rowbtn');
  await sleep(2000);   // the health answer
}

run('M4: a failed opt-out says so, and Try again repeats the opt-out, never an old location', () => using({ zero: false, fail: (b) => b.name === 'ui_locationoptout' }, async (h, ref) => {
  await openCard(h);
  await click(h, '#setcard-location .loc-rowbtn');
  await wait(h, '#locDlg [data-loc="optout"]');
  await click(h, '#locDlg [data-loc="optout"]');
  await click(h, '#locDlg [data-loc="optout-yes"]');
  await wait(h, '#locDlg [data-loc="retry"]');
  assert.match(await text(h, '#locDlg'), /Could not confirm that the location was removed/);
  ref.refused.length = 0; ref.posts.length = 0;
  await click(h, '#locDlg [data-loc="retry"]');
  for (let i = 0; i < 50 && !ref.refused.length; i++) await sleep(100);
  assert.deepEqual(ref.refused, ['ui_locationoptout']);
  assert.deepEqual(posts(ref), [], 'no old location is written');
}));

for (const sat of [true, false]) run(`M5: the wizard always has the location step, SAT ${sat ? 'on' : 'off'}: a known location is confirmed or changed`, () => using({ zero: false, onboarded: false, sat }, async (h) => {
  await wait(h, '#onbBack [data-act="begin"]');
  await click(h, '#onbBack [data-act="begin"]');
  await click(h, '#onbBack [data-act="to-mqtt"]');
  assert.match(await text(h, '#onbBack'), /Is this your location\?[\s\S]*52\.09, 5\.12/);
  await click(h, '#onbBack [data-act="loc-change"]');
  await wait(h, '#onbLocHost [data-loc="tab"]', 'the form after Change location');
  await click(h, '#onbBack [data-act="back-appliance"]');
  await click(h, '#onbBack [data-act="to-mqtt"]');
  await click(h, '#onbBack [data-act="loc-keep"]');
  assert.ok(await h.until(`!!document.querySelector('#onbBack [data-act="finish"]')`, 5000), 'the next step');
}));

run('M1 wizard: Yes on the telemetry step without a location asks for it first; Not now leaves no choice made', () => using({ onboarded: false, ask: true }, async (h) => {
  await wait(h, '#onbBack [data-act="begin"]');
  await click(h, '#onbBack [data-act="begin"]');
  await click(h, '#onbBack [data-act="to-mqtt"]');
  await wait(h, '#onbLocHost [data-loc="later"]');
  await click(h, '#onbLocHost [data-loc="later"]');
  await click(h, '#onbBack [data-act="finish"]');
  await wait(h, '#onbBack [data-act="tel-yes"]');
  assert.match(await text(h, '#onbBack'), /asks for your location first/);
  await click(h, '#onbBack [data-act="tel-yes"]');
  await wait(h, '#locDlg', 'the location dialog');
  await click(h, '#locDlg [data-loc="later"]');
  await gone(h, '#locDlg');
  assert.equal(await h.evalJs(`document.querySelector('#onbBack [data-act="tel-yes"]').getAttribute('aria-checked')`), 'false');
  await click(h, '#onbBack [data-act="tel-yes"]');
  await typeSave(h);
  assert.ok(await h.until(`!document.getElementById('locDlg') && document.querySelector('#onbBack [data-act="tel-yes"]').getAttribute('aria-checked') === 'true'`, 15000), 'Yes is chosen after the save');
}));

async function wizardYes(h) {   // a known location: keep it, then answer Yes on the telemetry step
  await wait(h, '#onbBack [data-act="begin"]');
  await click(h, '#onbBack [data-act="begin"]');
  await click(h, '#onbBack [data-act="to-mqtt"]');
  await click(h, '#onbBack [data-act="loc-keep"]');
  await click(h, '#onbBack [data-act="finish"]');
  await wait(h, '#onbBack [data-act="tel-yes"]');
  await click(h, '#onbBack [data-act="tel-yes"]');
}
async function finishWizard(h) {
  await click(h, '#onbBack [data-act="finish-tel"]');
  if (await h.until(`!!document.querySelector('#onbBack [data-act="sat-no"]')`, 3000)) await click(h, '#onbBack [data-act="sat-no"]');
  await wait(h, '#onbBack [data-act="go"]', 'the done screen');
  return text(h, '#onbBack');
}

run('R1: a Yes is withdrawn when the location is given up afterwards', () => using({ zero: false, onboarded: false, ask: true }, async (h, ref) => {
  await wizardYes(h);
  await click(h, '#onbBack [data-act="back-mqtt"]');
  await click(h, '#onbBack [data-act="back-appliance"]');
  await click(h, '#onbBack [data-act="loc-change"]');
  await wait(h, '#onbLocHost [data-loc="optout"]');
  await click(h, '#onbLocHost [data-loc="optout"]');
  await click(h, '#onbLocHost [data-loc="optout-yes"]');
  await wait(h, '#onbBack [data-act="finish"]');
  await click(h, '#onbBack [data-act="finish"]');
  await wait(h, '#onbBack [data-act="tel-yes"]');
  assert.equal(await h.evalJs(`document.querySelector('#onbBack [data-act="tel-yes"]').getAttribute('aria-checked')`), 'false', 'Yes is no longer chosen');
  assert.equal(await h.evalJs(`document.querySelector('#onbBack [data-act="finish-tel"]').disabled`), true, 'the question is open again');
  await click(h, '#onbBack [data-act="tel-no"]');
  assert.match(await finishWizard(h), /Remote telemetry\s+No/);
  assert.deepEqual(posts(ref).filter((b) => b.name === 'remotetelemetry').map((b) => b.value), [false]);
}));

run('R1: a refused POST is not reported as Yes', () => using({ zero: false, onboarded: false, ask: true, fail: (b) => b.name === 'remotetelemetry' }, async (h, ref) => {
  await wizardYes(h);
  const done = await finishWizard(h);
  assert.deepEqual(ref.refused, ['remotetelemetry']);
  assert.match(done, /Remote telemetry\s+Save failed/);
  assert.doesNotMatch(done, /Remote telemetry\s+Yes/);
}));

run('R2: right after switching telemetry on, the location can no longer be given up', () => using({ zero: false, ask: true }, async (h, ref) => {
  await wait(h, '#telAsk .tel-q');
  await click(h, '#telAsk .tel-q');
  await h.evalJs(`[].filter.call(document.querySelectorAll('#telAskPop button'), function (b) { return /^Yes/.test(b.textContent); })[0].click()`);
  for (let i = 0; i < 100 && !ref.optin; i++) await sleep(100);
  assert.equal(ref.optin, 1, 'the gateway accepted');
  await h.evalJs(`document.querySelector('.seg[data-page="settings"]').click()`);
  await wait(h, '#setRail .rail-item[data-cat="system"]');
  await click(h, '#setRail .rail-item[data-cat="system"]');
  await wait(h, '#setcard-location .loc-rowbtn');
  await click(h, '#setcard-location .loc-rowbtn');   // well inside one health poll (15 s)
  await wait(h, '#locDlg [data-loc="tab"]');
  assert.equal(await q(h, '#locDlg [data-loc="optout"]'), false, 'no opt-out while telemetry is on');
}));

run('M10: telemetry on and opted out asks for a location at the next visit, without an opt-out button or an automatic lookup', () => using({ tel: true, optout: true }, async (h, ref) => {
  await wait(h, '#locDlg', 'the dialog at page load');
  const t = await text(h, '#locDlg');
  assert.match(t, /Add a location for remote telemetry/); assert.match(t, /keeps running/);
  assert.equal(await q(h, '#locDlg [data-loc="optout"]'), false);
  assert.equal(await q(h, '#locDlg .loc-looking'), false, 'no lookup without a click after an opt-out');
  await click(h, '#locDlg [data-loc="later"]');
  await gone(h, '#locDlg');
  assert.deepEqual(posts(ref), [], 'the dialog and Not now write nothing: telemetry keeps running');
  assert.equal(ref.optin, 1);
}));

run('M6 and M9: the search results are reachable with the arrow keys, and focus stays inside the dialog', () => using({}, async (h) => {
  await wait(h, '#locDlg [data-loc="tab"][data-tab="search"]', 'the form after the blocked lookup');
  await click(h, '#locDlg [data-loc="tab"][data-tab="search"]');
  await h.evalJs(`(function(){ var e = document.getElementById('locQ'); e.value = 'Teststad'; e.form.requestSubmit(); })()`);
  await wait(h, '#locDlg .loc-r[data-i="0"]', 'three results');
  await h.evalJs(`document.querySelector('#locDlg .loc-r[data-i="0"]').focus()`);
  await h.evalJs(`document.activeElement.dispatchEvent(new KeyboardEvent('keydown', { key: 'ArrowDown', bubbles: true, cancelable: true }))`);
  assert.equal(await h.evalJs(`document.activeElement.getAttribute('data-i') + ' ' + document.activeElement.getAttribute('aria-checked')`), '1 true');
  await h.evalJs(`document.activeElement.dispatchEvent(new KeyboardEvent('keydown', { key: 'ArrowUp', bubbles: true, cancelable: true }))`);
  assert.equal(await h.evalJs(`document.activeElement.getAttribute('data-i')`), '0');
  await click(h, '#locDlg [data-loc="use-pick"]');
  assert.equal(await h.evalJs(`!!document.activeElement.closest('#locDlg')`), true, 'focus stays in the dialog while saving');
}));

const focused = (h) => h.evalJs(`(function(){ var e = document.activeElement; return e.getAttribute('data-act') || e.id || e.tagName; })()`);

run('Done screen: an opted-out re-run with telemetry already on reports Yes', () => using({ tel: true, optout: true, onboarded: false }, async (h, ref) => {
  await wait(h, '#onbBack [data-act="begin"]');
  await click(h, '#onbBack [data-act="begin"]');
  await click(h, '#onbBack [data-act="to-mqtt"]');
  await click(h, '#onbBack [data-act="loc-keep"]');
  await click(h, '#onbBack [data-act="finish"]');
  await wait(h, '#onbBack [data-act="finish-tel"]');
  assert.match(await finishWizard(h), /Remote telemetry\s+Yes/);
  assert.deepEqual(posts(ref).filter((b) => b.name === 'remotetelemetry'), [], 'the setting is left as it was');
}));

run('focus: Keep this location lands on the first control of the next step', () => using({ zero: false, onboarded: false }, async (h) => {
  await wait(h, '#onbBack [data-act="begin"]');
  await click(h, '#onbBack [data-act="begin"]');
  await click(h, '#onbBack [data-act="to-mqtt"]');
  await click(h, '#onbBack [data-act="loc-keep"]');
  assert.equal(await focused(h), 'toggle-mqtt');
}));

run('focus: Change location lands on the place field', () => using({ zero: false, onboarded: false }, async (h) => {
  await wait(h, '#onbBack [data-act="begin"]');
  await click(h, '#onbBack [data-act="begin"]');
  await click(h, '#onbBack [data-act="to-mqtt"]');
  await click(h, '#onbBack [data-act="loc-change"]');
  assert.equal(await focused(h), 'locQ');
}));

run('focus: Not now from the wizard telemetry step returns to Yes', () => using({ onboarded: false, ask: true }, async (h) => {
  await wait(h, '#onbBack [data-act="begin"]');
  await click(h, '#onbBack [data-act="begin"]');
  await click(h, '#onbBack [data-act="to-mqtt"]');
  await wait(h, '#onbLocHost [data-loc="later"]');
  await click(h, '#onbLocHost [data-loc="later"]');
  await click(h, '#onbBack [data-act="finish"]');
  await click(h, '#onbBack [data-act="tel-yes"]');
  await wait(h, '#locDlg [data-loc="later"]');
  await click(h, '#locDlg [data-loc="later"]');
  await gone(h, '#locDlg');
  assert.equal(await focused(h), 'tel-yes');
}));

run('focus: Not now from the Settings switch stays on the switch of the redrawn card', () => using({}, async (h) => {
  await openCard(h);
  if (await q(h, '#locDlg')) await dismissLoadDialog(h);
  await h.evalJs(`document.getElementById('rtelSwitch').focus()`);
  await click(h, '#rtelSwitch');
  await wait(h, '#locDlg [data-loc="later"]');
  await click(h, '#locDlg [data-loc="later"]');
  await gone(h, '#locDlg');
  assert.ok(await h.until(`!!document.querySelector('#rtelLocHint[role="status"]')`, 8000), 'the card was redrawn');
  assert.equal(await focused(h), 'rtelSwitch');
}));

async function toLocStep(h) {
  await wait(h, '#onbBack [data-act="begin"]');
  await click(h, '#onbBack [data-act="begin"]');
  await click(h, '#onbBack [data-act="to-mqtt"]');
}
const nextOff = (h) => h.evalJs(`document.querySelector('#onbBack [data-act="loc-next"]').disabled`);

run('wizard: Change location closes Continue until the new place is saved, so a typed place is not dropped', () => using({ zero: false, onboarded: false }, async (h, ref) => {
  await toLocStep(h);
  await click(h, '#onbBack [data-act="loc-change"]');
  await wait(h, '#onbLocHost [data-loc="tab"]');
  assert.equal(await nextOff(h), true, 'Continue waits for the save');
  await typeSave(h, '51.44', '5.48');
  assert.ok(await h.until(`!document.querySelector('#onbBack [data-act="loc-next"]').disabled`, 15000), 'open after the save');
  assert.ok(posts(ref).some((b) => b.name === 'satweatherlat' && Number(b.value) === 51.44));
  await click(h, '#onbBack [data-act="loc-next"]');
  await click(h, '#onbBack [data-act="back-appliance"]');
  assert.match(await text(h, '#onbBack'), /51\.44, 5\.48/, 'back on the step the saved place is shown');
}));

run('wizard: Change location and then Cancel keeps the old place and goes on', () => using({ zero: false, onboarded: false }, async (h, ref) => {
  await toLocStep(h);
  await click(h, '#onbBack [data-act="loc-change"]');
  await click(h, '#onbLocHost [data-loc="later"]');
  await wait(h, '#onbBack [data-act="finish"]');
  assert.deepEqual(posts(ref), []);
}));

run('wizard: with telemetry already on, Yes without a location never says that it is off', () => using({ tel: true, onboarded: false }, async (h, ref) => {
  await toLocStep(h);
  await wait(h, '#onbLocHost [data-loc="later"]');
  await click(h, '#onbLocHost [data-loc="later"]');
  await click(h, '#onbBack [data-act="finish"]');
  await click(h, '#onbBack [data-act="tel-yes"]');
  await wait(h, '#locDlg');
  assert.match(await text(h, '#locDlg'), /keeps running/); assert.doesNotMatch(await text(h, '#locDlg'), /stays off/);
  await click(h, '#locDlg [data-loc="later"]');
  await gone(h, '#locDlg');
  assert.doesNotMatch(await text(h, '#onbBack'), /still off/);
  assert.equal(await h.evalJs(`document.querySelector('#onbBack [data-act="tel-yes"]').getAttribute('aria-checked')`), 'true');
  assert.match(await finishWizard(h), /Remote telemetry\s+Yes/);
  assert.deepEqual(posts(ref).filter((b) => b.name === 'remotetelemetry'), []);
}));

run('wizard: a place saved from the telemetry step counts on the location step', () => using({ onboarded: false, ask: true }, async (h) => {
  await toLocStep(h);
  await wait(h, '#onbLocHost [data-loc="later"]');
  await click(h, '#onbLocHost [data-loc="later"]');
  await click(h, '#onbBack [data-act="finish"]');
  await click(h, '#onbBack [data-act="tel-yes"]');
  await typeSave(h);
  await gone(h, '#locDlg');
  await click(h, '#onbBack [data-act="back-mqtt"]');
  await click(h, '#onbBack [data-act="back-appliance"]');
  await wait(h, '#onbBack [data-act="loc-keep"]', 'the saved place to confirm, not a closed Continue');
}));
