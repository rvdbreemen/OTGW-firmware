// TASK-3249 (ADR-318 decision 1), SAT page: the Outside tile carries the Open-Meteo credit only when sat/status says
// its value came from the weather fetch (outside_src === 'weather', TASK-3254). A boiler sensor, no source, or an
// older firmware without the field: no credit and no guess.
// Real v2.html/v2.js in headless Chrome against a fake device. OTGW_DATA_DIR points at an old data/ for the red run.
//
// Run: node --test tests/webui/sat-outside-credit-3249.test.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { startPage, CHROME } from './lib/page-harness.mjs';

const BASE = { enabled: true, active: true, fallback_active: false, target_temp: 20.7, room_temp: 20.5, outside_temp: 8.3, outside_temp_age_s: 30 };
const CASES = {
  weather: Object.assign({}, BASE, { outside_src: 'weather' }),
  sensor: Object.assign({}, BASE, { outside_src: 'sensor' }),
  none: Object.assign({}, BASE, { outside_src: 'none' }),
  oldFirmware: BASE,
};
const R = {};

test('SAT Outside tile credits Open-Meteo only for outside_src weather', { skip: !CHROME && 'no Chrome' }, async (t) => {
  for (const [name, sat] of Object.entries(CASES)) {
    const h = await startPage({ width: 1280,
      beforeScript: `try { localStorage.setItem('otgw-v2-satview', 'control'); } catch (e) {}`,
      api: (m, p) => {
      if (p.endsWith('/v2/sat/status')) return Object.assign({ sat }, sat);
      return undefined;
    } });
    try {
      for (let i = 0; i < 150 && !h.log.some((l) => l.startsWith('GET /api/v2/sat/status')); i++) await h.sleep(100);
      await h.evalJs(`document.querySelector('.seg[data-page="sat"]').click()`);
      assert.ok(await h.until(`document.getElementById('satOut') && document.getElementById('satOut').textContent.indexOf('8.3') >= 0`, 20000), name + ': tile filled');
      await h.sleep(300);
      R[name] = JSON.parse(await h.evalJs(`(function () { var e = document.getElementById('satOutCredit'), a = e && e.querySelector('a');
        return JSON.stringify({ exists: !!e, hidden: e ? e.hidden : null, text: e ? e.textContent : '', href: a && a.getAttribute('href'), target: a && a.target, rel: a && a.rel }); })()`));
      assert.deepEqual(h.exceptions, [], name + ': no page errors');
    } finally { await h.close(); }
  }
  await t.test('weather: credit shown with the link', () => {
    const r = R.weather;
    assert.equal(r.exists, true); assert.equal(r.hidden, false);
    assert.equal(r.text, 'Weather data by Open-Meteo.com'); assert.equal(r.href, 'https://open-meteo.com/');
    assert.equal(r.target, '_blank'); assert.match(r.rel, /noopener/); assert.match(r.rel, /noreferrer/);
  });
  for (const name of ['sensor', 'none', 'oldFirmware']) {
    await t.test(name + ': no credit', () => { assert.equal(R[name].exists, true, 'element present'); assert.equal(R[name].hidden, true); });
  }
});
