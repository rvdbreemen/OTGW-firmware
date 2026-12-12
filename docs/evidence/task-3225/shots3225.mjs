// TASK-3225 AC1 evidence: Remote telemetry card on a phone, before and after, en/nl/de at 320 and 375 px, dark and light.
// Usage (env): WT3225=<worktree with tests/webui/lib and i18n>, OUT3225=<output dir>, LABEL3225=before|after,
//              OTGW_DATA_DIR=<data dir to serve; unset = the worktree data dir>. One Chrome page at a time (harness slot).
// Synthetic data only (a made-up gateway id). Same fixture as tests/webui/remote-telemetry-card-phone-3225.test.mjs.
import fs from 'node:fs';
import path from 'node:path';
import { pathToFileURL } from 'node:url';

const WT = process.env.WT3225, OUT = process.env.OUT3225, LABEL = process.env.LABEL3225;
if (!WT || !OUT || !LABEL) throw new Error('WT3225, OUT3225 and LABEL3225 are required');
const { startPage, CHROME } = await import(pathToFileURL(path.join(WT, 'tests', 'webui', 'lib', 'page-harness.mjs')).href);
if (!CHROME) throw new Error('no Chrome');
fs.mkdirSync(OUT, { recursive: true });

const asset = (p, q, s) => {
  const m = /^\/i18n\/([a-z]+)\.json$/.exec(p);
  if (!m) return false;
  const f = path.join(WT, 'i18n', m[1] + '.json');
  if (!fs.existsSync(f)) { s.writeHead(404); s.end('nf'); return true; }
  s.writeHead(200, { 'content-type': 'application/json' }); s.end(fs.readFileSync(f)); return true;
};
const device = (id) => (method, p) => {
  if (p.endsWith('/v2/settings')) return method === 'POST' ? { status: 'ok' } : { hostname: { value: 'otgw', type: 's', maxlen: 30 } };
  if (p.endsWith('/v2/device/info')) return { device: { hostname: 'otgw', otdirectavailable: false, otcommandinterface: 'PIC' } };
  if (p.endsWith('/v2/health')) {
    return { health: { otcommandinterface: 'PIC', otgwconnected: true, wifirssi: -60,
      remote_telemetry: { ask: false, optin: 1, psram: true, id, state: 'connected', consent_at: 1764000000, consent_ver: 1 } } };
  }
  return undefined;
};

const MEASURE = `(function () {
  var card = document.getElementById('setcard-rtel');
  var rows = [].map.call(card.querySelectorAll('.rtel-row'), function (r) {
    var k = r.querySelector('.rtel-k').getBoundingClientRect(), v = r.lastElementChild.getBoundingClientRect();
    return { label: r.querySelector('.rtel-k').textContent.trim(), kRight: Math.round(k.right), vLeft: Math.round(v.left), kTop: Math.round(k.top), vTop: Math.round(v.top), vRight: Math.round(v.right), rowH: Math.round(r.getBoundingClientRect().height) };
  });
  var cr = card.getBoundingClientRect();
  return { rows: rows, cardRight: Math.round(cr.right), vw: document.documentElement.clientWidth, scrollW: document.documentElement.scrollWidth,
    badgePx: parseFloat(getComputedStyle(document.getElementById('rtelExperimental')).fontSize),
    morePx: Math.round(document.getElementById('rtelMore').getBoundingClientRect().height * 10) / 10 };
})()`;

const cases = [[320, 'en', ''], [375, 'en', ''], [320, 'nl', ''], [375, 'nl', ''], [320, 'de', ''], [375, 'de', ''], [320, 'en', 'k3x7qd2m4a']];
const facts = [];
for (const [width, lang, id] of cases) {
  const h = await startPage({ api: device(id), asset, beforeScript: `try { localStorage.setItem('otgw.lang', '${lang}'); } catch (e) {}`, width, height: 1000 });
  let to;
  try {
    await Promise.race([(async () => {
      await h.until(`!!document.querySelector('.connsum')`, 40000);
      await h.evalJs(`[].forEach.call(document.querySelectorAll('button'), function (b) { if (/^(Not now|Nu niet|Jetzt nicht)$/.test(b.textContent.trim())) b.click(); })`);
      await h.evalJs(`document.querySelector('button.seg[data-page="settings"]').click()`);
      await h.until(`document.querySelectorAll('#setRail .rail-item').length > 0`, 40000);
      await h.evalJs(`document.querySelector('#setRail .rail-item[data-cat="system"]').click()`);
      if (!(await h.until(`!!document.getElementById('rtelConsent') && !!document.getElementById('rtelMore')`, 20000))) throw new Error('card not built');
      const m = JSON.parse(await h.evalJs(`JSON.stringify(${MEASURE})`));
      const xs = m.rows.map((r) => r.vLeft);
      m.pattern = {
        valueRightOfLabel: m.rows.every((r) => r.vLeft >= r.kRight - 1),
        valuesSameX: Math.max(...xs) - Math.min(...xs) <= 1,
        valueXs: xs,
        badgeAtLeast12: m.badgePx >= 12, linkAtLeast44: m.morePx >= 44, noSideScroll: m.scrollW <= m.vw
      };
      for (const theme of ['dark', 'light']) {
        await h.evalJs(`document.documentElement.setAttribute('data-theme', '${theme}')`);
        await h.sleep(250);
        await h.evalJs(`document.getElementById('setcard-rtel').scrollIntoView()`);
        await h.sleep(150);
        await h.shot(path.join(OUT, `${LABEL}-${width}-${lang}-${id ? 'id' : 'noid'}-${theme}.png`));
      }
      facts.push({ width, lang, idAssigned: !!id, exceptions: h.exceptions.length, ...m });
    })(), new Promise((_, rej) => { to = setTimeout(() => rej(new Error('hard limit 120 s')), 120000); })]);
  } catch (e) { facts.push({ width, lang, idAssigned: !!id, error: String(e && e.message || e) }); }
  finally { clearTimeout(to); await h.close(); }
}
fs.writeFileSync(path.join(OUT, `${LABEL}-facts.json`), JSON.stringify({ label: LABEL, dataDir: process.env.OTGW_DATA_DIR || '(worktree data)', cases: facts }, null, 1));
const bad = facts.filter((f) => f.error);
console.log(`${LABEL}: ${facts.length} pages, ${bad.length} errors; pattern ok in ${facts.filter((f) => f.pattern && f.pattern.valueRightOfLabel && f.pattern.valuesSameX).length}`);
