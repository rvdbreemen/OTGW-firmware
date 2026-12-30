// TASK-3249 AC4: the Open-Meteo credit link is a touch target of at least 44 px (Home, three designs; SAT Outside tile), at 320, 375 and 768 px,
// light and dark. The padded box grows into the margin (negative margin-block), so the layout does not move; the test also checks that no other
// control sits under that padded box, so the bigger target steals no tap from a neighbour.
// Real v2.html/v2.js/v2.css in headless Chrome against a fake device.
//
// Run: node --test tests/webui/credit-hit-area-3249.test.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { startPage, CHROME } from './lib/page-harness.mjs';

const SAT = { enabled: true, active: true, curve_self_tune: true, sun_elevation_source: 'none', outside_src: 'weather', outside_temp: 8.3, outside_temp_age_s: 60,
  curve_tune: { running: true, window_hours: 0, window_hours_needed: 12, last_decision: 'none', last_reason: '', excluded_hours: {} } };
// for each visible credit line: the link's box, the line's box, and every other control whose box meets the link's box
// checkVisibility: the links in the closed language menu (a <details>) keep an offsetParent and a box, but take no tap (TASK-3959)
const MEASURE = (sel) => `(function(){ var out = [];
  document.querySelectorAll(${JSON.stringify(sel)}).forEach(function (e) { var a = e.querySelector('a'); if (!a || e.offsetParent === null) return;
    var L = a.getBoundingClientRect(), R = e.getBoundingClientRect(), hit = [];
    document.querySelectorAll('a, button, input, select, textarea, summary, [tabindex], [role=button]').forEach(function (c) {
      if (c === a || a.contains(c) || c.contains(a) || c.offsetParent === null || !c.checkVisibility()) return;
      var b = c.getBoundingClientRect();
      if (b.width && b.height && b.left < L.right && b.right > L.left && b.top < L.bottom && b.bottom > L.top) hit.push((c.id || c.className || c.tagName) + ':' + Math.round(b.top) + '-' + Math.round(b.bottom));
    });
    out.push({ where: e.id || e.closest('section').id, linkH: Math.round(L.height), lineH: Math.round(R.height), hit: hit,
      hscroll: document.documentElement.scrollWidth > document.documentElement.clientWidth }); });
  return JSON.stringify(out); })()`;

test('credit link hit area is at least 44 px', { skip: !CHROME && 'no Chrome' }, async (t) => {
  const h = await startPage({ width: 375, api: (m, p) => {
    if (p.endsWith('/v2/health')) return { health: { otgwconnected: true, mqttconnected: true, boiler_age_s: 3, wifirssi: -60 } };
    if (p.endsWith('/v2/sat/weather')) return { enabled: true, valid: true, temperature: 8.3, latitude: 52.1, longitude: 6.2 };
    if (p.endsWith('/v2/sat/status')) return SAT;
    return undefined; } });
  try {
    assert.ok(await h.until('window.OTGWv2 && window.OTGWv2.model.wxValid === true', 20000), 'weather valid');
    for (const w of [320, 375, 768]) for (const theme of ['light', 'dark']) {
      await h.resize(w); await h.sleep(400);
      await h.evalJs(`document.documentElement.setAttribute('data-theme','${theme}'); document.documentElement.classList.toggle('dark', ${theme === 'dark'})`);
      for (const d of ['a', 'b', 'c']) await t.test(`Home design ${d}, ${w} px, ${theme}`, async () => {
        await h.evalJs(`window.OTGWv2.showPage('home'); window.OTGWv2.showDesign('${d}')`); await h.sleep(400);
        const r = JSON.parse(await h.evalJs(MEASURE('[data-wx-credit]')));
        assert.equal(r.length, 1, 'one visible credit line: ' + JSON.stringify(r));
        assert.ok(r[0].linkH >= 44, `link box ${r[0].linkH} px, need >= 44: ${JSON.stringify(r)}`);
        assert.deepEqual(r[0].hit, [], 'no other control under the padded link box: ' + JSON.stringify(r));
        assert.equal(r[0].hscroll, false, 'no horizontal scroll');
        assert.ok(r[0].lineH < 30, 'the layout line itself did not grow (negative margin): ' + JSON.stringify(r));
      });
      await t.test(`SAT Outside tile, ${w} px, ${theme}`, async () => {
        await h.evalJs(`window.OTGWv2.showPage('sat'); (document.querySelector('.satview-btn[data-view="technical"]') || document.querySelectorAll('.satview-btn')[2]).click()`);
        assert.ok(await h.until(`(function(){ var e = document.getElementById('satOutCredit'); return !!e && !e.hidden && e.offsetParent !== null && !!e.querySelector('a'); })()`, 8000), 'credit visible');
        const r = JSON.parse(await h.evalJs(MEASURE('#satOutCredit')));
        assert.equal(r.length, 1, JSON.stringify(r));
        assert.ok(r[0].linkH >= 44, `link box ${r[0].linkH} px, need >= 44: ${JSON.stringify(r)}`);
        assert.deepEqual(r[0].hit, [], 'no other control under the padded link box: ' + JSON.stringify(r));
        assert.equal(r[0].hscroll, false, 'no horizontal scroll');
      });
    }
  } finally { await h.close(); }
});
