// TASK-3854 (Robert 2026-12-25): a hidden tab keeps fetching the values that the live link does not carry, so the graph
// can be drawn with everything when the tab is shown again. Before, a hidden tab asked nothing (TASK-1741) and the points
// it recorded from the live link had no SAT target, SAT room, weather outside, Dallas, BLE, S0
// or SAT zone value.
//
// Drives the REAL v2.html/v2.js in headless Chrome against a fake device, on a VIRTUAL clock: the page's timers and
// Date.now run on it, it stands still while a request is open, and it moves only when the test says so. So 10 minutes take
// a second or so and machine load cannot change the outcome. A tab that is hidden for 5 minutes gets its timers only at whole
// minutes, all together, as Chrome does (intensive throttling, Chrome 88). That is a model of the browser, not the browser.
// The graph's samples are read through the page's own CSV export.
// Point OTGW_DATA_DIR at an older copy of data/ to see it red.
//
// Run: node --test tests/webui/hidden-tab-keeps-data-3854.test.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { startPage, CHROME } from './lib/page-harness.mjs';

const SKIP = { skip: !CHROME && 'no Chrome' };
const MIN = 60000;

// framesFree: the messages of the live link keep coming while the timers are held up; false holds them up as well, so
// that only the timers can keep the data going. ps: the socket is open but carries no frames (PS=1).
const clock = ({ framesFree, ps }) => `(function () {
  var nst = window.setTimeout.bind(window), f0 = window.fetch.bind(window);
  var v = Date.now(), list = [], seq = 0, hiddenAt = 0, held = [];
  window.__release = function () { window.__hold = ''; held.splice(0).forEach(function (f) { f(); }); };
  window.__hidden = false; window.__open = 0; window.__peak = 0; window.__req = []; window.__csv = null;
  Date.now = function () { return Math.round(v); };
  function add(fn, d, per, free) { list.push({ id: ++seq, fn: fn, due: v + Math.max(0, +d || 0), per: per, free: free }); return seq; }
  window.setTimeout = function (fn, d) { var a = [].slice.call(arguments, 2); return add(function () { if (typeof fn === 'function') fn.apply(window, a); }, d, 0); };
  window.setInterval = function (fn, d) { var a = [].slice.call(arguments, 2); return add(function () { fn.apply(window, a); }, d, Math.max(1, +d || 0)); };
  window.clearTimeout = window.clearInterval = function (id) { list = list.filter(function (x) { return x.id !== id; }); };
  function eff(x) {
    var due = Math.max(x.due, v);
    return (window.__hidden && !x.free && v - hiddenAt >= 300000) ? Math.ceil(due / 60000) * 60000 : due;
  }
  window.fetch = function (u, o) {
    var url = String(u && u.url || u), api = url.indexOf('/api/') >= 0;
    // window.__hold: requests with this text get no answer until __release(); the clock goes on meanwhile
    if (window.__hold && url.indexOf(window.__hold) >= 0) {
      window.__req.push({ u: url, t: v, h: window.__hidden });
      return new Promise(function (ok) { held.push(function () { ok(window.fetch(u, o).then(function (r) { window.__req.pop(); return r; })); }); });
    }
    window.__open++;
    if (api) { window.__req.push({ u: url, t: v, h: window.__hidden }); if (window.__hidden && window.__open > window.__peak) window.__peak = window.__open; }
    return f0(u, o).then(function (r) { return r.arrayBuffer().then(function (b) { return new Response(b, { status: r.status, headers: r.headers }); }); })
      .finally(function () { window.__open--; });
  };
  var settle = function () { return new Promise(function (ok) { (function again(n) { nst(function () { if (window.__open) again(0); else if (n < 2) again(n + 1); else ok(); }, 0); })(0); }); };
  window.__advance = async function (ms) {
    var end = v + ms;
    for (;;) {
      await settle();
      var x = null, at = 0;
      list.forEach(function (y) { var e = eff(y); if (!x || e < at || (e === at && y.id < x.id)) { x = y; at = e; } });
      if (!x || at > end) break;
      v = at;
      if (x.per) x.due = v + x.per; else list = list.filter(function (y) { return y !== x; });
      try { x.fn(); } catch (e) { console.error(e); }
    }
    v = end; await settle();
    return true;
  };
  window.__jump = function (ms) { v += ms; };   // the machine slept: time passed and nothing ran
  Object.defineProperty(Document.prototype, 'hidden', { configurable: true, get: function () { return window.__hidden; } });
  Object.defineProperty(Document.prototype, 'visibilityState', { configurable: true, get: function () { return window.__hidden ? 'hidden' : 'visible'; } });
  window.__show = function (on) { window.__hidden = !on; if (!on) hiddenAt = v; document.dispatchEvent(new Event('visibilitychange')); };
  function FakeWS() {
    var s = this; s.readyState = 0; window.__ws = s;
    if (window.__noLink) { add(function () { s.close(); }, 10, 0, true); return; }
    add(function () { s.readyState = 1; if (s.onopen) s.onopen({}); }, 10, 0, true);
    add(function () { if (s.readyState === 1 && s.onmessage) s.onmessage({ data: window.__quiet ? '{"type":"keepalive"}' : ${ps ? `'{"type":"keepalive"}'`
    : `'12:00:00.000000 ' + '                   ' + 'B40193200'`} }); }, 5000, ${ps ? 30000 : 5000}, ${framesFree});
  }
  FakeWS.prototype.send = function () {}; FakeWS.prototype.close = function () { this.readyState = 3; if (this.onclose) this.onclose({}); };
  FakeWS.OPEN = 1; window.WebSocket = FakeWS;
  URL.createObjectURL = function (b) { b.text().then(function (x) { window.__csv = x; }); return '#'; };
  HTMLAnchorElement.prototype.click = function () {};
  try { localStorage.setItem('otgw-v2-page', 'monitor'); localStorage.setItem('otgw-v2-montab', 'mgraph'); } catch (e) {}
})();`;

const ADDR = '28AA000000000001', MAC = 'A4:C1:38:00:00:01', BUSY = { __status: 503 };
const col = (n, x) => Array.from({ length: n }, () => x);
// The device's own history: 2 hours in slots of 2 minutes, with values that differ from the live ones.
const history = () => ({ interval_s: 120, newest_age_ms: 0, count: 60, scale: 10, flow: col(60, 444), ret: col(60, 333), chSet: col(60, 450),
  roomSet: col(60, 190), room: col(60, 188), outside: col(60, 77), mod: col(60, 30), flame: col(60, 0), dhw_on: col(60, 0), ch: col(60, 0),
  satTarget: col(60, 199), satRoom: col(60, 188) });

async function open(opts = {}) {
  const st = { sat: true, extra: true, sensors: opts.sensors !== false, hist: false, ps: !!opts.ps, satFail: 0 };
  const api = (m, p) => {
    if (p.endsWith('/v2/health')) return { health: { otgwconnected: true, mqttconnected: true, boiler_age_s: 3, wifirssi: -60 } };
    if (p.endsWith('/v2/sat/status')) {
      if (!st.sat || (st.satFail && --st.satFail >= 0)) return BUSY;
      return { enabled: true, active: true, target_temp: 21.5, room_temp: 20.4, room_temp_source: 'thermostat', final_setpoint: 42, flow_temp: 50, zones: st.sensors ? [{ index: 1, room_temp: 19.5, setpoint: 20, active: true }] : [] };
    }
    if (p.endsWith('/v2/sat/weather')) return st.extra ? { enabled: true, valid: true, temperature: 8.3 } : BUSY;
    if (p.endsWith('/v2/sensors')) {
      if (!st.sensors) return { sensors: { s0: { enabled: false, epoch: 0 } } };
      return st.extra ? { sensors: { devices: { [ADDR]: { temp: 33.3, epoch: 1 } }, s0: { enabled: true, power_kw: 1.25, total: 700, epoch: 1 } } } : BUSY;
    }
    if (p.endsWith('/v2/sat/ble/discovery')) {
      if (!st.sensors) return { psram: 1, ble_enable: false, sensors: [] };
      return st.extra ? { psram: 1, ble_enable: true, sensors: [{ mac: MAC, label: 'Attic', valid: true, temp: 18.2, hum: 55 }] } : BUSY;
    }
    if (p.endsWith('/v2/device/time')) return { devtime: { psmode: st.ps } };
    if (p.endsWith('/v2/otgw/otmonitor')) return { otmonitor: { boilertemperature: { value: 55, epoch: 1 } } };
    if (p.endsWith('/v2/graph/history')) return st.hist ? history() : { interval_s: 120, newest_age_ms: 0, count: 0, scale: 10 };
    return undefined;
  };
  const h = await startPage({ api, beforeScript: clock({ framesFree: opts.framesFree !== false, ps: st.ps }) });
  h.st = st;
  // One minute per call: a CDP call has a deadline.
  h.go = async (ms) => { for (let left = ms; left > 0; left -= MIN) await h.evalJs(`window.__advance(${Math.min(MIN, left)})`); };
  h.show = (on) => h.evalJs(`window.__show(${on})`);
  h.now = () => h.evalJs('Date.now()');
  h.reqs = async (from = 0) => JSON.parse(await h.evalJs('JSON.stringify(window.__req)')).filter((r) => r.t >= from);
  h.csv = async (from = 0) => {
    await h.evalJs(`window.__csv = null; Array.from(document.querySelectorAll('#mgraph .tbtn')).find(function (b) { return /csv/i.test(b.textContent); }).click()`);
    assert.ok(await h.until('window.__csv !== null', 5000), 'the CSV export gave a file');
    const lines = (await h.evalJs('window.__csv')).split('\n'), head = lines[0].split(',');
    return lines.slice(1).map((l) => Object.fromEntries(l.split(',').map((x, i) => [head[i], x === '' ? null : Number(x)]))).filter((r) => r.epoch_ms >= from);
  };
  try {
    assert.ok(await h.until('window.OTGWv2 && document.getElementById("mgraph").classList.contains("active")', 15000), 'the graph is open');
    await h.go(3 * MIN);   // start-up done, every value was asked at least once
  } catch (e) { await h.close(); throw e; }
  return h;
}
const POLLED = ['satTarget', 'satRoom', 'outside', 'd_' + ADDR, 'ble_' + MAC + '_temp', 'ble_' + MAC + '_hum', 's0_kw', 'zone_1_room'];
const empties = (rows, k) => rows.filter((r) => r[k] === null || r[k] === undefined).length;

for (const framesFree of [true, false]) {
  test('10 minutes hidden, ' + (framesFree ? 'live link running' : 'live link and timers held up') + ': no point misses a value, at most 1 request at a time', SKIP, async () => {
    const h = await open({ framesFree });
    try {
      h.st.satFail = 0;
      const t0 = await h.now();
      await h.show(false);
      await h.go(6 * MIN);
      h.st.satFail = 1;   // one refusal, while the timers come once a minute
      await h.go(4 * MIN);
      const rows = await h.csv(t0);
      assert.ok(rows.length >= (framesFree ? 100 : 50), rows.length + ' points recorded while hidden');
      for (const k of ['flow', ...POLLED]) assert.equal(empties(rows, k), 0, k + ': empty in ' + empties(rows, k) + ' of ' + rows.length + ' points');
      const r = (await h.reqs(t0)).filter((x) => x.h);
      assert.equal(h.st.satFail, 0, 'the refusal was given');
      assert.ok(await h.evalJs('window.__peak') <= 1, 'peak ' + await h.evalJs('window.__peak') + ' requests in flight');
      assert.ok(r.length <= 4 * 14, r.length + ' requests in 10 minutes');
      const other = r.filter((x) => !/\/v2\/(sat\/status|sat\/weather|sat\/ble\/discovery|sensors)$/.test(x.u)).map((x) => x.u);
      assert.deepEqual(other, [], 'only what the graph needs');
    } finally { await h.close(); }
  });
}

test('PS=1 (the live link carries no frames): the graph keeps its points while hidden', SKIP, async () => {
  const h = await open({ ps: true });
  try {
    const t0 = await h.now();
    await h.show(false);
    await h.go(10 * MIN);
    const t = [t0, ...(await h.csv(t0)).filter((r) => r.flow === 55).map((r) => r.epoch_ms), t0 + 10 * MIN];
    const gap = Math.max(...t.slice(1).map((x, i) => x - t[i]));
    assert.ok(gap < 150000, 'longest time without a point: ' + Math.round(gap / 1000) + ' s (a line breaks at 150 s)');
    assert.ok(await h.evalJs('window.__peak') <= 1, 'peak ' + await h.evalJs('window.__peak') + ' requests in flight');
  } finally { await h.close(); }
});

test('a value that can no longer be asked is not recorded as a live one', SKIP, async () => {
  const h = await open();
  try {
    h.st.sat = h.st.extra = false;
    const t0 = await h.now();
    await h.show(false);
    await h.go(10 * MIN);
    const late = await h.csv(t0 + 3 * MIN);
    assert.ok(late.length > 50, late.length + ' points');
    for (const k of POLLED) assert.equal(empties(late, k), late.length, k + ' still recorded after 3 minutes without an answer');
  } finally { await h.close(); }
});

test('shown again: the graph is drawn at once, and the device history fills the empty values and the time asleep', SKIP, async () => {
  const h = await open();
  try {
    const t0 = await h.now();
    await h.show(false);
    h.st.sat = false;               // the device is too busy for sat/status: points without SAT values
    await h.go(10 * MIN);
    const before = await h.csv(t0);
    assert.ok(empties(before, 'satTarget') > 50, 'the case has points without a SAT target');
    await h.evalJs(`window.__jump(${20 * MIN})`);   // asleep for 20 minutes
    h.st.sat = h.st.hist = true;
    const drawn = await h.evalJs(`(function () { document.getElementById('gSer').innerHTML = ''; window.__show(true); return document.getElementById('gSer').innerHTML.length; })()`);
    assert.ok(drawn > 0, 'the graph is drawn in the same moment the tab is shown');
    const t1 = await h.now();
    await h.go(10000);
    assert.equal((await h.reqs(t1)).filter((r) => /graph\/history/.test(r.u)).length, 1, 'one request for the device history');
    const rows = await h.csv(t0);
    // The 5 s point of the moment that the tab is shown can be recorded before the first SAT answer. The page did not know
    // the value then, and the history of the gateway does not reach that far yet, so that one point may stay empty.
    const filled = rows.filter((r) => r.epoch_ms !== t1 - t1 % 5000);
    assert.ok(rows.length - filled.length <= 1, 'one point left out at most');
    for (const k of ['satTarget', 'satRoom']) {
      assert.equal(empties(filled, k), 0, k + ' still empty in ' + empties(filled, k) + ' of ' + filled.length + ' points');
      const has = rows.filter((r) => r[k] !== null && r[k] !== undefined).map((r) => r.epoch_ms);
      assert.ok(Math.max(...has.slice(1).map((x, i) => x - has[i])) <= 150000, k + ' is drawn without a break');
    }
    const own = rows.filter((r) => r.epoch_ms < t0 + 2 * MIN);
    assert.ok(own.length > 10 && own.every((r) => r.satTarget === 21.5), 'a value the page had is not overwritten: ' + [...new Set(own.map((r) => r.satTarget))]);
    assert.ok(before.every((b) => rows.some((r) => r.epoch_ms === b.epoch_ms && r.flow === 50)), 'the live flow of 50 stays');
    const ts = rows.map((r) => r.epoch_ms), gap = Math.max(...ts.slice(1).map((x, i) => x - ts[i]));
    assert.ok(gap <= 150000, 'longest hole ' + Math.round(gap / 1000) + ' s');
  } finally { await h.close(); }
});

test('a laptop that slept with the page in view asks the device history again', SKIP, async () => {
  const h = await open();
  try {
    h.st.hist = true;
    await h.evalJs(`window.__jump(${20 * MIN})`);
    const t1 = await h.now();
    await h.go(40000);
    assert.equal((await h.reqs(t1)).filter((r) => /graph\/history/.test(r.u)).length, 1, 'one request for the device history');
  } finally { await h.close(); }
});

test('a short look at another tab costs no extra request', SKIP, async () => {
  const h = await open();
  try {
    const t0 = await h.now();
    await h.show(false); await h.go(5000); await h.show(true);
    assert.equal((await h.reqs(t0)).filter((r) => r.h || /graph\/history/.test(r.u)).length, 0, 'requests: ' + (await h.reqs(t0)).map((r) => r.u));
  } finally { await h.close(); }
});

test('a gateway without BLE, Dallas and S0 is asked for none of them while hidden', SKIP, async () => {
  const h = await open({ sensors: false });
  try {
    const t0 = await h.now();
    await h.show(false); await h.go(5 * MIN);
    const r = (await h.reqs(t0)).filter((x) => x.h).map((x) => x.u);
    assert.ok(r.some((u) => u.endsWith('/v2/sat/status')), 'the round runs');
    assert.deepEqual(r.filter((u) => /sensors|ble/.test(u)), []);
  } finally { await h.close(); }
});

test('a round that hung does not go on beside the next one', SKIP, async () => {
  const h = await open();
  try {
    const t0 = await h.now();
    await h.evalJs(`window.__hold = 'sat/status'; window.__show(false)`);
    await h.go(4 * MIN);      // the round waits for sat/status; after 2 minutes a new one starts and waits too
    const rounds = (await h.reqs(t0)).filter((r) => /sat\/status/.test(r.u)).length;
    assert.ok(rounds >= 2, rounds + ' rounds started');
    const t1 = await h.now();
    await h.evalJs('window.__release(); window.__advance(0)');   // the clock stands still while the round goes on
    const n = {};
    (await h.reqs(t1)).forEach((r) => { const u = r.u.replace(/^.*\/api\//, ''); n[u] = (n[u] || 0) + 1; });
    assert.equal(n['v2/sat/weather'], 1, 'the newest round goes on: ' + JSON.stringify(n));
    for (const u of ['v2/sensors', 'v2/sat/ble/discovery']) assert.equal(n[u], 1, 'only one round goes on: ' + JSON.stringify(n));
  } finally { await h.close(); }
});

test('without a live link the values of the boiler come from the round, not from a timer beside it', SKIP, async () => {
  const h = await open();
  try {
    const t0 = await h.now();
    await h.show(false);
    await h.evalJs('window.__noLink = true; window.__ws.close()');
    await h.go(10 * MIN);
    const r = (await h.reqs(t0)).filter((x) => x.h), n = (p) => r.filter((x) => x.u.endsWith(p)).length;
    assert.ok(n('/otgw/otmonitor') >= 8, n('/otgw/otmonitor') + ' otmonitor requests in 10 minutes');
    assert.ok(n('/otgw/otmonitor') <= n('/sat/status'), n('/otgw/otmonitor') + ' otmonitor requests in ' + n('/sat/status') + ' rounds');
    const t = [t0, ...(await h.csv(t0)).filter((x) => x.flow !== null).map((x) => x.epoch_ms), t0 + 10 * MIN];
    assert.ok(Math.max(...t.slice(1).map((x, i) => x - t[i])) < 150000, 'no hole in the flow line');
  } finally { await h.close(); }
});

test('a silent bus: a sensor answer does not record the last boiler values as live ones', SKIP, async () => {
  const h = await open();
  try {
    await h.evalJs('window.__quiet = true');   // the bus is silent; the gateway keeps the link open with its keepalive
    await h.go(3 * MIN);
    const t0 = await h.now();
    await h.go(3 * MIN);
    const rows = await h.csv(t0);
    assert.ok(rows.length >= 5, rows.length + ' points from the sensor answers');
    assert.equal(rows.filter((r) => r.flow !== null).length, 0, 'flow recorded after 3 minutes of silence');
    assert.equal(empties(rows, 'd_' + ADDR), 0, 'the sensor itself is recorded');
  } finally { await h.close(); }
});
