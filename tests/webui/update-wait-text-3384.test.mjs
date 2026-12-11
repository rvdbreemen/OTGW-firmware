// TASK-3384: what the REAL /update page shows while it waits for the unit after the settle countdown, in a real Chrome, against a stub
// unit that walks the real update protocol (POST /safeboot, GET /info, POST /update for the firmware, device/info, POST /update?cmd=100 for
// the web files, health, hash-check) and a LOCAL fake Pages origin (same fake as update-github-ui: the files come from ?pages=, so no file chooser).
//
// The orchestrator test (update-orchestrator.test.mjs) proves the engine with a fake io and a fake ui. This file proves the last step the engine
// tests cannot: the texts reach the visible element (#oneStatus, #oneErr, #oneRec, the Try again button) in the page a user sees.
//
// After the new firmware answered once, the stub unit answers every device/info poll with HTTP 503 (busy), HTTP 401 (admin password) or a
// dropped connection (net). Time runs 10 times faster in the page (setTimeout and Date.now), so the 35 s settle and the 60 s wait take about
// 10 s. A MutationObserver in the page records every text #oneStatus gets (into localStorage, which survives the redirect of the happy path).
//
// Proves: (busy, auth, net) the status line leaves "Letting it settle: 1 s" for "Waiting for the unit to answer...", then names the cause on every
// poll; the stop message names the real wait (60 seconds) and the last answer; the advice says Try again and not to reload; the Try again button
// shows. (ok) the happy path through the same page shows none of the waiting texts and ends on "Done". OTGW_UPDATE_HTML=<older update.html> shows it red.
// Does NOT prove: a real unit, real timing, the browser's own login dialog for a 401, the GitHub Pages site. Those are the bench and the first release pair.
//
// Run: node --test tests/webui/update-wait-text-3384.test.mjs   (one Chrome at a time; every test closes it in finally)
//      OTGW_SHOT=<path prefix> adds screenshots of the waiting line and of the stop message.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import crypto from 'node:crypto';
import fs from 'node:fs';
import http from 'node:http';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { startPage, CHROME } from './lib/page-harness.mjs';

const skip = !CHROME && 'no Chrome';
const HERE = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.join(HERE, '..', '..');
const PAGE = fs.readFileSync(process.env.OTGW_UPDATE_HTML || path.join(ROOT, 'src', 'OTGW-firmware', 'webui', 'update.html'));
const sha = (u8) => crypto.createHash('sha256').update(u8).digest('hex');
const mkApp = (ver, extra = '') => { const t = Buffer.from('OTGW-firmware ' + ver + ' ' + extra + '\0'); const b = new Uint8Array(0x100 + t.length); b[0] = 0xE9; b[12] = 9; b[0x20] = 0x32; b[0x21] = 0x54; b[0x22] = 0xCD; b[0x23] = 0xAB; b.set(t, 0x100); return b; };
const mkFs = (hash) => { const b = new Uint8Array(0xA0000); b.set(Buffer.from('littlefs'), 4104); b.set(Buffer.from('OTGW-firmware 2.0.0-beta.532+' + hash + ' version.hash\0'), 8192); return b; };
const OLD = '2.0.0-beta.520+aaaaaaa', NEW = '2.0.0-beta.532+dd9cb0a', HASH = 'dd9cb0a', TAG = 'v2.0.0-beta.532';
const APP = mkApp(NEW, 'otgw-layout=safeboot3'), FS = mkFs(HASH);
const manifest = () => ({ schema: 1, version: '2.0.0-beta.532', tag: TAG, githash: HASH, channel: 'beta', prerelease: true,
  release_url: 'https://github.com/rvdbreemen/OTGW-firmware/releases/tag/' + TAG, target: 'esp32-combo', partition_layout: 'safeboot3', needs_usb_from: null,
  files: [{ name: 'app.bin', role: 'app', size: APP.length, sha256: sha(APP) }, { name: 'fs.bin', role: 'fs', size: FS.length, sha256: sha(FS) }] });

// the fake Pages origin (CORS header as github.io)
async function origin() {
  const srv = http.createServer((q, s) => {
    const p = new URL(q.url, 'http://x').pathname, cors = { 'access-control-allow-origin': '*' };
    const send = (code, body, type = 'application/json') => { s.writeHead(code, Object.assign({ 'content-type': type }, cors)); s.end(body); };
    if (p === '/channels.json') return send(200, JSON.stringify({ schema: 1, stable: null, beta: { version: '2.0.0-beta.532', tag: TAG, manifest: 'releases/' + TAG + '/manifest.json' } }));
    if (p === '/releases/' + TAG + '/manifest.json') return send(200, JSON.stringify(manifest()));
    if (p === '/releases/' + TAG + '/app.bin') return send(200, Buffer.from(APP), 'application/octet-stream');
    if (p === '/releases/' + TAG + '/fs.bin') return send(200, Buffer.from(FS), 'application/octet-stream');
    send(404, 'nf', 'text/plain');
  });
  await new Promise((r) => srv.listen(0, '127.0.0.1', r));
  return { port: srv.address().port, close: () => srv.close() };
}

// The stub unit. mode says how it answers device/info after the new firmware has answered once: ok | busy | auth | net.
function unit(mode) {
  const st = { phase: 'main', bootAnswers: 0, calls: [] };
  const dev = (ver) => ({ device: { fwversion: ver, hostname: 'bench', ipaddress: '127.0.0.1', networkmode: 'WiFi', board: 'x', hardware_type: 'otgw32',
    safeboot_available: true, app_ota_available: false, partition_layout: 'safeboot3' } });
  const api = (method, p) => {
    st.calls.push(method + ' ' + p);
    if (p === '/api/v2/device/info') {
      if (st.phase === 'main') return dev(OLD);
      if (st.phase === 'booted' && st.bootAnswers === 0) { st.bootAnswers++; return dev(NEW); }   // the boot wait sees the new firmware once
      if (st.phase === 'fs' || mode === 'ok') return dev(NEW);
      if (mode === 'busy') return { __status: 503 };
      if (mode === 'auth') return { __status: 401 };
      return { __reset: true };
    }
    if (p === '/api/v2/filesystem/hash-check') return { filesystem_check: { match: st.phase === 'fs', fw_hash: HASH, fs_hash: st.phase === 'fs' ? HASH : 'aaaaaaa' } };
    if (p === '/api/v2/health') return { health: { status: 'UP' } };
    return {};
  };
  const asset = (p, q, s) => {
    const text = (code, body, type = 'text/plain') => { s.writeHead(code, { 'content-type': type }); s.end(body); return true; };
    if (p === '/update' && q.method === 'GET') return text(200, PAGE, 'text/html');
    if (p === '/safeboot' && q.method === 'POST') { st.calls.push('POST /safeboot'); st.phase = 'safeboot'; return text(200, 'ok'); }
    if (p === '/info') return text(200, JSON.stringify(st.phase === 'safeboot' ? { safeboot: 'bench' } : {}), 'application/json');
    if (p === '/update' && q.method === 'POST') { st.calls.push('POST ' + q.url); st.phase = /cmd=100/.test(q.url) ? 'fs' : 'booted'; return text(200, 'OK'); }
    return false;
  };
  return { st, api, asset };
}

// In the page: time 10 times faster; every text #oneStatus gets goes into localStorage (survives the redirect after a success).
const FAST = `(function(){ var S = 10, st = window.setTimeout, dn = Date.now.bind(Date), t0 = dn();
  window.setTimeout = function (fn, d) { var a = [].slice.call(arguments, 2); return st.apply(window, [fn, (+d || 0) / S].concat(a)); };
  Date.now = function () { return t0 + (dn() - t0) * S; }; })();`;
const REC = `document.addEventListener('DOMContentLoaded', function () { var el = document.getElementById('oneStatus'); if (!el) return;
  new MutationObserver(function () { var a = JSON.parse(localStorage.getItem('__say') || '[]'); a.push(el.textContent); localStorage.setItem('__say', JSON.stringify(a)); })
    .observe(el, { childList: true, characterData: true, subtree: true }); });`;
const sayOf = async (h) => { const a = JSON.parse(await h.evalJs(`localStorage.getItem('__say') || '[]'`)); return a.filter((t, i) => t !== a[i - 1]); };

async function run(mode, tag) {
  const og = await origin(), u = unit(mode);
  const h = await startPage({ api: u.api, asset: u.asset, beforeScript: REC + FAST, page: '/update?pages=' + encodeURIComponent('http://127.0.0.1:' + og.port + '/') + '#github', width: 900, height: 900 });
  try {
    assert.ok(await h.until(`document.getElementById('ghInstall').offsetParent !== null`, 30000), 'the install button appears');
    await h.evalJs(`document.getElementById('ghBackup').checked = false; document.getElementById('ghInstall').click()`);
    if (mode === 'ok') {
      assert.ok(await h.until(`(JSON.parse(localStorage.getItem('__say') || '[]')).some(function (t) { return /^Done\\./.test(t); })`, 60000), 'the update ends on Done: ' + JSON.stringify(await sayOf(h)));
      return { say: await sayOf(h), calls: u.st.calls };
    }
    const waiting = { busy: /^Waiting for the unit to answer: it is busy/, auth: /^Waiting for the admin password/, net: /^Waiting for the unit to answer: there was no connection/ }[mode];
    assert.ok(await h.until(`(JSON.parse(localStorage.getItem('__say') || '[]')).some(function (t) { return ${waiting}.test(t); })`, 60000), 'the waiting line names the cause: ' + JSON.stringify(await sayOf(h)));
    if (process.env.OTGW_SHOT) await h.shot(process.env.OTGW_SHOT + '-wait-' + tag + '.png');
    assert.ok(await h.until(`document.getElementById('oneErr').textContent.length > 0`, 60000), 'the page stops with a message: ' + JSON.stringify(await sayOf(h)));
    const r = JSON.parse(await h.evalJs(`JSON.stringify({ err: document.getElementById('oneErr').textContent, rec: document.getElementById('oneRec').textContent,
      retry: document.getElementById('oneRetry').style.display !== 'none', last: document.getElementById('oneStatus').textContent })`));
    if (process.env.OTGW_SHOT) await h.shot(process.env.OTGW_SHOT + '-stop-' + tag + '.png');
    assert.deepEqual(h.exceptions, [], 'no page exception');
    return { ...r, say: await sayOf(h), calls: u.st.calls };
  } finally { await h.close(); og.close(); }
}

const SETTLE1 = 'The new firmware is running. Letting it settle: 1 s';
function common(r, cause) {
  const i1 = r.say.lastIndexOf(SETTLE1), iw = r.say.indexOf('Waiting for the unit to answer...');
  assert.ok(i1 >= 0, 'the settle countdown ran to 1 s: ' + JSON.stringify(r.say));
  assert.ok(iw > i1, 'right after the countdown the line says "Waiting for the unit to answer...", it does not stay on "1 s": ' + JSON.stringify(r.say.slice(i1)));
  assert.ok(r.say.slice(iw + 1).some((t) => cause.test(t)), 'then it names the cause: ' + JSON.stringify(r.say.slice(iw)));
  assert.equal(r.say[r.say.length - 1], 'Stopped at: settle', 'the last line is the stop');
  assert.match(r.err, /did not come back within 60 seconds\./, 'the message names the real wait: ' + r.err);
  assert.doesNotMatch(r.err + r.rec, /two minutes/, 'no wrong "two minutes"');
  assert.match(r.rec, /Press Try again/, r.rec);
  assert.match(r.rec, /Do not reload this page/, r.rec);
  assert.doesNotMatch(r.rec, /Wait a minute and reload/, 'the old advice that loses the web files step is gone: ' + r.rec);
  assert.equal(r.retry, true, 'the Try again button shows');
  assert.equal(r.calls.filter((c) => /cmd=100/.test(c)).length, 0, 'the web files were not sent: the wait failed first');
}

test('busy unit (HTTP 503) after the settle: the line says what it waits for and why, the advice is Try again', { skip, timeout: 120000 }, async () => {
  const r = await run('busy', 'busy');
  common(r, /^Waiting for the unit to answer: it is busy \(HTTP 503/);
  assert.match(r.err, /Last answer: it is busy \(HTTP 503/, r.err);
});

test('admin password (HTTP 401) after the settle: the line says so at once, not a silent wait', { skip, timeout: 120000 }, async () => {
  const r = await run('auth', 'auth');
  common(r, /^Waiting for the admin password in your browser\.\.\./);
  assert.match(r.err, /Last answer: it asks for the admin password \(HTTP 401\)/, r.err);
});

test('no connection after the settle: the line names it, the stop message says 60 seconds and the last answer', { skip, timeout: 120000 }, async () => {
  const r = await run('net', 'net');
  common(r, /^Waiting for the unit to answer: there was no connection to it\./);
  assert.match(r.err, /Last answer: there was no connection to it/, r.err);
});

test('happy path through the same page and stub: no waiting text, ends on Done with the new version', { skip, timeout: 120000 }, async () => {
  const r = await run('ok', 'ok');
  assert.ok(r.say.includes(SETTLE1), 'the settle countdown still runs: ' + JSON.stringify(r.say));
  assert.equal(r.say.filter((t) => t === 'Waiting for the unit to answer...').length, 1, 'the plain line shows once after the countdown, then the first answer moves on: ' + JSON.stringify(r.say));
  assert.equal(r.say.filter((t) => /^Waiting for the (unit to answer: |admin password)/.test(t)).length, 0, 'a unit that answers names no cause: ' + JSON.stringify(r.say));
  assert.ok(r.say.some((t) => t === 'Sending the web files...'), 'the web files step follows the settle: ' + JSON.stringify(r.say));
  // The step list between the countdown and the upload is exactly these two texts (the second one lasts about 35 ms on a unit: seen on hardware with a MutationObserver).
  assert.deepEqual(r.say.slice(r.say.lastIndexOf(SETTLE1) + 1, r.say.indexOf('Sending the web files...')), ['Waiting for the unit to answer...', 'Preparing the web files...'], 'the steps between the settle countdown and the upload: ' + JSON.stringify(r.say));
  assert.match(r.say[r.say.length - 1], /^Done\. The unit runs 2\.0\.0-beta\.532\+dd9cb0a with matching web files/);
  assert.equal(r.calls.filter((c) => /cmd=100/.test(c)).length, 1, 'exactly one web files upload');
});
