// TASK-3835 (ADR-401), unit 1: which report the page sends to the project's server, and when. After a firmware change the page
// sends one report without a question, only while the gateway says that sharing is on. Unit 2 to 4 (wizard step, header card,
// Settings card) have their own cases.
// Real v2.html/v2.js in headless Chrome, a fake gateway and a second local server on another origin. The real server cannot be
// reached: page-harness.mjs makes its name unresolvable. All values are invented.
//
// A case that expects "nothing is sent" also passes on a page without the feature. Each has the positive case R1 as its
// control, with the same gateway and one value changed.
//
// R10 to R17 and R19 to R26 (TASK-3870, ADR-407 and ADR-415): after a failure the page tries again after 1, 3, 5 and 10 minutes and then every 15,
// while it is open. Those waits are shortened, and the page keeps the real values in window.__waits.
//
// Run: node --test tests/webui/registration-3835.test.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { startPage, sleep, CHROME } from './lib/page-harness.mjs';

const MB = 1024 * 1024;
const FIELDS = ['board', 'chip', 'consent', 'flash_mb', 'fw', 'lat', 'lon', 'net', 'psram_mb', 'uid', 'wired'];
// The 10 s wait after page load is shortened, so a case takes seconds; R1 runs with the real wait.
const FAST = `(() => { const st = window.setTimeout; window.setTimeout = (f, ms, ...a) => st(f, ms === 10000 ? 1500 : ms === 15000 ? 1000 : ms, ...a); })();`;

// Only the timer of the next attempt: other timers of the page also last a minute.
const retryAfter = (wait) => FAST + `(() => { const st = window.setTimeout; window.__waits = []; window.setTimeout = (f, ms, ...a) => { const r = f && f.name === 'maybeRegister' && ms >= 60000; if (r) window.__waits.push(ms / 60000); return st(f, r ? ${wait} : ms, ...a); }; })();`;
const KEPT = `localStorage.getItem('otgw-reg-accepted')`;

// The gateway keeps the two values as the firmware does: 200 at once, the settings answer decides.
function gateway(over = {}) {
  const g = {
    share: 'on', reported: '2.0.0-beta.800', keys: true, storeStatus: 200, keeps: true, fail: {}, posts: [], onSettings: null,
    settings: { ui_onboarded: { value: true, type: 'b' }, locationlat: { value: 52.1567, type: 'f' }, locationlon: { value: 5.3812, type: 'f' },
      satweatherlat: { value: 52.1567, type: 'f' }, satweatherlon: { value: 5.3812, type: 'f' }, ui_locationoptout: { value: false, type: 'b' },
      updatecheck: { value: false, type: 'b' }, updatecheckasked: { value: true, type: 'b' } },
    device: { hostname: 'secret-host', ipaddress: '192.0.2.17', ssid: 'secret-ssid', macaddress: '02:00:00:AA:BB:CC', chipid: 'SECRETCHIP', fwversion: '2.0.0-beta.900+abc1234',
      hardware_type: 'otgw32', hardwaremode: 'OT-Direct', networkmode: 'WiFi', ethernetpresent: true, flash_size: 16 * MB, psram_size: 8 * MB - 4096,
      efuse_psram_cap: 1, chip_model: 'ESP32-S3R8' },
    rt: { id: 'abcdefg234', psram: true, optin: 2, consent_ver: 0, ask: false, enabled: false, svc: 0, capturing: false },
  };
  for (const k of Object.keys(over)) g[k] = (g[k] && typeof g[k] === 'object' && !Array.isArray(g[k])) ? Object.assign({}, g[k], over[k]) : over[k];
  for (const o of [g.settings, g.device, g.rt]) for (const k of Object.keys(o)) if (o[k] === undefined) delete o[k];
  g.api = (m, p, search, body) => {
    for (const k of Object.keys(g.fail)) if (g.fail[k] && m === 'GET' && p.endsWith('/v2/' + k)) { g.failed = (g.failed || 0) + 1; return { __status: 500 }; }
    if (p.endsWith('/v2/health')) g.healths = (g.healths || 0) + 1;
    if (p.endsWith('/v2/health')) return { health: { otcommandinterface: 'OT-Direct', wifirssi: -60, remote_telemetry: g.rt } };
    if (p.endsWith('/v2/device/info')) return { device: g.device };
    if (p.endsWith('/v2/settings') && m === 'POST') {
      const b = JSON.parse(body); g.posts.push(b);
      if (b.name === 'statisticsreported' && g.storeStatus === 200 && g.keeps) g.reported = b.value;
      return g.storeStatus === 200 ? {} : { __status: g.storeStatus, error: 'refused' };
    }
    if (p.endsWith('/v2/settings')) {
      g.reads = (g.reads || 0) + 1;
      if (g.onSettings) g.onSettings(g);
      const st = !g.keys ? {} : { statistics: { value: g.share === 'on', type: 'b' }, statisticsasked: { value: g.share !== 'never', type: 'b' },
        statisticsreported: { value: g.reported, type: 'r', maxlen: 32 } };
      return { settings: Object.assign({}, g.settings, st) };
    }
    return undefined;
  };
  return g;
}
const fields = (rec) => Object.fromEntries([...rec.body.matchAll(/name="([^"]+)"\r\n\r\n([\s\S]*?)\r\n--/g)].map((m) => [m[1], m[2]]));
// The rules of the server's table (TASK-3836, tested there against a real PocketBase): a record that it refuses fails here too.
const TEXT = (max) => new RegExp('^[A-Za-z0-9][A-Za-z0-9 ._()/-]{0,' + (max - 1) + '}$'), PLACE = /^(-?\d{1,3}(\.\d)?)?$/, MBS = /^\d{1,3}$/;
const RULES = { uid: /^[a-z2-7]{10}$/, fw: TEXT(40), board: TEXT(32), chip: TEXT(48), lat: PLACE, lon: PLACE, flash_mb: MBS, psram_mb: MBS,
  net: /^(ethernet|wifi)$/, wired: /^(yes|no)$/, consent: /^(not_possible|not_asked|no|yes)$/ };
const refused = (rec) => { const f = fields(rec); return Object.keys(RULES).filter((k) => !RULES[k].test(f[k] === undefined ? (k === 'lat' || k === 'lon' ? '' : '?!') : f[k])); };
const sentPosts = (h) => h.collected.filter((r) => r.method === 'POST');
const reportedPosts = (g) => g.posts.filter((b) => b.name === 'statisticsreported');

async function run(over, { answer = 201, fast = true, wait = 6000, expect = 1, host } = {}) {
  const g = gateway(over); g.answer = answer;
  const h = await startPage({ api: g.api, collector: (rec) => (g.answer === 201 && refused(rec).length ? 400 : g.answer), beforeScript: fast ? FAST : undefined, host });
  const t0 = Date.now();
  while (Date.now() - t0 < (expect ? 20000 : wait) && sentPosts(h).length < (expect || 1)) await sleep(100);
  await sleep(expect ? 1500 : 0);
  return { g, h, loadedAt: t0 };
}
async function record(over) {
  const { h } = await run(over);
  try { assert.equal(sentPosts(h).length, 1, 'one report'); assert.deepEqual(refused(sentPosts(h)[0]), [], 'the server accepts every field'); return fields(sentPosts(h)[0]); } finally { await h.close(); }
}
async function silent(over, opts) {
  const { g, h } = await run(over, Object.assign({ expect: 0 }, opts));
  try { assert.ok(g.reads >= 1, 'the page has read the settings'); assert.deepEqual(h.collected, [], 'nothing went to the server'); assert.deepEqual(h.exceptions, []); return g; } finally { await h.close(); }
}

test('registration, unit 1: the report after a firmware change', { skip: !CHROME && 'no Chrome' }, async (t) => {
  await t.test('R1 one report about 10 s after page load, the exact fields, stored on the gateway, nothing at the next load', async () => {
    const { g, h, loadedAt } = await run({}, { fast: false });
    try {
      assert.equal(sentPosts(h).length, 1, 'one report');
      const r = sentPosts(h)[0], f = fields(r);
      assert.equal(r.url, '/api/collections/registrations/records');
      assert.deepEqual(Object.keys(f).sort(), FIELDS);
      assert.deepEqual(f, { uid: 'abcdefg234', fw: '2.0.0-beta.900', lat: '52.2', lon: '5.4', board: 'otgw32', flash_mb: '16', psram_mb: '8',
        chip: 'ESP32-S3R8', net: 'wifi', wired: 'yes', consent: 'not_asked' });
      assert.ok(r.at - loadedAt > 7000, 'not in the busy first seconds: ' + (r.at - loadedAt) + ' ms');
      assert.deepEqual(reportedPosts(g), [{ name: 'statisticsreported', value: '2.0.0-beta.900', source: 'card' }]);
      await h.send('Page.reload'); await sleep(14000);
      assert.equal(sentPosts(h).length, 1, 'the next page load sends nothing');
    } finally { await h.close(); }
  });
  // A browser adds an Origin header with the address of the page to a plain POST to another server, also with no-referrer. On a gateway
  // that is its IP address or its host name. The page on "localhost" stands for the host name; the server is on 127.0.0.1.
  await t.test('R2 no header and no field holds the address or the host name of the page; no cookie, no referrer, no preflight', async () => {
    for (const host of ['127.0.0.1', 'localhost']) {
      const { h } = await run({}, { host });
      try {
        assert.equal(await h.evalJs('location.hostname'), host);
        assert.equal(h.collected.length, 1, 'the POST only, no OPTIONS');
        const { headers, body } = h.collected[0], all = JSON.stringify(headers) + body;
        assert.equal(headers.origin, 'null'); assert.equal(headers.cookie, undefined); assert.equal(headers.referer, undefined);
        assert.doesNotMatch(all, new RegExp('localhost|secret|192\\.0\\.2|02:00:00|SECRETCHIP|:' + h.PORT, 'i'));
      } finally { await h.close(); }
    }
  });
  await t.test('R2b a browser that cannot start the worker sends nothing at all', async () => {
    const g = gateway();
    const h = await startPage({ api: g.api, collector: () => 201, beforeScript: FAST + 'window.Worker = function () { throw new Error("no worker"); };' });
    try { await sleep(7000); assert.ok(g.reads >= 2, 'a report was due'); assert.deepEqual(h.collected, []); assert.deepEqual(reportedPosts(g), []); } finally { await h.close(); }
  });
  await t.test('R3 the consent value in its states', async () => {
    for (const [rt, want] of [[{ psram: false }, 'not_possible'], [{ optin: 0 }, 'no'], [{ optin: 1, consent_ver: 1 }, 'yes'], [{ optin: 1, consent_ver: 0 }, 'not_asked']]) {
      assert.equal((await record({ rt })).consent, want, JSON.stringify(rt));
    }
  });
  await t.test('R4 the place: 0.1 degree, empty when it is not set or not used', async () => {
    const place = (lat, lon, out) => ({ settings: { locationlat: { value: lat, type: 'f' }, locationlon: { value: lon, type: 'f' }, ui_locationoptout: { value: !!out, type: 'b' } } });
    for (const [over, lat, lon] of [[place(-33.8688, -0.04), '-33.9', '0.0'], [place(0, 0), '', ''], [place(52.1, 5.3, true), '', '']]) {
      const f = await record(over);
      assert.equal(f.lat, lat); assert.equal(f.lon, lon);
    }
  });
  await t.test('R5 a board without PSRAM, on the cable; and PSRAM that is in the chip but did not start', async () => {
    const a = await record({ device: { psram_size: 0, efuse_psram_cap: 0, flash_size: 4 * MB, networkmode: 'Ethernet', ethernetpresent: 'true', hardware_type: 'otgw-original', hardwaremode: 'PIC', chip_model: 'unknown' }, rt: { psram: false } });
    assert.deepEqual([a.psram_mb, a.flash_mb, a.net, a.wired, a.board, a.chip], ['0', '4', 'ethernet', 'yes', 'otgw-original', 'unknown']);
    const b = await record({ device: { psram_size: 0, efuse_psram_cap: 2, ethernetpresent: false } });
    assert.deepEqual([b.psram_mb, b.wired], ['2', 'no']);
  });
  await t.test('R6 after a downgrade one report follows as well', async () => {
    assert.equal((await record({ reported: '2.0.0-beta.950' })).fw, '2.0.0-beta.900');
  });
  await t.test('R7 nothing is sent: never asked, off, already reported, or a firmware without the three keys', async () => {
    for (const over of [{ share: 'never', reported: '' }, { share: 'off' }, { reported: '2.0.0-beta.900' }, { keys: false }]) {
      const g = await silent(over); assert.deepEqual(reportedPosts(g), [], JSON.stringify(over));
    }
  });
  await t.test('R8 nothing is sent while the gateway is not ready: hardware not known, own network, no or a wrong id, a value missing', async () => {
    for (const over of [{ device: { hardwaremode: 'Detecting' } }, { device: { apfallback: true } }, { rt: { id: '' } }, { rt: { id: 'otgw-' + '0123456789ab' } }, { device: { chip_model: undefined } }]) await silent(over);
  });
  await t.test('R9 switched off between the page load and the report: nothing is sent', async () => {
    const g = await silent({ onSettings: (x) => { if (x.reads > 1) x.share = 'off'; } });
    assert.ok(g.reads >= 2, 'the settings were read again before a report');
  });
  const until = async (fn, ms = 20000) => { const t0 = Date.now(); while (Date.now() - t0 < ms) { if (fn()) return true; await sleep(50); } return !!fn(); };
  const STORE = { name: 'statisticsreported', value: '2.0.0-beta.900', source: 'card' };
  // One page whose first report fails with this answer. fn starts after that report.
  async function failed(over, fn, { answer = 404, wait = 3000, script = '' } = {}) {
    const g = gateway(over); g.answer = answer;
    const h = await startPage({ api: g.api, collector: () => g.answer, beforeScript: script + retryAfter(wait) });
    try {
      assert.ok(await until(() => sentPosts(h).length === 1), 'the first report');
      await fn(g, h);
      assert.deepEqual(h.exceptions, []);
    } finally { await h.close(); }
  }
  await t.test('R10 refused or no answer: tried again after every failure, without a message; stored after a good answer, and then it stops', async () => {
    // 404: no table or a closed path. 403: this id is blocked. 429: more than 10 rows in an hour from one internet address.
    for (const answer of [404, 403, 429, 500, 'silent']) {
      await failed({}, async (g, h) => {
        assert.ok(await until(() => sentPosts(h).length === 3, 40000), 'a second and a third attempt at ' + answer);
        const at = sentPosts(h).map((r) => r.at);
        for (const i of [1, 2]) assert.ok(at[i] - at[i - 1] >= 2900, 'not before the wait is over: ' + (at[i] - at[i - 1]) + ' ms');
        assert.deepEqual(reportedPosts(g), [], 'not stored after ' + answer); assert.equal(await h.evalJs(KEPT), null, 'nothing kept in the browser after ' + answer);
        assert.equal(await h.evalJs(`document.getElementById('toast').classList.contains('show')`), false, 'no message to the user');
        g.answer = 201; const n = sentPosts(h).length;
        assert.ok(await until(() => reportedPosts(g).length === 1), 'stored after a good answer');
        const end = sentPosts(h).length; assert.ok(end > n, 'by a new report');
        await sleep(8000);
        assert.equal(sentPosts(h).length, end, 'nothing after that'); assert.deepEqual(reportedPosts(g), [STORE]);
      }, { answer });
    }
  });
  await t.test('R11 accepted, but the gateway does not store it (409, or 200 and lost): only the storing is repeated, never the report', async () => {
    for (const over of [{ storeStatus: 409 }, { keeps: false }]) {
      await failed(over, async (g, h) => {
        assert.ok(await until(() => reportedPosts(g).length >= 2, 30000), 'the storing is tried again ' + JSON.stringify(over));
        assert.equal(sentPosts(h).length, 1, 'one report');
        g.storeStatus = 200; g.keeps = true;
        assert.ok(await until(() => g.reported === '2.0.0-beta.900', 30000), 'stored in the end');
        await sleep(3000); const n = reportedPosts(g).length; await sleep(6000);
        assert.equal(reportedPosts(g).length, n, 'and then it stops'); assert.equal(sentPosts(h).length, 1, 'still one report');
      }, { answer: 201 });
    }
  });
  await t.test('R11b a new ID after an accepted report: the new ID is reported', async () => {
    await failed({ storeStatus: 409 }, async (g, h) => {
      g.rt.id = 'zyxwvut765'; g.storeStatus = 200;
      assert.ok(await until(() => sentPosts(h).length === 2), 'a report for the new ID'); assert.equal(fields(sentPosts(h)[1]).uid, 'zyxwvut765');
    }, { answer: 201 });
  });
  await t.test('R12 between two attempts switched off, or reported by another page: nothing more is sent', async () => {
    for (const change of [{ share: 'off' }, { reported: '2.0.0-beta.900' }]) {
      await failed({}, async (g, h) => {
        assert.ok(await until(() => sentPosts(h).length === 2), 'control: it does try again');
        Object.assign(g, change); const reads = g.reads; await sleep(9000);
        assert.ok(g.reads > reads, 'the settings were read again'); assert.equal(sentPosts(h).length, 2, JSON.stringify(change)); assert.deepEqual(reportedPosts(g), []);
      });
    }
  });
  await t.test('R13 the gateway does not answer before an attempt: nothing is sent, and a later attempt works', async () => {
    for (const k of ['health', 'device/info', 'settings']) {
      // Longer than the 8 s that the page may use a device/info answer again. The version changes, so an old answer would show.
      await failed({}, async (g, h) => {
        g.answer = 201; g.failed = 0; g.fail[k] = true; g.device.fwversion = '2.0.0-beta.901+abc1234';
        await sleep(16000);
        assert.ok(g.failed >= 1, k + ' was asked'); assert.equal(sentPosts(h).length, 1, 'nothing is sent without ' + k);
        g.fail[k] = false;
        assert.ok(await until(() => sentPosts(h).length === 2, 30000), 'sent once ' + k + ' answers again');
        assert.equal(fields(sentPosts(h)[1]).fw, '2.0.0-beta.901', 'with the version that runs now');
      }, { wait: 10500 });
    }
  });
  await t.test('R14 a hidden tab: the attempt after a failure still comes, with the consent of this moment', async () => {
    await failed({}, async (g, h) => {
      await h.evalJs(`Object.defineProperty(document, 'hidden', { configurable: true, get: () => true }); Object.defineProperty(document, 'visibilityState', { configurable: true, get: () => 'hidden' }); document.dispatchEvent(new Event('visibilitychange')); 1`);
      g.rt.optin = 0; const n = sentPosts(h).length;
      assert.ok(await until(() => sentPosts(h).length > n), 'an attempt while hidden');
      assert.equal(fields(sentPosts(h)[0]).consent, 'not_asked'); assert.equal(fields(sentPosts(h)[n]).consent, 'no');
    });
  });
  await t.test('R15 a tab that is hidden before the first attempt: the first attempt waits until it is in view', async () => {
    const g = gateway();
    const h = await startPage({ api: g.api, collector: () => 201, beforeScript: `(() => { const st = window.setTimeout; window.setTimeout = (f, ms, ...a) => st(f, ms === 10000 ? 6000 : ms === 15000 ? 1000 : ms, ...a); })(); window.__hid = false; Object.defineProperty(document, 'hidden', { configurable: true, get: () => window.__hid });` });
    try {
      // hidden only after the page has all the values, else a missing health answer would hold the report back, not the hidden tab
      assert.ok(await until(() => g.healths > 0, 5000)); await sleep(1000);
      assert.deepEqual(h.collected, []); await h.evalJs(`window.__hid = true; document.dispatchEvent(new Event('visibilitychange')); 1`);
      await sleep(9000); assert.deepEqual(h.collected, [], 'nothing while hidden');
      await h.evalJs(`window.__hid = false; document.dispatchEvent(new Event('visibilitychange')); 1`);
      assert.ok(await until(() => sentPosts(h).length === 1), 'sent once in view');
    } finally { await h.close(); }
  });
  await t.test('R16 a gateway that needs longer than the 8 quick looks is still reported', async () => {
    const g = gateway({ device: { hardwaremode: 'Detecting' } });
    const h = await startPage({ api: g.api, collector: () => 201, beforeScript: retryAfter(3000) });
    try {
      await sleep(20000); assert.deepEqual(h.collected, [], 'not ready, nothing sent');
      g.device.hardwaremode = 'OT-Direct';
      assert.ok(await until(() => sentPosts(h).length === 1, 25000), 'sent when it is ready');
    } finally { await h.close(); }
  });
  await t.test('R18 the settings did not load at the start: the page asks for them again, and then reports', async () => {
    const g = gateway(); g.fail.settings = true;
    const h = await startPage({ api: g.api, collector: () => 201, beforeScript: retryAfter(3000) });
    try {
      await sleep(12000); assert.deepEqual(h.collected, [], 'nothing without the settings'); g.fail.settings = false;
      assert.ok(await until(() => sentPosts(h).length === 1), 'sent once the settings are in');
    } finally { await h.close(); }
  });
  await t.test('R27 the settings did not load at the start and the tab is hidden by then: they are asked for again only once it is in view', async () => {
    const g = gateway(); g.fail.settings = true; let asked = 0; g.onSettings = () => { asked++; };
    const h = await startPage({ api: g.api, collector: () => 201, beforeScript: retryAfter(1000) + `window.__hid = false; Object.defineProperty(document, 'hidden', { configurable: true, get: () => window.__hid });` });
    try {
      let waits = 0; for (let i = 0; i < 80 && !waits; i++) { await sleep(500); waits = await h.evalJs('window.__waits.length'); }
      assert.ok(waits, 'the quick looks are over');
      await h.evalJs(`window.__hid = true; document.dispatchEvent(new Event('visibilitychange')); 1`); await sleep(7000);   // a request that already ran ends first
      g.fail.settings = false; const n = asked; await sleep(6000);
      assert.equal(asked, n, 'no request for the settings while hidden'); assert.deepEqual(h.collected, []);
      await h.evalJs(`window.__hid = false; document.dispatchEvent(new Event('visibilitychange')); 1`);
      assert.ok(await until(() => sentPosts(h).length === 1), 'reported once in view');
    } finally { await h.close(); }
  });
  await t.test('R19 the waits grow: 1, 3, 5, 10, 15 and 15 minutes; a new page load starts again at 1', async () => {
    await failed({}, async (g, h) => {
      assert.ok(await until(() => sentPosts(h).length >= 6, 40000), 'six attempts'); await sleep(500);
      assert.deepEqual((await h.evalJs(`window.__waits`)).slice(0, 6), [1, 3, 5, 10, 15, 15]);
      await h.send('Page.reload'); const n = sentPosts(h).length;
      assert.ok(await until(() => sentPosts(h).length >= n + 2), 'the new page tries again too');
      assert.deepEqual((await h.evalJs(`window.__waits`)).slice(0, 2), [1, 3]);
    }, { wait: 1500 });
  });
  // The page notes what the browser holds at the moment that it asks the gateway to store the version.
  const NOTE = `(() => { const f = window.fetch; window.__held = []; window.fetch = function (u, o) { if (o && /statisticsreported/.test(o.body || '')) window.__held.push(localStorage.getItem('otgw-reg-accepted')); return f.apply(this, arguments); }; })();`;
  await t.test('R20 accepted, not stored by the gateway, page loaded again: no second report, only the storing', async () => {
    await failed({ storeStatus: 409 }, async (g, h) => {
      assert.ok(await until(() => reportedPosts(g).length >= 1));
      assert.deepEqual((await h.evalJs(`window.__held`)).slice(0, 1), ['abcdefg234 2.0.0-beta.900'], 'first the browser, then the gateway; only the ID and the version');
      await h.send('Page.reload'); const n = reportedPosts(g).length;
      assert.ok(await until(() => reportedPosts(g).length > n), 'the new page asks the gateway to store it');
      assert.equal(sentPosts(h).length, 1, 'one report'); g.storeStatus = 200;
      assert.ok(await until(() => g.reported === '2.0.0-beta.900'), 'stored in the end'); await sleep(4000);
      assert.equal(sentPosts(h).length, 1, 'still one report');
    }, { answer: 201, script: NOTE });
  });
  await t.test('R21 the browser holds another ID or another version: that is no reason to stay silent', async () => {
    for (const held of ['zyxwvut765 2.0.0-beta.900', 'abcdefg234 2.0.0-beta.899']) {
      await failed({}, async (g, h) => {
        assert.ok(await until(() => reportedPosts(g).length === 1), 'stored on the gateway'); assert.equal(await h.evalJs(KEPT), 'abcdefg234 2.0.0-beta.900', 'the newest replaces the older one');
      }, { answer: 201, script: `localStorage.getItem('otgw-reg-accepted') || localStorage.setItem('otgw-reg-accepted', '${held}');` });
    }
  });
  await t.test('R22 a browser that blocks localStorage: the report goes out once while the page is open', async () => {
    const BLOCK = `['getItem', 'setItem'].forEach((k) => { const f = Storage.prototype[k]; Storage.prototype[k] = function (n) { if (/^otgw-reg/.test(n)) throw new Error('blocked'); return f.apply(this, arguments); }; });`;
    await failed({ storeStatus: 409 }, async (g, h) => {
      assert.ok(await until(() => reportedPosts(g).length >= 2, 40000), 'the storing is tried again'); assert.equal(sentPosts(h).length, 1, 'one report');
    }, { answer: 201, script: BLOCK });
  });
  await t.test('R23 the gateway no longer says what the choice is (NVS not readable, older firmware, or another gateway): nothing is sent', async () => {
    await failed({}, async (g, h) => {
      g.keys = false; g.rt.id = 'zyxwvut765'; await sleep(1500); const n = sentPosts(h).length, reads = g.reads; await sleep(9000);
      assert.ok(g.reads >= reads + 2, 'the settings were read again'); assert.equal(sentPosts(h).length, n, 'nothing without the choice');
      g.keys = true; assert.ok(await until(() => sentPosts(h).length > n), 'control: with the choice back it goes on');
    }, { wait: 1500 });
  });
  await t.test('R24 ready only after the 8 quick looks, in a tab that is hidden by then: reported, with the ID of this moment', async () => {
    const g = gateway({ device: { hardwaremode: 'Detecting' } });
    const h = await startPage({ api: g.api, collector: () => 201, beforeScript: retryAfter(3000) });
    try {
      let waits = 0; for (let i = 0; i < 80 && !waits; i++) { await sleep(500); waits = await h.evalJs('window.__waits.length'); }
      assert.ok(waits, 'the quick looks are over'); assert.deepEqual(h.collected, []);
      await h.evalJs(`Object.defineProperty(document, 'hidden', { configurable: true, get: () => true }); Object.defineProperty(document, 'visibilityState', { configurable: true, get: () => 'hidden' }); document.dispatchEvent(new Event('visibilitychange')); 1`);
      g.rt.id = 'zyxwvut765'; g.device.hardwaremode = 'OT-Direct';
      assert.ok(await until(() => sentPosts(h).length === 1, 25000), 'sent while hidden'); assert.equal(fields(sentPosts(h)[0]).uid, 'zyxwvut765');
    } finally { await h.close(); }
  });
  // The limit of 90 s for one attempt is shortened. hang(m, p) says which requests get no answer at all.
  async function hanging(hang, script, fn) {
    const g = gateway(); g.answer = 404; g.hung = 0;
    const api = (m, p, search, body) => { if (hang(g, m, p)) { g.hung++; return { __raw: () => { } }; } return g.api(m, p, search, body); };
    const h = await startPage({ api, collector: () => g.answer, beforeScript: script + retryAfter(3000) + `(() => { const st = window.setTimeout; window.setTimeout = (f, ms, ...a) => st(f, ms === 90000 ? 4000 : ms, ...a); })();` });
    try { await fn(g, h); } finally { await h.close(); }
  }
  await t.test('R25 one device info request that never gets an answer does not hold up all later attempts', async () => {
    await hanging((g, m, p) => g.hang && p.endsWith('/v2/device/info'), '', async (g, h) => {
      assert.ok(await until(() => sentPosts(h).length === 1), 'the first report');
      g.hang = true; assert.ok(await until(() => g.hung > 0, 30000), 'a request hangs'); g.hang = false; g.answer = 201; const n = sentPosts(h).length;
      assert.ok(await until(() => sentPosts(h).length > n, 25000), 'a later attempt works');
    });
  });
  await t.test('R26 only the storing is left and its request gets no answer: the same growing waits', async () => {
    await hanging((g, m, p) => m === 'POST' && p.endsWith('/v2/settings'), `localStorage.setItem('otgw-reg-accepted', 'abcdefg234 2.0.0-beta.900');`, async (g, h) => {
      assert.ok(await until(() => g.hung >= 3, 30000), 'the storing is tried again'); assert.deepEqual((await h.evalJs('window.__waits')).slice(0, 2), [1, 3]);
      assert.deepEqual(h.collected, [], 'the report is not sent again');
    });
  });
  await t.test('R17 a gateway that takes a request and never answers does not end the attempts', async () => {
    const g = gateway(); g.answer = 404; let hang = false, hung = 0;
    const api = (m, p, search, body) => { if (hang && m === 'GET' && p.endsWith('/v2/health')) { hung++; return { __raw: () => { } }; } return g.api(m, p, search, body); };
    const h = await startPage({ api, collector: () => g.answer, beforeScript: retryAfter(3000) + `(() => { const st = window.setTimeout; window.setTimeout = (f, ms, ...a) => st(f, ms === 90000 ? 4000 : ms, ...a); })();` });
    try {
      assert.ok(await until(() => sentPosts(h).length === 1), 'the first report');
      hang = true; assert.ok(await until(() => hung > 0)); await sleep(9000); const n = sentPosts(h).length;
      hang = false; g.answer = 201;
      assert.ok(await until(() => sentPosts(h).length > n), 'a later attempt works'); assert.ok(await until(() => reportedPosts(g).length === 1), 'and is stored');
    } finally { await h.close(); }
  });
});
