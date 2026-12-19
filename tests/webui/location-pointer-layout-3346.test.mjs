// TASK-3346 (PROPOSAL 13.6, L6/L7): the pointer row in the SAT Weather card stays small on a phone in every state.
//   - English, three states (Set, Not set, Opted out), 320 / 375 / 390 / 1280 px: no horizontal overflow, the row at most 120 px high, its label at most 80 px on a phone, the button a 44 px tap target inside the viewport.
//   - nl, de, el at 320 px (the longest hint): the label at most 80 px, no overflow.
//   - L7: with latitude and longitude 0 and the weather fetch off, the Weather topic still lists its 12 setting rows plus the pointer.
// Light/dark do not change geometry (colours only), so one scheme is measured; the two schemes are in the task notes' screenshots.
// Real v2.html/v2.js/v2.css in headless Chrome against a fake device (synthetic data, tests/webui/lib/sat-rail-fixture.mjs).
//
// Run: node --test tests/webui/location-pointer-layout-3346.test.mjs
// Old-vs-fix: OTGW_DATA_DIR=<an older copy of data/> shows it red (the row there is the old 330 px Location row, and it has the old texts).
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { startPage, CHROME } from './lib/page-harness.mjs';
import { makeSettings, device, packAsset, SATVIEW_SETTINGS, openSat, clickTopic } from './lib/sat-rail-fixture.mjs';

const skip = !CHROME && 'no Chrome';
const S = (value, type) => ({ value, type });
const STATES = {
  set: {},
  unset: { satweatherlat: S('0', 'f'), satweatherlon: S('0', 'f') },
  off: { satweatherlat: S('0', 'f'), satweatherlon: S('0', 'f'), ui_locationoptout: S('true', 'b') },
};
const MEASURE = `(function(){ var r = document.querySelector('#satSetL4 .srow.loc-row'); if (!r) return JSON.stringify({ missing: true });
  var d = document.documentElement, rr = r.getBoundingClientRect(), l = r.querySelector('.slbl').getBoundingClientRect(), b = r.querySelector('.loc-rowbtn').getBoundingClientRect();
  return JSON.stringify({ missing: false, w: d.clientWidth, rowH: Math.round(rr.height), lblH: Math.round(l.height), btnH: Math.round(b.height), btnW: Math.round(b.width), hintH: Math.round(r.querySelector('.shint').getBoundingClientRect().height),
    overflow: d.scrollWidth > d.clientWidth, rowOverflow: r.scrollWidth > r.clientWidth + 1, btnInView: b.left >= -1 && b.right <= d.clientWidth + 1,
    txt: r.querySelector('.loc-val-txt').textContent }); })()`;
const open = async (state, lang, width) => {
  const ref = { settings: makeSettings({ add: STATES[state] }) };
  const h = await startPage({ api: device(ref), asset: packAsset, width, height: 900,
    beforeScript: SATVIEW_SETTINGS + `try { localStorage.setItem('otgw.lang', '${lang}'); localStorage.setItem('otgw-theme', 'light'); } catch (e) {}` });
  await openSat(h); await clickTopic(h, 'weather');
  assert.ok(await h.until(`!!document.querySelector('#satSetL4 .srow.loc-row')`, 10000), 'the pointer row is there');
  if (lang !== 'en') assert.ok(await h.until(`document.documentElement.lang === '${lang}' || !!document.querySelector('#satSetL4 .loc-rowbtn')`, 5000));
  return h;
};

for (const state of Object.keys(STATES)) {
  test(`L6 en, ${state}: 320, 375, 390 and 1280 px, the pointer row stays small and inside the viewport`, { skip }, async () => {
    const h = await open(state, 'en', 1280);
    try {
      for (const w of [1280, 390, 375, 320]) {
        await h.resize(w, 900); await h.sleep(250);
        const m = JSON.parse(await h.evalJs(MEASURE));
        const at = `${state} at ${w}: ${JSON.stringify(m)}`;
        assert.equal(m.missing, false, at); assert.equal(m.overflow, false, 'no horizontal overflow, ' + at); assert.equal(m.rowOverflow, false, 'row fits, ' + at);
        assert.equal(m.btnInView, true, 'button inside the viewport, ' + at); assert.ok(m.btnH >= 44, '44 px tap target, ' + at);
        assert.ok(m.rowH <= 120, 'row at most 120 px, ' + at);   // the designer's bound (PROPOSAL 13.6), the same at every width; the 330 px defect fails it
        if (w <= 390) assert.ok(m.lblH <= 80, 'label at most 80 px on a phone, ' + at);
      }
    } finally { await h.close(); }
  });
}

for (const lang of ['nl', 'de', 'el', 'it']) {
  test(`L6 ${lang}, not set, 320 px: the label stays at most 80 px, no overflow`, { skip }, async () => {
    const h = await open('unset', lang, 320);
    try {
      await h.sleep(300);
      const m = JSON.parse(await h.evalJs(MEASURE));
      const at = `${lang}: ${JSON.stringify(m)}`;
      assert.equal(m.overflow, false, 'no horizontal overflow, ' + at); assert.equal(m.rowOverflow, false, at); assert.equal(m.btnInView, true, at);
      assert.ok(m.lblH <= 80, 'label at most 80 px, ' + at);
    } finally { await h.close(); }
  });
}

test('L7: latitude and longitude 0 with the weather fetch off: the Weather topic still lists its 12 rows and the pointer row (never empty)', { skip }, async () => {
  const ref = { settings: makeSettings({ add: { ...STATES.off, satweatherenable: S('false', 'b') } }) };
  const h = await startPage({ api: device(ref), asset: packAsset, width: 375, height: 900, beforeScript: SATVIEW_SETTINGS });
  try {
    await openSat(h); await clickTopic(h, 'weather');
    const r = JSON.parse(await h.evalJs(`JSON.stringify({ rows: document.querySelectorAll('#satSetL4 .srow:not(.loc-row)').length, ptr: document.querySelectorAll('#satSetL4 .srow.loc-row').length,
      cnt: document.querySelector('#satSetRail .rail-item[data-topic="weather"] .cnt').textContent })`));
    assert.deepEqual(r, { rows: 12, ptr: 1, cnt: '12' });
  } finally { await h.close(); }
});
