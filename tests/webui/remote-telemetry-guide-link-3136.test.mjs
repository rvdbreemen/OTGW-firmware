// TASK-3136 AC2: the remote telemetry consent dialog (Settings switch) and the read-only "What is sent" dialog link to the guide
// docs/guides/remote-telemetry.md. The link opens in a new tab (noopener), is a 44 px touch target, and sits under the approved consent
// text without changing it. Drives the REAL v2.html/v2.js in headless Chrome against a fake device.
// Red run: OTGW_DATA_DIR=<git archive of origin/dev src/OTGW-firmware/data>.
//
// Run (one file only, one Chrome): node --test tests/webui/remote-telemetry-guide-link-3136.test.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { startPage, CHROME, sleep } from './lib/page-harness.mjs';

const skip = !CHROME && 'no Chrome';
const HERE = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.join(HERE, '..', '..');
const asset = (p, q, s) => {
  const m = /^\/i18n\/([a-z]+)\.json$/.exec(p);
  if (!m) return false;
  const f = path.join(ROOT, 'i18n', m[1] + '.json');
  if (!fs.existsSync(f)) { s.writeHead(404); s.end('nf'); return true; }
  s.writeHead(200, { 'content-type': 'application/json' }); s.end(fs.readFileSync(f)); return true;
};
const device = () => (method, p) => {
  if (p.endsWith('/v2/settings')) return method === 'POST' ? { status: 'ok' } : { hostname: { value: 'otgw', type: 's', maxlen: 30 } };
  if (p.endsWith('/v2/device/info')) return { device: { hostname: 'otgw', otdirectavailable: false, otcommandinterface: 'PIC' } };
  if (p.endsWith('/v2/health')) return { health: { otcommandinterface: 'PIC', otgwconnected: true, wifirssi: -60, remote_telemetry: { ask: false, optin: 0, psram: true, id: '', state: 'off' } } };
  return undefined;
};
const LINK = `(function () { var a = document.querySelector('#rtelBackdrop a#rtelGuide'); if (!a) return null; var r = a.getBoundingClientRect();
  return { href: a.getAttribute('href'), target: a.target, rel: a.rel, text: a.textContent, h: r.height, inModal: !!a.closest('.rtel-modal') }; })()`;

for (const lang of ['en', 'nl']) {
  test(`consent dialog and What is sent link to the guide (${lang})`, { skip, timeout: 150000 }, async () => {
    const h = await startPage({ api: device(), asset, beforeScript: `try { localStorage.setItem('otgw.lang', '${lang}'); } catch (e) {}` });
    try {
      assert.ok(await h.until(`!!document.querySelector('.connsum')`, 40000), 'v2.js started');
      await h.evalJs(`document.querySelector('button.seg[data-page="settings"]').click()`);
      assert.ok(await h.until(`document.querySelectorAll('#setRail .rail-item').length > 0`, 40000), 'settings rail built');
      await h.evalJs(`document.querySelector('#setRail .rail-item[data-cat="system"]').click()`);
      assert.ok(await h.until(`!!document.getElementById('rtelSwitch') && !!document.getElementById('rtelMore')`, 20000), 'card built');
      await sleep(400);
      // 1. the consent dialog behind the switch
      await h.evalJs(`document.getElementById('rtelSwitch').click()`);
      assert.ok(await h.until(`!!document.getElementById('rtelConsentNo')`, 5000), 'consent dialog opens');
      const a = await h.evalJs(LINK);
      assert.ok(a, 'consent dialog has the guide link #rtelGuide');
      assert.match(a.href, /^https:\/\/github\.com\/rvdbreemen\/OTGW-firmware\/blob\/dev\/docs\/guides\/remote-telemetry\.md#what-is-sent$/);
      assert.equal(a.target, '_blank'); assert.match(a.rel, /noopener/); assert.ok(a.inModal);
      assert.ok(a.h >= 44 - 0.5, 'link is a 44 px target: ' + a.h);
      assert.ok(a.text.length > 8 && a.text.indexOf('rtel.') < 0, 'link text is a real string: ' + a.text);
      if (lang === 'nl') assert.notEqual(a.text, 'Read the full explanation (opens GitHub)', 'nl pack has its own text');
      await h.evalJs(`document.getElementById('rtelConsentNo').click()`);
      assert.equal(await h.evalJs(`!!document.getElementById('rtelBackdrop')`), false, 'dialog closed');
      // 2. the read-only dialog
      await h.evalJs(`document.getElementById('rtelMore').click()`);
      assert.ok(await h.until(`!!document.getElementById('rtelBackdrop')`, 5000), 'What is sent opens');
      const b = await h.evalJs(LINK);
      assert.ok(b, 'What is sent has the guide link too');
      assert.equal(b.href, a.href);
      assert.deepEqual(h.exceptions, []);
    } finally { await h.close(); }
  });
}
