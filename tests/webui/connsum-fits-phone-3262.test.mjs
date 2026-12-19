// TASK-3262: the connection pill (#connStrip .connsum) must stay inside the viewport at 320 and 375 px in en, nl, de and el, and the
// page must not scroll sideways. Before: German "Alle Verbindungen in Ordnung" + "Verbindung ›" ended at 340 px on a 320 px screen.
//
// Runs the REAL data/v2.js and v2.css in headless Chrome against the fake device of lib/page-harness.mjs and measures the live layout.
// Red run: OTGW_DATA_DIR=<git archive of origin/dev src/OTGW-firmware/data>.
// Run (one file only, one Chrome): node --test tests/webui/connsum-fits-phone-3262.test.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { startPage, CHROME } from './lib/page-harness.mjs';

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
  if (p.endsWith('/v2/health')) return { health: { otcommandinterface: 'PIC', otgwconnected: true, wifirssi: -60 } };
  return undefined;
};

async function measure(width, lang) {
  const h = await startPage({ api: device(), asset, beforeScript: `try { localStorage.setItem('otgw.lang', '${lang}'); } catch (e) {}`, width });
  let to;
  try {
    return await Promise.race([(async () => {
      await h.until(`!!document.querySelector('.connsum')`, 40000);
      await h.until(`document.documentElement.lang === '${lang}' || '${lang}' === 'en'`, 20000);
      // the longest label the pill can show: the health text after the pack arrived (worst case = "all connected" or "N limited")
      await new Promise((r) => setTimeout(r, 800));
      // the pill shows one of three labels depending on the health of the five links: issues, degraded or all connected.
      // The fake device gives "issues"; the other two are put in with the real strings of the language pack (en: v2.js).
      const pack = lang === 'en' ? { conn: { issues_other: '{{count}} connection issues', degraded: '{{count}} degraded', all_ok: 'All systems connected' } }
        : JSON.parse(fs.readFileSync(path.join(ROOT, 'i18n', lang + '.json'), 'utf8'));
      const labels = [pack.conn.issues_other, pack.conn.degraded, pack.conn.all_ok].map((x) => x.replace('{{count}}', '4'));
      return h.evalJs(`(function () {
        var b = document.querySelector('#connStrip .connsum'), lbl = b.children[1], out = [];
        ${JSON.stringify(labels)}.forEach(function (txt) {
          lbl.textContent = txt;
          var r = b.getBoundingClientRect();
          out.push({ text: b.textContent, left: r.left, right: r.right, h: r.height, scrollW: document.documentElement.scrollWidth });
        });
        return { vw: document.documentElement.clientWidth, v: out };
      })()`).then(async (res) => {
        if (process.env.OTGW_SHOT) {
          await h.evalJs(`document.querySelector('#connStrip .connsum').children[1].textContent = ${JSON.stringify(labels[2])}`);
          await h.shot(process.env.OTGW_SHOT + '-' + width + '-' + lang + '.png');
        }
        return res;
      });
    })(), new Promise((_, rej) => { to = setTimeout(() => rej(new Error('hard limit 120 s')), 120000); })]);
  } finally { clearTimeout(to); await h.close(); }
}

for (const width of [320, 375]) {
  for (const lang of ['en', 'nl', 'de', 'el', 'it']) {
    test(`connection pill at ${width} px, ${lang}`, { skip, timeout: 150000 }, async () => {
      const m = await measure(width, lang);
      for (const v of m.v) {
        assert.ok(v.right <= m.vw + 0.5, `pill "${v.text}" ends at ${v.right} px, viewport ${m.vw}`);
        assert.ok(v.left >= -0.5, 'pill starts inside the viewport: ' + v.left);
        assert.ok(v.scrollW <= m.vw, `"${v.text}": no sideways scroll: ${v.scrollW} > ${m.vw}`);
        assert.ok(v.h >= 44 - 0.5, `"${v.text}": pill is a 44 px target: ${v.h}`);
      }
    });
  }
}
