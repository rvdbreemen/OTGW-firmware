// TASK-3383 (ADR-341): "Repair web files" on /update, in a real Chrome against a fake gateway and a LOCAL fake Pages origin
// (Access-Control-Allow-Origin: * like github.io). It runs the real update.html. The pure logic is in update-repair-3383.test.mjs.
//
// What this proves: a unit that runs the newest release (same version and githash) but reports web files that do NOT match its
// firmware is offered "Repair web files (<version>)" with the size of the web-files image only; no offer for another githash, for
// matching web files or for a newer release (which stays the normal update); and the install saves the settings first, downloads
// only fs.bin, never talks to the updater (/safeboot) and makes the web-files upload the first change to the unit, failing with
// the cause and Try again. What it does NOT prove: a real unit (bench), the real Pages site, the safeboot-free restart.
//
// Run: node --test tests/webui/update-repair-ui-3383.test.mjs   (one Chrome at a time; each test closes it in finally)
// Red on the old page: OTGW_UPDATE_HTML=<copy of origin/dev update.html> node --test tests/webui/update-repair-ui-3383.test.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import crypto from 'node:crypto';
import fs from 'node:fs';
import http from 'node:http';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { startPage, sleep } from './lib/page-harness.mjs';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.join(HERE, '..', '..');
const PAGE = fs.readFileSync(process.env.OTGW_UPDATE_HTML || path.join(ROOT, 'src', 'OTGW-firmware', 'webui', 'update.html'));
const sha = (u8) => crypto.createHash('sha256').update(u8).digest('hex');
const VER = '2.0.0-beta.532', HASH = 'dd9cb0a', RUN = VER + '+' + HASH, TAG = 'v' + VER;
const mkApp = (ver, extra = '') => { const t = Buffer.from('OTGW-firmware ' + ver + ' ' + extra + '\0'); const b = new Uint8Array(0x100 + t.length); b[0] = 0xE9; b[12] = 9; b[0x20] = 0x32; b[0x21] = 0x54; b[0x22] = 0xCD; b[0x23] = 0xAB; b.set(t, 0x100); return b; };
const mkFs = (hash) => { const b = new Uint8Array(0xA0000); b.set(Buffer.from('littlefs'), 4104); b.set(Buffer.from('OTGW-firmware ' + VER + '+' + hash + ' version.hash\0'), 8192); return b; };
const APP = mkApp(RUN, 'otgw-layout=safeboot3'), FS = mkFs(HASH);
const manifest = () => ({ schema: 1, version: VER, tag: TAG, githash: HASH, channel: 'beta', prerelease: true,
  release_url: 'https://github.com/rvdbreemen/OTGW-firmware/releases/tag/' + TAG, target: 'esp32-combo', partition_layout: 'safeboot3', needs_usb_from: null,
  files: [{ name: 'app.bin', role: 'app', size: APP.length, sha256: sha(APP) }, { name: 'fs.bin', role: 'fs', size: FS.length, sha256: sha(FS) }] });

async function origin(order, o = {}) {
  const srv = http.createServer((q, s) => {
    const p = new URL(q.url, 'http://x').pathname;
    order.push('PAGES ' + q.method + ' ' + p);
    const cors = { 'access-control-allow-origin': '*' };
    const send = (code, body, type = 'application/json') => { s.writeHead(code, Object.assign({ 'content-type': type }, cors)); s.end(body); };
    if (p === '/channels.json') return send(200, JSON.stringify(o.channels || { schema: 1, stable: null, beta: { version: VER, tag: TAG, manifest: 'releases/' + TAG + '/manifest.json' } }));
    if (p === '/releases/' + TAG + '/manifest.json') {
      if (o.noManifest) return send(404, 'nf', 'text/plain');
      const m = manifest(); if (o.mutate) o.mutate(m); return send(200, JSON.stringify(m));
    }
    if (p === '/releases/' + TAG + '/app.bin') return send(200, Buffer.from(APP), 'application/octet-stream');
    if (p === '/releases/' + TAG + '/fs.bin') return send(200, Buffer.from(FS), 'application/octet-stream');
    send(404, 'nf', 'text/plain');
  });
  await new Promise((r) => srv.listen(0, '127.0.0.1', r));
  return { port: srv.address().port, close: () => srv.close() };
}

// hc: what the unit's web-files check answers (an object, or a function of the unit state: AC2 verify tests). The repair case is match=false
// with an older fs_hash. up: how the unit answers the web-files upload (POST /update); without it the unit answers 500 and stops the test.
// unit: what the fake unit remembers (writes = uploads seen, checks = every hash-check answer it gave with the write count at that moment).
function gateway(order, ver, hc, up, unit = { writes: 0, post: 0, checks: [] }) {
  const dev = { device: { fwversion: ver, hostname: 'bench', ipaddress: '127.0.0.1', networkmode: 'WiFi', board: 'x', hardware_type: 'otgw32', safeboot_available: true, app_ota_available: false, partition_layout: 'safeboot3', partition_layout_expected: 'safeboot3' } };
  const api = (method, p) => {
    order.push('GATEWAY ' + method + ' ' + p);
    if (p === '/api/v2/device/info') return dev;
    if (p === '/api/v2/filesystem/hash-check') {
      const v = typeof hc === 'function' ? hc(unit) : hc;
      unit.checks.push({ afterWrites: unit.writes, answer: v });
      order.push('GATEWAY ANSWER match=' + v.match + ' fs=' + v.fs_hash);
      return { filesystem_check: v };
    }
    if (p === '/api/v2/health') return { health: { status: 'UP' } };
    return {};
  };
  const asset = (p, q, s) => {
    if (p === '/update' && q.method === 'GET') { s.writeHead(200, { 'content-type': 'text/html' }); s.end(PAGE); return true; }
    if (p === '/settings.ini') { order.push('GATEWAY GET /settings.ini'); s.writeHead(200, { 'content-type': 'text/plain' }); s.end('[settings]\nadminpw=synthetic\n'); return true; }
    if (p === '/update' && q.method === 'POST' && up) {
      order.push('GATEWAY POST /update'); unit.writes++;
      const r = up(unit); s.writeHead(r.code, { 'content-type': 'text/plain' }); s.end(r.text);   // the harness has read the whole body before it calls asset()
      return true;
    }
    if (p === '/safeboot' || p === '/update' || p === '/info') { order.push('GATEWAY ' + q.method + ' ' + p); s.writeHead(500, { 'content-type': 'text/plain' }); s.end('stop here (test)'); return true; }
    return false;
  };
  return { api, asset, unit };
}
const BAD = { match: false, fw_hash: HASH, fs_hash: 'aaaaaaa' }, GOOD = { match: true, fw_hash: HASH, fs_hash: HASH };

async function open(o = {}, ver = RUN, hc = BAD, host, x = {}) {
  const order = [], og = await origin(order, o), gw = gateway(order, ver, hc, x.up, x.unit);
  const h = await startPage({ api: gw.api, asset: gw.asset, page: '/update?pages=' + encodeURIComponent('http://127.0.0.1:' + og.port + '/') + '#github', width: 900, host, beforeScript: x.before });
  return { h, order, unit: gw.unit, close: async () => { await h.close(); og.close(); } };
}
// The page waits 10 s for the restart and gives the unit 120 s to show matching web files. Both are real time in the page, so the verify tests
// run its clock 40 times faster: Date.now() runs 40x, and only the two long waits (10 s up to 100 s) of setTimeout are cut by 40. Everything else
// (the 8 s request limits, the 1.5 s poll, the 3 s redirect after Done) stays real.
const FAST = "(function(){ var K = 40, r0 = Date.now(), now = Date.now.bind(Date), st = window.setTimeout.bind(window); Date.now = function () { return r0 + (now() - r0) * K; }; window.setTimeout = function (f, ms) { var a = [].slice.call(arguments, 2); return st.apply(window, [f, (ms >= 10000 && ms < 100000 ? Math.round(ms / K) : ms)].concat(a)); }; })();";
const OK200 = () => ({ code: 200, text: 'OK' });
const writes = (order) => order.filter((l) => /^GATEWAY (POST|PUT|DELETE)/.test(l));
const result = (h) => h.evalJs(`document.getElementById('ghResult').textContent`);
const askShown = (h) => h.evalJs(`document.getElementById('ghInstall').offsetParent !== null`);

test('AC1: same version and githash with web files that do not match: the offer reads "Repair web files (<version>)", sized for the web files only', { timeout: 90000 }, async () => {
  const { h, order, close } = await open();
  try {
    assert.ok(await h.until(`document.getElementById('ghInstall').offsetParent !== null`, 30000), 'the repair button appears: ' + (await result(h)) + ' | ' + (await h.evalJs(`document.getElementById('ghErr').textContent`)));
    assert.equal(await h.evalJs(`document.getElementById('ghInstall').value`), 'Repair web files (' + VER + ')');
    const text = await result(h);
    assert.match(text, /web files do not match its firmware/);
    assert.match(text, /0\.6 MB/, 'the size is the web-files image (655360 bytes), not firmware plus web files: ' + text);
    assert.ok(!/2\.\d MB/.test(text), 'the firmware size must not be in the repair text: ' + text);
    assert.match(text, /Only the web files are installed/);
    assert.match(await h.evalJs(`document.getElementById('oneWarn').textContent`), /can repair them when it is the version the unit runs/, 'the unit-line note points at the release check');
    assert.equal(writes(order).length, 0, 'looking for a release changes nothing on the unit');
    assert.deepEqual(order.filter((l) => l.startsWith('PAGES')), ['PAGES GET /channels.json', 'PAGES GET /releases/' + TAG + '/manifest.json'], 'no image is downloaded before the user asks');
    assert.deepEqual(h.exceptions, []);
    if (process.env.OTGW_SHOT) await h.shot(process.env.OTGW_SHOT + '-update-repair-offer.png');
  } finally { await close(); }
});

test('no offer: another githash with the same version (a local build) keeps "no newer release" and says what to do', { timeout: 90000 }, async () => {
  const { h, close } = await open({ mutate: (m) => { m.githash = 'abcdef0'; } });
  try {
    assert.ok(await h.until(`/no newer/.test(document.getElementById('ghResult').textContent)`, 30000), await result(h));
    assert.equal(await askShown(h), false, 'no install or repair button');
    assert.match(await result(h), /no release in this list can repair them\. Choose the files/);
  } finally { await close(); }
});

test('no offer: web files that match (or the answer is match=true) keep the plain "no newer release" text from ADR-321', { timeout: 90000 }, async () => {
  const { h, close } = await open({}, RUN, GOOD);
  try {
    assert.ok(await h.until(`/no newer/.test(document.getElementById('ghResult').textContent)`, 30000), await result(h));
    assert.equal(await askShown(h), false);
    assert.ok(!/repair/i.test(await result(h)), await result(h));
  } finally { await close(); }
});

test('no offer: the release list names an older release than the unit runs', { timeout: 90000 }, async () => {
  const { h, close } = await open({}, '2.0.0-beta.540+' + HASH);
  try {
    assert.ok(await h.until(`/no newer/.test(document.getElementById('ghResult').textContent)`, 30000), await result(h));
    assert.equal(await askShown(h), false, 'never an older release');
  } finally { await close(); }
});

test('a newer release stays the normal update, also when the web files do not match', { timeout: 90000 }, async () => {
  const { h, close } = await open({}, '2.0.0-beta.520+aaaaaaa');
  try {
    assert.ok(await h.until(`document.getElementById('ghInstall').offsetParent !== null`, 30000), await result(h));
    assert.equal(await h.evalJs(`document.getElementById('ghInstall').value`), 'Install ' + VER);
    assert.match(await result(h), /is available/);
  } finally { await close(); }
});

test('a page opened by hostname still asks for the IP address, and the IP link keeps #github so the check starts on arrival', { timeout: 90000 }, async () => {
  const { h, close } = await open({}, RUN, BAD, 'localhost');
  try {
    assert.ok(await h.until(`document.getElementById('oneWarn').textContent.indexOf('open this page by IP') >= 0`, 30000), await h.evalJs(`document.getElementById('oneWarn').textContent`));
    assert.equal(await h.evalJs(`document.querySelector('#oneWarn a').getAttribute('href')`), 'http://127.0.0.1/update#github');
  } finally { await close(); }
});

test('a hostname page never starts a plan that needs the updater: the install refuses before anything is sent to the unit', { timeout: 90000 }, async () => {
  // The GitHub box is hidden on a hostname page (preflight), but the release check still runs because of #github and the button
  // still exists. The only thing that kept the full update from starting there was that hidden box: ghInstall itself checked only
  // the block text. A newer release is available here, so the plan would start with the safeboot hand-over (POST /safeboot).
  const { h, order, close } = await open({}, '2.0.0-beta.520+aaaaaaa', GOOD, 'localhost');
  try {
    assert.ok(await h.until(`document.getElementById('ghInstall').value === 'Install ' + '${VER}'`, 30000), 'the check ran on the hostname page: ' + (await result(h)));
    assert.equal(await askShown(h), false, 'the box is hidden');
    await h.evalJs(`document.getElementById('ghInstall').click()`);
    assert.ok(await h.until(`document.getElementById('ghErr').textContent.length > 0`, 30000), 'the install says why it does not start: ' + order.join(' | '));
    assert.match(await h.evalJs(`document.getElementById('ghErr').textContent`), /by IP address/);
    assert.deepEqual(writes(order), [], 'nothing was sent to the unit: ' + order.join(' | '));
  } finally { await close(); }
});

test('Pages unreachable: a clear message and no button', { timeout: 90000 }, async () => {
  const { h, close } = await open({ noManifest: true });
  try {
    assert.ok(await h.until(`document.getElementById('ghErr').textContent.length > 0`, 30000), 'an error is shown');
    assert.match(await h.evalJs(`document.getElementById('ghErr').textContent`), /Could not read the release information from GitHub/);
    assert.equal(await askShown(h), false);
  } finally { await close(); }
});

test('AC2: Repair saves the settings first, downloads only the web files, never touches the updater, and the first change is the web-files upload', { timeout: 90000 }, async () => {
  const { h, order, close } = await open();
  try {
    await h.until(`document.getElementById('ghInstall').offsetParent !== null`, 30000);
    await h.evalJs(`document.getElementById('ghInstall').click()`);
    const t0 = Date.now(); let posted = false;
    while (Date.now() - t0 < 30000 && !posted) { posted = order.some((l) => l === 'GATEWAY POST /update'); if (!posted) await sleep(200); }
    assert.ok(posted, 'the web-files upload is the first change to the unit: ' + order.join(' | '));
    const i = (re) => order.findIndex((l) => re.test(l));
    assert.ok(i(/GATEWAY GET \/settings\.ini/) >= 0, 'settings copy requested');
    assert.ok(i(/GATEWAY GET \/settings\.ini/) < i(/PAGES GET .*fs\.bin/), 'the settings copy comes before the download');
    assert.ok(i(/PAGES GET .*fs\.bin/) < i(/GATEWAY POST \/update/), 'the web files are downloaded and checked before anything is written');
    assert.equal(order.filter((l) => /app\.bin/.test(l)).length, 0, 'the firmware image is never downloaded');
    assert.equal(order.filter((l) => /safeboot/.test(l)).length, 0, 'no request to the updater');
    assert.deepEqual(writes(order), ['GATEWAY POST /update']);
    // the fake unit refuses the upload: the page names the cause and offers Try again
    assert.ok(await h.until(`document.getElementById('oneErr').textContent.length > 0`, 20000), 'the failure is shown');
    assert.match(await h.evalJs(`document.getElementById('oneErr').textContent`), /web files/);
    assert.equal(await h.evalJs(`document.getElementById('oneRetry').offsetParent !== null`), true, 'Try again is offered');
    assert.deepEqual(h.exceptions, []);
    if (process.env.OTGW_SHOT) await h.shot(process.env.OTGW_SHOT + '-update-repair-failed.png');
  } finally { await close(); }
});

// ---- AC2, second half: what ends the repair, and what the page says when it does not end well. A fake unit that takes the upload (200) and
// then answers the web-files check the way the scenario says. The page's own read of that answer decides: Done only on match=true with the
// release hash, otherwise the cause and Try again. The earlier test above covers a unit that refuses the upload with HTTP 500.
const failureShown = (h) => h.until(`document.getElementById('oneErr').textContent.length > 0`, 30000);
const doneShown = (h) => h.until(`document.getElementById('oneBarText').textContent === 'Done' && document.getElementById('oneOpen').offsetParent !== null`, 30000);
const startRepair = async (h) => { await h.until(`document.getElementById('ghInstall').offsetParent !== null`, 30000); await h.evalJs(`document.getElementById('ghInstall').click()`); };

test('AC2 done: the repair ends only when the page itself reads match=true and the release hash; a stale answer after the write keeps it polling', { timeout: 90000 }, async () => {
  const { h, order, unit, close } = await open({}, RUN, (u) => (u.writes === 0 ? BAD : (++u.post >= 2 ? GOOD : BAD)), undefined, { up: OK200, before: FAST, unit: { writes: 0, post: 0, checks: [] } });
  try {
    await startRepair(h);
    assert.ok(await doneShown(h), 'the page ends in Done: ' + order.join(' | '));
    const after = unit.checks.filter((c) => c.afterWrites > 0).map((c) => c.answer.match + '/' + c.answer.fs_hash);
    assert.deepEqual(after, ['false/aaaaaaa', 'true/' + HASH], 'the first answer after the write was stale (match=false) and the page asked again; it stopped on match=true with the release hash');
    assert.match(await h.evalJs(`document.getElementById('oneStatus').textContent`), /Done\. The unit runs .* with matching web files/);
    assert.equal(await h.evalJs(`document.getElementById('oneErr').textContent`), '', 'no failure text');
    assert.deepEqual(writes(order), ['GATEWAY POST /update'], 'one upload, nothing else changed on the unit');
    assert.equal(order.filter((l) => /safeboot|app\.bin/.test(l)).length, 0, 'no updater, no firmware image');
    assert.deepEqual(h.exceptions, []);
  } finally { await close(); }
});

test('AC2 failure: the write did not take (the web files still do not match): the cause and Try again, never Done; Try again then finishes the repair', { timeout: 90000 }, async () => {
  let fixed = false;
  const { h, order, unit, close } = await open({}, RUN, (u) => (u.writes === 0 || !fixed ? BAD : GOOD), undefined, { up: OK200, before: FAST, unit: { writes: 0, post: 0, checks: [] } });
  try {
    await startRepair(h);
    assert.ok(await failureShown(h), 'the failure is shown: ' + order.join(' | '));
    const err = await h.evalJs(`document.getElementById('oneErr').textContent`), rec = await h.evalJs(`document.getElementById('oneRec').textContent`);
    assert.match(err, /web files on the unit do not match the firmware/, 'names the cause: ' + err);
    assert.match(rec, /Try again/, 'says what to do: ' + rec);
    assert.equal(await h.evalJs(`document.getElementById('oneRetry').offsetParent !== null`), true, 'Try again is offered');
    assert.notEqual(await h.evalJs(`document.getElementById('oneBarText').textContent`), 'Done', 'never Done');
    assert.equal(await h.evalJs(`document.getElementById('oneOpen').offsetParent !== null`), false, 'the open-the-web-UI link stays hidden');
    assert.ok(unit.checks.filter((c) => c.afterWrites > 0).length >= 2, 'the page kept asking until its deadline, not one look');
    // Try again from the web-files step, once the unit really has the files: a second upload, then Done
    fixed = true;
    await h.evalJs(`document.getElementById('oneRetry').click()`);
    assert.ok(await doneShown(h), 'Try again ends in Done: ' + order.join(' | '));
    assert.equal(unit.writes, 2, 'Try again sent the web files once more');
    assert.equal(order.filter((l) => /safeboot|app\.bin/.test(l)).length, 0, 'still no updater, no firmware image');
    assert.deepEqual(h.exceptions, []);
    if (process.env.OTGW_SHOT) await h.shot(process.env.OTGW_SHOT + '-update-repair-done-after-retry.png');
  } finally { await close(); }
});

test('AC2 failure: match=true but the web files are another build (fs_hash is not the release hash): the cause and Try again, never Done', { timeout: 90000 }, async () => {
  const OTHER = { match: true, fw_hash: HASH, fs_hash: 'bbbbbbb' };
  const { h, order, close } = await open({}, RUN, (u) => (u.writes === 0 ? BAD : OTHER), undefined, { up: OK200, before: FAST, unit: { writes: 0, post: 0, checks: [] } });
  try {
    await startRepair(h);
    assert.ok(await failureShown(h), 'the failure is shown: ' + order.join(' | '));
    assert.match(await h.evalJs(`document.getElementById('oneErr').textContent`), /web files on the unit do not match the firmware/);
    assert.equal(await h.evalJs(`document.getElementById('oneRetry').offsetParent !== null`), true, 'Try again is offered');
    assert.notEqual(await h.evalJs(`document.getElementById('oneBarText').textContent`), 'Done', 'never Done');
    assert.deepEqual(h.exceptions, []);
  } finally { await close(); }
});

test('AC2 failure: the unit answers the upload with a flash error: the unit\'s own words, Try again, and no verify poll', { timeout: 90000 }, async () => {
  const { h, order, unit, close } = await open({}, RUN, BAD, undefined, { up: () => ({ code: 200, text: 'Flash error: not enough space' }), before: FAST, unit: { writes: 0, post: 0, checks: [] } });
  try {
    await startRepair(h);
    assert.ok(await failureShown(h), 'the failure is shown: ' + order.join(' | '));
    assert.match(await h.evalJs(`document.getElementById('oneErr').textContent`), /The unit refused the web files: not enough space/);
    assert.equal(await h.evalJs(`document.getElementById('oneRetry').offsetParent !== null`), true, 'Try again is offered');
    assert.equal(unit.checks.filter((c) => c.afterWrites > 0).length, 0, 'a refused upload is not followed by a verify');
    assert.deepEqual(h.exceptions, []);
  } finally { await close(); }
});
