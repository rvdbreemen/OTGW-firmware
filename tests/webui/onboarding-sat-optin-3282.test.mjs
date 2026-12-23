// TASK-3282 (Robert 2026-12-05: "SAT moet een opt-in optie zijn."): the first-run wizard ends with one neutral question whether to turn SAT on.
// No, Enter, Escape: nothing is written for SAT. Yes: the first-run answers are saved and the existing SAT setup wizard runs; satenabled is written
// only by that wizard's own Finish, so cancelling it leaves SAT off. A unit that is already onboarded, or has SAT on, is never asked.
// Real v2.html/v2.js in headless Chrome against a fake device that records every settings write.
//
// Run: node --test tests/webui/onboarding-sat-optin-3282.test.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { startPage, CHROME } from './lib/page-harness.mjs';

const b = (v) => ({ value: v, type: 'b' });
const FRESH = { ui_onboarded: b(false), satenabled: b(false), sat_onboarded: b(false), ui_locationoptout: b(false), mqttenable: b(false),
  satsource: { value: 1, type: 'i' }, satsystem: { value: 0, type: 'i' }, satmanufacturer: { value: 0, type: 'i' }, satcoefficient: { value: 2, type: 'f' },
  satweatherlat: { value: 52.1, type: 'f' }, satweatherlon: { value: 6.2, type: 'f' } };
const writes = (h) => h.log.filter((l) => l.startsWith('POST /api/v2/settings')).map((l) => JSON.parse(l.slice(l.indexOf('{'))));
const wrote = (h, name) => writes(h).filter((w) => w.name === name);
const click = (h, attr, v) => h.evalJs(`document.querySelector('[${attr}="${v}"]').click()`);
const key = async (h, k) => { for (const type of ['keyDown', 'keyUp']) await h.send('Input.dispatchKeyEvent', { type, key: k, code: k, windowsVirtualKeyCode: k === 'Enter' ? 13 : 27, text: type === 'keyDown' && k === 'Enter' ? '\r' : undefined }); };

const SCREEN = `(function(){ var bk = document.getElementById('onbBack'); return bk ? (bk.querySelector('[data-act="sat-no"]') ? 'sat' : bk.querySelector('[data-act="go"]') ? 'done' : 'other') : (document.getElementById('satOnbBack') ? 'satwizard' : 'none'); })()`;

async function toSatScreen(settings, expectSat = true) {
  const h = await startPage({ api: (m, p) => {
    if (p.endsWith('/v2/settings')) return m === 'POST' ? {} : { settings: Object.assign({}, FRESH, settings || {}) };
    return undefined; } });
  assert.ok(await h.until(`!!document.getElementById('onbBack')`, 20000), 'first-run wizard open');
  await click(h, 'data-act', 'begin'); await click(h, 'data-act', 'to-mqtt');
  assert.ok(await h.until(`!!document.querySelector('[data-act="loc-keep"]')`, 8000), 'the location step asks to confirm the known place (TASK-3342 AC6)');
  await click(h, 'data-act', 'loc-keep'); await click(h, 'data-act', 'finish');
  if (expectSat) assert.ok(await h.until(`${SCREEN} === 'sat'`, 8000), 'the SAT question is shown');   // else the No/Enter/Escape cases would pass on a wizard without the question
  return h;
}

test('first-run wizard: SAT is an opt-in question', { skip: !CHROME && 'no Chrome' }, async (t) => {
  await t.test('the question is the last step, neutral, nothing chosen, focus on No', async () => {
    const h = await toSatScreen();
    try {
      assert.equal(await h.evalJs(SCREEN), 'sat');
      const st = JSON.parse(await h.evalJs(`(function(){ var n = document.querySelector('[data-act="sat-no"]'), y = document.querySelector('[data-act="sat-yes"]');
        return JSON.stringify({ same: n.getAttribute('style').replace(/flex[^;]*;?/,'') === y.getAttribute('style').replace(/flex[^;]*;?/,''), focus: document.activeElement === n,
          checked: !!document.querySelector('#onbBack [aria-checked="true"], #onbBack input:checked'), text: document.getElementById('onbBack').textContent }); })()`));
      assert.equal(st.same, true, 'Yes and No look the same'); assert.equal(st.focus, true, 'focus on No');
      assert.equal(st.checked, false, 'nothing preselected');
      assert.doesNotMatch(st.text, /recommend|best|should/i, 'no nudge');
      assert.deepEqual(wrote(h, 'satenabled'), [], 'nothing written for SAT yet'); assert.deepEqual(wrote(h, 'ui_onboarded'), [], 'first-run answers are saved at the answer, not before');
    } finally { await h.close(); }
  });
  for (const [name, act] of [['No button', (h) => click(h, 'data-act', 'sat-no')], ['Enter', (h) => key(h, 'Enter')], ['Escape', (h) => key(h, 'Escape')]]) {
    await t.test(`${name}: first run saved, SAT untouched`, async () => {
      const h = await toSatScreen();
      try {
        await act(h);
        assert.ok(await h.until(`${SCREEN} === 'done'`, 8000), 'wizard reaches Done');
        assert.equal(wrote(h, 'ui_onboarded').length, 1, 'first run saved'); assert.deepEqual(wrote(h, 'satenabled'), []); assert.deepEqual(wrote(h, 'sat_onboarded'), []);
        assert.equal(await h.evalJs(`!!document.getElementById('satOnbBack')`), false, 'no SAT wizard');
      } finally { await h.close(); }
    });
  }
  await t.test('Yes then the SAT wizard completed: satenabled written only at its Finish', async () => {
    const h = await toSatScreen();
    try {
      await click(h, 'data-act', 'sat-yes');
      assert.ok(await h.until(`${SCREEN} === 'satwizard'`, 8000), 'SAT wizard opens');
      assert.equal(wrote(h, 'ui_onboarded').length, 1, 'first run saved'); assert.deepEqual(wrote(h, 'satenabled'), [], 'not enabled by the Yes');
      await h.evalJs(`var c = document.getElementById('satOnbBetaOk'); c.checked = true; c.dispatchEvent(new Event('change', { bubbles: true }))`);
      for (const a of ['beta-ok', 'begin', 'to-mfr', 'to-boiler', 'to-tuning', 'to-sources']) { await click(h, 'data-sa', a); await h.sleep(150); }
      assert.deepEqual(wrote(h, 'satenabled'), [], 'still off before Finish');
      await click(h, 'data-sa', 'finish');
      assert.ok(await h.until(`document.querySelector('#satOnbBack [data-sa="go"]') !== null`, 8000), 'wizard done');
      assert.equal(wrote(h, 'satenabled').length, 1, 'enabled once, at Finish'); assert.equal(wrote(h, 'satenabled')[0].value, true);
      assert.equal(wrote(h, 'sat_onboarded').length, 1);
    } finally { await h.close(); }
  });
  await t.test('Yes then the SAT wizard cancelled: SAT stays off', async () => {
    const h = await toSatScreen();
    try {
      await click(h, 'data-act', 'sat-yes');
      assert.ok(await h.until(`${SCREEN} === 'satwizard'`, 8000));
      await h.evalJs(`var c = document.getElementById('satOnbBetaOk'); c.checked = true; c.dispatchEvent(new Event('change', { bubbles: true }))`);
      await click(h, 'data-sa', 'beta-ok'); await h.sleep(150); await click(h, 'data-sa', 'notnow'); await h.sleep(300);
      assert.equal(await h.evalJs(`!!document.getElementById('satOnbBack')`), false, 'wizard closed');
      assert.deepEqual(wrote(h, 'satenabled'), [], 'SAT off'); assert.deepEqual(wrote(h, 'sat_onboarded'), []);
    } finally { await h.close(); }
  });
  await t.test('already onboarded unit: no wizard, no question, nothing written', async () => {
    const h = await startPage({ api: (m, p) => p.endsWith('/v2/settings') ? (m === 'POST' ? {} : { settings: Object.assign({}, FRESH, { ui_onboarded: b(true) }) }) : undefined });
    try {
      assert.ok(await h.until(`!!document.querySelector('.connsum')`, 20000)); await h.sleep(2500);
      assert.equal(await h.evalJs(`!!document.getElementById('onbBack') || !!document.getElementById('satOnbBack')`), false);
      assert.deepEqual(writes(h), [], 'nothing written at load');
    } finally { await h.close(); }
  });
  await t.test('first run on a unit with SAT already on: not asked', async () => {
    const h = await toSatScreen({ satenabled: b(true), sat_onboarded: b(true) }, false);
    try {
      assert.ok(await h.until(`${SCREEN} === 'done'`, 8000), 'goes straight to Done');
      assert.deepEqual(wrote(h, 'satenabled'), []);
    } finally { await h.close(); }
  });
});
