// TASK-3861 (N1 + N2 of the UX check on 2.0.0-beta.883):
//   N1  the SAT beta notice follows the language: after a language change, when a pack arrives late, and a notice
//       that was closed stays closed.
//   N2  the "Enable simulation" question opens with the focus on No, and after it closes the focus is back on the
//       control that had it before.
//
// Real v2.html/v2.js in headless Chrome against a fake device. Point OTGW_DATA_DIR at an older copy of data/ to see it red.
//
// Run: node --test tests/webui/sat-beta-notice-language-sim-3861.test.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { startPage, CHROME } from './lib/page-harness.mjs';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.join(HERE, '..', '..');
const skip = !CHROME && 'no Chrome';
const b = (v) => ({ value: v, type: 'b' });
const NL = JSON.parse(fs.readFileSync(path.join(ROOT, 'i18n', 'nl.json'), 'utf8'));
const NL_NOTICE = NL.tools.sat_beta_head + ' ' + NL.tools.sat_beta_body;

const STATUS = {
  enabled: false, active: true, safety_tripped: false, window_open: false, summer_active: false,
  control_mode: 1, room_temp: 20.9, target_temp: 21.0, final_setpoint: 32.0, heating_curve: 30.0,
  pid_output: 2.0, error: 0.1, flame: false, boiler_status: 'idle',
  dhw_enabled: true, dhw_enable: true, dhw_setpoint: 50, cycle_mode: 'continuous',
};
const SETTINGS = {
  satenabled: b(false), sat_onboarded: b(true), ui_onboarded: b(true), sat_onboarded2: b(true),
  satsystem: { value: 0, type: 'i' }, satmanufacturer: { value: 0, type: 'i' }, satsimulation: b(false),
  mqttenable: b(false), remotetelemetryasked: b(true), statisticsasked: b(true),
};
const DEVINFO = { device: { otcommandinterface: 'PIC', otgwsimulation: false, boilerconnected: false, thermostatconnected: false,
  otgwconnected: false, fwversion: '2.0.0-beta.1', hostname: 'otgw' } };

const steep = (p, q, s) => {
  const m = /^\/i18n\/([a-z]+)\.json$/.exec(p);
  if (!m) return false;
  const f = path.join(ROOT, 'i18n', m[1] + '.json');
  if (!fs.existsSync(f)) { s.writeHead(404); s.end('nf'); return true; }
  s.writeHead(200, { 'content-type': 'application/json' }); s.end(fs.readFileSync(f));
  return true;
};

// packDelay: ms before /i18n/<lang>.json is answered (a pack that arrives late)
async function open({ packDelay = {} } = {}) {
  const asset = (p, q, s) => {
    const m = /^\/i18n\/([a-z]+)\.json$/.exec(p);
    if (m && packDelay[m[1]] !== undefined) {
      const d = packDelay[m[1]];
      setTimeout(() => { const f = path.join(ROOT, 'i18n', m[1] + '.json'); s.writeHead(200, { 'content-type': 'application/json' }); s.end(fs.existsSync(f) ? fs.readFileSync(f) : '{}'); }, d);
      return true;
    }
    return steep(p, q, s);
  };
  const h = await startPage({
    api: (m, p) => {
      if (p.endsWith('/v2/sat/status')) return STATUS;
      if (p.endsWith('/v2/device/info')) return DEVINFO;
      if (p.endsWith('/v2/settings')) return m === 'POST' ? { status: 'ok' } : { settings: SETTINGS };
      return undefined;
    },
    asset,
    beforeScript: `try { localStorage.removeItem('otgw.lang'); localStorage.removeItem('otgw-sim-prompted'); sessionStorage.removeItem('otgw-v2-satbeta-dismissed'); } catch (e) {}`,
    width: 1280, height: 900,
  });
  return h;
}
const NOTICE = `(function(){ var b = document.getElementById('satBetaNotice'), tx = document.getElementById('satBetaNoticeText');
  return b && tx ? { shown: b.style.display !== 'none' && getComputedStyle(b).display !== 'none', text: tx.textContent } : null; })()`;

test('N1: the beta notice follows the language, a late pack and a closed notice', { skip, timeout: 120000 }, async () => {
  const h = await open({ packDelay: { nl: 1200 } });
  try {
    assert.ok(await h.until(`!!document.querySelector('.connsum')`, 20000), 'page started');
    await h.evalJs(`document.querySelector('.seg[data-page="sat"]').click()`);
    assert.ok(await h.until(`(${NOTICE} || {}).shown === true`, 20000), 'beta notice shown on the SAT page');
    const en = await h.evalJs(NOTICE);
    assert.ok(en.text && en.text !== NL_NOTICE, 'notice text in English');

    // N1 after a language change: the pack arrives late (1.2 s), the notice text turns Dutch with it
    await h.evalJs(`document.querySelector('details.lang-menu a[lang="nl"]').click()`);
    assert.ok(await h.until(`(${NOTICE} || {}).text === ${JSON.stringify(NL_NOTICE)}`, 8000), `late pack: the beta notice is in the new language (${JSON.stringify(await h.evalJs(NOTICE))})`);
    assert.equal((await h.evalJs(NOTICE)).shown, true, 'notice still shown after the language change');

    // N1 closed stays closed: Dismiss, then switch language again
    await h.evalJs(`document.getElementById('satBetaNoticeClose').click()`);
    assert.equal((await h.evalJs(NOTICE)).shown, false, 'dismissed');
    await h.evalJs(`document.querySelector('details.lang-menu a[lang="en"]').click()`);
    await h.sleep(1200);
    assert.equal((await h.evalJs(NOTICE)).shown, false, 'a closed notice stays closed after a language change');
    assert.deepEqual(h.exceptions, [], 'no page exception');
  } finally { await h.close(); }
});

test('N2: the simulation question opens on No and gives the keyboard back', { skip, timeout: 120000 }, async () => {
  const h = await open();
  try {
    assert.ok(await h.until(`!!document.querySelector('.connsum')`, 20000), 'page started');
    // a control of the page has the focus before the question appears
    await h.evalJs(`document.querySelector('.seg[data-page="monitor"]').focus()`);
    const before = await h.evalJs(`(function(){ var a = document.activeElement; return a ? (a.getAttribute('data-page') ? 'seg:' + a.getAttribute('data-page') : a.tagName) : ''; })()`);
    assert.equal(before, 'seg:monitor', 'a page control has the focus before the question');
    assert.ok(await h.until(`!!document.querySelector('#simBackdrop .sim-modal')`, 25000), 'the simulation question opens');
    const openFocus = await h.evalJs(`(function(){ var b = document.querySelectorAll('#simBackdrop .acts button'), a = document.activeElement;
      return { onNo: a === b[0], no: b[0].textContent, yes: b[1].textContent }; })()`);
    assert.equal(openFocus.onNo, true, `the focus is on No when the question opens (${JSON.stringify(openFocus)})`);
    // Enter on No closes it and the keyboard goes back to the control that had it
    for (const type of ['keyDown', 'keyUp']) await h.send('Input.dispatchKeyEvent', { type, key: 'Enter', code: 'Enter', windowsVirtualKeyCode: 13, text: type === 'keyDown' ? '\r' : undefined });
    assert.ok(await h.until(`!document.getElementById('simBackdrop')`, 5000), 'the question closed');
    const after = await h.evalJs(`(function(){ var a = document.activeElement; return a ? (a.getAttribute('data-page') ? 'seg:' + a.getAttribute('data-page') : a.tagName) : ''; })()`);
    assert.equal(after, 'seg:monitor', `the focus is back on the control that had it (${after})`);
    assert.deepEqual(h.exceptions, [], 'no page exception');
  } finally { await h.close(); }
});
