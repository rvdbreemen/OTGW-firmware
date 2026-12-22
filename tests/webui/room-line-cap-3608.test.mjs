// TASK-3608 (follow-up of TASK-3520, UX review 2026-12-20): the Home room lines under the big room value.
//   W1  the wording of line 2 (#aRoomSub): "thermostat reads 20.9° · via BLE sensor" and its nl/de/el/it forms, placeholders kept
//   W2  at the normal font every language's line 2 and line 1 (with the injected mark) is its natural width: no textLength cap
//       is needed, and line 2 stays at or under 215 svg units (the designer's condition: the cap is the safety net, not the plan)
//   C1  with a font about 8 % wider (a device that serves the page offline may fall back to a wider font) both lines still end at
//       or before x=800 of the 800 wide viewBox, and #aRoomSet carries the textLength cap like #aRoomSub does
//   C2  source: setMark() puts the cap on #aRoomSet, also for the injected-mark text
// Real v2.html/v2.js in headless Chrome against a fake device; synthetic data (setpoint 20.5, SAT target 19.5, BLE room 20.9).
// Run: node --test tests/webui/room-line-cap-3608.test.mjs
// Old-vs-fix: OTGW_DATA_DIR=<an older copy of data/> shows W1 and C1 red on the old v2.js/v2.html.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { startPage, CHROME } from './lib/page-harness.mjs';

const skip = !CHROME && 'no Chrome';
const HERE = path.dirname(new URL(import.meta.url).pathname.replace(/^\/([A-Za-z]:)/, '$1'));
const PACKS = path.join(HERE, '..', '..', 'i18n');
const DATA = process.env.OTGW_DATA_DIR || path.join(HERE, '..', '..', 'src', 'OTGW-firmware', 'data');
const VIEWBOX_RIGHT = 800;
const SUB_MAX = 215;

const OPEN = [];
async function closeAll() { for (const h of OPEN.splice(0)) { try { await h.close(); } catch { /* already closed */ } } }
function T(name, fn) {
  test(name, { skip, timeout: 120000 }, async () => {
    let to;
    try { await Promise.race([fn(), new Promise((_, rej) => { to = setTimeout(() => rej(new Error('hard limit: test took over 100 s')), 100000); })]); }
    finally { clearTimeout(to); await closeAll(); }
  });
}

const SAT = { enabled: true, active: true, safety_tripped: false, control_mode: 1, room_temp: 20.9, room_temp_source: 'ble', target_temp: 19.5, final_setpoint: 32.0 };
const api = (method, p) => {
  if (p.endsWith('/v2/sat/status')) return SAT;
  if (p.endsWith('/v2/otgw/otmonitor')) return { otmonitor: { roomsetpoint: { value: '20.5', epoch: 1700000000 }, roomtemperature: { value: '20.9', epoch: 1700000000 }, outsidetemperature: { value: '-12.5', epoch: 1700000000 } } };
  if (p.endsWith('/v2/device/info')) return { device: { hostname: 'otgw', otdirectavailable: false, otcommandinterface: 'PIC' } };
  if (p.endsWith('/v2/health')) return { health: { otcommandinterface: 'PIC', otgwconnected: true, wifirssi: -60 } };
  return undefined;
};
const asset = (p, q, s) => {
  const m = p.match(/^\/i18n\/([a-z]+)\.json$/);
  if (!m) return false;
  const f = path.join(PACKS, m[1] + '.json');
  if (!fs.existsSync(f)) return false;
  s.writeHead(200, { 'content-type': 'application/json' }); s.end(fs.readFileSync(f)); return true;
};
const BOX = `function box(id){var e=document.getElementById(id),s=document.getElementById('schem'),b=e.getBBox(),
  m=s.getScreenCTM().inverse().multiply(e.getScreenCTM()),p=s.createSVGPoint();
  p.x=b.x;p.y=b.y;var a=p.matrixTransform(m);p.x=b.x+b.width;p.y=b.y+b.height;var z=p.matrixTransform(m);
  return {l:a.x,r:z.x,txt:e.textContent,cap:e.getAttribute('textLength')};}`;
// a font 8 % wider than the 11px the schematic sub lines use
const WIDE = `document.addEventListener('DOMContentLoaded',function(){var s=document.createElement('style');s.textContent='#schem .label-sub{font-size:11.88px !important}';document.head.appendChild(s)});`;

const WORDING = {
  en: /^thermostat reads 20\.9° · via /,
  nl: /^thermostaat meet 20\.9° · via /,
  de: /^Thermostat misst 20\.9° · /,
  el: /^θερμοστάτης μετρά 20\.9° · /,
};
const READY = `(function(){var e=document.getElementById('aRoomSet'),s=document.getElementById('aRoomSub');return !!e&&/20\\.5/.test(e.textContent)&&!!s&&/20\\.9/.test(s.textContent)})()`;

for (const lang of Object.keys(WORDING)) {
  T(`W1/W2 ${lang}: line 2 wording, natural width at the normal font`, async () => {
    const h = await startPage({ api, asset, beforeScript: `try{localStorage.setItem('otgw.lang','${lang}')}catch(e){}`, width: 1400, height: 1000 });
    OPEN.push(h);
    assert.ok(await h.until(READY, 40000), 'both room lines are drawn');
    const r = JSON.parse(await h.evalJs(`(function(){${BOX} var e=document.getElementById('aRoomSet'),base=e.textContent;
      e.textContent=base+' ⛓'; e.removeAttribute('textLength'); var set=box('aRoomSet'); e.textContent=base;
      var sb=document.getElementById('aRoomSub'), cap=sb.getAttribute('textLength'); sb.removeAttribute('textLength'); var sub=box('aRoomSub'); sub.cap=cap;
      return JSON.stringify({ sub: sub, set: set });})()`));
    assert.match(r.sub.txt, WORDING[lang], `${lang} line 2 wording: "${r.sub.txt}"`);
    assert.ok(!/\{\{/.test(r.sub.txt), 'placeholders are filled');
        assert.ok(r.sub.r - r.sub.l <= SUB_MAX, `${lang}: line 2 natural width ${(r.sub.r - r.sub.l).toFixed(1)} is at most ${SUB_MAX} (the cap is the safety net, not the plan)`);
    console.log(`# ${lang}: line 2 ${(r.sub.r - r.sub.l).toFixed(1)}, line 1 with mark ${(r.set.r - r.set.l).toFixed(1)} svg units`);
  });
}

for (const lang of Object.keys(WORDING)) {
  T(`C1 ${lang}: with a font 8 % wider both lines still end by x=${VIEWBOX_RIGHT} and #aRoomSet is capped`, async () => {
    const h = await startPage({ api, asset, beforeScript: `try{localStorage.setItem('otgw.lang','${lang}')}catch(e){}${WIDE}`, width: 1400, height: 1000 });
    OPEN.push(h);
    assert.ok(await h.until(READY, 40000), 'both room lines are drawn');
    const r = JSON.parse(await h.evalJs(`(function(){${BOX} return JSON.stringify({ sub: box('aRoomSub'), set: box('aRoomSet') });})()`));
    for (const k of ['sub', 'set']) assert.ok(r[k].r <= VIEWBOX_RIGHT, `${lang} ${k}: right edge ${r[k].r.toFixed(1)} is inside ${VIEWBOX_RIGHT} for "${r[k].txt}"`);
    // the cap value is the schematic room; whichever line is wider than 215 at the wide font carries it
    for (const k of ['sub', 'set']) if (r[k].cap !== null) assert.equal(Number(r[k].cap), SUB_MAX, `${lang} ${k}: cap is ${SUB_MAX}`);
  });
}

test('W3 it: the remote Italian pack carries the wording (a remote pack is fetched from GitHub Pages, not served here)', () => {
  const it = JSON.parse(fs.readFileSync(path.join(PACKS, 'it.json'), 'utf8'));
  assert.equal(it.home.room_thermostat_sub, 'termostato legge {{temp}} · tramite {{source}}');
});

test('C2 source: setMark() caps #aRoomSet like #aRoomSub', () => {
  const js = fs.readFileSync(path.join(DATA, 'v2.js'), 'utf8');
  assert.match(js, /function capSvgText\(el, maxW\)/, 'one shared cap helper');
  assert.match(js, /function setMark\(id, base, on\)[\s\S]{0,400}?if \(id === 'aRoomSet'\) capSvgText\(el, 215\)/, 'setMark caps #aRoomSet after the mark is added');
  assert.match(js, /capSvgText\(sub, id === 'aRoom' \? 215 : 220\)/, 'the room sub line uses the same helper');
});
