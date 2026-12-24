// TASK-3241 (ADR-321): the "Update from GitHub" block of /update in a real Chrome, against a fake gateway and a LOCAL fake
// Pages origin that sends the same CORS header as github.io (Access-Control-Allow-Origin: *). It runs the real update.html.
//
// What this proves: the page fetches channels.json, the manifest and the two images with a plain cross-origin GET (no
// preflight, no credentials), checks them, offers the settings backup before the first write, refuses a damaged download
// before any request that changes the unit, and falls back to the manual chooser when the manifest is unreadable.
// What it does NOT prove (C1 stays open in TASK-3241): a fetch from a gateway page on a LAN IP against the real Pages site,
// Firefox/Safari, a real unit. The fake origin is not GitHub.
//
// Run: node --test tests/webui/update-github-ui.test.mjs   (one Chrome at a time; each test closes it in finally)
import { test } from 'node:test';
import assert from 'node:assert/strict';
import crypto from 'node:crypto';
import fs from 'node:fs';
import http from 'node:http';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { startPage, sleep } from './lib/page-harness.mjs';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.join(HERE, '..', '..');
const PAGE = fs.readFileSync(process.env.OTGW_UPDATE_HTML || path.join(ROOT, 'src', 'OTGW-firmware', 'webui', 'update.html'));
const sha = (u8) => crypto.createHash('sha256').update(u8).digest('hex');
const mkApp = (ver, extra = '') => { const t = Buffer.from('OTGW-firmware ' + ver + ' ' + extra + '\0'); const b = new Uint8Array(0x100 + t.length); b[0] = 0xE9; b[12] = 9; b[0x20] = 0x32; b[0x21] = 0x54; b[0x22] = 0xCD; b[0x23] = 0xAB; b.set(t, 0x100); return b; };
const mkFs = (hash) => { const b = new Uint8Array(0xA0000); b.set(Buffer.from('littlefs'), 4104); b.set(Buffer.from('OTGW-firmware 2.0.0-beta.532+' + hash + ' version.hash\0'), 8192); return b; };
const APP = mkApp('2.0.0-beta.532+dd9cb0a', 'otgw-layout=safeboot3'), FS = mkFs('dd9cb0a');
const TAG = 'v2.0.0-beta.532';
const manifest = () => ({ schema: 1, version: '2.0.0-beta.532', tag: TAG, githash: 'dd9cb0a', channel: 'beta', prerelease: true,
  release_url: 'https://github.com/rvdbreemen/OTGW-firmware/releases/tag/' + TAG, target: 'esp32-combo', partition_layout: 'safeboot3', needs_usb_from: null,
  files: [{ name: 'app.bin', role: 'app', size: APP.length, sha256: sha(APP) }, { name: 'fs.bin', role: 'fs', size: FS.length, sha256: sha(FS) }] });

// the fake Pages origin
async function origin(order, o = {}) {
  const srv = http.createServer((q, s) => {
    const p = new URL(q.url, 'http://x').pathname;
    order.push('PAGES ' + q.method + ' ' + p + (q.headers.authorization || q.headers.cookie ? ' CREDENTIALS' : '') + (q.method === 'OPTIONS' ? ' PREFLIGHT' : '') + (q.headers.referer ? ' REFERER' : ''));
    const cors = { 'access-control-allow-origin': '*' };
    const send = (code, body, type = 'application/json') => { s.writeHead(code, Object.assign({ 'content-type': type }, cors)); s.end(body); };
    if (p === '/channels.json') return send(200, JSON.stringify(o.channels || { schema: 1, stable: null, beta: { version: '2.0.0-beta.532', tag: TAG, manifest: 'releases/' + TAG + '/manifest.json' } }));
    if (p === '/releases/' + TAG + '/manifest.json') {
      if (o.noManifest) return send(404, 'nf', 'text/plain');
      if (o.rawManifest !== undefined) return send(200, o.rawManifest);
      const m = manifest(); if (o.mutate) o.mutate(m); return send(200, JSON.stringify(m));
    }
    if (p === '/releases/' + TAG + '/app.bin') {
      const b = Buffer.from(APP); if (o.flip) b[b.length - 1] ^= 1;
      if (o.slow) { s.writeHead(200, Object.assign({ 'content-type': 'application/octet-stream', 'content-length': b.length }, cors)); s.write(b.subarray(0, 1000)); return; }
      return send(200, b, 'application/octet-stream');
    }
    if (p === '/releases/' + TAG + '/fs.bin') return send(200, Buffer.from(FS), 'application/octet-stream');
    send(404, 'nf', 'text/plain');
  });
  await new Promise((r) => srv.listen(0, '127.0.0.1', r));
  return { port: srv.address().port, close: () => srv.close() };
}

function gateway(order, ver = '2.0.0-beta.520+aaaaaaa', layout = 'safeboot3') {
  const dev = { device: { fwversion: ver, hostname: 'bench', ipaddress: '127.0.0.1', networkmode: 'WiFi', board: 'x', hardware_type: 'otgw32', safeboot_available: true, app_ota_available: false, partition_layout: layout } };
  const api = (method, p) => {
    order.push('GATEWAY ' + method + ' ' + p);
    if (p === '/api/v2/device/info') return dev;
    if (p === '/api/v2/filesystem/hash-check') return { filesystem_check: { match: true, fw_hash: 'aaaaaaa', fs_hash: 'aaaaaaa' } };
    return {};
  };
  const asset = (p, q, s) => {
    if (p === '/update' && q.method === 'GET') { s.writeHead(200, { 'content-type': 'text/html' }); s.end(PAGE); return true; }
    if (p === '/settings.ini') { order.push('GATEWAY GET /settings.ini'); s.writeHead(200, { 'content-type': 'text/plain' }); s.end('[settings]\nadminpw=synthetic\n'); return true; }
    if (p === '/safeboot' || p === '/update' || p === '/info') { order.push('GATEWAY ' + q.method + ' ' + p); s.writeHead(500, { 'content-type': 'text/plain' }); s.end('stop here (test)'); return true; }
    return false;
  };
  return { api, asset };
}

async function open(o = {}, ver, layout) {
  const order = [], og = await origin(order, o), gw = gateway(order, ver, layout);
  const h = await startPage({ api: gw.api, asset: gw.asset, page: '/update?pages=' + encodeURIComponent('http://127.0.0.1:' + og.port + '/') + '#github', width: 900 });
  const close = async () => { await h.close(); og.close(); };
  return { h, order, close };
}
const writes = (order) => order.filter((l) => /^GATEWAY (POST|PUT|DELETE)/.test(l));

test('C1 (local origin): the check is a plain cross-origin GET with no preflight and no credentials, and offers the release', { timeout: 90000 }, async () => {
  const { h, order, close } = await open();
  try {
    assert.ok(await h.until(`document.getElementById('ghInstall').offsetParent !== null`, 30000), 'the install button appears: ' + (await h.evalJs(`document.getElementById('ghResult').textContent + ' | ' + document.getElementById('ghErr').textContent`)));
    const text = await h.evalJs(`document.getElementById('ghResult').textContent`);
    assert.match(text, /2\.0\.0-beta\.532 \(beta\) is available/);
    assert.equal(await h.evalJs(`document.getElementById('ghInstall').value`), 'Install 2.0.0-beta.532');
    const pages = order.filter((l) => l.startsWith('PAGES'));
    assert.deepEqual(pages, ['PAGES GET /channels.json', 'PAGES GET /releases/' + TAG + '/manifest.json']);
    assert.equal(order.filter((l) => /PREFLIGHT|CREDENTIALS/.test(l)).length, 0);
    assert.equal(writes(order).length, 0, 'looking for a release changes nothing on the unit');
    assert.deepEqual(h.exceptions, []);
    if (process.env.OTGW_SHOT) await h.shot(process.env.OTGW_SHOT + '-update-github-available.png');
  } finally { await close(); }
});

test('N5 + N2b: install saves the settings first, then downloads, checks and only then talks to the unit', { timeout: 90000 }, async () => {
  const { h, order, close } = await open();
  try {
    await h.until(`document.getElementById('ghInstall').offsetParent !== null`, 30000);
    await h.evalJs(`document.getElementById('ghInstall').click()`);
    const t0 = Date.now(); let posted = false;
    while (Date.now() - t0 < 30000 && !posted) { posted = order.some((l) => l === 'GATEWAY POST /safeboot'); if (!posted) await sleep(200); }
    assert.ok(posted, 'the hand-over to the updater is the first change to the unit: ' + order.join(' | '));
    const i = (re) => order.findIndex((l) => re.test(l));
    assert.ok(i(/GATEWAY GET \/settings\.ini/) >= 0, 'settings copy requested');
    assert.ok(i(/GATEWAY GET \/settings\.ini/) < i(/PAGES GET .*app\.bin/), 'the settings copy comes before the download');
    assert.ok(i(/PAGES GET .*app\.bin/) < i(/PAGES GET .*fs\.bin/));
    assert.ok(i(/PAGES GET .*fs\.bin/) < i(/GATEWAY POST \/safeboot/), 'both files are downloaded and checked before the hand-over');
    assert.equal(writes(order)[0], 'GATEWAY POST /safeboot');
    assert.equal(order.filter((l) => l === 'GATEWAY GET /settings.ini').length, 1);
  } finally { await close(); }
});

test('AC8: the settings copy is saved by the browser as a file with the unit\'s exact settings, goes nowhere else, and the page says it holds passwords', { timeout: 90000 }, async () => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'otgw-dl-'));
  const { h, order, close } = await open();
  try {
    let r = await h.send('Browser.setDownloadBehavior', { behavior: 'allow', downloadPath: dir });
    if (r && r.error) r = await h.send('Page.setDownloadBehavior', { behavior: 'allow', downloadPath: dir });
    assert.ok(!(r && r.error), 'download behaviour could be set: ' + JSON.stringify(r && r.error));
    await h.until(`document.getElementById('ghInstall').offsetParent !== null`, 30000);
    assert.equal(await h.evalJs(`document.getElementById('ghBackup').checked`), true, 'the settings copy is on by default');
    assert.equal(await h.evalJs(`(function () { var n = [].filter.call(document.querySelectorAll('p.note'), function (e) { return /contains your passwords/.test(e.textContent); })[0]; return !!n && n.offsetParent !== null; })()`),
      true, 'the line that the file holds passwords is visible before Install');
    await h.evalJs(`document.getElementById('ghInstall').click()`);
    let saved = [];
    const t0 = Date.now();
    while (Date.now() - t0 < 30000) { saved = fs.readdirSync(dir).filter((f) => !/\.crdownload$|\.tmp$/.test(f)); if (saved.length) break; await sleep(200); }
    assert.equal(saved.length, 1, 'the browser saved one file: ' + fs.readdirSync(dir).join(', '));
    assert.match(saved[0], /^otgw-settings-.+\.ini$/);
    assert.equal(fs.readFileSync(path.join(dir, saved[0]), 'utf8'), '[settings]\nadminpw=synthetic\n', 'the file is the unit\'s settings body, byte for byte');
    // kept in the browser only: Pages gets GETs only, and no request body anywhere carries the settings
    assert.equal(order.filter((l) => /^PAGES (POST|PUT|PATCH|DELETE)/.test(l)).length, 0);
    assert.equal(h.log.filter((l) => /adminpw/.test(l)).length, 0, 'no request to the unit carries the settings: ' + h.log.join(' | '));
    assert.equal(order.filter((l) => l === 'GATEWAY GET /settings.ini').length, 1, 'the unit is asked for the settings once');
  } finally { await close(); fs.rmSync(dir, { recursive: true, force: true }); }
});

test('N3: a damaged download stops with a checksum message and no request that changes the unit', { timeout: 90000 }, async () => {
  const { h, order, close } = await open({ flip: true });
  try {
    await h.until(`document.getElementById('ghInstall').offsetParent !== null`, 30000);
    await h.evalJs(`document.getElementById('ghBackup').checked = false; document.getElementById('ghInstall').click()`);
    assert.ok(await h.until(`/checksum/.test(document.getElementById('ghErr').textContent)`, 30000), await h.evalJs(`document.getElementById('ghErr').textContent`));
    assert.equal(writes(order).length, 0, 'no write reached the unit: ' + writes(order).join(', '));
    assert.equal(order.filter((l) => l === 'GATEWAY GET /settings.ini').length, 0, 'backup was off');
    assert.match(await h.evalJs(`document.getElementById('ghErr').textContent`), /Nothing was sent to the unit/);
    assert.equal(await h.evalJs(`document.getElementById('oneRun').style.display`), 'none', 'the install flow never started');
    if (process.env.OTGW_SHOT) await h.shot(process.env.OTGW_SHOT + '-update-github-checksum.png');
  } finally { await close(); }
});

test('F4: with the manifest missing the page shows the release page link and keeps the manual chooser', { timeout: 90000 }, async () => {
  const { h, order, close } = await open({ noManifest: true });
  try {
    assert.ok(await h.until(`document.getElementById('ghErr').textContent.length > 0`, 30000));
    const err = await h.evalJs(`document.getElementById('ghErr').textContent`);
    assert.match(err, /Could not read the release information/);
    assert.equal(await h.evalJs(`document.getElementById('ghErr').querySelector('a').href`), 'https://github.com/rvdbreemen/OTGW-firmware/releases');
    assert.equal(await h.evalJs(`!document.getElementById('oneFiles').disabled && document.getElementById('oneIntake').style.display !== 'none'`), true);
    assert.equal(writes(order).length, 0);
  } finally { await close(); }
});

test('no newer release: the page says so and offers no install', { timeout: 90000 }, async () => {
  const { h, close } = await open({}, '2.0.0-beta.540+bbbbbbb');
  try {
    assert.ok(await h.until(`/no newer/.test(document.getElementById('ghResult').textContent)`, 30000), await h.evalJs(`document.getElementById('ghResult').textContent`));
    assert.equal(await h.evalJs(`document.getElementById('ghAsk').style.display`), 'none');
  } finally { await close(); }
});

test('N6: a unit with another partition layout gets the USB text and no install button', { timeout: 90000 }, async () => {
  const { h, order, close } = await open({}, undefined, 'safeboot2');
  try {
    assert.ok(await h.until(`/USB/.test(document.getElementById('ghErr').textContent)`, 30000), await h.evalJs(`document.getElementById('ghErr').textContent + document.getElementById('ghResult').textContent`));
    assert.equal(await h.evalJs(`document.getElementById('ghAsk').style.display`), 'none');
    assert.match(await h.evalJs(`document.getElementById('ghErr').textContent`), /safeboot3.*safeboot2/);
    assert.equal(writes(order).length, 0);
    assert.equal(order.filter((l) => /\.bin/.test(l)).length, 0, 'no image was downloaded for a unit that cannot take it');
  } finally { await close(); }
});

test('N7: only the named Pages host is contacted, with no referrer, no credentials and no preflight', { timeout: 90000 }, async () => {
  const { h, order, close } = await open();
  try {
    await h.until(`document.getElementById('ghInstall').offsetParent !== null`, 30000);
    await h.evalJs(`document.getElementById('ghBackup').checked = false; document.getElementById('ghInstall').click()`);
    const t0 = Date.now(); while (Date.now() - t0 < 30000 && !order.includes('GATEWAY POST /safeboot')) await sleep(200);
    assert.equal(order.filter((l) => /REFERER|CREDENTIALS|PREFLIGHT/.test(l)).length, 0, order.join(' | '));
    const hosts = (await h.evalJs(`JSON.stringify(performance.getEntriesByType('resource').map(function (e) { return new URL(e.name).host; }))`));
    const set = new Set(JSON.parse(hosts));
    assert.ok(set.size <= 2, 'only the gateway and the Pages origin: ' + hosts);
  } finally { await close(); }
});

test('N8/F3: cancelling the download leaves the unit untouched and says so', { timeout: 90000 }, async () => {
  const { h, order, close } = await open({ slow: true });
  try {
    await h.until(`document.getElementById('ghInstall').offsetParent !== null`, 30000);
    await h.evalJs(`document.getElementById('ghBackup').checked = false; document.getElementById('ghInstall').click()`);
    assert.ok(await h.until(`document.getElementById('ghCancel').offsetParent !== null`, 15000), 'the cancel button shows while downloading');
    await h.evalJs(`document.getElementById('ghCancel').click()`);
    assert.ok(await h.until(`/cancelled/.test(document.getElementById('ghErr').textContent)`, 15000), await h.evalJs(`document.getElementById('ghErr').textContent`));
    assert.match(await h.evalJs(`document.getElementById('ghErr').textContent`), /Nothing was sent to the unit/);
    assert.equal(writes(order).length, 0);
    assert.equal(await h.evalJs(`document.getElementById('ghCancel').style.display`), 'none');
    assert.equal(await h.evalJs(`!document.getElementById('ghInstall').disabled`), true, 'the user can try again');
  } finally { await close(); }
});

test('N11: an unreadable or invalid manifest shows the fallback, sends nothing to the unit and keeps the manual chooser', { timeout: 180000 }, async () => {
  const cases = { 'bad json': { rawManifest: '{nope' }, 'missing field': { mutate: (m) => { delete m.files; } }, 'wrong checksum shape': { mutate: (m) => { m.files[0].sha256 = 'abc'; } },
    'other schema': { mutate: (m) => { m.schema = 2; } }, 'version differs from list': { mutate: (m) => { m.version = '2.0.0-beta.999'; m.tag = 'v2.0.0-beta.999'; } } };
  for (const [name, o] of Object.entries(cases)) {
    const { h, order, close } = await open(o);
    try {
      assert.ok(await h.until(`document.getElementById('ghErr').textContent.length > 0`, 30000), name);
      assert.match(await h.evalJs(`document.getElementById('ghErr').textContent`), /Could not read the release information/, name);
      assert.equal(writes(order).length, 0, name);
      assert.equal(order.filter((l) => /\.bin/.test(l)).length, 0, name + ': nothing was downloaded');
      assert.equal(await h.evalJs(`document.getElementById('ghAsk').style.display`), 'none', name);
      assert.equal(await h.evalJs(`!document.getElementById('oneFiles').disabled`), true, name);
    } finally { await close(); }
  }
});

test('N9: the /update page stays English only (no translation hooks, no pack loader)', () => {
  const text = PAGE.toString('utf8');
  assert.ok(!/data-i18n/.test(text));
  assert.ok(!/i18n\//.test(text) && !/\bt\(['"]/.test(text) && !/setLang|otgw\.lang/.test(text));
});

// TASK-3824. The second test must also pass on the update page of beta.835 (OTGW_UPDATE_HTML): older firmware still accepts the file.
const labelled = (label) => ({ channels: { schema: 1, stable: null, beta: { version: '2.0.0-beta.532', tag: TAG, manifest: 'releases/' + TAG + '/manifest.json', label } } });
const offer = async (o) => {
  const { h, close } = await open(o);
  try {
    assert.ok(await h.until(`document.getElementById('ghInstall').offsetParent !== null`, 30000), 'the release is offered');
    if (process.env.OTGW_SHOT && o.channels.beta.label === 'RC2') await h.shot(process.env.OTGW_SHOT + '-update-rc.png');
    return await h.evalJs(`[document.getElementById('ghResult').textContent, document.getElementById('ghInstall').value]`);
  } finally { await close(); }
};

test('TASK-3824: the update page names a release candidate, in the text and on the button', { timeout: 90000 }, async () => {
  const [text, button] = await offer(labelled('RC2'));
  assert.match(text, /^Release RC2 \(2\.0\.0-beta\.532\) is available/);
  assert.equal(button, 'Install RC2 (2.0.0-beta.532)');
});

test('TASK-3824: a channels.json with a label is accepted, also a wrong one, and a wrong one is not shown', { timeout: 180000 }, async () => {
  if (process.env.OTGW_UPDATE_HTML) await offer(labelled('RC2'));   // an older page: offered, that is all it has to do
  for (const bad of ['<b>RC2</b>', 'RC123', 7]) {
    const [text, button] = await offer(labelled(bad));
    assert.match(text, /^Release 2\.0\.0-beta\.532 \(beta\) is available/);
    assert.equal(button, 'Install 2.0.0-beta.532');
  }
});
