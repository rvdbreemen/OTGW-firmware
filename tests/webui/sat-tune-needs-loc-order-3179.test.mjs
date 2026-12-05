// TASK-3179: the self-tune card says "needs your location" (and offers Set location) at lat/lon 0,0, however the two
// answers arrive. Bench of beta.553 saw the line in some page loads and not in others. The real page and v2.js run in
// headless Chrome against a fake device; a fetch wrapper in the page delays one of the two answers, as a busy device does.
//
// Run: node --test tests/webui/sat-tune-needs-loc-order-3179.test.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { startPage, CHROME } from './lib/page-harness.mjs';

const STATUS = { enabled: true, active: true, curve_self_tune: true, sun_elevation_source: 'none',
  curve_tune: { running: true, window_hours: 0, window_hours_needed: 48, last_decision: 'hold', last_reason: 'no_sun', excluded_hours: { no_sun: 12 } } };
const STATUS_REAL = { enabled: true, active: true, curve_self_tune: true, sun_elevation_source: 'none',
  curve_tune: { running: true, window_hours: 0, window_hours_needed: 12, last_decision: 'none', last_reason: '', advice_7d: { state: 'insufficient', days_with_data: 0, coeff: null },
    excluded_hours: { no_sun: 0, no_flame: 0, dhw: 0 } } };
const WEATHER = { enabled: true, valid: false, latitude: 0, longitude: 0, fetch_errors: 0 };
// delay (ms) per URL suffix, a 503 count per suffix: the page fetch is wrapped before v2.js runs
const wrap = (cfg) => `(function(){ var f = window.fetch, odd = ${cfg.alt ? 'true' : 'false'}, n = 0, left = ${JSON.stringify(cfg.fail || {})}, dl = ${JSON.stringify(cfg.delay || {})};
  window.fetch = function (u) { var a = arguments, s = String(u), k = Object.keys(dl).filter(function (x) { return s.indexOf(x) >= 0; })[0];
    var fk = Object.keys(left).filter(function (x) { return s.indexOf(x) >= 0; })[0];
    if (odd && s.indexOf('sat/weather') >= 0 && (n++ % 2) === 0) return Promise.resolve(new Response('Server busy', { status: 503 }));
    if (fk && left[fk] > 0) { left[fk]--; return Promise.resolve(new Response('{}', { status: 503 })); }
    return k ? new Promise(function (r) { setTimeout(function () { r(f.apply(window, a)); }, dl[k]); }) : f.apply(window, a); }; })();`;
const FAST = `(function () { var S = 10, st = window.setTimeout, si = window.setInterval;
  window.setTimeout = function (fn, d) { var a = [].slice.call(arguments, 2); return st.apply(window, [fn, (+d || 0) / S].concat(a)); };
  window.setInterval = function (fn, d) { var a = [].slice.call(arguments, 2); return si.apply(window, [fn, (+d || 0) / S].concat(a)); }; })();`;
const HIDDEN = `(function(){ Object.defineProperty(Document.prototype, 'hidden', { configurable: true, get: function () { return true; } });
  Object.defineProperty(Document.prototype, 'visibilityState', { configurable: true, get: function () { return 'hidden'; } }); })();`;
const CARD = `(function(){ var b = document.getElementById('satTuneProgress'), n = b && b.querySelector('#satTuneNeedsLoc');
  var nd = document.getElementById('satNoData'), lh = document.getElementById('satLocHint');
  return JSON.stringify({ banner: nd ? nd.style.display !== 'none' : null, locHint: lh ? !lh.hidden : null, hidden: b ? b.hidden : null, line: n ? n.textContent : null, button: n ? !!n.querySelector('button.sat-link') : false }); })()`;

// the device's settings at 0,0 as the bench had them: the page then opens the location dialog by itself (TASK-3227)
const SETTINGS = { settings: { satweatherlat: { value: 0, type: 'f' }, satweatherlon: { value: 0, type: 'f' },
  ui_locationoptout: { value: false, type: 'b' }, ui_onboarded: { value: true, type: 'b' }, satenabled: { value: true, type: 'b' } } };
const SAVED = { settings: Object.assign({}, SETTINGS.settings, { satweatherlat: { value: 52.14, type: 'f' }, satweatherlon: { value: 6.18, type: 'f' } }) };
async function run(cfg) {
  const h = await startPage({ api: (m, p) => p.endsWith('/v2/sat/status') ? (cfg.real ? STATUS_REAL : STATUS) : p.endsWith('/v2/sat/weather') ? WEATHER
      : (cfg.settings && p.endsWith('/v2/settings')) ? (cfg.saved ? SAVED : SETTINGS) : undefined,
    beforeScript: (cfg.hidden ? HIDDEN : '') + wrap(cfg) });
  try {
    assert.ok(await h.until(`!!document.querySelector('.connsum')`, 20000), 'v2.js started');
    await h.evalJs(`document.querySelector('button.seg[data-page="sat"]').click()`);
    await h.sleep((cfg.alt || cfg.long) ? 18000 : 6000);   // several 5 s polls
    return JSON.parse(await h.evalJs(CARD));
  } finally { await h.close(); }
}
const want = (r, name) => {
  assert.equal(r.hidden, false, name + ': card shown');
  assert.ok(r.line && /location/i.test(r.line), name + ': needs-location line present, got ' + JSON.stringify(r));
  assert.equal(r.button, true, name + ': Set location button');
};

test('needs-location line at 0,0 in every arrival order', { skip: !CHROME && 'no Chrome' }, async (t) => {
  await t.test('both answered at once', async () => want(await run({}), 'plain'));
  await t.test('weather first, status 1.5 s later', async () => want(await run({ delay: { 'sat/status': 1500 } }), 'weather first'));
  await t.test('status first, weather 1.5 s later', async () => want(await run({ delay: { 'sat/weather': 1500 } }), 'status first'));
  await t.test('weather 503 twice, then fine', async () => want(await run({ fail: { 'sat/weather': 2 } }), 'weather 503'));
  await t.test('settings at 0,0 too: the location dialog opens on load', async () => want(await run({ settings: true }), 'with settings'));
  await t.test('tab hidden', async () => want(await run({ hidden: true }), 'hidden'));
  await t.test('tab hidden, settings at 0,0', async () => want(await run({ hidden: true, settings: true }), 'hidden+settings'));
  await t.test('tab hidden, weather late', async () => want(await run({ hidden: true, delay: { 'sat/weather': 1500 } }), 'hidden+late'));
  await t.test('bench status shape, every other weather answer 503, status 503 x3 first', async () => want(await run({ real: true, alt: true, fail: { 'sat/status': 3 } }), 'busy device'));
  // a busy device answers sat/weather 503 for a long time; the page already holds the settings and must still say it
  await t.test('weather never answers, settings at 0,0: the line is shown from the settings', async () => want(await run({ settings: true, fail: { 'sat/weather': 999 } }), 'no weather, settings 0,0'));
  await t.test('weather never answers, location saved: no line', async () => {
    const r = await run({ settings: true, saved: true, fail: { 'sat/weather': 999 } });
    assert.equal(r.line, null, 'no line with a saved location: ' + JSON.stringify(r));
  });
  await t.test('weather never answers, settings unknown: no line (unknown is not 0,0)', async () => {
    const r = await run({ fail: { 'sat/weather': 999 } });
    assert.equal(r.line, null, JSON.stringify(r));
  });
  // the DE bench page showed "SAT status could not be loaded, retrying" in 4 of 5 loads (503 on sat/status at load): after the retry the page and the card with its location line must all be there
  await t.test('status 503 for two full polls (7 answers), weather 503 once: banner gone, card and location line after the retry', async () => {
    const r = await run({ long: true, real: true, fail: { 'sat/status': 7, 'sat/weather': 1 }, settings: true });
    want(r, 'long 503');
    assert.equal(r.banner, false, 'retry banner gone: ' + JSON.stringify(r));
  });
  await t.test('status 503 twice, then fine', async () => want(await run({ fail: { 'sat/status': 2 } }), 'status 503'));
});
