// TASK-3125 evidence: the REAL data/v2.js in headless Chrome against the fake device of tests/webui/lib/page-harness.mjs,
// Monitor > Graph with a synthetic 1 h history (no real data). Prints the on-screen font size of every graph text.
// Usage: node capture.mjs <width> <outfile.png>      OTGW_DATA_DIR=<older data dir> runs the old code.
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { startPage, sleep } from '../../../tests/webui/lib/page-harness.mjs';

const [width, out, winMs] = process.argv.slice(2);   // winMs: optional window chip (data-win-ms), e.g. 86400000
const HERE = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.join(HERE, '..', '..', '..');
const asset = (p, q, s) => {
  const m = /^\/i18n\/([a-z]+)\.json$/.exec(p);
  if (!m) return false;
  const f = path.join(ROOT, 'i18n', m[1] + '.json');
  if (!fs.existsSync(f)) { s.writeHead(404); s.end('nf'); return true; }
  s.writeHead(200, { 'content-type': 'application/json' }); s.end(fs.readFileSync(f)); return true;
};
const N = 720, SC = 100;
const col = (f) => Array.from({ length: N }, (_, i) => f(i));
const hist = () => ({
  count: N, interval_s: 5, newest_age_ms: 2000, scale: SC,
  flow: col((i) => Math.round((38 + 22 * Math.sin(i / 90) + (i % 200 < 120 ? 8 : 0)) * SC)),
  ret: col((i) => Math.round((32 + 14 * Math.sin(i / 90)) * SC)),
  chSet: col((i) => Math.round((55 + 10 * Math.sin(i / 150)) * SC)),
  roomSet: col(() => 20 * SC),
  room: col((i) => Math.round((19.2 + 0.8 * Math.sin(i / 200)) * SC)),
  outside: col((i) => Math.round((4 + 1.5 * Math.sin(i / 300)) * SC)),
  mod: col((i) => (i % 200 < 120 ? Math.round(30 + 40 * Math.abs(Math.sin(i / 25))) : 0)),
  flame: col((i) => (i % 200 < 120 ? 1 : 0)),
  dhw_on: col((i) => (i > 500 && i < 600 ? 1 : 0)),
  ch: col((i) => (i % 200 < 150 ? 1 : 0)),
});
const api = (method, p) => {
  if (p.endsWith('/v2/health')) return { health: { otcommandinterface: 'PIC', otgwconnected: true, wifirssi: -60 } };
  if (p.endsWith('/v2/device/info')) return { device: { hostname: 'otgw', otdirectavailable: false, otcommandinterface: 'PIC' } };
  if (p.endsWith('/v2/graph/history')) return hist();
  if (p.endsWith('/v2/settings')) return method === 'POST' ? { status: 'ok' } : { hostname: { value: 'otgw', type: 's', maxlen: 30 } };
  return undefined;
};
const h = await startPage({ api, asset, beforeScript: `try { localStorage.setItem('otgw.lang', '${process.env.LANG_CODE || 'en'}'); } catch (e) {}`, width: Number(width) || 1400 });
try {
  await h.until(`!!document.querySelector('.connsum')`, 40000);
  await h.evalJs(`[].forEach.call(document.querySelectorAll('button'), function (b) { if (/^(Not now|Niet nu)$/.test(b.textContent.trim())) b.click(); })`);
  await h.evalJs(`document.querySelector('button.seg[data-page="monitor"]').click()`);
  await sleep(500);
  await h.evalJs(`var b = document.querySelector('button.subtab[data-tab="mgraph"]'); if (b) b.click()`);
  await sleep(3500);
  if (winMs) { await h.evalJs(`var c = document.querySelector('#mgraph .tchip[data-win-ms="${winMs}"]'); if (c) c.click()`); await sleep(2500); }
  const m = await h.evalJs(`(function () {
    var svg = document.getElementById('gstrip'), r = svg.getBoundingClientRect(), vb = svg.viewBox.baseVal, k = r.width / vb.width, sizes = {};
    [].forEach.call(svg.querySelectorAll('text'), function (t) { var fs = parseFloat(getComputedStyle(t).fontSize) * k; sizes[t.textContent.trim()] = +fs.toFixed(1); });
    var bb = [].map.call(svg.querySelectorAll('text'), function (t) { var b = t.getBBox(); return { s: t.textContent, x0: b.x, x1: b.x + b.width, y0: b.y, y1: b.y + b.height }; }), over = [];
    for (var i = 0; i < bb.length; i++) for (var j = i + 1; j < bb.length; j++) { var a = bb[i], c = bb[j]; if (a.x0 < c.x1 && c.x0 < a.x1 && a.y0 < c.y1 && c.y0 < a.y1) over.push(a.s + '|' + c.s); }
    return { dbg: bb.filter(function (b) { return b.s === 'on' || b.s === 'off'; }).slice(0, 2), overlaps: over, cssWidth: Math.round(r.width), viewBox: vb.width + 'x' + vb.height, scale: +k.toFixed(3), minFontPx: Math.min.apply(null, Object.values(sizes)), sizes: sizes };
  })()`);
  console.log(JSON.stringify(m));
  await h.evalJs(`document.getElementById('gstrip').scrollIntoView({ block: 'center' })`);
  await sleep(400);
  await h.shot(out);
} finally { await h.close(); }
