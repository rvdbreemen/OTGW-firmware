// TASK-3345 (R10, committed subset): the SAT Settings rail at 320, 375 and 1280 px, light and dark, every topic. On a phone the six
// topics wrap into rows and all stay visible; on a desktop the rail is the 215 px sticky column. No horizontal overflow, no clipped
// label, the active item keeps its contrast. The full matrix (899 and 900 px, nl, de, el) is a scratch run, see the task notes.
// Real v2.html/v2.js/v2.css in headless Chrome against a fake device (synthetic data, tests/webui/lib/sat-rail-fixture.mjs).
//
// Run: node --test tests/webui/sat-rail-layout-3345.test.mjs
// Old-vs-fix: OTGW_DATA_DIR=<an older copy of data/> shows it red (there is no rail).
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { startPage } from './lib/page-harness.mjs';
import { TOPICS, makeSettings, device, packAsset, SATVIEW_SETTINGS, openSat, clickTopic } from './lib/sat-rail-fixture.mjs';

// Everything is measured in the page: the geometry of the rail and its items, overflow, clipped labels and the contrast of the active item.
const MEASURE = `(function(){
  function lum(c) { var a = c.map(function (v) { v /= 255; return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4); }); return 0.2126 * a[0] + 0.7152 * a[1] + 0.0722 * a[2]; }
  function parse(s) { var m = s.match(/[\\d.]+(?:e-?\\d+)?%?/g).map(function (x) { return x.slice(-1) === '%' ? parseFloat(x) / 100 : parseFloat(x); });
    if (/^color\\(srgb/.test(s)) return { c: m.slice(0, 3).map(function (v) { return Math.round(v * 255); }), a: m.length > 3 ? m[3] : 1 };
    return { c: m.slice(0, 3), a: m.length > 3 ? m[3] : 1 }; }
  var rail = document.getElementById('satSetRail'), items = [].slice.call(rail.querySelectorAll('.rail-item')), rr = rail.getBoundingClientRect();
  var act = rail.querySelector('.rail-item.active'), base = parse(getComputedStyle(rail).backgroundColor), tint = parse(getComputedStyle(act).backgroundColor), fg = parse(getComputedStyle(act).color);
  var bg = base.c.map(function (v, i) { return v * (1 - tint.a) + tint.c[i] * tint.a; });
  var L1 = lum(fg.c), L2 = lum(bg), contrast = (Math.max(L1, L2) + 0.05) / (Math.min(L1, L2) + 0.05);
  return JSON.stringify({ w: document.documentElement.clientWidth, overflow: document.documentElement.scrollWidth > document.documentElement.clientWidth,
    railW: Math.round(rr.width), railH: Math.round(rr.height), position: getComputedStyle(rail).position, railScroll: rail.scrollWidth > rail.clientWidth,
    items: items.length, visible: items.filter(function (b) { var r = b.getBoundingClientRect(); return r.left >= rr.left - 1 && r.right <= rr.right + 1 && r.width > 0; }).length,
    minH: Math.round(Math.min.apply(null, items.map(function (b) { return b.getBoundingClientRect().height; }))),
    clipped: items.filter(function (b) { var l = b.querySelector('.ri-lbl'); return l.scrollWidth > l.clientWidth; }).map(function (b) { return b.dataset.topic; }),
    contrast: Math.round(contrast * 100) / 100 }); })()`;

test('R10 rail layout: phone wraps and shows all six, desktop is the 215 px column, no overflow or clipped label, contrast holds', async () => {
  const ref = { settings: makeSettings() };
  const h = await startPage({ api: device(ref), asset: packAsset, width: 1280, height: 900, beforeScript: SATVIEW_SETTINGS });
  const seenAll = [];
  try {
    await openSat(h);
    for (const theme of ['light', 'dark']) {
      await h.evalJs(`document.documentElement.setAttribute('data-theme', '${theme}'); 1`);
      for (const w of [320, 375, 1280]) {
        await h.resize(w, 900); await h.sleep(150);
        for (const t of TOPICS) {
          await clickTopic(h, t.id);
          const m = JSON.parse(await h.evalJs(MEASURE));
          seenAll.push(Object.assign({ theme, topic: t.id }, m));
          const at = `${theme} ${w}px ${t.id}: ` + JSON.stringify(m);
          assert.equal(m.overflow, false, 'no horizontal overflow, ' + at);
          assert.equal(m.items, 6, 'six items, ' + at); assert.equal(m.visible, 6, 'all six fully visible, ' + at);
          assert.deepEqual(m.clipped, [], 'no clipped label, ' + at);
          assert.ok(m.contrast >= 4.5, 'the active item keeps a contrast of at least 4.5, ' + at);
          if (w < 900) {
            assert.equal(m.railScroll, false, 'the phone rail does not scroll sideways, ' + at);
            // TASK-3415: the items are lifted to 44 px on a phone, so the rows are 44 px high (budgets were 138 and 180 at 36 px).
            assert.ok(m.railH <= (w <= 320 ? 212 : 162), 'the wrapped rail is at most ' + (w <= 320 ? 212 : 162) + ' px high, ' + at);
            assert.ok(m.minH >= 44, 'a pill is at least 44 px high, ' + at);
          } else {
            assert.ok(Math.abs(m.railW - 215) <= 2, 'the desktop rail is the 215 px column, ' + at);
            assert.equal(m.position, 'sticky', 'and it is sticky, ' + at);
          }
        }
      }
    }
    assert.equal(seenAll.length, 36, 'two themes, three widths, six topics');
    assert.deepEqual(h.exceptions, [], 'no page exception');
  } finally { await h.close(); }
});

// R7 (contrast part): the unsaved dot, on an active and on an inactive rail item, against the background it sits on (WCAG 1.4.11, 3:1).
const DOT = `(function(){
  function lum(c) { var a = c.map(function (v) { v /= 255; return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4); }); return 0.2126 * a[0] + 0.7152 * a[1] + 0.0722 * a[2]; }
  function parse(s) { var m = s.match(/[\\d.]+(?:e-?\\d+)?%?/g).map(function (x) { return x.slice(-1) === '%' ? parseFloat(x) / 100 : parseFloat(x); });
    if (/^color\\(srgb/.test(s)) return { c: m.slice(0, 3).map(function (v) { return Math.round(v * 255); }), a: m.length > 3 ? m[3] : 1 };
    return { c: m.slice(0, 3), a: m.length > 3 ? m[3] : 1 }; }
  var rail = document.getElementById('satSetRail'), base = parse(getComputedStyle(rail).backgroundColor), out = {};
  [].forEach.call(rail.querySelectorAll('.rail-item'), function (b) {
    var d = b.querySelector('.ri-dirty'); if (!d) return;
    var tint = parse(getComputedStyle(b).backgroundColor), bg = base.c.map(function (v, i) { return v * (1 - tint.a) + tint.c[i] * tint.a; }), fg = parse(getComputedStyle(d).backgroundColor).c;
    var L1 = lum(fg), L2 = lum(bg); out[b.classList.contains('active') ? 'active' : 'inactive'] = Math.round((Math.max(L1, L2) + 0.05) / (Math.min(L1, L2) + 0.05) * 100) / 100; });
  return JSON.stringify(out); })()`;

test('R7 the unsaved dot keeps a contrast of 3:1 on an active and on an inactive item, light and dark', async () => {
  const ref = { settings: makeSettings() };
  const h = await startPage({ api: device(ref), asset: packAsset, width: 1280, height: 900, beforeScript: SATVIEW_SETTINGS });
  try {
    await openSat(h);
    await h.evalJs(`var i = document.querySelector('#satSetL4 .srow[data-key="satboilerratedkw"] input'); i.value = '25'; i.dispatchEvent(new Event('input', { bubbles: true })); 1`);
    for (const theme of ['light', 'dark']) {
      await h.evalJs(`document.documentElement.setAttribute('data-theme', '${theme}'); 1`);
      const onActive = JSON.parse(await h.evalJs(DOT));                      // System is shown: its dot is on the active item
      await clickTopic(h, 'rooms');
      const onInactive = JSON.parse(await h.evalJs(DOT));                    // System is not shown: its dot is on an inactive item
      await clickTopic(h, 'system');
      assert.ok(onActive.active >= 3, theme + ' dot on the active item: ' + JSON.stringify(onActive));
      assert.ok(onInactive.inactive >= 3, theme + ' dot on an inactive item: ' + JSON.stringify(onInactive));
    }
    assert.deepEqual(h.exceptions, [], 'no page exception');
  } finally { await h.close(); }
});
