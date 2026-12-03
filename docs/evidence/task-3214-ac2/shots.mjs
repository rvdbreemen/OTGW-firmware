// TASK-3214 AC2 screenshots: Remote telemetry card on a board without PSRAM, per language, synthetic data.
// Run from the repo root: node docs/evidence/task-3214-ac2/shots.mjs <outdir>
import fs from 'node:fs';
import path from 'node:path';
import { startPage, CHROME, sleep } from '../../../tests/webui/lib/page-harness.mjs';
import assert from 'node:assert/strict';
const ROOT = path.resolve(new URL('../../..', import.meta.url).pathname.replace(/^\/([A-Za-z]:)/, '$1'));
const out = process.argv[2];
const asset = (p, q, s) => {
  const m = /^\/i18n\/([a-z]+)\.json$/.exec(p);
  if (!m) return false;
  const f = path.join(ROOT, 'i18n', m[1] + '.json');
  if (!fs.existsSync(f)) { s.writeHead(404); s.end('nf'); return true; }
  s.writeHead(200, { 'content-type': 'application/json' }); s.end(fs.readFileSync(f)); return true;
};
const S = (value, maxlen = 30) => ({ value, type: 's', maxlen });
const api = (method, p) => {
  if (p.endsWith('/v2/settings')) return method === 'POST' ? { status: 'ok' } : { hostname: S('otgw'), ledblink: { value: true, type: 'b' } };
  if (p.endsWith('/v2/device/info')) return { device: { hostname: 'otgw', otdirectavailable: false, otcommandinterface: 'PIC' } };
  if (p.endsWith('/v2/health')) return { health: { otcommandinterface: 'PIC', otgwconnected: true, wifirssi: -60, remote_telemetry: { ask: false, optin: 1, svc: 3, capturing: true, psram: false, id: 'a1B2c3D4e5', state: 'connected' } } };
  return undefined;
};
for (const lang of ['en', 'nl', 'de', 'el']) {
  const h = await startPage({ api, asset, width: 390, beforeScript: `try { localStorage.setItem('otgw.lang', '${lang}'); localStorage.setItem('otgw-theme','light'); } catch (e) {}` });
  try {
    assert.ok(await h.until(`!!document.querySelector('.connsum')`, 40000), 'v2.js started');
    await h.evalJs(`document.querySelector('button.seg[data-page="settings"]').click()`);
    assert.ok(await h.until(`document.querySelectorAll('#setRail .rail-item').length > 0`, 40000));
    await h.evalJs(`document.querySelector('#setRail .rail-item[data-cat="system"]').click()`);
    await sleep(800);
    const info = await h.evalJs(`JSON.stringify({lang: document.documentElement.lang, card: (document.getElementById('rtelCard')||{}).innerText||null, sw: !!document.getElementById('rtelSwitch'), more: !!document.getElementById('rtelMore'), chip: !!document.getElementById('hdrTel') && getComputedStyle(document.getElementById('hdrTel')).display})`);
    console.log(lang, info);
    await h.shot(`${out}/nopsram-${lang}-390-light.png`);
  } finally { await h.close(); }
}
