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

async function toBoiler(width) {
  const h = await startPage({ width, api: (m, p) => {
    if (p.endsWith('/v2/settings')) return m === 'POST' ? {} : { settings: SET };
    if (p.endsWith('/v2/sat/status')) return STATUS;
    return undefined; } });
  const act = async (attr, v) => { assert.ok(await h.until(`!!document.querySelector('[${attr}="${v}"]')`, 20000), v); await h.evalJs(`document.querySelector('[${attr}="${v}"]').click()`); };
  for (const a of ['begin', 'to-mqtt', 'loc-keep', 'finish', 'sat-yes']) await act('data-act', a);
  assert.ok(await h.until(`!!document.getElementById('satOnbBetaOk')`, 8000), 'SAT wizard open');
  await h.evalJs(`var c = document.getElementById('satOnbBetaOk'); c.checked = true; c.dispatchEvent(new Event('change', { bubbles: true }))`);
  for (const a of ['beta-ok', 'begin', 'to-mfr', 'to-boiler']) await act('data-sa', a);
  assert.ok(await h.until(`/35\\.0/.test(document.getElementById('satOnbBack').textContent)`, 8000), 'the step names what the boiler reports');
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

test('wizard: both boxes left on "I do not know" write no boiler value', { skip }, async () => {
  const h = await toBoiler(375);
  try {
    if (process.env.SHOT_DIR && h.shot) await h.shot(process.env.SHOT_DIR + '/3730-wizard-375.png');
    await h.finish();
    assert.deepEqual(h.boiler(), [['satenabled', 'true']]);
    assert.deepEqual(h.exceptions, []);
  } finally { await h.close(); }
});

test('wizard: a bad value closes Continue; good values are written once, with a point, before satenabled', { skip }, async () => {
  const h = await toBoiler(1280);
  try {
    const off = () => h.evalJs(`document.getElementById('satOnbPwrGo').disabled`);
    await h.fill('max', '101'); assert.equal(await off(), true);
    await h.fill('max', '28'); await h.fill('min', '6,5'); assert.equal(await off(), false);
    if (process.env.SHOT_DIR && h.shot) await h.shot(process.env.SHOT_DIR + '/3730-wizard-desktop.png');
    await h.finish();
    assert.deepEqual(h.boiler(), [['satboilercapacity', '28'], ['satboilerminpower', '6.5'], ['satenabled', 'true']]);
    assert.deepEqual(h.exceptions, []);
  } finally { await h.close(); }
});
