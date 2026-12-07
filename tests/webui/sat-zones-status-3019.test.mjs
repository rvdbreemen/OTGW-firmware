// TASK-3019: the SAT page shows the extra rooms (zones) from /api/v2/sat/status zones[]: one row per zone with
// room temperature, target and active, "waiting for data" while a zone has none, and no card at all when
// zones[] is empty or missing (no extra rooms, or an older firmware). The REAL v2.html + v2.js in headless
// Chrome against a fake device; the zones array has the shape satEmitStatusZones() writes (SATcontrol.ino).
// Synthetic data only. OTGW_DATA_DIR=<older data dir> shows it red. OTGW_SHOT_DIR=<dir> also saves screenshots.
//
// Run: node --test tests/webui/sat-zones-status-3019.test.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import path from 'node:path';
import fs from 'node:fs';
import { startPage, CHROME } from './lib/page-harness.mjs';

const PACKS = path.join(path.dirname(new URL(import.meta.url).pathname.replace(/^\/([A-Za-z]:)/, '$1')), '..', '..', 'i18n');
// the language packs live in i18n/, not in data/: serve them to the page the way the device does
const packs = (p, q, s) => { const m = p.match(/^\/i18n\/([a-z]+)\.json$/); const f = m && path.join(PACKS, m[1] + '.json');
  if (f && fs.existsSync(f)) { s.writeHead(200, { 'content-type': 'application/json' }); s.end(fs.readFileSync(f)); return true; } return false; };

const skip = !CHROME && 'no Chrome';
const BASE = { enabled: true, active: true, curve_self_tune: false, outside_temp: 8.3, outside_temp_age_s: 60 };

async function open(sat, { width = 1400, lang } = {}) {
  const pre = lang ? `try{localStorage.setItem('otgw.lang','${lang}')}catch(e){}` : '';
  const h = await startPage({ width, beforeScript: pre, asset: packs, api: (m, p) => {
    if (p.endsWith('/v2/health')) return { health: { otgwconnected: true, mqttconnected: true, boiler_age_s: 3, wifirssi: -60 } };
    if (p.endsWith('/v2/sat/status')) return sat;
    return undefined; } });
  await h.evalJs(`window.OTGWv2.showPage('sat'); (document.querySelector('.satview-btn[data-view="technical"]') || document.querySelectorAll('.satview-btn')[2]).click()`);
  assert.ok(await h.until(`document.getElementById('satBody') && document.getElementById('satBody').style.display !== 'none' && !!document.getElementById('satExtKv') && document.getElementById('satExtKv').children.length > 0`, 20000), 'SAT page rendered');
  return h;
}
const card = (h) => h.evalJs(`(function(){var c=document.getElementById('satZonesCard');if(!c)return null;var r=c.offsetParent!==null;
  return JSON.stringify({visible:r,rows:[].slice.call(c.querySelectorAll('.kv-row')).map(function(x){return [x.children[0].textContent,x.children[1].textContent];}),h3:c.querySelector('h3').textContent});})()`).then((s) => s && JSON.parse(s));

test('two zones: one row each with room, target and state; a zone without data says waiting', { skip, timeout: 120000 }, async () => {
  const h = await open({ ...BASE, zones: [
    { index: 1, room_temp: 20.6, setpoint: 21, active: true },
    { index: 2, room_temp: null, setpoint: null, active: false }] });
  try {
    const c = await card(h);
    assert.ok(c && c.visible, 'the zones card is visible');
    assert.deepEqual(c.rows, [['Zone 1', '20.6 °C, target 21.0 °C, active'], ['Zone 2', '—, target —, waiting for data']]);
    if (process.env.OTGW_SHOT_DIR) { fs.mkdirSync(process.env.OTGW_SHOT_DIR, { recursive: true }); await h.evalJs("document.getElementById('satZonesCard').scrollIntoView({block:'center'})"); await h.sleep(300); await h.shot(path.join(process.env.OTGW_SHOT_DIR, 'zones-1400.png')); }
  } finally { await h.close(); }
});

test('an inactive zone with data says inactive', { skip, timeout: 120000 }, async () => {
  const h = await open({ ...BASE, zones: [{ index: 1, room_temp: 22.4, setpoint: 20, active: false }] });
  try {
    const c = await card(h);
    assert.deepEqual(c && c.rows, [['Zone 1', '22.4 °C, target 20.0 °C, inactive']]);
  } finally { await h.close(); }
});

test('empty or missing zones[]: no card', { skip, timeout: 120000 }, async () => {
  for (const sat of [{ ...BASE, zones: [] }, { ...BASE }]) {
    const h = await open(sat);
    try { const c = await card(h); assert.ok(!c || !c.visible, 'no visible zones card: ' + JSON.stringify(c)); } finally { await h.close(); }
  }
});

test('the card follows the language (Dutch) and a phone width has no horizontal scroll', { skip, timeout: 150000 }, async () => {
  const h = await open({ ...BASE, zones: [{ index: 1, room_temp: 19.2, setpoint: 21, active: true }] }, { width: 375, lang: 'nl' });
  try {
    assert.ok(await h.until(`!!document.getElementById('satZonesCard') && /Extra ruimtes/.test(document.getElementById('satZonesCard').innerText)`, 15000), 'Dutch title');
    const c = await card(h);
    assert.deepEqual(c.rows, [['Zone 1', '19.2 °C, doel 21.0 °C, actief']]);
    assert.equal(await h.evalJs(`document.documentElement.scrollWidth > window.innerWidth + 1`), false, 'no horizontal scroll at 375');
    if (process.env.OTGW_SHOT_DIR) { await h.evalJs("document.getElementById('satZonesCard').scrollIntoView({block:'center'})"); await h.sleep(300); await h.shot(path.join(process.env.OTGW_SHOT_DIR, 'zones-375-nl.png')); }
  } finally { await h.close(); }
});
