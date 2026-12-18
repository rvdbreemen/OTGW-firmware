// TASK-3414: the max flow setpoint (satmaxsetpoint) keeps both editors, the slider on the SAT page and the row in SAT Settings >
// System & boiler > Boiler data (Robert, question 16 of 23, 'A: beide houden'). Two things were wrong:
//   1. After a slider POST only the SAT status page was refreshed, not the settings model behind the row: the row kept the old value,
//      and typing that old value counted as unchanged (markDirty compares with setData) so the save did nothing.
//   2. The row hint said '0 = not chosen, default 62 / 50 underfloor'; the device accepts 0 or 20 to 80 and ignores 1 to 19, so the
//      hint now only states the accepted values (and no text may call 0 a reset: SAT sends no SH= for 0, the boiler keeps its value).
//
// Part 1 reads the hint of the row in the English pack (v2.js) and in nl, de and el (i18n/*.json). Part 2 runs the real v2.html and
// v2.js in headless Chrome against a fake device (synthetic data).
//
// Run: node --test tests/webui/sat-max-setpoint-3414.test.mjs
// Old-vs-fix: OTGW_DATA_DIR=<an older copy of data/> shows part 2 red; OTGW_V2_JS=<an older v2.js> shows part 1 red.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { startPage, CHROME } from './lib/page-harness.mjs';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.join(HERE, '..', '..');
const V2JS = process.env.OTGW_V2_JS || path.join(ROOT, 'src', 'OTGW-firmware', 'data', 'v2.js');
const SRC = fs.readFileSync(V2JS, 'utf8');
const skip = !CHROME && 'no Chrome';

// ---- part 1: the hint says which values the device accepts, and nothing else
const packHint = (lang) => JSON.parse(fs.readFileSync(path.join(ROOT, 'i18n', lang + '.json'), 'utf8')).settings.hint.satmaxsetpoint;
const packHelp = (lang) => JSON.parse(fs.readFileSync(path.join(ROOT, 'i18n', lang + '.json'), 'utf8')).settings.help.satmaxsetpoint;
const enMeta = (SRC.match(/satmaxsetpoint:\s+\{ cat: 'sat', label: 'Max flow setpoint', hint: '([^']*)'/) || [])[1];
const enPack = (SRC.match(/"satmaxsetpoint": "(°C[^"]*)"/) || [])[1];
const HINTS = { 'en (SET_META)': [enMeta, /\b0 or 20 to 80\b/], 'en (pack)': [enPack, /\b0 or 20 to 80\b/], nl: [packHint('nl'), /\b0 of 20 tot 80\b/],
  de: [packHint('de'), /\b0 oder 20 bis 80\b/], el: [packHint('el'), /\b0 ή 20 έως 80\b/] };

for (const [name, [text, re]] of Object.entries(HINTS)) {
  test('hint ' + name + ': states the accepted values 0 or 20 to 80', () => {
    assert.ok(text, 'the hint exists');
    assert.match(text, re, text);
    assert.ok(text.startsWith('°C'), 'keeps the unit: ' + text);
  });
  test('hint ' + name + ': only accepted values, no default and no word for a reset', () => {
    assert.doesNotMatch(text, /default|standaard|standard|προεπιλογ|not chosen|niet gekozen|nicht gewählt|δεν έχει επιλεγεί|reset|herstel|zurück|επαναφορ/i, text);
    assert.ok(!text.includes('='), 'no "0 = ..." explanation: ' + text);
  });
}
test('the help texts of the packs do not call 0 a reset of the boiler value either', () => {
  for (const lang of ['nl', 'de', 'el', 'it']) assert.doesNotMatch(packHelp(lang), /reset|resetten|zurücksetz|επαναφορ/i, lang + ': ' + packHelp(lang));
});

// ---- part 2: the row follows the slider
const BASE = { satenabled: { value: 'true', type: 'b' }, satsource: { value: 1, type: 'i' }, satsystem: { value: 0, type: 'i' }, satroomsource: { value: 0, type: 'i' },
  satweatherlat: { value: 52.09, type: 'f' }, satweatherlon: { value: 5.12, type: 'f' }, satthermalcoeff: { value: '0.42', type: 'f' },
  satminpressure: { value: '1', type: 'f' }, satboilerratedkw: { value: '24', type: 'i' } };   // two more rows in the same card, for the unsaved-edit test
const rowSel = '#satSetL4 .srow[data-key="satmaxsetpoint"]';
function fakeDevice(start) {
  const dev = { stored: start, posts: [], settingsGets: 0 };
  dev.api = (m, p, s, body) => {
    if (p.endsWith('/v2/settings') && m === 'GET') { dev.settingsGets++; return { settings: Object.assign({}, BASE, { satmaxsetpoint: { value: dev.stored, type: 'i' } }) }; }
    if (p.endsWith('/v2/sat/status')) return { enabled: true, active: true, boiler_status: 'idle', target_temp: 20, room_temp: 19.5, max_setpoint_user: dev.stored, max_setpoint_system: dev.stored || 62 };
    if (p.endsWith('/v2/sat/settings/max_setpoint') && m === 'POST') { dev.posts.push(body); dev.stored = Number(body); return { ok: true }; }
    return undefined;
  };
  return dev;
}
async function openRow(h) {
  await h.evalJs(`document.querySelector('.seg[data-page="sat"]').click()`);
  assert.ok(await h.until(`!!document.querySelector('#satSetL4 .srow')`, 15000), 'settings rendered');
  await h.evalJs(`document.querySelector('.satview-btn[data-sv="settings"]').click()`);
  await h.evalJs(`document.querySelector('#satSetRail .rail-item[data-topic="system"]').click()`);
  assert.ok(await h.until(`!!document.querySelector('${rowSel} input')`, 10000), 'the max flow setpoint row is shown');
}
const rowValue = (h) => h.evalJs(`document.querySelector('${rowSel} input').value`);
const typeInRow = (h, v) => h.evalJs(`(function(){ var i = document.querySelector('${rowSel} input'); i.value = '${v}'; i.dispatchEvent(new Event('input', { bubbles: true })); i.dispatchEvent(new Event('change', { bubbles: true })); return document.querySelector('${rowSel}').classList.contains('dirty'); })()`);
const moveSlider = (h, v) => h.evalJs(`(function(){ var s = document.getElementById('satMaxSlider'); s.value = '${v}'; s.dispatchEvent(new Event('input', { bubbles: true })); s.dispatchEvent(new Event('change', { bubbles: true })); })()`);

test('the row shows the hint in the English page', { skip, timeout: 90000 }, async () => {
  const dev = fakeDevice(48), h = await startPage({ api: dev.api });
  try {
    await openRow(h);
    const hint = await h.evalJs(`(function(){ var r = document.querySelector('${rowSel}'); var n = r.querySelector('.hint, .shint, small'); return n ? n.textContent : r.textContent; })()`);
    assert.match(hint, /0 or 20 to 80/, 'hint on the row: ' + hint);
    assert.doesNotMatch(hint, /reset|default|not chosen/i, hint);
    assert.equal(await h.evalJs(`!!document.getElementById('satMaxSlider')`), true, 'the slider on the SAT page stays');
  } finally { await h.close(); }
});

test('after the slider POST the row shows the value just set; the old value is a real change, the new one is unchanged', { skip, timeout: 90000 }, async () => {
  const dev = fakeDevice(48), h = await startPage({ api: dev.api });
  try {
    await openRow(h);
    assert.equal(await rowValue(h), '48', 'the row starts at the stored value');
    await moveSlider(h, 60);
    assert.ok(await h.until(`document.querySelector('${rowSel} input').value === '60'`, 12000),
      'the row follows the slider (stale row: ' + (await rowValue(h)) + ', posts ' + JSON.stringify(dev.posts) + ', settings GETs ' + dev.settingsGets + ')');
    assert.deepEqual(dev.posts, ['60'], 'one POST with the slider value');
    assert.equal(await typeInRow(h, 60), false, 'typing the value that is stored counts as unchanged');
    assert.equal(await typeInRow(h, 48), true, 'typing the old value is a real change: the device holds 60');
  } finally { await h.close(); }
});

test('an unsaved edit in another row survives the refresh after the slider POST', { skip, timeout: 90000 }, async () => {
  const dev = fakeDevice(48), h = await startPage({ api: dev.api });
  try {
    await openRow(h);
    await h.evalJs(`(function(){ var i = document.querySelector('#satSetL4 .srow[data-key="satminpressure"] input') || document.querySelector('#satSetL4 .srow[data-key="satboilerratedkw"] input'); if (!i) return; i.value = '7'; i.dispatchEvent(new Event('input', { bubbles: true })); i.dispatchEvent(new Event('change', { bubbles: true })); })()`);
    const dirtyBefore = await h.evalJs(`document.querySelectorAll('#satSetL4 .srow.dirty').length`);
    assert.ok(dirtyBefore >= 1, 'the premise holds: one row is edited and unsaved');
    await moveSlider(h, 55);
    assert.ok(await h.until(`document.querySelector('${rowSel} input').value === '55'`, 12000), 'row follows: ' + (await rowValue(h)));
    assert.equal(await h.evalJs(`document.querySelectorAll('#satSetL4 .srow.dirty').length`), dirtyBefore, 'unsaved edits kept (fetchSettings keeps setDirty)');
    assert.deepEqual(h.exceptions, [], 'no page exception');
  } finally { await h.close(); }
});
