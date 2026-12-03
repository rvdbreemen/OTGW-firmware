// TASK-3211: Remote telemetry card per language (en, nl, de, el), synthetic data, real v2.html/v2.js.
// Usage: node capture.mjs <outDir>   (run from the repo root; packs are served from ./i18n)
import fs from 'node:fs';
import path from 'node:path';
import { startPage, CHROME, sleep } from '../../../tests/webui/lib/page-harness.mjs';
const out = process.argv[2] || '.';
if (!CHROME) { console.error('no Chrome'); process.exit(2); }
const S = (value, maxlen = 30) => ({ value, type: 's', maxlen });
const RT = {
  never: { ask: false, optin: 2, psram: true, id: '' },
  connected: { ask: false, optin: 1, svc: 1, capturing: true, psram: true, id: 'a1B2c3D4e5', state: 'connected', consent_at: 1795800000, consent_ver: 1 },
  nopsram: { ask: false, optin: 2, psram: false, id: '' }
};
const device = (rt) => (method, p) => {
  if (p.endsWith('/v2/settings')) return method === 'POST' ? { status: 'ok' } : { hostname: S('otgw'), ledblink: { value: true, type: 'b' } };
  if (p.endsWith('/v2/device/info')) return { device: { hostname: 'otgw', otdirectavailable: false, otcommandinterface: 'PIC' } };
  if (p.endsWith('/v2/health')) return { health: { otcommandinterface: 'PIC', otgwconnected: true, wifirssi: -60, remote_telemetry: rt } };
  return undefined;
};
const asset = (p, q, s) => {
  const m = p.match(/^\/i18n\/([a-z]+)\.json$/);
  if (!m) return false;
  const f = path.join('i18n', m[1] + '.json');
  if (!fs.existsSync(f)) { s.writeHead(404); s.end('nf'); return true; }
  s.writeHead(200, { 'content-type': 'application/json' }); s.end(fs.readFileSync(f)); return true;
};
const res = [];
for (const lang of ['en', 'nl', 'de', 'el']) {
  for (const [state, width] of [['connected', 1400], ['never', 375], ['connected', 375], ['nopsram', 375]]) {
    const h = await startPage({ api: device(RT[state]), asset, width, height: width > 800 ? 900 : 1000,
      beforeScript: `try{localStorage.setItem('otgw.lang','${lang}')}catch(e){}` });
    try {
      await h.until(`!!document.querySelector('.connsum')`, 60000);
      await h.until(`document.documentElement.lang==='${lang}' || '${lang}'==='en'`, 20000).catch(() => {});
      await h.evalJs(`document.querySelector('button.seg[data-page="settings"]').click()`);
      await h.until(`document.querySelectorAll('#setRail .rail-item').length > 0`, 40000);
      await h.evalJs(`document.querySelector('#setRail .rail-item[data-cat="system"]').click()`);
      await h.until(`!!document.getElementById('setcard-rtel')`, 20000);
      await sleep(600);
      await h.evalJs(`document.getElementById('setcard-rtel').scrollIntoView({block:'center'})`);
      await sleep(300);
      const info = await h.evalJs(`(function(){var c=document.getElementById('setcard-rtel');var r=c.getBoundingClientRect();
        return {text:c.innerText.replace(/\s+/g,' ').slice(0,260), overflowX:c.scrollWidth>c.clientWidth+1, docOverflow:document.documentElement.scrollWidth>window.innerWidth+1, lang:document.documentElement.lang};})()`);
      await h.shot(path.join(out, `card-${lang}-${state}-${width}.png`));
      res.push({ lang, state, width, ...info });
    } finally { await h.close(); }
  }
}
fs.writeFileSync(path.join(out, 'summary.json'), JSON.stringify(res, null, 1));
for (const r of res) console.log(r.lang, r.state, r.width, 'overflowX', r.overflowX, 'docOverflow', r.docOverflow, '|', r.text.slice(0, 110));
