// TASK-3415 (Robert, question 17 of 23, 'A: .rail-item naar 44 px'): on a phone the rail items of the SAT Settings tab and of the Settings
// page are lifted to the 44 px touch target like every other sub-44px control (v2.css, the max-width:719px list 'lift sub-44px
// controls'). Before, .rail-item was about 36 px high up to 899 px. From 720 px (tablet) and on the desktop column the height stays.
//
// Real v2.html/v2.js/v2.css in headless Chrome against a fake device (synthetic data, tests/webui/lib/sat-rail-fixture.mjs): the height of
// every item is measured with getBoundingClientRect at 320, 375 and 719 px (at least 44) and at 720, 899 and 1280 px (unchanged, under 44).
//
// Run: node --test tests/webui/rail-item-44px-3415.test.mjs
// Old-vs-fix: OTGW_DATA_DIR=<an older copy of data/> shows it red (about 36 px on a phone).
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { startPage } from './lib/page-harness.mjs';
import { makeSettings, device, packAsset, SATVIEW_SETTINGS, openSat } from './lib/sat-rail-fixture.mjs';

const HEIGHTS = (sel) => `(function(){ var items = [].slice.call(document.querySelectorAll('${sel} .rail-item')); return JSON.stringify({ n: items.length,
  h: items.map(function (b) { return Math.round(b.getBoundingClientRect().height * 10) / 10; }),
  overflow: document.documentElement.scrollWidth > document.documentElement.clientWidth }); })()`;
const PHONE = [320, 375, 719], WIDE = [720, 899, 1280];

test('SAT Settings rail: every item is at least 44 px high up to 719 px and keeps its height from 720 px', { timeout: 120000 }, async () => {
  const ref = { settings: makeSettings() };
  const h = await startPage({ api: device(ref), asset: packAsset, width: 1280, height: 900, beforeScript: SATVIEW_SETTINGS });
  try {
    await openSat(h);
    for (const w of [...PHONE, ...WIDE]) {
      await h.resize(w, 900); await h.sleep(150);
      const m = JSON.parse(await h.evalJs(HEIGHTS('#satSetRail')));
      assert.equal(m.n, 6, 'six items at ' + w + ' px');
      const min = Math.min(...m.h), at = w + ' px: ' + JSON.stringify(m.h);
      if (w <= 719) assert.ok(min >= 44, 'every rail item is at least 44 px high, ' + at);
      else assert.ok(min < 44 && min >= 30, 'from 720 px the items keep their height (under 44), ' + at);
      assert.equal(m.overflow, false, 'no horizontal overflow, ' + at);
    }
    assert.deepEqual(h.exceptions, [], 'no page exception');
  } finally { await h.close(); }
});

test('Settings page rail: every item is at least 44 px high up to 719 px and keeps its height from 720 px', { timeout: 120000 }, async () => {
  const ref = { settings: makeSettings() };
  const h = await startPage({ api: device(ref), asset: packAsset, width: 1280, height: 900 });
  try {
    await h.evalJs(`document.querySelector('.seg[data-page="settings"]').click()`);
    assert.ok(await h.until(`document.querySelectorAll('#setRail .rail-item').length > 0`, 20000), 'the Settings rail is built');
    for (const w of [...PHONE, ...WIDE]) {
      await h.resize(w, 900); await h.sleep(150);
      const m = JSON.parse(await h.evalJs(HEIGHTS('#setRail')));
      assert.ok(m.n >= 1, 'the rail has items at ' + w + ' px');
      const min = Math.min(...m.h), at = w + ' px: ' + JSON.stringify(m.h);
      if (w <= 719) assert.ok(min >= 44, 'every rail item is at least 44 px high, ' + at);
      else assert.ok(min < 44 && min >= 30, 'from 720 px the items keep their height (under 44), ' + at);
      assert.equal(m.overflow, false, 'no horizontal overflow, ' + at);
    }
    assert.deepEqual(h.exceptions, [], 'no page exception');
  } finally { await h.close(); }
});
