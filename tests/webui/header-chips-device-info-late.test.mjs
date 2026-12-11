// The two header chips (hostname + version, IP + Wi-Fi bars) start as three dots in v2.html and were filled once, 1200 ms
// after load, from device/info. fetchWithRetry gives up after 3 tries; a busy unit (503, ADR-300 memory rule) then left the
// chips empty until a page reload, and a later device/info that succeeded (another part of the page asked for it) did not
// fill them either, because only that one startup callback did.
//
// Now: any successful device/info fills the chips, and a failed start arms a retry timer (4, 8, 16, 32 s, then 60 s) that makes
// one device/info call at a time, pauses while the tab is hidden or the REST queue is full, and stops once the chips are
// filled. Until then the hostname chip shows the address the page was opened on and "v—" (never a version), and the IP chip
// shows that address when it is an IPv4 address.
//
// Drives the REAL v2.html/v2.js in headless Chrome against a fake device. OTGW_V2_JS=<older v2.js> shows it red.
//   1. device/info 503 on the first three tries (the startup retry), 200 afterwards: both chips fill within 20 s, no reload;
//      once filled no more device/info call is made.
//   2. device/info never succeeds: no endless dots, fallback text without a version, and a bounded number of calls with
//      never two device/info in flight.
//   3. a device/info asked by another part of the page (Advanced > Debug) fills the chips.
//   4. a hidden tab makes no retry call; when it is shown again the retry runs.
//   5. a full REST queue: the retry call waits for a slot (the device sees none, the queue never exceeds its limit) and runs
//      when a slot frees.
//
// Run: node --test tests/webui/header-chips-device-info-late.test.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { startPage, CHROME, sleep } from './lib/page-harness.mjs';

const skip = !CHROME && 'no Chrome';

const DEV = { hostname: 'otgw-bench', fwversion: '2.0.0-beta.580+abc', ipaddress: '192.168.88.63', ssid: 'MyWifi', wifiquality: 80,
  wifiquality_text: 'Good', otcommandinterface: 'PIC' };
const HEALTH = { status: 'UP', networkmode: 'Wifi', wifirssi: -60, otcommandinterface: 'PIC', otgwconnected: true };

// answers(n) -> 503 or 200 for the n-th (1-based) device/info call the device sees
function fakeDevice(answers) {
  let n = 0;
  const seen = [];
  const api = (method, p) => {
    if (p.endsWith('/v2/device/info')) { n++; const a = answers(n); seen.push(a); return a === 503 ? { __status: 503 } : { device: DEV }; }
    if (p.endsWith('/v2/health')) return { health: HEALTH };
    return undefined;
  };
  return { api, count: () => n, seen };
}

// Runs before the page scripts, so the page's REST queue wraps this fetch: every device/info takes 250 ms (so two at once would
// overlap and be counted); a URL containing /hold takes 12 s (to fill the REST queue); document.hidden follows window.__hid.
// otgw-sim-prompted silences maybePromptSimulation (12 s after load, its own device/info call that ignores a hidden tab), so
// the counts below are the start and the retry timer only.
const BEFORE = `(function () {
  try { localStorage.setItem('otgw-sim-prompted', '1'); } catch (e) { }
  var f = window.fetch.bind(window);
  window.__di = { cur: 0, max: 0 };
  window.__hid = false;
  Object.defineProperty(document, 'hidden', { get: function () { return window.__hid; } });
  window.fetch = function (i, o) {
    var u = (typeof i === 'string') ? i : (i && i.url) || '';
    if (u.indexOf('/hold') >= 0) return new Promise(function (r) { setTimeout(r, 12000); }).then(function () { return f(i, o); });
    if (u.indexOf('v2/device/info') < 0) return f(i, o);
    var d = window.__di; d.cur++; if (d.cur > d.max) d.max = d.cur;
    return new Promise(function (r) { setTimeout(r, 250); }).then(function () { return f(i, o); })
      .then(function (x) { d.cur--; return x; }, function (e) { d.cur--; throw e; });
  };
})();`;

const chips = (h) => h.evalJs(`JSON.stringify({ host: document.getElementById('hdrHost').textContent, net: document.getElementById('hdrNet').textContent })`)
  .then((s) => JSON.parse(s));
const filled = (c) => c.host.indexOf('otgw-bench') >= 0 && c.host.indexOf('v2.0.0-beta.580') >= 0 && c.net.indexOf('192.168.88.63') >= 0;
const started = (h) => h.until(`!!document.querySelector('.connsum')`, 40000);

test('device/info 503 on the first three tries, then 200: both chips fill within 20 s, and the retry stops once they are filled', { skip }, async () => {
  const dev = fakeDevice((n) => (n <= 3 ? 503 : 200));
  const h = await startPage({ api: dev.api, beforeScript: BEFORE });
  try {
    assert.ok(await started(h), 'v2.js started');
    const ok = await h.until(`document.getElementById('hdrHost').textContent.indexOf('otgw-bench') >= 0`, 20000);
    const c = await chips(h);
    assert.ok(ok && filled(c), 'the chips fill from the retry (got ' + JSON.stringify(c) + ', answers ' + dev.seen.join(',') + ')');
    const after = dev.count();
    await sleep(12000);   // longer than every wait of the timer up to the 16 s step
    assert.equal(dev.count(), after, 'no device/info call after the chips are filled');
    assert.deepEqual(h.exceptions, []);
  } finally { await h.close(); }
});

test('device/info never succeeds: no endless dots, no version number, a bounded number of calls, never two at once', { skip }, async () => {
  const dev = fakeDevice(() => 503);
  const h = await startPage({ api: dev.api, beforeScript: BEFORE });
  try {
    assert.ok(await started(h), 'v2.js started');
    await sleep(4500);   // the startup try ends at about 2.4 s
    const c = await chips(h);
    assert.ok(c.host.indexOf('…') < 0 && c.host.indexOf('v—') >= 0, 'hostname chip is a fallback, not the dots: ' + JSON.stringify(c));
    assert.ok(!/v\d/.test(c.host), 'the fallback names no version: ' + JSON.stringify(c.host));
    assert.ok(c.host.indexOf('127.0.0.1') >= 0, 'the fallback shows the address the page was opened on: ' + JSON.stringify(c.host));
    assert.ok(c.net.indexOf('127.0.0.1') >= 0 && c.net.indexOf('…') < 0, 'IP chip shows the IPv4 address it was opened on: ' + JSON.stringify(c.net));
    await sleep(34000);   // timer rounds 5, 14 and 32 s after the start (4, 8 and 16 s waits), each up to 3 tries; the next is due at 65 s
    const max = await h.evalJs(`window.__di.max`);
    assert.ok(dev.count() >= 6, 'the retry timer made calls: ' + dev.count());
    assert.ok(dev.count() <= 12, 'at most 3 start tries + 3 timer rounds of 3 tries, got ' + dev.count());
    assert.equal(max, 1, 'never two device/info calls in flight at once');
    assert.deepEqual(h.exceptions, []);
  } finally { await h.close(); }
});

test('a device/info asked by another part of the page (Advanced > Debug) fills the chips, with the retry timer paused', { skip }, async () => {
  let open = false;
  const dev = fakeDevice(() => (open ? 200 : 503));
  const h = await startPage({ api: dev.api, beforeScript: BEFORE });
  try {
    assert.ok(await started(h), 'v2.js started');
    assert.ok(await h.until(`document.getElementById('hdrHost').textContent.indexOf('v—') >= 0`, 8000), 'the start failed and showed the fallback');
    open = true;
    await h.evalJs(`window.__hid = true`);   // the retry timer skips a hidden tab, so only the page's own device/info call can fill the chips
    await h.evalJs(`document.querySelector('[data-page="advanced"]').click()`);
    await h.sleep(300);
    await h.evalJs(`(document.querySelector('#advTabs .subtab[data-adv="debug"]') || { click: function () {} }).click()`);
    const ok = await h.until(`document.getElementById('hdrHost').textContent.indexOf('otgw-bench') >= 0`, 6000);
    assert.ok(ok, 'chips filled (got ' + JSON.stringify(await chips(h)) + ', answers ' + dev.seen.join(',') + ')');
    assert.deepEqual(h.exceptions, []);
  } finally { await h.close(); }
});

test('a hidden tab makes no retry call; shown again, the retry runs', { skip }, async () => {
  let open = false;
  const dev = fakeDevice(() => (open ? 200 : 503));
  const h = await startPage({ api: dev.api, beforeScript: BEFORE });
  try {
    assert.ok(await started(h), 'v2.js started');
    assert.ok(await h.until(`document.getElementById('hdrHost').textContent.indexOf('v—') >= 0`, 8000), 'the start failed and showed the fallback');
    await h.evalJs(`window.__hid = true`);
    open = true;
    const before = dev.count();
    await sleep(15000);   // three timer waits of 4 s would have fired
    assert.equal(dev.count(), before, 'no device/info call while the tab is hidden');
    await h.evalJs(`window.__hid = false`);
    const ok = await h.until(`document.getElementById('hdrHost').textContent.indexOf('otgw-bench') >= 0`, 10000);
    assert.ok(ok, 'chips filled once the tab is shown (got ' + JSON.stringify(await chips(h)) + ')');
  } finally { await h.close(); }
});

test('a full REST queue: the retry call waits for a slot and never exceeds the limit; when a slot frees the retry runs', { skip }, async () => {
  let open = false;
  const dev = fakeDevice(() => (open ? 200 : 503));
  const h = await startPage({ api: dev.api, beforeScript: BEFORE });
  try {
    assert.ok(await started(h), 'v2.js started');
    assert.ok(await h.until(`document.getElementById('hdrHost').textContent.indexOf('v—') >= 0`, 8000), 'the start failed and showed the fallback');
    open = true;
    const before = dev.count();
    // two requests that take 12 s fill the page's queue (2 in flight until the device reports another limit)
    await h.evalJs(`fetch('/api/v2/hold1'); fetch('/api/v2/hold2'); 0`);
    let worst = 0;
    for (let i = 0; i < 17; i++) {   // 8.5 s: the first retry is due 4 s after the failed start
      await sleep(500);
      worst = Math.max(worst, await h.evalJs(`window.__otgwApiQueue.inFlight() - window.__otgwApiQueue.limit()`));
    }
    assert.ok(worst <= 0, 'the page never has more requests in flight than its limit (worst excess ' + worst + ')');
    assert.equal(dev.count(), before, 'the device sees no device/info call while the queue is full');
    const ok = await h.until(`document.getElementById('hdrHost').textContent.indexOf('otgw-bench') >= 0`, 15000);
    assert.ok(ok, 'chips filled after the queue freed (got ' + JSON.stringify(await chips(h)) + ')');
  } finally { await h.close(); }
});
