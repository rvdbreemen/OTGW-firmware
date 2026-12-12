// TASK-3345 defect A: on a phone the Location row of the SAT Settings tab had about 215 px of dead space.
// `.srow.loc-row .slbl{flex:1 1 260px}` is a width in the desktop row; below 560 px the row becomes a column and the
// same 260 px became the label's HEIGHT (row 330 px high at 320, 375 and 390 px, measured by the ux-designer). With the fix the row is
// 114 px: padding 8 + 8, label 44 (name and a two-line hint), gap 10, value and button 44. The bound is 120 px; the 330 px row fails it.
// TASK-3346 (ADR-336): the row is now the pointer row (value, hint and a "Settings" button); location-pointer-layout-3346 covers all three states.
// Real v2.html/v2.js/v2.css in headless Chrome against a fake device (synthetic data).
//
// Run: node --test tests/webui/sat-location-row-phone-3345.test.mjs
// Old-vs-fix: OTGW_DATA_DIR=<an older copy of data/> shows it red.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { startPage, CHROME } from './lib/page-harness.mjs';

const S = (value, type) => ({ value, type });
const SETTINGS = {
  satenabled: S('true', 'b'), satsystem: S(1, 'i'), satsource: S(1, 'i'), satweatherlat: S(52.09, 'f'), satweatherlon: S(5.12, 'f'),
  satweatherenable: S('false', 'b'), satweatherinterval: S('900', 'i'), ui_onboarded: S(true, 'b'), sat_onboarded: S(true, 'b'),
};
const STATUS = { enabled: true, active: true, boiler_status: 'idle', target_temp: 20, room_temp: 19.5 };
const api = (m, p) => ((p.endsWith('/v2/settings') && m === 'GET') ? { settings: SETTINGS } : p.endsWith('/v2/sat/status') ? STATUS : undefined);
const skip = !CHROME && 'no Chrome';

test('the Location row is a compact row on a phone and unchanged on desktop', { skip }, async () => {
  const h = await startPage({ api, width: 1280, height: 900, beforeScript: "try { localStorage.setItem('otgw-v2-satview', 'settings'); } catch (e) {}" });
  try {
    await h.evalJs(`document.querySelector('.seg[data-page="sat"]').click()`);
    assert.ok(await h.until(`!!document.querySelector('#satSetRail .rail-item[data-topic="weather"]')`, 20000), 'the rail rendered');
    await h.evalJs(`document.querySelector('#satSetRail .rail-item[data-topic="weather"]').click()`);   // TASK-3345: the Location row is in the Weather topic
    assert.ok(await h.until(`!!document.querySelector('#satSetL4 .srow.loc-row')`, 20000), 'the Location row rendered');
    const measure = async (w) => {
      await h.resize(w, 900);
      await h.sleep(150);
      return JSON.parse(await h.evalJs(`(function(){ var row = document.querySelector('#satSetL4 .srow.loc-row'), l = row.querySelector('.slbl'), v = row.querySelector('.loc-val');
        return JSON.stringify({ w: document.documentElement.clientWidth, dir: getComputedStyle(row).flexDirection, rowH: Math.round(row.getBoundingClientRect().height),
          lblH: Math.round(l.getBoundingClientRect().height), valH: Math.round(v.getBoundingClientRect().height),
          overflow: document.documentElement.scrollWidth > document.documentElement.clientWidth }); })()`));
    };
    const got = [];
    for (const w of [320, 375, 390]) got.push(await measure(w));
    for (const r of got) {
      assert.equal(r.dir, 'column', 'a phone stacks the label above the value: ' + JSON.stringify(r));
      assert.ok(r.rowH <= 120, `row at ${r.w} px is at most 120 px high (was 330 px), got ${r.rowH} px, label ${r.lblH} px: ` + JSON.stringify(r));
      assert.ok(r.lblH <= 80, `the label is not 260 px high at ${r.w} px, got ${r.lblH} px`);
      assert.equal(r.overflow, false, `no horizontal overflow at ${r.w} px`);
    }
    // between the phone and the desktop breakpoint the row stays a row, and the desktop row keeps its shape
    for (const w of [561, 1280]) {
      const r = await measure(w);
      assert.equal(r.dir, 'row', `a wide screen keeps label and value side by side at ${w} px: ` + JSON.stringify(r));
      assert.ok(r.rowH <= 120, `row at ${w} px is at most 120 px high, got ${r.rowH} px`);
      assert.ok(r.lblH <= 80, `label at ${w} px: ${r.lblH} px`);
      assert.equal(r.overflow, false, `no horizontal overflow at ${w} px`);
    }
    assert.deepEqual(h.exceptions, [], 'no page exception');
  } finally { await h.close(); }
});
