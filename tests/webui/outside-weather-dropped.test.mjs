// TASK-1875: gruijter's graph export showed the outside column flat for hours while SAT's weather
// input moved. The tab was hidden: fetchWeather() skips a hidden tab (TASK-1741) and the
// visibilitychange handler only cleared model.wxValid, so model.outside kept the last weather
// value and pushGraphSlot() (v2.js, which copies model.outside into every graph slot) recorded it.
//   1. TASK-3854 (Robert 2026-12-25): a hidden tab keeps asking, so the value is no longer dropped on hide. That an old
//      value is not recorded for hours is now an age limit, tested in hidden-tab-keeps-data-3854.test.mjs.
//   2. A hide/show storm stays within the request limits.
//   3. A weather answer that turns invalid drops the old weather value too.
//   4. TASK-3856: then MsgID 27 fills OUTSIDE, on Home and in the model that the graph copies, and after the next good answer the
//      weather value is back without a reload. Green on the old page too: the fault was in the firmware, which kept saying valid.
// Drives the REAL v2.html/v2.js in headless Chrome against a fake device. Point OTGW_DATA_DIR at an
// older copy of data/ to see it red.
//
// Run: node --test tests/webui/outside-weather-dropped.test.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { startPage, CHROME } from './lib/page-harness.mjs';

const HEALTH = { health: { otgwconnected: true, mqttconnected: true, boiler_age_s: 3, wifirssi: -60 } };
const HIDDEN = `(function () {
  window.__hidden = false;
  Object.defineProperty(Document.prototype, 'hidden', { configurable: true, get: function () { return window.__hidden; } });
  Object.defineProperty(Document.prototype, 'visibilityState', { configurable: true, get: function () { return window.__hidden ? 'hidden' : 'visible'; } });
})();`;
const setHidden = (h, v) => h.evalJs(`window.__hidden = ${v}; document.dispatchEvent(new Event("visibilitychange"))`);
const outside = (h) => h.evalJs('window.OTGWv2 && window.OTGWv2.model.outside');

function apiWith(state) {
  return (m, p) => {
    if (p.endsWith('/v2/health')) return HEALTH;
    if (p.endsWith('/v2/sat/weather')) return { enabled: true, valid: state.valid, temperature: state.temp };
    return undefined;
  };
}

test('a short look at another tab keeps the weather OUTSIDE value', { skip: !CHROME && 'no Chrome' }, async () => {
  const state = { valid: true, temp: 8.3 };
  const h = await startPage({ api: apiWith(state), beforeScript: HIDDEN });
  try {
    assert.ok(await h.until('window.OTGWv2 && window.OTGWv2.model.outside === 8.3', 15000), 'weather OUTSIDE 8.3 after start-up');
    await setHidden(h, true);
    await h.sleep(300);
    assert.equal(await outside(h), 8.3, 'hidden: OUTSIDE stays, it is still a live value');
    await setHidden(h, false);
    await h.sleep(300);
    assert.equal(await outside(h), 8.3, 'shown again');
  } finally { await h.close(); }
});

// Counts the requests that really reach the network, under the v2 API queue (ADR-184), which
// wraps window.fetch when v2.js loads and so calls this wrapper as its underlying fetch.
const NET = `(function () {
  var f0 = window.fetch; window.__net = { now: 0, peak: 0, wx: 0 };
  window.fetch = function (u) {
    var n = window.__net; n.now++; if (n.now > n.peak) n.peak = n.now;
    if (String(u && u.url || u).indexOf('v2/sat/weather') >= 0) n.wx++;
    return f0.apply(this, arguments).finally(function () { n.now--; });
  };
})();`;

test('a hide/show storm keeps 2 requests in flight and one weather request at a time', { skip: !CHROME && 'no Chrome' }, async () => {
  const state = { valid: true, temp: 7.1 };
  const h = await startPage({ api: apiWith(state), beforeScript: HIDDEN + NET });
  try {
    assert.ok(await h.until('window.OTGWv2 && window.OTGWv2.model.outside === 7.1', 15000), 'weather OUTSIDE after start-up');
    await h.sleep(4000);   // let the start-up burst finish
    const wx0 = await h.evalJs('window.__net.wx');
    await h.evalJs(`(function () { for (var i = 0; i < 20; i++) { window.__hidden = true; document.dispatchEvent(new Event('visibilitychange'));
      window.__hidden = false; document.dispatchEvent(new Event('visibilitychange')); } })()`);
    await h.sleep(3000);
    const net = JSON.parse(await h.evalJs('JSON.stringify(window.__net)'));
    assert.ok(net.peak <= 2, 'peak ' + net.peak + ' requests in flight');
    assert.ok(net.wx - wx0 <= 2, (net.wx - wx0) + ' weather requests for 20 hide/show toggles');
    assert.ok(await h.until('window.OTGWv2.model.outside === 7.1', 5000), 'OUTSIDE back after the storm');
  } finally { await h.close(); }
});

// Page timers run 30x faster here, so the 60 s weather poll comes every 2 s real; the tab stays visible.
const FAST = `(function () {
  var S = 30, st = window.setTimeout, si = window.setInterval;
  window.setTimeout = function (fn, d) { var a = [].slice.call(arguments, 2); return st.apply(window, [fn, (+d || 0) / S].concat(a)); };
  window.setInterval = function (fn, d) { var a = [].slice.call(arguments, 2); return si.apply(window, [fn, (+d || 0) / S].concat(a)); };
})();`;

test('a weather answer that turns invalid drops the old weather value', { skip: !CHROME && 'no Chrome' }, async () => {
  const state = { valid: true, temp: 6.5 };
  const h = await startPage({ api: apiWith(state), beforeScript: HIDDEN + FAST });
  try {
    assert.ok(await h.until('window.OTGWv2 && window.OTGWv2.model.outside === 6.5', 15000), 'weather OUTSIDE 6.5 after start-up');
    state.valid = false;   // the next periodic weather poll answers valid:false
    assert.ok(await h.until('window.OTGWv2.model.outside === null', 8000),
      'an invalid weather answer left OUTSIDE at ' + (await outside(h)));
  } finally { await h.close(); }
});

// The page gets its frames over a WebSocket of the test.
const WS = `(function () { window.__ws = []; window.WebSocket = function () { var s = this; s.readyState = 1; s.send = function () {}; s.close = function () {};
  window.__ws.push(s); setTimeout(function () { if (s.onopen) s.onopen({}); }, 0); }; window.WebSocket.OPEN = 1; window.__loaded = Math.random();
  window.__frame = function (raw) { window.__ws.forEach(function (s) { if (s.onmessage) s.onmessage({ data: 'Boiler             ' + raw + '  27 Read-Ack        > Toutside = 0' }); }); }; })();`;

test('after a stale weather value MsgID 27 fills OUTSIDE, and the next good fetch brings the weather value back without a reload', { skip: !CHROME && 'no Chrome' }, async () => {
  const state = { valid: true, temp: 6.5 };
  const h = await startPage({ api: apiWith(state), beforeScript: HIDDEN + WS + FAST });
  const tile = () => h.evalJs(`document.getElementById('aOut').textContent`);
  try {
    assert.ok(await h.until('window.OTGWv2 && window.OTGWv2.model.outside === 6.5', 15000), 'weather OUTSIDE 6.5 after start-up');
    const loaded = await h.evalJs('window.__loaded');
    await h.evalJs(`window.__frame('B401B0340')`);   // 3.25
    assert.equal(await outside(h), 6.5, 'a valid weather value goes before MsgID 27');
    state.valid = false;
    assert.ok(await h.until('window.OTGWv2.model.outside === null', 8000), 'the stale value is gone from the model that the graph copies');
    assert.ok(await h.until(`document.getElementById('aOut').textContent === '—'`, 3000), 'and from Home: ' + (await tile()));
    await h.evalJs(`window.__frame('B401B0340')`);
    assert.equal(await outside(h), 3.25, 'MsgID 27 takes over');
    assert.ok(await h.until(`document.getElementById('aOut').textContent.indexOf('3.') === 0`, 3000), 'Home shows it: ' + (await tile()));
    state.valid = true; state.temp = 9.4;
    assert.ok(await h.until('window.OTGWv2.model.outside === 9.4', 8000), 'the next good answer brings the weather value back');
    assert.ok(await h.until(`document.getElementById('aOut').textContent === '9.4°'`, 3000), 'on Home too: ' + (await tile()));
    assert.equal(await h.evalJs('window.__loaded'), loaded, 'the page was not loaded again');
    assert.deepEqual(h.exceptions, []);
  } finally { await h.close(); }
});
