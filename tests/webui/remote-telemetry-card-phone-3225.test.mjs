// TASK-3225: the Remote telemetry card on a phone (design review 2026-12-03, beta.522, 320 and 375 px, en/de/nl).
// Before: Status put label and value side by side, Gateway ID and Consent put the value on its own line under the label (three rows,
// two patterns), the "not assigned yet" text wrapped under a bare label, the Experimental badge was 11.2 px and the "What is sent"
// link 36 px high. Now every row is one two-column grid: value to the right of the label, values start at the same x.
//
// Runs the REAL data/v2.js and v2.css in headless Chrome against the fake device of lib/page-harness.mjs, measures the live layout.
// Red run: OTGW_DATA_DIR=<git archive of origin/dev src/OTGW-firmware/data>.
// Run (one file only, one Chrome): node --test tests/webui/remote-telemetry-card-phone-3225.test.mjs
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
const device = (id) => (method, p) => {
  if (p.endsWith('/v2/settings')) return method === 'POST' ? { status: 'ok' } : { hostname: { value: 'otgw', type: 's', maxlen: 30 } };
  if (p.endsWith('/v2/device/info')) return { device: { hostname: 'otgw', otdirectavailable: false, otcommandinterface: 'PIC' } };
  if (p.endsWith('/v2/health')) {
    return { health: { otcommandinterface: 'PIC', otgwconnected: true, wifirssi: -60,
      remote_telemetry: { ask: false, optin: 1, psram: true, id, state: 'connected', consent_at: 1764000000, consent_ver: 1 } } };
  }
  return undefined;
};

async function measure(width, lang, id) {
  const h = await startPage({ api: device(id), asset, beforeScript: `try { localStorage.setItem('otgw.lang', '${lang}'); } catch (e) {}`, width });
  let to;
  try {
    return await Promise.race([(async () => {
      await h.until(`!!document.querySelector('.connsum')`, 40000);
      await h.evalJs(`[].forEach.call(document.querySelectorAll('button'), function (b) { if (/^(Not now|Nu niet|Jetzt nicht)$/.test(b.textContent.trim())) b.click(); })`);
      await h.evalJs(`document.querySelector('button.seg[data-page="settings"]').click()`);
      await h.until(`document.querySelectorAll('#setRail .rail-item').length > 0`, 40000);
      await h.evalJs(`document.querySelector('#setRail .rail-item[data-cat="system"]').click()`);
      if (!(await h.until(`!!document.getElementById('rtelConsent') && !!document.getElementById('rtelMore')`, 20000))) throw new Error('card not built');
      if (process.env.OTGW_SHOT) { await h.evalJs(`document.getElementById('setcard-rtel').scrollIntoView()`); await h.shot(process.env.OTGW_SHOT + '-' + width + '-' + lang + (id ? '-id' : '-noid') + '.png'); }
      return h.evalJs(`(function () {
        var card = document.getElementById('setcard-rtel');
        var rows = [].map.call(card.querySelectorAll('.rtel-row'), function (r) {
          var k = r.querySelector('.rtel-k').getBoundingClientRect(), v = r.lastElementChild.getBoundingClientRect();
          return { label: r.querySelector('.rtel-k').textContent, kRight: k.right, vLeft: v.left, kTop: k.top, vTop: v.top, vRight: v.right };
        });
        var cr = card.getBoundingClientRect();
        return { rows: rows, cardRight: cr.right, vw: document.documentElement.clientWidth, scrollW: document.documentElement.scrollWidth,
          badge: parseFloat(getComputedStyle(document.getElementById('rtelExperimental')).fontSize),
          more: document.getElementById('rtelMore').getBoundingClientRect().height };
      })()`);
    })(), new Promise((_, rej) => { to = setTimeout(() => rej(new Error('hard limit 120 s')), 120000); })]);
  } finally { clearTimeout(to); await h.close(); }
}

const cases = [[320, 'en', ''], [375, 'en', ''], [320, 'nl', ''], [320, 'de', ''], [375, 'de', ''], [320, 'en', 'k3x7qd2m4a']];
for (const [width, lang, id] of cases) {
  test(`card at ${width} px, ${lang}, ${id ? 'ID assigned' : 'ID not assigned yet'}`, { skip, timeout: 150000 }, async () => {
    const m = await measure(width, lang, id);
    assert.equal(m.rows.length, 3, 'Status, Gateway ID and Consent rows: ' + JSON.stringify(m.rows.map((r) => r.label)));
    for (const r of m.rows) {
      assert.ok(r.vLeft >= r.kRight - 0.5, `${r.label}: value is to the right of the label (value x ${r.vLeft}, label right ${r.kRight})`);
      assert.ok(r.vRight <= m.cardRight + 0.5, `${r.label}: value stays inside the card`);
    }
    const xs = m.rows.map((r) => Math.round(r.vLeft));
    assert.ok(Math.max(...xs) - Math.min(...xs) <= 1, 'the three values start at the same x: ' + xs);
    assert.ok(m.badge >= 12, 'Experimental badge ' + m.badge + ' px');
    assert.ok(m.more >= 44, 'What is sent link ' + m.more + ' px high');
    assert.ok(m.scrollW <= m.vw, 'no sideways scroll: ' + m.scrollW + ' > ' + m.vw);
  });
}
