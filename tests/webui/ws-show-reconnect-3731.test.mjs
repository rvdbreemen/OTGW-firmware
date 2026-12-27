// TASK-3731 guard (GitHub #746): when the page becomes visible again it connects the live link at once, and the live link state
// follows the socket (onopen/onclose) instead of waiting for the 15 s health poll.
//
// Runs the REAL code of data/v2.js: the connectWs() block and the visibilitychange handler are cut out and run against a fake
// WebSocket, fake timers and a fake document. OTGW_V2_JS=<older v2.js> shows it red.
//
// Run: node --test tests/webui/ws-show-reconnect-3731.test.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const V2JS = process.env.OTGW_V2_JS || path.join(HERE, '..', '..', 'src', 'OTGW-firmware', 'data', 'v2.js');
const SRC = fs.readFileSync(V2JS, 'utf8');

function cut(from, to) {
  const a = SRC.indexOf(from), b = SRC.indexOf(to, a);
  assert.ok(a >= 0 && b > a, 'not found in ' + V2JS + ': ' + from);
  return SRC.slice(a, b);
}

function page() {
  const timers = []; const sockets = []; const shown = []; let listener = null;
  const setT = (fn, ms) => { timers.push({ fn, ms, id: timers.length + 1 }); return timers.length; };
  const clearT = (id) => { if (timers[id - 1]) timers[id - 1].dead = true; };
  function FakeWS() { this.readyState = 0; this.close = () => {}; sockets.push(this); }
  // a small DOM for the real renderConnStrip(): the bar at the top is the text of its one button
  const el = () => ({ textContent: '', children: [], appendChild(c) { this.children.push(c); }, addEventListener() {} });
  const strip = el(); const text = (n) => n.textContent + n.children.map(text).join('|');
  Object.defineProperty(strip, 'textContent', { get: () => '', set: () => { strip.children = []; } });
  const doc = { hidden: false, addEventListener: (n, fn) => { if (n === 'visibilitychange') listener = fn; }, createElement: el,
    getElementById: (id) => (id === 'connStrip' ? strip : null) };
  const body = `
    var ws = null, wsTimer = null, wsOpenMs = 0, wsLastMsgMs = 0, WS_PATH = '/ws', BASE = '', location = { protocol: 'http:', host: 'x' };
    var psMode = false, gDallas = null, satPollTimer = null, blePollTimer = null, healthSeen = false,
      CONN = { ws: { s: 'st-unknown', detail: '' }, mqtt: { s: 'st-ok' }, wifi: { s: 'st-ok' }, boiler: { s: 'st-ok' }, therm: { s: 'st-ok' } };
    function noteWsMark() {} function onWsMessage() {} function fetchSeed() {} function renderConnDetail() {}
    function renderConnMap() { SHOWN.push(CONN.ws.s); } function scheduleRender() {} function showPage() {}
    function t(k, p) { return k + (p && p.count ? ' ' + p.count : ''); }
    function dropWeatherOutside() {} function fetchWeather() {} function fetchConn() {} function fetchSatPage() {} function fetchSatStatus() {}
    function pollDallasDiscovery() {} function fetchBle() {}
    var gHistFails = 0, hidLastMs = 0, HID_DUE_MS = 45000, HID_FIRST_MS = 15000;   // TASK-3854
    function hiddenRound() {} function graphHistoryAgain() {} function isMonitorVisible() { return false; } function renderGraph() {}
    ${cut('function renderConnStrip()', '// Keep the firmware-style header status pill')} }
    ${cut('function connectWs()', '// ---------- render scheduling')}
    ${cut('var hiddenSince = 0;', '// Hooks for later phases')}
    return { live: setLiveLink, seen: function () { healthSeen = true; renderConnStrip(); }, connectWs: connectWs, conn: CONN, pause: function () { wsPaused = true; }, state: function () { return { attempt: wsAttempt, hasTimer: !!wsTimer, paused: wsPaused }; },
             grow: function (n) { wsAttempt = n; } };
  `;
  const api = new Function('WebSocket', 'setTimeout', 'clearTimeout', 'document', 'SHOWN', body)(FakeWS, setT, clearT, doc, shown);
  const hide = () => { doc.hidden = true; listener(); };
  const show = () => { doc.hidden = false; listener(); };
  return { api, sockets, timers, shown, hide, show, bar: () => text(strip).split('|')[1] };
}
// a socket that opened and then dropped while the page was away: ws is null and a retry is waiting
function dropped() {
  const p = page();
  p.api.connectWs();
  p.sockets[0].readyState = 1; p.sockets[0].onopen();
  p.hide();
  p.sockets[0].readyState = 3; p.sockets[0].onclose();
  return p;
}

test('show with no socket: exactly one connect at once, the waiting retry is cancelled', () => {
  const p = dropped();
  assert.equal(p.sockets.length, 1);
  p.show();
  assert.equal(p.sockets.length, 2, 'connects on show, also after less than 15 s');
  assert.equal(p.api.state().hasTimer, false, 'the pending retry is cleared');
  assert.ok(p.timers.every((x) => x.dead || x.ms < 4000), 'no live reconnect timer left');
  p.show();
  assert.equal(p.sockets.length, 2, 'a second show while connecting does not connect again');
});

test('show while paused (flapping endpoint) does not connect', () => {
  const p = dropped();
  p.api.pause();
  p.show();
  assert.equal(p.sockets.length, 1);
});

test('the live link follows the socket without a health poll', () => {
  const p = page();
  p.api.connectWs();
  p.sockets[0].readyState = 1; p.sockets[0].onopen();
  assert.equal(p.api.conn.ws.s, 'st-ok');
  assert.equal(p.shown.at(-1), 'st-ok', 'and the map is drawn with it');
  p.sockets[0].readyState = 3; p.sockets[0].onclose();
  assert.equal(p.api.conn.ws.s, 'st-down');
});

test('a late onclose after show connects at once, not after the backoff', () => {
  const p = page();
  p.api.connectWs();
  p.api.grow(4);
  p.sockets[0].readyState = 2;   // closing, onclose not delivered yet
  p.hide(); p.show();
  assert.equal(p.sockets.length, 1, 'no second socket next to a closing one');
  p.sockets[0].readyState = 3; p.sockets[0].onclose();
  assert.equal(p.sockets.length, 2);
});

function cycle(p, away) {   // the newest socket opens, the page hides for a moment, the socket drops
  const s = p.sockets.at(-1);
  s.readyState = 1; s.onopen();
  if (away) p.hide();
  s.readyState = 3; s.onclose();
  if (away) p.show();
}
test('quick app switches never pause the page', () => {
  const p = page(); p.api.connectWs();
  for (let i = 0; i < 5; i++) cycle(p, true);
  assert.equal(p.api.state().paused, false);
  assert.equal(p.sockets.length, 6, 'one connect per show');
});
test('a socket that drops three times while the page stays visible still pauses', () => {
  const p = page(); p.api.connectWs();
  for (let i = 0; i < 3; i++) { cycle(p, false); if (i < 2) p.api.connectWs(); }
  assert.equal(p.api.state().paused, true);
});
test('a drop after the page came back counts again for the next socket', () => {
  const p = page(); p.api.connectWs();
  cycle(p, true);
  for (let i = 0; i < 3; i++) { cycle(p, false); if (i < 2) p.api.connectWs(); }
  assert.equal(p.api.state().paused, true);
});

test('show with an open socket that has been silent for 40 s replaces it; a talking one stays', () => {
  const real = Date.now; let now = 1e6; Date.now = () => now;
  try {
    for (const [silent, closes] of [[39000, 0], [41000, 1]]) {
      const p = page(); let n = 0;
      p.api.connectWs();
      const s = p.sockets[0]; s.close = () => { n++; s.readyState = 2; };
      s.readyState = 1; s.onopen();
      p.hide(); now += silent; p.show();
      assert.equal(n, closes, silent + ' ms');
      if (closes) { s.readyState = 3; s.onclose(); assert.equal(p.sockets.length, 2, 'connects at once'); }
    }
  } finally { Date.now = real; }
});

// TASK-3914 (GitHub #746, third point): while the first attempt runs the link says "connecting" and is no fault.
test('the first attempt after opening the page shows "connecting"; when it fails the link is down, also during the retry', () => {
  const p = page(); p.api.connectWs(); p.api.live();
  assert.equal(p.api.conn.ws.s, 'st-unknown'); assert.equal(p.api.conn.ws.detail, 'graph.conn_ws_connecting');
  p.sockets[0].readyState = 3; p.sockets[0].onclose();
  assert.equal(p.api.conn.ws.s, 'st-down'); assert.equal(p.api.conn.ws.detail, 'graph.conn_ws_reconnecting');
  p.api.connectWs(); p.api.live(); assert.equal(p.api.conn.ws.s, 'st-down', 'a retry after a failure is still a fault');
});
test('back on the screen: "connecting" at once for the new attempt, and down when that fails', () => {
  const p = dropped(); assert.equal(p.api.conn.ws.s, 'st-down');
  p.show(); assert.equal(p.api.conn.ws.s, 'st-unknown'); assert.equal(p.shown.at(-1), 'st-unknown', 'drawn at once');
  p.sockets[1].readyState = 3; p.sockets[1].onclose(); assert.equal(p.api.conn.ws.s, 'st-down');
});
test('a socket that was closing when the page came back: the next attempt is a first one too', () => {
  const p = page(); p.api.connectWs(); p.sockets[0].readyState = 1; p.sockets[0].onopen(); p.sockets[0].readyState = 2;
  p.hide(); p.show(); p.sockets[0].readyState = 3; p.sockets[0].onclose();
  assert.equal(p.sockets.length, 2); assert.equal(p.api.conn.ws.s, 'st-unknown');
});

// Review of TASK-3914 by otgw-dev-2: three moments right after the page is back on the screen.
test('back with a socket that looks open but is dead: "connecting" at once, before its onclose', () => {
  const real = Date.now; let now = 1e6; Date.now = () => now;
  try {
    const p = page(); p.api.connectWs(); const s = p.sockets[0]; s.close = () => { s.readyState = 2; };
    s.readyState = 1; s.onopen(); p.api.seen(); assert.equal(p.bar(), 'conn.all_ok');
    p.hide(); now += 60000; p.show();
    assert.equal(p.shown.at(-1), 'st-unknown', 'drawn at once');
    p.api.live(); assert.equal(p.api.conn.ws.s, 'st-unknown', 'and still so when the health poll of the same return answers');
    assert.equal(p.api.conn.ws.detail, 'graph.conn_ws_connecting');
    s.readyState = 3; s.onclose(); assert.equal(p.api.conn.ws.s, 'st-unknown');
    p.sockets[1].readyState = 3; p.sockets[1].onclose(); assert.equal(p.api.conn.ws.s, 'st-down', 'the new attempt failed');
  } finally { Date.now = real; }
});
test('back while an attempt is under way: "connecting", and down when that one fails', () => {
  const p = dropped(); p.api.connectWs(); p.api.live(); assert.equal(p.api.conn.ws.s, 'st-down');
  p.show(); assert.equal(p.sockets.length, 2, 'the running attempt is kept');
  assert.equal(p.shown.at(-1), 'st-unknown'); p.api.live(); assert.equal(p.api.conn.ws.s, 'st-unknown');
  p.sockets[1].readyState = 3; p.sockets[1].onclose(); assert.equal(p.api.conn.ws.s, 'st-down');
});
test('back while the gateway cannot be reached: the bar never says that all is connected; a real fault still counts', () => {
  const p = dropped(); p.api.seen(); assert.equal(p.bar(), 'conn.issues 1');
  p.show(); assert.equal(p.bar(), 'graph.conn_checking', 'the attempt runs');
  p.api.conn.boiler.s = 'st-down'; p.api.seen(); assert.equal(p.bar(), 'conn.issues 1', 'another part is down');
  p.api.conn.boiler.s = 'st-warn'; p.api.seen(); assert.equal(p.bar(), 'conn.degraded 1');
  p.api.conn.boiler.s = 'st-ok';
  p.sockets[1].readyState = 3; p.sockets[1].onclose(); assert.equal(p.bar(), 'conn.issues 1', 'the attempt failed');
  p.api.connectWs(); p.sockets[2].readyState = 1; p.sockets[2].onopen(); assert.equal(p.bar(), 'conn.all_ok');
});
test('back with a healthy socket: nothing changes', () => {
  const p = page(); p.api.connectWs(); p.sockets[0].readyState = 1; p.sockets[0].onopen(); p.api.seen();
  p.hide(); p.show(); p.api.live(); assert.equal(p.api.conn.ws.s, 'st-ok'); assert.equal(p.bar(), 'conn.all_ok');
});
