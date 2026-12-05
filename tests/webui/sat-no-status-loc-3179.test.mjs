// TASK-3179: bench 375 px, .63: sat/status answered 503 "low heap" for a whole minute. The page showed the generic "Couldn't load SAT status",
// no self-tune card and no needs-location line, and asked 3 times per 5 s poll (fetchWithRetry). With the location at 0,0 in the settings
// the banner now carries the needs-location line, a 503 "low heap" body says so, and the page asks once per poll while that lasts.
// A device starved further closes the connection without a body (sendApiBusy): that stays the generic text (case d).
//
// Run: node --test tests/webui/sat-no-status-loc-3179.test.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { startPage, CHROME } from './lib/page-harness.mjs';

const LOWHEAP = { __status: 503, error: { status: 503, message: 'low heap' } };
const BUSY = { __status: 503, error: { status: 503, message: 'Server busy: too many concurrent requests, please retry' } };
const STATUS = { enabled: true, active: true, curve_self_tune: true, sun_elevation_source: 'none',
  curve_tune: { running: true, window_hours: 0, window_hours_needed: 12, last_decision: 'none', last_reason: '', excluded_hours: { no_sun: 0 } } };
const WEATHER = { enabled: true, valid: false, latitude: 0, longitude: 0, fetch_errors: 0 };
const base = { satweatherlat: { value: 0, type: 'f' }, satweatherlon: { value: 0, type: 'f' }, ui_locationoptout: { value: false, type: 'b' },
  ui_onboarded: { value: true, type: 'b' }, satenabled: { value: true, type: 'b' }, satcurveselftune: { value: true, type: 'b' } };
const BANNER = `(function(){ var nd = document.getElementById('satNoData'), m = document.getElementById('satNoDataMsg'), l = document.getElementById('satNoDataLoc');
  var c = document.getElementById('satTuneProgress'), n = c && c.querySelector('#satTuneNeedsLoc');
  return JSON.stringify({ banner: nd ? nd.style.display !== 'none' : null, msg: m ? m.textContent : null, loc: l && !l.hidden ? l.textContent : null,
    button: !!(l && l.querySelector('button.sat-link')), cardLine: n ? n.textContent : null, dbg: window.__satDbg ? window.__satDbg() : null }); })()`;

async function run(cfg) {
  let n = 0;
  const h = await startPage({ api: (m, p) => {
    if (p.endsWith('/v2/sat/status')) { n++; return cfg.status(n); }
    if (p.endsWith('/v2/sat/weather')) return cfg.weather || WEATHER;
    if (p.endsWith('/v2/settings')) return { settings: Object.assign({}, base, cfg.settings || {}) };
    return undefined; } });
  try {
    assert.ok(await h.until(`!!document.querySelector('.connsum')`, 20000), 'v2.js started');
    await h.evalJs(`document.querySelector('button.seg[data-page="sat"]').click()`);
    await h.sleep(cfg.sleep || 12000);
    const r = JSON.parse(await h.evalJs(BANNER));
    r.requests = h.log.filter((l) => l.includes('/v2/sat/status')).length;
    return r;
  } finally { await h.close(); }
}
const LOWTXT = /short of memory/i, GENERIC = /Couldn.t load SAT status/i;

test('SAT page while sat/status does not load', { skip: !CHROME && 'no Chrome' }, async (t) => {
  await t.test('a: 503 low heap for a minute: memory text, needs-location line with button, one request per poll', async () => {
    const r = await run({ status: () => LOWHEAP });
    assert.equal(r.banner, true, JSON.stringify(r));
    assert.match(r.msg, LOWTXT, 'honest text: ' + JSON.stringify(r));
    assert.ok(r.loc && /location/i.test(r.loc) && r.button, 'needs-location line with button: ' + JSON.stringify(r));
    assert.ok(r.requests <= 6, 'one request per poll after the first answer (3 tries + about 2 polls), got ' + r.requests);
  });
  await t.test('b: location saved in the settings: no line', async () => {
    const r = await run({ status: () => LOWHEAP, weather: Object.assign({}, WEATHER, { latitude: 52.14, longitude: 6.18 }), settings: { satweatherlat: { value: 52.14, type: 'f' }, satweatherlon: { value: 6.18, type: 'f' } } });
    assert.equal(r.loc, null, JSON.stringify(r));
  });
  await t.test('c: self-tune off in the settings: no line', async () => {
    const r = await run({ status: () => LOWHEAP, settings: { satcurveselftune: { value: false, type: 'b' } } });
    assert.equal(r.loc, null, JSON.stringify(r));
  });
  await t.test('d: other 503 body, and a connection closed without a body: generic text, line still shown', async () => {
    for (const [name, st] of [['busy body', () => BUSY], ['no body (abort)', () => ({ __reset: true })]]) {
      const r = await run({ status: st });
      assert.match(r.msg, GENERIC, name + ': generic text, no claim about memory: ' + JSON.stringify(r));
      assert.ok(r.loc && r.button, name + ': line from the settings: ' + JSON.stringify(r));
    }
  });
  await t.test('e: status comes back (200 on the 7th answer): banner and banner line gone, the self-tune card line takes over', async () => {
    const r = await run({ status: (n) => n < 7 ? LOWHEAP : STATUS, sleep: 18000 });
    assert.equal(r.banner, false, JSON.stringify(r));
    assert.equal(r.loc, null, 'banner line gone: ' + JSON.stringify(r));
    assert.ok(r.cardLine && /location/i.test(r.cardLine), 'card line: ' + JSON.stringify(r));
  });
  await t.test('f: opted out of the location: no line', async () => {
    const r = await run({ status: () => LOWHEAP, settings: { ui_locationoptout: { value: true, type: 'b' } } });
    assert.equal(r.loc, null, JSON.stringify(r));
  });
});
