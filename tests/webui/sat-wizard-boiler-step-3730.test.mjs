// TASK-3730 (Robert 2026-12-23, before 2.0.0-rc2): the SAT setup wizard asks the boiler's maximum and minimum heat
// output in kW, each with "I don't know". When the boiler reports them itself (MsgID 15, sat/status boiler_max_source /
// boiler_limits_source = "id15") the step shows them read-only and the wizard writes neither setting: the firmware uses
// the boiler's own values first. Otherwise the user's values are checked (max 1..100, 0 < min < max) and written at
// Finish; "I don't know" for the minimum writes 0 (the firmware then assumes 20 % of the maximum).
// Real v2.html/v2.js in headless Chrome against a fake device that records every settings write.
// OTGW_DATA_DIR=<older data dir> runs it against the old wizard (red: there is no boiler step).
// SHOT_DIR=<dir> saves a screenshot of the step in both cases.
//
// Run: node --test tests/webui/sat-wizard-boiler-step-3730.test.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import path from 'node:path';
import { startPage, CHROME } from './lib/page-harness.mjs';

const b = (v) => ({ value: v, type: 'b' });
const f = (v) => ({ value: v, type: 'f' });
const SETTINGS = { ui_onboarded: b(true), satenabled: b(true), sat_onboarded: b(true), ui_locationoptout: b(true), mqttenable: b(false),
  satsource: { value: 1, type: 'i' }, satsystem: { value: 0, type: 'i' }, satmanufacturer: { value: 0, type: 'i' }, satcoefficient: f(2),
  satboilercapacity: f(24), satboilerminkw: f(0), satweatherlat: f(52.1), satweatherlon: f(6.2) };
const SAT = { enabled: true, active: true, fallback_active: false, target_temp: 20.5, room_temp: 20.1, outside_temp: 8.2,
  heating_source: 1, heating_source_detected: 1 };
const ID15 = Object.assign({}, SAT, { boiler_max_source: 'id15', boiler_limits_source: 'id15', boiler_pmax_kw: 28, boiler_pmin_kw: 5.6 });
const NO_ID15 = Object.assign({}, SAT, { boiler_max_source: 'user', boiler_limits_source: 'estimate', boiler_pmax_kw: 24, boiler_pmin_kw: 4.8 });

const writes = (h) => h.log.filter((l) => l.startsWith('POST /api/v2/settings')).map((l) => JSON.parse(l.slice(l.indexOf('{'))));
const wrote = (h, name) => writes(h).filter((w) => w.name === name);
const sa = (h, a) => h.evalJs(`document.querySelector('#satOnbBack [data-sa="${a}"]').click()`);
const text = (h) => h.evalJs(`document.getElementById('satOnbBack').textContent`);
const setVal = (h, id, v) => h.evalJs(`(function(){ var e = document.getElementById('${id}'); e.value = '${v}'; e.dispatchEvent(new Event('input', { bubbles: true })); })()`);

async function toBoilerStep(status) {
  const h = await startPage({ api: (m, p) => {
    if (p.endsWith('/v2/settings')) return m === 'POST' ? {} : { settings: Object.assign({}, SETTINGS) };
    if (p.endsWith('/v2/sat/status')) return status;
    return undefined; } });
  try {
  await h.until(`!!document.querySelector('.seg[data-page="sat"]')`, 20000);
  await h.evalJs(`document.querySelector('.seg[data-page="sat"]').click()`);
  assert.ok(await h.until(`(function(){ if (document.getElementById('satOnbBack')) return true;
    var b = document.getElementById('satRerunSetup'); if (b) b.click(); return !!document.getElementById('satOnbBack'); })()`, 15000),
    'the setup wizard opens from Re-run setup');
  for (const a of ['begin', 'to-mfr', 'to-boiler']) {
    assert.ok(await h.until(`!!document.querySelector('#satOnbBack [data-sa="${a}"]')`, 8000), 'wizard button ' + a);
    await sa(h, a);
  }
  } catch (e) { await h.close(); throw e; }   // a failed step must not leave Chrome running (the run would hang)
  return h;
}

async function shot(h, name) {
  if (!process.env.SHOT_DIR) return;
  await h.shot(path.join(process.env.SHOT_DIR, name));
}

async function finish(h) {
  await sa(h, 'to-tuning');
  assert.ok(await h.until(`!!document.querySelector('#satOnbBack [data-sa="to-sources"]')`, 8000), 'tuning step');
  await sa(h, 'to-sources');
  assert.ok(await h.until(`!!document.querySelector('#satOnbBack [data-sa="finish"]')`, 8000), 'sources step');
  await sa(h, 'finish');
  assert.ok(await h.until(`!!document.querySelector('#satOnbBack [data-sa="go"]')`, 8000), 'wizard done');
}

test('SAT wizard boiler step (TASK-3730)', { skip: !CHROME && 'no Chrome' }, async (t) => {
  await t.test('boiler reports MsgID 15: values read-only, nothing written for them', async () => {
    const h = await toBoilerStep(ID15);
    try {
      assert.ok(await h.until(`/28\\.0 kW/.test(document.getElementById('satOnbBack').textContent)`, 8000), 'max from the boiler: ' + await text(h));
      assert.match(await text(h), /5\.6 kW/);
      assert.match(await text(h), /reported by your boiler/);
      assert.equal(await h.evalJs(`!!document.getElementById('satOnbPmax') || !!document.getElementById('satOnbPmin')`), false, 'no input fields');
      await shot(h, 'boiler-step-id15.png');
      await finish(h);
      assert.deepEqual(wrote(h, 'satboilercapacity'), []);
      assert.deepEqual(wrote(h, 'satboilerminkw'), []);
      assert.equal(wrote(h, 'satenabled').length, 1);
    } finally { await h.close(); }
  });

  await t.test('no MsgID 15: kW fields, "I don\'t know", validation, written at Finish', async () => {
    const h = await toBoilerStep(NO_ID15);
    try {
      assert.ok(await h.until(`!!document.getElementById('satOnbPmax')`, 8000), 'max input');
      assert.equal(await h.evalJs(`document.getElementById('satOnbPmax').value`), '24');
      assert.equal(await h.evalJs(`document.getElementById('satOnbPmin').disabled`), true, 'minimum 0 = unknown, field off');
      assert.match(await text(h), /20 % of the maximum/);
      await shot(h, 'boiler-step-manual.png');
      // out of range maximum: stays on the step with a message
      await setVal(h, 'satOnbPmax', '150');
      await sa(h, 'to-tuning');
      assert.ok(await h.until(`!!document.querySelector('#satOnbBack [role="alert"]')`, 4000), 'error shown');
      assert.ok(await h.evalJs(`!!document.getElementById('satOnbPmax')`), 'still on the boiler step');
      // a minimum above the maximum is refused too
      await setVal(h, 'satOnbPmax', '18');
      await sa(h, 'unk-min');
      assert.equal(await h.evalJs(`document.getElementById('satOnbPmin').disabled`), false, 'minimum field on');
      await setVal(h, 'satOnbPmin', '20');
      await sa(h, 'to-tuning');
      assert.ok(await h.evalJs(`!!document.querySelector('#satOnbBack [role="alert"]') && !!document.getElementById('satOnbPmin')`), 'min > max refused');
      await setVal(h, 'satOnbPmin', '3.6');
      await finish(h);
      assert.deepEqual(wrote(h, 'satboilercapacity').map((w) => '' + w.value), ['18']);
      assert.deepEqual(wrote(h, 'satboilerminkw').map((w) => '' + w.value), ['3.6']);
    } finally { await h.close(); }
  });

  await t.test('no MsgID 15, minimum unknown: writes 0, keeps the maximum', async () => {
    const h = await toBoilerStep(NO_ID15);
    try {
      assert.ok(await h.until(`!!document.getElementById('satOnbPmax')`, 8000), 'max input');
      await setVal(h, 'satOnbPmax', '12');
      await finish(h);
      assert.deepEqual(wrote(h, 'satboilercapacity').map((w) => '' + w.value), ['12']);
      assert.deepEqual(wrote(h, 'satboilerminkw').map((w) => '' + w.value), ['0']);
    } finally { await h.close(); }
  });
});
