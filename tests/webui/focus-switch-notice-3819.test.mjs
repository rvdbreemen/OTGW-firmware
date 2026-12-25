// TASK-3819: four small remainders of the review of TASK-3342 and TASK-3525.
//   A1  a failed save in the location dialog puts the focus on "Try again"
//   A2  a failed opt-out does the same
//   A3  a save in the setup wizard puts the focus on Continue, never on the page body
//   A4  Yes in the consent dialog: the switch the user sees is on and disabled at once, also when a health answer redrew the
//       card while the dialog was open
//   A5  a refused Yes puts the switch back to off, says why, and the switch works again
//   A6  the Hardware board select names the board notice in aria-describedby while the notice is shown, and only then
//   F1  the telemetry switch gets the focus back when the answer is in: after Yes, after a refused Yes, after switching off; the
//       answer is slow here, because the switch only loses the focus while it is disabled
//   F2  the Location card: after a save, Cancel and an opt-out the focus is on the button of the card
//
// Real v2.html/v2.js in headless Chrome against a fake device (synthetic data). The place service is answered by the page itself:
// nothing leaves this machine. A5 also holds on the older page: it guards the failure path that A4 changed.
//
// Run: node --test tests/webui/focus-switch-notice-3819.test.mjs
// Old-vs-fix: OTGW_DATA_DIR=<an older copy of data/> shows A1 to A4 and A6 red; the page of beta.841 shows F1 and F2 red.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { startPage, CHROME } from './lib/page-harness.mjs';
import { makeSettings, device, packAsset } from './lib/sat-rail-fixture.mjs';

const skip = !CHROME && 'no Chrome';
const S = (value, type) => ({ value, type });
const NO_PLACE_SERVICE = `(function(){ var real = window.fetch.bind(window); window.fetch = function (u, i) {
  return ('' + u).indexOf('get.geojs.io') >= 0 ? Promise.reject(new TypeError('blocked'))
  : window.__slowSettings && /v2\\/settings$/.test('' + u) && !(i && i.method === 'POST') ? new Promise(function (ok) { setTimeout(ok, 2500); }).then(function () { window.__settingsIn = 1; return real(u, i); })
  : window.__slow && i && /"remotetelemetry"/.test('' + i.body) ? new Promise(function (ok) { setTimeout(ok, 800); }).then(function () { return real(u, i); }) : real(u, i); }; })();`;

async function using({ onboarded = true, noPlace = false, fail = null, board = null, optin = 0 } = {}, fn) {
  const add = { ...(noPlace ? { satweatherlat: S('0', 'f'), satweatherlon: S('0', 'f') } : {}), ui_locationoptout: S('false', 'b'),
    remotetelemetry: S(optin ? 'true' : 'false', 'b'), remotetelemetryasked: S('true', 'b'), remotetelemetrypsram: S('true', 'b'),
    ui_onboarded: S(onboarded ? 'true' : 'false', 'b'), updatecheck: S('false', 'b'), updatecheckasked: S('true', 'b'),
    ...(board ? { boardmode: { value: board.mode, type: 'i', min: 0, max: 4 } } : {}) };
  const ref = { optin, settings: makeSettings({ add }), extra: (m, p, s, body) => {
    const cmd = board ? 'OT-Direct' : 'PIC';
    if (p.endsWith('/v2/health')) return { health: { otcommandinterface: cmd, otgwconnected: true, wifirssi: -60,
      remote_telemetry: { ask: false, optin: ref.optin, psram: true, id: '', state: ref.optin ? 'connected' : 'off' } } };
    if (board && p.endsWith('/v2/device/info')) return { device: { hostname: 'otgw', otdirectavailable: true, otcommandinterface: cmd, module_kind: 'flash-psram' } };
    if (m === 'POST' && p.endsWith('/v2/settings')) {
      const b = JSON.parse(body);
      if (fail && fail(b)) return { __status: 500 };
      if (b.name === 'remotetelemetry') ref.optin = b.value ? 1 : 0;
    }
    return undefined;
  } };
  const h = await startPage({ api: device(ref), asset: packAsset, width: 1280, height: 900, beforeScript: NO_PLACE_SERVICE });
  try { await fn(h, ref); assert.deepEqual(h.exceptions, [], 'no page exception'); } finally { await h.close(); }
}
const run = (name, opts, fn) => test(name, { skip, timeout: 120000 }, () => using(opts, fn));
const wait = async (h, sel, ms = 20000) => assert.ok(await h.until(`!!document.querySelector(${JSON.stringify(sel)})`, ms), 'on the page: ' + sel);
// as a user does it: the control has the focus when it is pressed
const press = async (h, sel) => assert.equal(await h.evalJs(`(function(){ var e = document.querySelector(${JSON.stringify(sel)}); if (!e) return false; e.focus(); e.click(); return true; })()`), true, 'press ' + sel);
const focus = (h) => h.evalJs(`(function(){ var a = document.activeElement; return !a || a === document.body ? 'body' : a.getAttribute('data-loc') || a.getAttribute('data-act') || a.id || a.tagName; })()`);
const sw = (h) => h.evalJs(`(function(){ var s = document.getElementById('rtelSwitch'); return s ? { checked: s.checked, disabled: s.disabled } : null; })()`);
async function typePlace(h) {
  await wait(h, '[data-loc="tab"][data-tab="type"]');
  await press(h, '[data-loc="tab"][data-tab="type"]');
  await h.evalJs(`[['locLat', '52.09'], ['locLon', '5.12']].forEach(function (x) { var e = document.getElementById(x[0]); e.value = x[1]; e.dispatchEvent(new Event('input', { bubbles: true })); })`);
  await press(h, '[data-loc="use-coords"]');
}
async function openSystem(h, sel, first = '1') {
  await wait(h, '.connsum', 40000);
  await h.evalJs(first);
  await h.evalJs(`document.querySelector('.seg[data-page="settings"]').click()`);
  await wait(h, '#setRail .rail-item[data-cat="system"]');
  await press(h, '#setRail .rail-item[data-cat="system"]');
  await wait(h, sel);
}

run('A1 a failed save: the focus is on Try again', { fail: (b) => /lat$/.test(b.name) }, async (h) => {
  await openSystem(h, '#setcard-location .loc-rowbtn');
  await press(h, '#setcard-location .loc-rowbtn');
  await typePlace(h);
  await wait(h, '#locDlg [data-loc="retry"]');
  assert.equal(await focus(h), 'retry');
});

run('A2 a failed opt-out: the focus is on Try again', { fail: (b) => b.name === 'ui_locationoptout' }, async (h) => {
  await openSystem(h, '#setcard-location .loc-rowbtn');
  await press(h, '#setcard-location .loc-rowbtn');
  await wait(h, '#locDlg [data-loc="optout"]');
  await press(h, '#locDlg [data-loc="optout"]');
  await wait(h, '#locDlg [data-loc="optout-yes"]');
  await press(h, '#locDlg [data-loc="optout-yes"]');
  await wait(h, '#locDlg [data-loc="retry"]');
  assert.equal(await focus(h), 'retry');
});

run('A3 a save in the setup wizard: the focus is on Continue', { onboarded: false, noPlace: true }, async (h) => {
  await wait(h, '#onbBack [data-act="begin"]', 40000);
  await press(h, '#onbBack [data-act="begin"]');
  await press(h, '#onbBack [data-act="to-mqtt"]');
  await wait(h, '#onbLocHost');
  await typePlace(h);
  await wait(h, '#onbLocHost .loc-ok');
  assert.ok(await h.until(`!document.querySelector('#onbBack [data-act="loc-next"]').disabled`, 5000), 'Continue is enabled');
  assert.equal(await focus(h), 'loc-next');
});

// Opens the consent dialog and waits until a health answer (every 15 s, plus up to 15 s offset) has redrawn the card behind it.
async function consentOverRedrawnCard(h) {
  await openSystem(h, '#rtelSwitch');
  await h.evalJs(`window.__pressed = document.getElementById('rtelSwitch'); 1`);
  await press(h, '#rtelSwitch');
  await wait(h, '#rtelBackdrop');
  assert.ok(await h.until(`!window.__pressed.isConnected && !!document.getElementById('rtelSwitch')`, 45000), 'the card was redrawn while the dialog was open');
  assert.equal(await h.evalJs(`!!document.getElementById('rtelBackdrop')`), true, 'the dialog is still open');
}

run('A4 Yes after the card was redrawn: the visible switch is on and disabled at once, and on when it is done', {}, async (h, ref) => {
  await consentOverRedrawnCard(h);
  // read in the same step as the click: no request can have been answered yet
  const now = await h.evalJs(`(function(){ document.getElementById('rtelConsentYes').click(); var s = document.getElementById('rtelSwitch'); return { checked: s.checked, disabled: s.disabled }; })()`);
  assert.deepEqual(now, { checked: true, disabled: true });
  assert.ok(await h.until(`(function(){ var s = document.getElementById('rtelSwitch'); return s && !s.disabled; })()`, 15000), 'usable again');
  assert.equal((await sw(h)).checked, true);
  assert.equal(ref.optin, 1, 'the choice reached the device');
});

run('A5 a refused Yes: the switch is off again, the card says why, and it can be pressed', { fail: (b) => b.name === 'remotetelemetry' }, async (h, ref) => {
  await consentOverRedrawnCard(h);
  await press(h, '#rtelConsentYes');
  await wait(h, '#setcard-rtel .sim-err');
  assert.deepEqual(await sw(h), { checked: false, disabled: false });
  assert.equal(ref.optin, 0);
});

const described = (h) => h.evalJs(`(function(){ var s = document.querySelector('.srow[data-key="boardmode"] select'), ids = (s.getAttribute('aria-describedby') || '').split(' ').filter(Boolean);
  return { missing: ids.filter(function (i) { return !document.getElementById(i); }), text: ids.map(function (i) { return (document.getElementById(i) || {}).textContent || ''; }).join(' | '), notice: !!document.querySelector('.board-banner') }; })()`);

run('A6 the board notice is part of the description of the Hardware board select', { board: { mode: 0 } }, async (h) => {
  await openSystem(h, '.srow[data-key="boardmode"] select');
  await wait(h, '.board-banner');
  const d = await described(h);
  assert.match(d.text, /applied after a reboot/, 'the hint is still there');
  assert.match(d.text, /no PIC answers/, 'the notice is in it');
  assert.deepEqual(d.missing, []);
});

run('A6 no notice: the description names nothing that is not on the page', { board: { mode: 4 } }, async (h) => {
  await openSystem(h, '.srow[data-key="boardmode"] select');
  const d = await described(h);
  assert.equal(d.notice, false);
  assert.ok(d.text.length > 0, 'the hint');
  assert.deepEqual(d.missing, []);
});

// The switch is off for the user while the choice is sent; then the answer comes in and the card is redrawn.
async function answered(h) {
  assert.equal((await sw(h)).disabled, true, 'the choice is being sent');
  await wait(h, '#rtelSwitch:not([disabled])', 15000);
  await h.evalJs(`new Promise(function (ok) { setTimeout(ok, 500); })`);
}
for (const [name, opts, on] of [['accepted', {}, true], ['refused', { fail: (b) => b.name === 'remotetelemetry' }, false]]) {
  run('F1 Yes ' + name + ': the focus is on the switch', opts, async (h) => {
    await openSystem(h, '#rtelSwitch');
    await h.evalJs(`window.__slow = true`);
    await press(h, '#rtelSwitch');
    await wait(h, '#rtelConsentYes');
    await press(h, '#rtelConsentYes');
    await answered(h);
    assert.deepEqual(await sw(h), { checked: on, disabled: false });
    assert.equal(await focus(h), 'rtelSwitch');
  });
}
run('F1 switched off: the focus is on the switch', { optin: 1 }, async (h, ref) => {
  await openSystem(h, '#rtelSwitch');
  assert.ok(await h.until(`document.getElementById('rtelSwitch').checked`, 40000), 'it is on');
  await h.evalJs(`window.__slow = true`);
  await press(h, '#rtelSwitch');
  await answered(h);
  assert.equal(ref.optin, 0);
  assert.equal(await focus(h), 'rtelSwitch');
});
run('F1 the user went to another control: the focus stays there', { optin: 1 }, async (h) => {
  await openSystem(h, '#rtelSwitch');
  assert.ok(await h.until(`document.getElementById('rtelSwitch').checked`, 40000), 'it is on');
  await h.evalJs(`window.__slow = true`);
  await press(h, '#rtelSwitch');
  await h.evalJs(`document.querySelector('#setcard-location .loc-rowbtn').focus()`);
  await answered(h);
  assert.equal(await h.evalJs(`document.activeElement.classList.contains('loc-rowbtn')`), true);
});

const onCardButton = async (h, what) => {
  await h.evalJs(`new Promise(function (ok) { setTimeout(ok, 500); })`);
  assert.equal(await h.evalJs(`document.activeElement === document.querySelector('#setcard-location .loc-rowbtn')`), true, what + ': the focus is on ' + await focus(h));
};
run('F2 Location card, saved: the focus is on the button of the card', {}, async (h) => {
  await openSystem(h, '#setcard-location .loc-rowbtn');
  await press(h, '#setcard-location .loc-rowbtn');
  await typePlace(h);
  assert.ok(await h.until(`!document.getElementById('locDlg')`, 15000), 'the dialog closes by itself');
  await onCardButton(h, 'saved');
});
run('F2 Location card, Cancel, and then the settings come in: the focus is on the button of the card', {}, async (h) => {
  await openSystem(h, '#setcard-location .loc-rowbtn', 'window.__slowSettings = true');
  await press(h, '#setcard-location .loc-rowbtn');
  await wait(h, '#locDlg [data-loc="later"]');
  await press(h, '#locDlg [data-loc="later"]');
  assert.ok(await h.until(`!document.getElementById('locDlg')`, 5000), 'closed');
  assert.equal(await h.evalJs(`!!window.__settingsIn`), false, 'the settings are still being read');
  assert.equal(await focus(h), 'locRowBtn', 'right after Cancel');
  await h.evalJs(`document.querySelector('#setcard-location .loc-rowbtn').__old = true`);
  assert.ok(await h.until(`!document.querySelector('#setcard-location .loc-rowbtn').__old`, 15000), 'the page was drawn again');
  await onCardButton(h, 'Cancel');
});
run('F2 Location card, opt-out: the focus is on the button of the card', {}, async (h) => {
  await openSystem(h, '#setcard-location .loc-rowbtn');
  await press(h, '#setcard-location .loc-rowbtn');
  await wait(h, '#locDlg [data-loc="optout"]');
  await press(h, '#locDlg [data-loc="optout"]');
  await wait(h, '#locDlg [data-loc="optout-yes"]');
  await press(h, '#locDlg [data-loc="optout-yes"]');
  assert.ok(await h.until(`!document.getElementById('locDlg')`, 15000), 'closed');
  await onCardButton(h, 'opt-out');
});
