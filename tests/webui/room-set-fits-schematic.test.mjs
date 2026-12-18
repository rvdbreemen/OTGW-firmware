// TASK-3520: on Home > System view the setpoint line under the room readout (#aRoomSet) was cut off at the right edge of the
// schematic ("set 20.5° (thermostat 2"): it started at user x=680 (group 580 + text x 100) of a 800 wide viewBox, 120 units, and the
// thermostat form is 148 (en) to 216 (nl, with the injected mark) units wide at 11px. The width is in user units, so it clips at every card width.
//
//   R1  per language (en, nl, de, el, it), with and without the injected-marker, in the short and the thermostat form: the right edge of
//       #aRoomSet stays inside the viewBox (800), and
//   R2  #aRoomSet does not overlap #aRoomSub (shown while SAT's room differs from the thermostat's), and
//   R3  the outside readout (#aOut and its tag) stays inside the viewBox too (checked for the same overflow in nl).
//
// Real v2.html/v2.js in headless Chrome against a fake device; synthetic data (setpoint 20.5, SAT target 19.5).
// Run: node --test tests/webui/room-set-fits-schematic.test.mjs
// Old-vs-fix: OTGW_DATA_DIR=<an older copy of data/> shows R1 (thermostat form) and R2 red on the old v2.html.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { startPage, CHROME } from './lib/page-harness.mjs';

const skip = !CHROME && 'no Chrome';
const HERE = path.dirname(new URL(import.meta.url).pathname.replace(/^\/([A-Za-z]:)/, '$1'));
const PACKS = path.join(HERE, '..', '..', 'i18n');
const VIEWBOX_RIGHT = 800;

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

// bounding box of a schematic text in the viewBox's user space: the element's screen CTM taken relative to the root svg's screen CTM,
// so the group translate counts and the card width (the scale) does not
const BOX = `function box(id){var e=document.getElementById(id),s=document.getElementById('schem'),b=e.getBBox(),
  m=s.getScreenCTM().inverse().multiply(e.getScreenCTM()),p=s.createSVGPoint();
  p.x=b.x;p.y=b.y;var a=p.matrixTransform(m);p.x=b.x+b.width;p.y=b.y+b.height;var z=p.matrixTransform(m);
  return {l:a.x,t:a.y,r:z.x,b:z.y,txt:e.textContent};}`;

for (const lang of ['en', 'nl', 'de', 'el', 'it']) {
  T(`R1/R2 ${lang}: the setpoint line fits the schematic and does not overlap the thermostat room line`, async () => {
    const h = await startPage({ api, asset, beforeScript: `try{localStorage.setItem('otgw.lang','${lang}')}catch(e){}`, width: 1400, height: 1000 });
    OPEN.push(h);
    assert.ok(await h.until(`(function(){var e=document.getElementById('aRoomSet'),s=document.getElementById('aRoomSub');return !!e&&/20\\.5/.test(e.textContent)&&/thermostat|thermostaat|Thermostat|θερμοστ|termostat/i.test(e.textContent)&&!!s&&s.textContent.length>0})()`, 40000), 'SAT line and thermostat room line are drawn');
    // the page's own text in the thermostat form; the mark variant is the same text plus ' ⛓' as setMark() writes it
    const r = JSON.parse(await h.evalJs(`(function(){${BOX} var e=document.getElementById('aRoomSet'),base=e.textContent;var out={};
      var short=null;
      [['thermostat',base],['thermostat+mark',base+' ⛓']].forEach(function(c){e.textContent=c[1];out[c[0]]=box('aRoomSet');});
      e.textContent=base; out.sub=box('aRoomSub'); out.vbw=document.getElementById('schem').viewBox.baseVal.width; return JSON.stringify(out);})()`));
    assert.equal(r.vbw, VIEWBOX_RIGHT, 'the schematic viewBox is 800 wide');
    for (const k of ['thermostat', 'thermostat+mark']) {
      assert.ok(r[k].r <= VIEWBOX_RIGHT, `${lang} ${k}: right edge ${r[k].r.toFixed(1)} is inside the viewBox (${VIEWBOX_RIGHT}) for "${r[k].txt}"`);
      assert.ok(r[k].b <= r.sub.t + 0.01 || r[k].t >= r.sub.b - 0.01 || r[k].r <= r.sub.l || r[k].l >= r.sub.r, `${lang} ${k}: does not overlap the thermostat room line`);
    }
  });
}

for (const lang of ['en', 'nl', 'de', 'el', 'it']) {
  T(`R3 ${lang}: the outside readout and its tag stay inside the schematic`, async () => {
    const h = await startPage({ api, asset, beforeScript: `try{localStorage.setItem('otgw.lang','${lang}')}catch(e){}`, width: 1400, height: 1000 });
    OPEN.push(h);
    assert.ok(await h.until(`(function(){var e=document.getElementById('aOut');return !!e&&/12/.test(e.textContent)})()`, 40000), 'the outside value is drawn');
    const r = JSON.parse(await h.evalJs(`(function(){${BOX} var tag=document.querySelector('[data-i18n="h_home.svg_outside"]');tag.id='aOutTag';
      return JSON.stringify({ out: box('aOut'), tag: box('aOutTag') });})()`));
    assert.ok(r.out.r <= VIEWBOX_RIGHT, `${lang}: outside value right edge ${r.out.r.toFixed(1)} inside ${VIEWBOX_RIGHT}`);
    assert.ok(r.tag.r <= VIEWBOX_RIGHT, `${lang}: outside tag "${r.tag.txt}" right edge ${r.tag.r.toFixed(1)} inside ${VIEWBOX_RIGHT}`);
  });
}
