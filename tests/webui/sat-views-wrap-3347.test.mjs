// TASK-3347: the four SAT view tabs (Thermostat, Control, Technical, SAT Settings) must all be visible and tappable on a phone.
// Before the fix the strip scrolled sideways: at 320, 375 and 390 px the fourth tab, SAT Settings, lay outside it and only an edge
// fade hinted that it existed. On a phone the tabs now wrap into two rows of two; from 720 px up they stay one row.
// Measured in the page, in en, nl, de and el, at the three phone widths and around the breakpoint (599, 719, 720, 899, 900, 1280).
// Real v2.html/v2.js/v2.css in headless Chrome against a fake device (synthetic data, tests/webui/lib/sat-rail-fixture.mjs).
//
// Run: node --test tests/webui/sat-views-wrap-3347.test.mjs
// Old-vs-fix: OTGW_DATA_DIR=<an older copy of data/> shows it red at 320, 375 and 390 px.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { startPage } from './lib/page-harness.mjs';
import { makeSettings, device, packAsset, SATVIEW_SETTINGS, openSat } from './lib/sat-rail-fixture.mjs';

const MEASURE = `(function(){
  var strip = document.querySelector('.sat-views'), sr = strip.getBoundingClientRect();
  var btns = [].slice.call(strip.querySelectorAll('.satview-btn')), rects = btns.map(function (b) { return b.getBoundingClientRect(); });
  var tops = {}; rects.forEach(function (r) { tops[Math.round(r.top)] = 1; });
  return JSON.stringify({
    w: document.documentElement.clientWidth, pageOverflow: document.documentElement.scrollWidth > document.documentElement.clientWidth,
    count: btns.length, names: btns.map(function (b) { return b.dataset.sv; }),
    inside: rects.filter(function (r) { return r.width > 0 && r.left >= sr.left - 1 && r.right <= sr.right + 1; }).length,
    stripScrolls: strip.scrollWidth > strip.clientWidth + 1, fade: strip.getAttribute('data-overflow'),
    rows: Object.keys(tops).length, stripH: Math.round(sr.height),
    minW: Math.round(Math.min.apply(null, rects.map(function (r) { return r.width; }))), minH: Math.round(Math.min.apply(null, rects.map(function (r) { return r.height; }))),
    sub: btns.map(function (b) { return b.querySelector('small').textContent; }) }); })()`;

const WIDTHS = [320, 375, 390, 599, 719, 720, 899, 900, 1280];

for (const lang of ['en', 'nl', 'de', 'el', 'it']) {
  test(`${lang}: all four SAT view tabs are visible and tappable on a phone, one row on a desktop, never a sideways strip`, async () => {
    const ref = { settings: makeSettings() };
    const h = await startPage({ api: device(ref), asset: packAsset, width: 1280, height: 900,
      beforeScript: SATVIEW_SETTINGS + `; try { localStorage.setItem('otgw.lang', '${lang}'); } catch (e) {}` });
    const problems = [], seenAt = [];   // every width is measured, so a red run lists all of them, not only the first
    try {
      await openSat(h);
      for (const w of WIDTHS) {
        await h.resize(w, 900); await h.sleep(200);
        const m = JSON.parse(await h.evalJs(MEASURE));
        seenAt.push(`${w}px inside=${m.inside}/4 scrolls=${m.stripScrolls} rows=${m.rows} minW=${m.minW} minH=${m.minH} stripH=${m.stripH}`);
        const at = `${lang} ${w}px`;
        if (m.count !== 4) problems.push(at + ': ' + m.count + ' view tabs, not four');
        if (m.inside !== 4) problems.push(at + ': only ' + m.inside + ' of 4 tabs lie inside the strip (a tab is off screen)');
        if (m.stripScrolls) problems.push(at + ': the strip scrolls sideways');
        if (m.fade !== null) problems.push(at + ': the edge fade is on (data-overflow=' + m.fade + ')');
        if (m.pageOverflow) problems.push(at + ': the page overflows sideways');
        if (w < 720) {
          if (m.rows > 2) problems.push(at + ': ' + m.rows + ' rows, a phone shows two rows of two at most');
          if (m.minH < 44 || m.minW < 44) problems.push(at + ': a tab is ' + m.minW + ' by ' + m.minH + ' px, under 44 by 44');
        } else if (m.rows !== 1) problems.push(at + ': ' + m.rows + ' rows, from 720 px up the four tabs are one row');
      }
      assert.deepEqual(problems, [], 'view tabs, ' + lang + '\n' + seenAt.join('\n'));
      assert.deepEqual(h.exceptions, [], 'no page exception');
    } finally { await h.close(); }
  });
}
