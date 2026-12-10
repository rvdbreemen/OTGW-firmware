// Remote telemetry card on Settings > System, before and after hiding it on a board without PSRAM. Synthetic data only.
// Run from the repo root:
//   node docs/evidence/task-3369/shots.mjs <outdir> <prefix>                       (the data dir of this tree = "after")
//   OTGW_DATA_DIR=<older data dir> node docs/evidence/task-3369/shots.mjs <outdir> <prefix>   (the old code = "before")
// Writes <prefix>-*.png and <prefix>-facts.json (what the page holds, and a hash of the card on a PSRAM board).
import fs from 'node:fs';
import path from 'node:path';
import crypto from 'node:crypto';
import { startPage, sleep } from '../../../tests/webui/lib/page-harness.mjs';
import assert from 'node:assert/strict';
const out = process.argv[2], prefix = process.argv[3];
const ROOT = path.resolve(new URL('../../..', import.meta.url).pathname.replace(/^\/([A-Za-z]:)/, '$1'));
const asset = (p, q, s) => {
  const m = /^\/i18n\/([a-z]+)\.json$/.exec(p);
  if (!m) return false;
  const f = path.join(ROOT, 'i18n', m[1] + '.json');
  if (!fs.existsSync(f)) { s.writeHead(404); s.end('nf'); return true; }
  s.writeHead(200, { 'content-type': 'application/json' }); s.end(fs.readFileSync(f)); return true;
};
const S = (value, maxlen = 30) => ({ value, type: 's', maxlen });
const device = (rt) => (method, p) => {
  if (p.endsWith('/v2/settings')) return method === 'POST' ? { status: 'ok' } : { hostname: S('otgw'), ledblink: { value: true, type: 'b' } };
  if (p.endsWith('/v2/device/info')) return { device: { hostname: 'otgw', otdirectavailable: false, otcommandinterface: 'PIC' } };
  if (p.endsWith('/v2/health')) return { health: { otcommandinterface: 'PIC', otgwconnected: true, wifirssi: -60, remote_telemetry: rt } };
  return undefined;
};
const BOARDS = {
  nopsram: { ask: false, optin: 2, psram: false, id: '' },
  psram: { ask: false, optin: 1, psram: true, id: 'a1B2c3D4e5', state: 'connected', consent_at: 1795800000, consent_ver: 1 },
};
const facts = {};
for (const [board, rt] of Object.entries(BOARDS)) {
  for (const [width, theme] of [[390, 'dark'], [390, 'light'], [1280, 'dark']]) {
    const h = await startPage({ api: device(rt), asset, width, beforeScript: `try { localStorage.setItem('otgw.lang', 'en'); } catch (e) {}` });
    try {
      assert.ok(await h.until(`!!document.querySelector('.connsum')`, 40000), 'v2.js started');
      await h.evalJs(`document.querySelector('button.seg[data-page="settings"]').click()`);
      assert.ok(await h.until(`document.querySelectorAll('#setRail .rail-item').length > 0`, 40000));
      await h.evalJs(`document.querySelector('#setRail .rail-item[data-cat="system"]').click()`);
      await sleep(2200);   // the health answer builds (or does not build) the card
      await h.evalJs(`document.documentElement.setAttribute('data-theme', '${theme}')`);
      await sleep(300);
      const f = JSON.parse(await h.evalJs(`JSON.stringify((function () { var c = document.getElementById('setcard-rtel'), cols = document.getElementById('setCols');
        return { card: !!c, cardText: c ? c.textContent.trim().slice(0, 120) : null, cardHtml: c ? c.outerHTML : null, telemetryWordOnPage: /telemetry/i.test(cols.textContent), cards: cols.querySelectorAll('.set-cards > .set-group').length }; })())`));
      const key = `${board}-${width}-${theme}`;
      facts[key] = { card: f.card, cardText: f.cardText, telemetryWordOnPage: f.telemetryWordOnPage, cards: f.cards, cardHtmlSha256: f.cardHtml ? crypto.createHash('sha256').update(f.cardHtml).digest('hex') : null };
      await h.shot(`${out}/${prefix}-${key}.png`);
    } finally { await h.close(); }
  }
}
fs.writeFileSync(`${out}/${prefix}-facts.json`, JSON.stringify(facts, null, 2));
console.log(JSON.stringify(facts, null, 1));
