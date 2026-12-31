// TASK-4006: the list "Active gateway overrides" on Monitor > Statistics is fresh while the tab stays open, and keeps its rows on an
// error answer. The bench of 2.0.3 opened the tab before the first override, and the list stayed empty for as long as it was open.
//
// The REAL v2.html/v2.js in headless Chrome against a fake device. OTGW_DATA_DIR points at an older data/ for the red run.
// OTGW_SHOT_DIR=<dir> also writes screenshots.
//
// Run: node --test tests/webui/statistics-overrides-4006.test.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import path from 'node:path';
import { startPage, CHROME } from './lib/page-harness.mjs';

const row = (id, friendly, value) => ({ id, label: 'L' + id, friendly, kind: 'substituted', value, age_s: 2 });
const TEXT = `document.getElementById('ovStatList').textContent`;
// the 15 s poll and its phase, sped up; nothing else on the page is changed
const FAST = `(function () { var st = window.setTimeout, si = window.setInterval; window.setTimeout = function (f, ms) { return st.call(window, f, ms >= 15000 && ms <= 30000 ? 1000 : ms); };
  window.setInterval = function (f, ms) { return si.call(window, f, ms === 15000 ? 1000 : ms); }; })();`;

test('Statistics opened before the first override shows it, keeps it on 503 and 500, and drops it when it ended', { skip: !CHROME && 'no Chrome' }, async () => {
  const dev = { rows: [], status: 0 }; let asked = 0;
  const h = await startPage({ beforeScript: `try{localStorage.setItem('otgw.lang','en')}catch(e){} ${FAST}`, api: (m, p) => {
    if (p.endsWith('/v2/health')) return { health: { otgwconnected: true, mqttconnected: true, boiler_age_s: 3, wifirssi: -60, otcommandinterface: 'PIC' } };
    if (p.endsWith('/v2/otgw/overrides')) { asked++; return dev.status ? { __status: dev.status, error: 'x' } : { overrides: dev.rows }; }
    return undefined;
  } });
  const shot = async (n) => { if (process.env.OTGW_SHOT_DIR) { await h.evalJs(`document.getElementById('ovStatList').scrollIntoView({block:'center'})`); await h.shot(path.join(process.env.OTGW_SHOT_DIR, `statistics-4006-${n}.png`)); } };
  try {
    await h.until(`!!document.querySelector('.seg[data-page="monitor"]')`);
    await h.evalJs(`document.querySelector('.seg[data-page="monitor"]').click(); document.querySelector('#page-monitor .subtab[data-tab="mstats"]').click()`);
    assert.ok(await h.until(`/No active gateway overrides/.test(${TEXT})`), 'the list starts empty');
    dev.rows = [row(1, 'Control setpoint', 42), row(14, 'Maximum relative modulation level setting', 35)];
    const came = await h.until(`/Control setpoint/.test(${TEXT}) && /Maximum relative modulation/.test(${TEXT})`, 10000);
    await shot('rows');
    assert.ok(came, 'the overrides appear without a click: ' + await h.evalJs(TEXT));
    for (const status of [503, 500]) {
      dev.status = status; const n = asked;
      for (let i = 0; i < 150 && asked < n + 4; i++) await h.sleep(100);
      assert.ok(asked >= n + 4, 'the page asked while the gateway answered ' + status); await h.sleep(300);
      assert.match(await h.evalJs(TEXT), /Control setpoint/, 'the rows stay on ' + status);
    }
    dev.status = 0; dev.rows = [];
    assert.ok(await h.until(`/No active gateway overrides/.test(${TEXT})`, 10000), 'an ended override goes away');
    assert.deepEqual(h.exceptions, []);
  } finally { await h.close(); }
});
