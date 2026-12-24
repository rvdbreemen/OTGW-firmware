// TASK-3730: the boiler step of the SAT wizard and the two kW rows on the real page, against a fake device that records every
// settings write and answers sat/status like the firmware does.
//
// Run: node --test tests/webui/sat-boiler-power-page-3730.test.mjs   (SHOT_DIR=<dir> also writes screenshots)
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { startPage, CHROME } from './lib/page-harness.mjs';

const skip = !CHROME && 'no Chrome';
const f = (v) => ({ value: v, type: 'f' }), b = (v) => ({ value: v, type: 'b' }), i = (v) => ({ value: v, type: 'i' });
const STATUS = { boiler_capacity: 24, boiler_min_power: 0, power_max_kw: 35, power_max_source: 'boiler', power_min_kw: 8.75, power_min_source: 'boiler', power_max_boiler_kw: 35, power_min_boiler_kw: 8.75 };
const SET = { ui_onboarded: b(false), satenabled: b(false), sat_onboarded: b(false), ui_locationoptout: b(false), mqttenable: b(false), satsource: i(1), satsystem: i(0),
  satmanufacturer: i(0), satcoefficient: f(2), satweatherlat: f(52.1), satweatherlon: f(6.2), satboilercapacity: f(24), satboilerminpower: f(0) };

async function toBoiler(width, status = STATUS) {
  const h = await startPage({ width, api: (m, p) => {
    if (p.endsWith('/v2/settings')) return m === 'POST' ? {} : { settings: SET };
    if (p.endsWith('/v2/sat/status')) return status;
    return undefined; } });
  const act = async (attr, v) => { assert.ok(await h.until(`!!document.querySelector('[${attr}="${v}"]')`, 20000), v); await h.evalJs(`document.querySelector('[${attr}="${v}"]').click()`); };
  for (const a of ['begin', 'to-mqtt', 'loc-keep', 'finish', 'sat-yes']) await act('data-act', a);
  assert.ok(await h.until(`!!document.getElementById('satOnbBetaOk')`, 8000), 'SAT wizard open');
  await h.evalJs(`var c = document.getElementById('satOnbBetaOk'); c.checked = true; c.dispatchEvent(new Event('change', { bubbles: true }))`);
  for (const a of ['beta-ok', 'begin', 'to-mfr', 'to-boiler']) await act('data-sa', a);
  if (status.power_max_boiler_kw) assert.ok(await h.until(`/35\\.0/.test(document.getElementById('satOnbBack').textContent + ' ' + (document.getElementById('satOnbPmax') || {}).value)`, 8000), 'the step names what the boiler reports');
  else assert.ok(await h.until(`!!document.getElementById('satOnbPmax')`, 8000), 'the step is open');
  h.act = act;
  h.fill = async (w, v) => {
    if (await h.evalJs(`document.getElementById('satOnbP${w}Unk').checked`)) await h.evalJs(`document.getElementById('satOnbP${w}Unk').click()`);
    await h.evalJs(`var x = document.getElementById('satOnbP${w}'); x.value = '${v}'; x.dispatchEvent(new Event('input', { bubbles: true }))`);
  };
  h.boiler = () => h.log.filter((l) => l.startsWith('POST /api/v2/settings')).map((l) => JSON.parse(l.slice(l.indexOf('{')))).filter((w) => /^satboiler|^satenabled$/.test(w.name)).map((w) => [w.name, '' + w.value]);
  h.finish = async () => { for (const a of ['to-tuning', 'to-sources', 'finish', 'go']) { if (a === 'go') break; await act('data-sa', a); await h.sleep(150); }
    assert.ok(await h.until(`!!document.querySelector('#satOnbBack [data-sa="go"]')`, 8000), 'wizard done'); };
  return h;
}

// The boiler reports nothing: the fields are open.
const SILENT = { ...STATUS, power_max_kw: 24, power_max_source: 'estimate', power_min_kw: 4.8, power_min_source: 'estimate', power_max_boiler_kw: 0, power_min_boiler_kw: 0 };

test('wizard: the boiler reports both values: read-only, no box to tick, nothing written (TASK-3783)', { skip }, async () => {
  const h = await toBoiler(375);
  try {
    const seen = JSON.parse(await h.evalJs(`JSON.stringify(['max','min'].map(function (w) { var e = document.getElementById('satOnbP' + w); return [e.value, e.readOnly, !!document.getElementById('satOnbP' + w + 'Unk')]; }))`));
    assert.deepEqual(seen, [['35.0', true, false], ['8.8', true, false]]);
    assert.match(await h.evalJs(`document.getElementById('satOnbBack').innerText`), /Reported by your boiler\. SAT uses this value\./);
    if (process.env.SHOT_DIR && h.shot) await h.shot(process.env.SHOT_DIR + '/3783-wizard-reported-375.png');
    await h.finish();
    assert.deepEqual(h.boiler(), [['satenabled', 'true']]);
    assert.deepEqual(h.exceptions, []);
  } finally { await h.close(); }
});

test('wizard: both boxes left on "I do not know": the minimum is written as 20 % of 24 kW, never 0 (TASK-3783 AC6)', { skip }, async () => {
  const h = await toBoiler(375, SILENT);
  try {
    if (process.env.SHOT_DIR && h.shot) await h.shot(process.env.SHOT_DIR + '/3783-wizard-unknown-375.png');
    await h.finish();
    assert.deepEqual(h.boiler(), [['satboilerminpower', '4.8'], ['satenabled', 'true']]);
    assert.deepEqual(h.exceptions, []);
  } finally { await h.close(); }
});

test('wizard: a bad value closes Continue; good values are written once, with a point, before satenabled', { skip }, async () => {
  const h = await toBoiler(1280, SILENT);
  try {
    const off = () => h.evalJs(`document.getElementById('satOnbPwrGo').disabled`);
    await h.fill('max', '101'); assert.equal(await off(), true);
    await h.fill('max', '28'); await h.fill('min', '6,5'); assert.equal(await off(), false);
    if (process.env.SHOT_DIR && h.shot) await h.shot(process.env.SHOT_DIR + '/3783-wizard-typed-desktop.png');
    await h.finish();
    assert.deepEqual(h.boiler(), [['satboilercapacity', '28'], ['satboilerminpower', '6.5'], ['satenabled', 'true']]);
    assert.deepEqual(h.exceptions, []);
  } finally { await h.close(); }
});
