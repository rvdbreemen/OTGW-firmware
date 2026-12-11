// TASK-3383 (ADR-341): the main UI banner for web files that do not match the firmware. It said "Firmware/filesystem mismatch ...
// Flash the matching LittleFS image" and linked to /update, a dead end for a unit that already runs the newest release. Now the text
// says what is wrong and what to do, in English and Dutch, and the link opens the update page on the GitHub source (/update#github),
// where "Repair web files" is offered when the release is the running build.
//
// Drives the REAL v2.html/v2.js (and the real i18n/nl.json) in headless Chrome against a fake device. The check runs 5.2 s after load.
//   1. English: hash-check match=false -> the banner shows the new text and the link ends in /update#github.
//   2. Dutch (otgw.lang=nl, the real nl pack): the same, in Dutch.
//   3. match=true: no banner.
// Red on the old page: OTGW_DATA_DIR=<older data/ folder> node --test tests/webui/fs-mismatch-banner-3383.test.mjs
//
// Run: node --test tests/webui/fs-mismatch-banner-3383.test.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { startPage, CHROME } from './lib/page-harness.mjs';

const skip = !CHROME && 'no Chrome';
const HERE = path.dirname(fileURLToPath(import.meta.url));
const NL = fs.readFileSync(path.join(HERE, '..', '..', 'i18n', 'nl.json'));
const DEV = { hostname: 'otgw-bench', fwversion: '2.0.0-beta.603+178e48e', ipaddress: '192.168.1.50', ssid: 'MyWifi', wifiquality: 80, wifiquality_text: 'Good', otcommandinterface: 'PIC' };
const HEALTH = { status: 'UP', networkmode: 'Wifi', wifirssi: -60, otcommandinterface: 'PIC', otgwconnected: true };
const BAD = { match: false, fw_hash: '178e48e', fs_hash: 'aaaaaaa' }, GOOD = { match: true, fw_hash: '178e48e', fs_hash: '178e48e' };

const api = (hc) => (method, p) => {
  if (p.endsWith('/v2/device/info')) return { device: DEV };
  if (p.endsWith('/v2/health')) return { health: HEALTH };
  if (p.endsWith('/v2/filesystem/hash-check')) return { filesystem_check: hc };
  return undefined;
};
const asset = (p, q, s) => {
  if (p === '/i18n/nl.json') { s.writeHead(200, { 'content-type': 'application/json' }); s.end(NL); return true; }
  return false;
};
const BEFORE_NL = `try { localStorage.setItem('otgw.lang', 'nl'); localStorage.setItem('otgw-sim-prompted', '1'); } catch (e) { }`;
const BEFORE_EN = `try { localStorage.removeItem('otgw.lang'); localStorage.setItem('otgw-sim-prompted', '1'); } catch (e) { }`;
const banner = (h) => h.evalJs(`(function () { var b = document.getElementById('fsMismatch'), a = b && b.querySelector('a');
  return JSON.stringify({ hidden: !b || b.hidden, text: b ? b.textContent : '', link: a ? a.textContent : '', href: a ? a.getAttribute('href') : '' }); })()`).then((s) => JSON.parse(s));

test('English: the banner names the problem, says what to do, and links to the update page on the GitHub source', { skip, timeout: 60000 }, async () => {
  const h = await startPage({ api: api(BAD), asset, beforeScript: BEFORE_EN });
  try {
    assert.ok(await h.until(`!!document.getElementById('fsMismatch') && !document.getElementById('fsMismatch').hidden`, 30000), 'the banner appears after the check');
    const b = await banner(h);
    assert.match(b.text, /The web files do not match the firmware \(firmware 178e48e, web files aaaaaaa\)\./);
    assert.equal(b.link, 'Repair them on the update page');
    assert.match(b.href, /update#github$/);
    assert.ok(!/LittleFS|Flash the matching/.test(b.text + b.link), 'the old dead-end wording is gone: ' + JSON.stringify(b));
    assert.deepEqual(h.exceptions, []);
    if (process.env.OTGW_SHOT) await h.shot(process.env.OTGW_SHOT + '-fs-mismatch-banner-en.png');
  } finally { await h.close(); }
});

test('Dutch: the same banner in the Dutch pack, with the same link', { skip, timeout: 60000 }, async () => {
  const h = await startPage({ api: api(BAD), asset, beforeScript: BEFORE_NL });
  try {
    assert.ok(await h.until(`document.documentElement.lang === 'nl' || localStorage.getItem('otgw.lang') === 'nl'`, 20000), 'the Dutch pack is selected');
    assert.ok(await h.until(`!!document.getElementById('fsMismatch') && !document.getElementById('fsMismatch').hidden`, 30000), 'the banner appears after the check');
    const b = await banner(h);
    assert.match(b.text, /De webbestanden horen niet bij de firmware \(firmware 178e48e, webbestanden aaaaaaa\)\./);
    assert.equal(b.link, 'Herstel ze op de updatepagina');
    assert.match(b.href, /update#github$/);
    assert.deepEqual(h.exceptions, []);
    if (process.env.OTGW_SHOT) await h.shot(process.env.OTGW_SHOT + '-fs-mismatch-banner-nl.png');
  } finally { await h.close(); }
});

test('web files that match: no banner', { skip, timeout: 60000 }, async () => {
  const h = await startPage({ api: api(GOOD), asset, beforeScript: BEFORE_EN });
  try {
    assert.ok(await h.until(`!!document.querySelector('.connsum')`, 30000), 'v2.js started');
    await new Promise((r) => setTimeout(r, 7000));   // the check runs 5.2 s after load
    assert.equal((await banner(h)).hidden, true);
  } finally { await h.close(); }
});
