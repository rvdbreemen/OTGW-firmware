// TASK-3835 (ADR-401), unit 1: which report the page sends to the project's server, and when. After a firmware change the page
// sends one report without a question, only while the gateway says that sharing is on. Unit 2 to 4 (wizard step, header card,
// Settings card) have their own cases.
// Real v2.html/v2.js in headless Chrome, a fake gateway and a second local server on another origin. The real server cannot be
// reached: page-harness.mjs makes its name unresolvable. All values are invented.
//
// A case that expects "nothing is sent" also passes on a page without the feature. Each has the positive case R1 as its
// control, with the same gateway and one value changed.
//
// Run: node --test tests/webui/registration-3835.test.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { startPage, sleep, CHROME } from './lib/page-harness.mjs';

const MB = 1024 * 1024;
const FIELDS = ['board', 'chip', 'consent', 'flash_mb', 'fw', 'lat', 'lon', 'net', 'psram_mb', 'uid', 'wired'];
// The 10 s wait after page load is shortened, so a case takes seconds; R1 runs with the real wait.
const FAST = `(() => { const st = window.setTimeout; window.setTimeout = (f, ms, ...a) => st(f, ms === 10000 ? 1500 : ms === 15000 ? 1000 : ms, ...a); })();`;

// The gateway keeps the two values as the firmware does: 200 at once, the settings answer decides.
function gateway(over = {}) {
  const g = {
    share: 'on', reported: '2.0.0-beta.800', keys: true, storeStatus: 200, settingsFail: 0, posts: [], onSettings: null,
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
    if (p.endsWith('/v2/health')) return { health: { otcommandinterface: 'OT-Direct', wifirssi: -60, remote_telemetry: g.rt } };
    if (p.endsWith('/v2/device/info')) return { device: g.device };
    if (p.endsWith('/v2/settings') && m === 'POST') {
      const b = JSON.parse(body); g.posts.push(b);
      if (b.name === 'statisticsreported' && g.storeStatus === 200) g.reported = b.value;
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
    const a = await record({ device: { psram_size: 0, efuse_psram_cap: 0, flash_size: 4 * MB, networkmode: 'Ethernet', ethernetpresent: 'true', hardware_type: 'otgw-classic', hardwaremode: 'PIC', chip_model: 'unknown' }, rt: { psram: false } });
    assert.deepEqual([a.psram_mb, a.flash_mb, a.net, a.wired, a.board, a.chip], ['0', '4', 'ethernet', 'yes', 'otgw-classic', 'unknown']);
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
  await t.test('R10 refused or no answer: one attempt, nothing stored, no message; the next page load tries again and stores it', async () => {
    // 404: no table or a closed path. 403: this id is blocked. 429: more than 10 rows in an hour from one internet address.
    for (const answer of [404, 403, 429, 'silent']) {
      const { g, h } = await run({}, { answer });
      try {
        await sleep(answer === 'silent' ? 7000 : 2500);
        assert.equal(sentPosts(h).length, 1, 'one attempt at ' + answer); assert.deepEqual(reportedPosts(g), [], 'not stored after ' + answer);
        assert.equal(await h.evalJs(`document.getElementById('toast').classList.contains('show')`), false, 'no message to the user');
        g.answer = 201;
        await h.send('Page.reload'); await sleep(6000);
        assert.equal(sentPosts(h).length, 2, 'the next page load tries again after ' + answer);
        assert.deepEqual(reportedPosts(g), [{ name: 'statisticsreported', value: '2.0.0-beta.900', source: 'card' }], 'and stores it');
        assert.deepEqual(h.exceptions, []);
      } finally { await h.close(); }
    }
  });
  await t.test('R11 the gateway refuses to store the release (409): the page does not send again', async () => {
    const { g, h } = await run({ storeStatus: 409 });
    try { await sleep(3000); assert.equal(sentPosts(h).length, 1); assert.equal(reportedPosts(g).length, 1); assert.deepEqual(h.exceptions, []); } finally { await h.close(); }
  });
});
