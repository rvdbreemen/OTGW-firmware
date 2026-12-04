// The Monitor graph time axis on a phone: the time labels never touch (ux note on TASK-3125, 320 px).
// Before: graphTimeTicks drew up to 8 labels whatever the card width; at 320 px (card 266 px) the 4 h and 24 h windows
// put 7 pairs of labels on top of each other. Now a narrow card gets fewer ticks (GTICK_SP, in viewBox units).
//
// Runs the REAL data/v2.js in headless Chrome against the fake device of lib/page-harness.mjs with a synthetic
// 1 h history, measures every label in #gTime with getBBox and fails on any overlap of two labels.
// Red run: OTGW_DATA_DIR=<git archive of origin/dev src/OTGW-firmware/data>.
// Run (one file only, one Chrome): node --test tests/webui/graph-tick-labels-phone.test.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { startPage, sleep } from './lib/page-harness.mjs';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.join(HERE, '..', '..');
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
  flow: col((i) => Math.round((38 + 22 * Math.sin(i / 90)) * SC)), ret: col((i) => Math.round((32 + 14 * Math.sin(i / 90)) * SC)),
  chSet: col(() => 55 * SC), roomSet: col(() => 20 * SC), room: col(() => Math.round(19.5 * SC)), outside: col(() => 4 * SC),
  mod: col((i) => (i % 200 < 120 ? 40 : 0)), flame: col((i) => (i % 200 < 120 ? 1 : 0)), dhw_on: col(() => 0), ch: col((i) => (i % 200 < 150 ? 1 : 0)),
});
const api = (method, p) => {
  if (p.endsWith('/v2/health')) return { health: { otcommandinterface: 'PIC', otgwconnected: true, wifirssi: -60 } };
  if (p.endsWith('/v2/device/info')) return { device: { hostname: 'otgw', otdirectavailable: false, otcommandinterface: 'PIC' } };
  if (p.endsWith('/v2/graph/history')) return hist();
  if (p.endsWith('/v2/settings')) return method === 'POST' ? { status: 'ok' } : { hostname: { value: 'otgw', type: 's', maxlen: 30 } };
  return undefined;
};

async function measure(width, winMs) {
  const h = await startPage({ api, asset, beforeScript: `try { localStorage.setItem('otgw.lang', 'en'); } catch (e) {}`, width });
  let to;
  try {
    return await Promise.race([(async () => {
      await h.until(`!!document.querySelector('.connsum')`, 40000);
      await h.evalJs(`[].forEach.call(document.querySelectorAll('button'), function (b) { if (/^Not now$/.test(b.textContent.trim())) b.click(); })`);
      await h.evalJs(`document.querySelector('button.seg[data-page="monitor"]').click()`);
      await sleep(500);
      await h.evalJs(`var b = document.querySelector('button.subtab[data-tab="mgraph"]'); if (b) b.click()`);
      await sleep(3000);
      if (winMs) { await h.evalJs(`var c = document.querySelector('#mgraph .tchip[data-win-ms="${winMs}"]'); if (c) c.click()`); await sleep(2000); }
      return h.evalJs(`(function () {
        var g = document.getElementById('gTime'), bb = [].map.call(g.querySelectorAll('text'), function (t) { var b = t.getBBox(); return { s: t.textContent, x0: b.x, x1: b.x + b.width }; }), over = [];
        for (var i = 0; i < bb.length; i++) for (var j = i + 1; j < bb.length; j++) if (bb[i].x0 < bb[j].x1 && bb[j].x0 < bb[i].x1) over.push(bb[i].s + '|' + bb[j].s);
        return { n: bb.length, overlaps: over, labels: bb.map(function (b) { return b.s; }), cssWidth: Math.round(document.getElementById('gstrip').getBoundingClientRect().width) };
      })()`);
    })(), new Promise((_, rej) => { to = setTimeout(() => rej(new Error('hard limit 120 s')), 120000); })]);
  } finally { clearTimeout(to); await h.close(); }
}

for (const width of [320, 375]) {
  for (const win of [3600000, 14400000, 86400000]) {
    test(`time labels do not touch at ${width} px, window ${win / 3600000} h`, { timeout: 150000 }, async () => {
      const m = await measure(width, win);
      assert.ok(m.n >= 3, `at least 3 time labels, got ${m.n}: ${m.labels}`);
      assert.deepEqual(m.overlaps, [], `labels overlap at card ${m.cssWidth} px: ${m.labels}`);
    });
  }
}

test('desktop 1400 px keeps its 4..8 labels', { timeout: 150000 }, async () => {
  const m = await measure(1400, 14400000);
  assert.ok(m.n >= 4 && m.n <= 8, `desktop ticks ${m.n}: ${m.labels}`);
  assert.deepEqual(m.overlaps, []);
});
