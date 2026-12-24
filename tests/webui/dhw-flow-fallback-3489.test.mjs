// TASK-3489: a boiler that never sends msgID 26 left the DHW box on a dash while hot water ran (flow 60 to 71 degrees). While the
// DHW-active bit is set and msgID 26 was NEVER seen (the OT support grid's own 'seen', live or persisted), every DHW display shows
// the flow temperature with a visible label "flow, no DHW sensor". Display only: model.dhw, graph and history are not touched.
//
//   F1  hot water on, no msgID 26, support map loaded and says never seen, flow 70: "70°" + the flow label on every display place
//   F2  the support map is not loaded yet / its GET failed: the old dash, never the label
//   F3  the support map says 26 was seen (no value): the dash, never the flow
//   F4  a real DHW value (msgID 26): the real value, no label
//   F5  hot water off: the dash, even though 26 was never seen
//   F6  the label is translated (nl, de, el)
//   G1  source check: no display path reads model.dhw except through dhwView() (the one setter stays)
//   G2  the support map is requested once at start, through the queue (one GET, no extra call at load)
//
// Real v2.html/v2.js in headless Chrome against a fake device (synthetic frames through the otmonitor poll).
// Run: node --test tests/webui/dhw-flow-fallback-3489.test.mjs
// Old-vs-fix: OTGW_DATA_DIR=<an older copy of data/> shows F1 (and F6, G1, G2) red on the old v2.js.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { startPage, CHROME } from './lib/page-harness.mjs';

const skip = !CHROME && 'no Chrome';
const HERE = path.dirname(new URL(import.meta.url).pathname.replace(/^\/([A-Za-z]:)/, '$1'));
const PACKS = path.join(HERE, '..', '..', 'i18n');
const DATA = process.env.OTGW_DATA_DIR || path.join(HERE, '..', '..', 'src', 'OTGW-firmware', 'data');

const OPEN = [];
async function closeAll() { for (const h of OPEN.splice(0)) { try { await h.close(); } catch { /* already closed */ } } }
function T(name, fn) {
  test(name, { skip, timeout: 120000 }, async () => {
    let to;
    try { await Promise.race([fn(), new Promise((_, rej) => { to = setTimeout(() => rej(new Error('hard limit: test took over 100 s')), 100000); })]); }
    finally { clearTimeout(to); await closeAll(); }
  });
}

const E = (v) => ({ value: String(v), epoch: 1700000000 });
// sup: 'never' (map loaded, 26 absent), 'seen' (map loaded, 26 read by the thermostat), 'fail' (GET answers 500)
function device({ dhwOn, dhwTemp, sup, noFlow }) {
  const otm = { boilertemperature: E('70.0'), returnwatertemperature: E('55.0'), roomtemperature: E('20.9'), roomsetpoint: E('20.5'), outsidetemperature: E('5.0'),
    flamestatus: E(dhwOn ? 'on' : 'off'), dhwmode: E(dhwOn ? 'on' : 'off'), chmodus: E('off') };
  if (dhwTemp !== undefined) otm.dhwtemperature = E(dhwTemp);
  if (noFlow) delete otm.boilertemperature;
  return (method, p) => {
    if (p.endsWith('/v2/otgw/otmonitor')) return { otmonitor: otm };
    if (p.endsWith('/v2/otgw/ot-support')) return sup === 'fail' ? { __status: 500 } : { msgids: sup === 'seen' ? [{ id: 26, tsR: 1700000000, tsW: 0, blAR: 0, blAW: 0, blUR: 0, blUW: 0 }] : [{ id: 5, tsR: 1700000000, tsW: 0, blAR: 0, blAW: 0, blUR: 0, blUW: 0 }] };
    if (p.endsWith('/v2/sat/status')) return { enabled: false };
    if (p.endsWith('/v2/device/info')) return { device: { hostname: 'otgw', otdirectavailable: false, otcommandinterface: 'PIC' } };
    if (p.endsWith('/v2/health')) return { health: { otcommandinterface: 'PIC', otgwconnected: true, wifirssi: -60, rest_max_inflight: 2 } };
    return undefined;
  };
}
const asset = (p, q, s) => {
  const m = p.match(/^\/i18n\/([a-z]+)\.json$/);
  if (!m) return false;
  const f = path.join(PACKS, m[1] + '.json');
  if (!fs.existsSync(f)) return false;
  s.writeHead(200, { 'content-type': 'application/json' }); s.end(fs.readFileSync(f)); return true;
};
// sup 'pending': the support map request never settles (the harness answers at once, so the page's own fetch is held)
const PENDING = `;(function(){var f=window.fetch;window.fetch=function(u){return String(u).indexOf('ot-support')>=0?new Promise(function(){}):f.apply(this,arguments)}})();`;
async function open(scn, lang = 'en', width = 1400) {
  const h = await startPage({ api: device(scn), asset, beforeScript: `try{localStorage.setItem('otgw.lang','${lang}')}catch(e){}` + (scn.sup === 'pending' ? PENDING : ''), width, height: 1000 });
  OPEN.push(h);
  assert.ok(await h.until(`!!document.querySelector('.connsum')`, 60000), 'v2.js started');
  // the otmonitor seed has landed (flow 70, or the return 55 when this case has no flow) and the support map was asked for
  // (2.6 s after start) and answered or refused
  const [el, val] = scn.noFlow ? ['aRet', '55'] : ['aFlow', '70'];
  assert.ok(await h.until(`document.getElementById('${el}') && /${val}/.test(document.getElementById('${el}').textContent)`, 30000), 'the seed is drawn');
  assert.ok(await h.until(`true`, 100), 'ok');
  for (let i = 0; i < 60 && !h.log.some((l) => /ot-support/.test(l)); i++) await new Promise((r) => setTimeout(r, 250));
  await new Promise((r) => setTimeout(r, 1200));
  return h;
}
// the DHW text of every display place of the three Home views and the mobile strip
async function places(h) {
  const grab = `(function(){function tx(id){var e=document.getElementById(id);return e?e.textContent:null}
    var cap=document.querySelector('[data-i18n="h_home.svg_dhw"]');
    return {aDhw:tx('aDhw'),cap:cap?cap.textContent:null,lcd:tx('aLcd'),strip:tx('aStrip'),bDhw:tx('bDhw'),bState:tx('bDhwState'),cGrid:tx('cGrid'),chipAria:(function(){var c=document.querySelector('#aStrip .mchip[aria-label]');return c?c.getAttribute('aria-label')+'|'+c.getAttribute('title'):null})()};})()`;
  const out = {};
  for (const d of ['a', 'b', 'c']) {
    await h.evalJs(`document.querySelector('.vp-item[data-design="${d}"]').click()`);
    await new Promise((r) => setTimeout(r, 500));
    Object.assign(out, await h.evalJs(`JSON.stringify(${grab})`).then((s) => ({ ['v' + d]: JSON.parse(s) })));
  }
  return out;
}
const FLOWWORDS = /boiler flow|Boiler flow|FLOW, NO SENSOR/;

T('F1 hot water on, msgID 26 never seen, flow 70: the flow with the label on every display place', async () => {
  const h = await open({ dhwOn: true, sup: 'never' });
  const p = await places(h);
  assert.equal(p.va.aDhw, '70°', 'the schematic chip shows the flow');
  assert.match(p.va.cap, /NO SENSOR/, 'the chip caption names it');
  assert.match(p.va.lcd, /Boiler flow 70°/, 'the LCD line says boiler flow, not DHW');
  assert.match(p.va.strip, /Boiler flow\s*70°/, 'the mobile chip says Boiler flow');
  assert.equal(p.va.chipAria, 'Boiler flow 70 degrees, no DHW sensor|boiler flow (no DHW sensor)', 'the chip aria-label and title carry the full wording');
  assert.equal(p.vb.bDhw, '70°');
  assert.match(p.vb.bState, /boiler flow \(no DHW sensor\)/, 'the at-a-glance tile carries the label');
  assert.match(p.vc.cGrid, /DHW: boiler flow \(no DHW sensor\)70\.0°/, 'the value cell caption has no nested brackets');
});

for (const [why, scn] of [['F2 map GET failed', { dhwOn: true, sup: 'fail' }], ['F3 map says 26 was seen', { dhwOn: true, sup: 'seen' }], ['F5 hot water off', { dhwOn: false, sup: 'never' }]]) {
  T(`${why}: the dash, never the label`, async () => {
    const h = await open(scn);
    const p = await places(h);
    assert.equal(p.va.aDhw, '—'); assert.equal(p.vb.bDhw, '—');
    assert.doesNotMatch(JSON.stringify(p), FLOWWORDS, 'no flow label anywhere');
    assert.doesNotMatch(p.va.cap, /SENSOR/);
  });
}

T('F4 a real DHW value (msgID 26) wins: the real value, no label', async () => {
  const h = await open({ dhwOn: true, dhwTemp: '55.0', sup: 'never' });
  const p = await places(h);
  assert.equal(p.va.aDhw, '55°'); assert.equal(p.vb.bDhw, '55°'); assert.match(p.va.lcd, /DHW 55°/);
  assert.doesNotMatch(JSON.stringify(p), FLOWWORDS, 'no flow label anywhere');
});

for (const [lang, re] of [['nl', /ketelaanvoer \(geen tapwatersensor\)/], ['de', /Kesselvorlauf \(kein Warmwassersensor\)/], ['el', /προσαγωγή λέβητα \(χωρίς αισθητήρα ΖΝΧ\)/]]) {
  T(`F6 ${lang}: the label is translated`, async () => {
    const h = await open({ dhwOn: true, sup: 'never' }, lang);
    const p = await places(h);
    assert.match(p.va.chipAria, re, 'chip title (full label)'); assert.match(p.vb.bState, re, 'tile label');
    assert.doesNotMatch(p.va.strip + p.va.chipAria + p.vb.bState, /no DHW sensor/, 'not the English text');
  });
}

test('G1 no display path reads model.dhw except through dhwView()', () => {
  const src = fs.readFileSync(path.join(DATA, 'v2.js'), 'utf8').replace(/\r/g, '').replace(/\/\/[^\n]*/g, '');   // LF, line comments out
  const a = src.indexOf('function dhwView()');
  assert.ok(a > 0, 'dhwView() exists');
  const b = src.indexOf('\n  }\n', a) + 5;
  const rest = src.slice(0, a) + src.slice(b);
  const reads = (rest.match(/model\.dhw(?![_\w])/g) || []).length;
  assert.equal(reads, 1, 'only the msgID 26 setter writes model.dhw outside the helper (found ' + reads + ')');
  assert.match(rest, /case 26: if \(isAck\) \{ model\.dhw = /, 'the one remaining use is the setter');
});

T('G2 the support map is asked once at start, through the queue', async () => {
  const h = await open({ dhwOn: true, sup: 'never' });
  const n = h.log.filter((l) => /ot-support/.test(l)).length;
  assert.equal(n, 1, 'one GET of the support map after start (found ' + n + ')');
});

// TASK-3489 AC2: nothing is shown when the flow is unknown.
T('F7 hot water on, 26 never seen, flow unknown: the dash, never the label', async () => {
  const h = await open({ dhwOn: true, sup: 'never', noFlow: true });
  const p = await places(h);
  assert.equal(p.va.aDhw, '—'); assert.equal(p.vb.bDhw, '—');
  assert.doesNotMatch(JSON.stringify(p), FLOWWORDS, 'no flow label anywhere');
});

// TASK-3489 AC10: before the support map has arrived the dash shows.
T('F8 support map not loaded yet: the dash, never the label', async () => {
  const h = await open({ dhwOn: true, sup: 'pending' });
  const p = await places(h);
  assert.equal(p.va.aDhw, '—'); assert.equal(p.vb.bDhw, '—');
  assert.doesNotMatch(JSON.stringify(p), FLOWWORDS, 'no flow label anywhere');
});

// TASK-3489 AC9: a failed GET is not retried on a timer.
T('F9 a failed support map GET is not retried', async () => {
  const h = await open({ dhwOn: true, sup: 'fail' });
  await new Promise((r) => setTimeout(r, 12000));
  const n = h.log.filter((l) => /ot-support/.test(l)).length;
  assert.equal(n, 1, 'one GET after a failure (found ' + n + ')');
});

// TASK-3489 AC8: the OT support grid and the DHW box agree about msgID 26.
for (const [sup, seen] of [['seen', true], ['never', false]]) {
  T(`F10 grid and DHW box agree when 26 is ${sup}`, async () => {
    const h = await open({ dhwOn: true, sup });
    const p = await places(h);
    await h.evalJs(`document.querySelector('.seg[data-page="monitor"]').click()`);
    await h.evalJs(`document.querySelector('#page-monitor .subtab[data-tab="msupport"]').click()`);
    await new Promise((r) => setTimeout(r, 1000));
    const cls = await h.evalJs(`document.querySelector('#supMatrix .mcellq[data-id="26"]').className`);
    assert.equal(cls.trim() !== 'mcellq' && cls.trim() !== 'mcellq sel', seen, 'grid cell 26 class: ' + cls);
    assert.equal(p.va.aDhw === '70°', !seen, 'the DHW box shows the labelled flow only when the grid says not seen');
  });
}
