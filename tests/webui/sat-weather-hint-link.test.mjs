// TASK-2959 F11 (spec T4): on a plain-HTTP page the weather card hides "Detect location" and its
// hint no longer says "HTTPS"; the words "Settings › Location" open the Location card in Settings
// (TASK-3346) with its heading focused. The harness serves 127.0.0.1, which browsers treat as secure,
// so the page is told it is not (window.isSecureContext = false), as on the gateway's own address.
// OTGW_DATA_DIR=<dir> runs it against another tree (old-vs-fix).
//
// Run: node --test tests/webui/sat-weather-hint-link.test.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { startPage } from './lib/page-harness.mjs';

const S = (value, type) => ({ value, type });
const SETTINGS = { satweatherenable: S('true', 'b'), satweatherlat: S('0', 'f'), satweatherlon: S('0', 'f'), satweatherinterval: S('900', 'i'),
  ui_locationoptout: S('true', 'b'),   // TASK-3227: no page-load location dialog over the SAT page (it would take the focus)
  hostname: S('otgw', 's') };          // a System setting: without one the System category is empty and the Location card has no page
const SAT = { enabled: true, active: true, boiler_status: 'idle', target_temp: 20, room_temp: 19.5, sun_elevation_source: 'calc' };

test('HTTP page: Change location stays (the dialog has no device-location tab), no HTTPS in the hint, the link focuses the Location card heading in Settings', async () => {
  const h = await startPage({
    api: (m, p) => (p.endsWith('/v2/sat/status') ? SAT : (p.endsWith('/v2/settings') && m === 'GET') ? SETTINGS
      : p.endsWith('/v2/sat/weather') ? { enabled: true, latitude: 0, longitude: 0 } : undefined),
    beforeScript: "try { Object.defineProperty(window, 'isSecureContext', { value: false }); localStorage.setItem('otgw-v2-satview', 'control'); } catch (e) {}",
  });
  try {
    await h.evalJs(`document.querySelector('.seg[data-page="sat"]').click()`);
    const shown = await h.until(`(function(){ var e = document.getElementById('satLocHint'); return !!e && !e.hidden && e.textContent.length > 0; })()`, 12000);
    const r = await h.evalJs(`({ hint: document.getElementById('satLocHint').textContent,
      link: (document.querySelector('#satLocHint button') || {}).textContent || '', dl: document.getElementById('satChangeLoc').hidden })`);
    assert.ok(shown, 'the location hint shows');
    assert.equal(r.dl, false, 'Change location is shown on HTTP: the dialog still searches and types (TASK-3284)');
    assert.doesNotMatch(r.hint, /HTTPS/);
    assert.equal(r.link, 'Settings › Location');
    await h.evalJs(`document.querySelector('#satLocHint button').click()`);
    assert.ok(await h.until(`document.getElementById('page-settings').classList.contains('active') && document.activeElement === document.querySelector('#setcard-location h3')`, 8000),
      'the Settings Location card heading has the focus');
  } finally { await h.close(); }
});
