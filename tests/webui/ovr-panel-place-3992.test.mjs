// TASK-3992: the panel with the overrides opens under what opened it, never over the value it is about, and scrolls along with the page.
// Before, it was fixed at the top right: on a phone over the tabs, and in the System view over the Outside tile.
//
// 1. ovrPlace(), cut out of data/v2.js, against the table of the design (Claude-ux-designer, SPEC.md of 2026-12-31).
// 2. The REAL v2.html/v2.js in headless Chrome against a fake device. OTGW_DATA_DIR=<older data/> shows it red.
// OTGW_SHOT_DIR=<dir> also writes screenshots.
// Not covered: a real device, and a page zoomed in with two fingers.
//
// Run: node --test tests/webui/ovr-panel-place-3992.test.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { startPage, CHROME } from './lib/page-harness.mjs';

const skip = !CHROME && 'no Chrome';
const DATA = process.env.OTGW_DATA_DIR || path.join(path.dirname(fileURLToPath(import.meta.url)), '..', '..', 'src', 'OTGW-firmware', 'data');
const SRC = fs.readFileSync(path.join(DATA, 'v2.js'), 'utf8').replace(/\r\n/g, '\n');
const ROOT = new URL('../../', import.meta.url);

test('the place for the eight cases of the design', () => {
  const m = SRC.match(/^  function ovrPlace\([^]*?^  \}$/m);
  assert.ok(m, 'ovrPlace() is in v2.js');
  const place = new Function(m[0] + '\nreturn ovrPlace;')();
  for (const [name, vw, vh, top, bottom, left, h, above, wantTop, wantLeft] of [
    ['badge, phone', 375, 800, 323, 367, 253, 132, false, 373, 67],
    ['chip, one row', 375, 800, 570, 614, 29, 132, false, 620, 29],
    ['chip, four rows', 375, 800, 570, 614, 29, 280, true, 284, 29],
    ['badge, Mission control', 1265, 900, 221, 253, 158, 279, false, 259, 158],
    ['card CH setpoint', 1265, 900, 741, 848, 328, 279, true, 456, 328],
    ['Flow, System view', 1280, 900, 310, 403, 467, 132, false, 409, 467],
    ['phone on its side', 667, 320, 200, 244, 29, 280, false, 250, 29],
    ['a screen that is too low', 667, 260, 110, 154, 29, 280, false, 160, 29],
  ]) assert.deepEqual(place({ top, bottom }, left, 300, h, vw, vh), { above, top: wantTop, left: wantLeft }, name);
});

const WS = `(function () { window.__ws = []; window.WebSocket = function () { var s = this; s.readyState = 1; s.send = function () {}; s.close = function () {}; window.__ws.push(s);
  setTimeout(function () { if (s.onopen) s.onopen({}); }, 0); }; window.WebSocket.OPEN = 1;
  window.__frames = function (l) { l.forEach(function (raw) { window.__ws.forEach(function (s) { if (s.onmessage) s.onmessage({ data: 'Boiler             ' + raw + '  25 Read-Ack        > x = 0' }); }); }); }; })();`;
const NAME = { 1: 'Control Setpoint', 17: 'Relative Modulation Level', 25: 'Boiler Flow Temperature', 27: 'Outside Temperature' };
const row = (id, value) => ({ id, label: 'L' + id, friendly: NAME[id], kind: id === 1 ? 'substituted' : 'answer', value, age_s: 5 });
const FRAMES = ['B401B0733', 'B40192D00', 'B401C2600', 'B4012018C', 'T90181480', 'B401A3000', 'T90013C00', 'R90012D00', 'B40110A00', 'T90101400'];

async function open(rows, { width = 1280, height = 900, lang = 'en', dark = false, design = 'a' } = {}) {
  const dev = { rows }, seen = {};
  const h = await startPage({ width, height,
    beforeScript: `try{localStorage.setItem('otgw.lang','${lang}');localStorage.setItem('otgw-v2-design','${design}');localStorage.setItem('otgw-theme','${dark ? 'dark' : 'light'}');localStorage.setItem('otgw-sim-prompted','1')}catch(e){}` + WS,
    asset: (p, q, s) => {
      const m = /^\/i18n\/([a-z]+)\.json$/.exec(p); if (!m) return false;
      s.writeHead(200, { 'content-type': 'application/json' }); s.end(fs.readFileSync(new URL(`i18n/${m[1]}.json`, ROOT))); return true;
    },
    api: (m, p) => {
      if (p.endsWith('/overrides')) seen.ovr = 1;
      if (p.endsWith('/v2/sat/status')) seen.sat = 1;
      if (p.endsWith('/v2/health')) return { health: { otgwconnected: true, mqttconnected: true, boiler_age_s: 3, wifirssi: -60, otcommandinterface: 'PIC' } };
      if (p.endsWith('/v2/otgw/overrides')) return { overrides: dev.rows };
      return undefined;
    } });
  for (let i = 0; i < 150 && !(seen.ovr && seen.sat); i++) await h.sleep(100);
  assert.ok(seen.ovr && seen.sat, 'the page has its data');
  if (dark) await h.evalJs(`document.documentElement.setAttribute('data-theme','dark')`);
  await h.evalJs(`document.querySelector('.vp-item[data-design="${design}"]').click()`);
  await h.sleep(500);
  await h.evalJs(`window.__frames(${JSON.stringify(FRAMES)})`);
  await h.sleep(300);
  h.dev = dev;
  return h;
}
const box = (h, sel) => h.evalJs(`(function () { var e = document.querySelector(${JSON.stringify(sel)}); if (!e) return null; var r = e.getBoundingClientRect(); return { t: r.top, b: r.bottom, l: r.left, r: r.right }; })()`);
const click = async (h, sel) => { await h.evalJs(`document.querySelector(${JSON.stringify(sel)}).dispatchEvent(new MouseEvent('click', { bubbles: true, cancelable: true }))`); await h.sleep(150); };
const shown = (h) => h.evalJs(`document.getElementById('ovrPanel').classList.contains('show')`);
const over = (a, b) => a.l < b.r - 1 && a.r > b.l + 1 && a.t < b.b - 1 && a.b > b.t + 1;
const P = '#ovrPanel';
const shot = async (h, name) => { if (process.env.OTGW_SHOT_DIR) await h.shot(path.join(process.env.OTGW_SHOT_DIR, `3992-${name}.png`)); };
const four = [row(27, 19.7), row(1, 45), row(25, 52), row(17, 40)];

// [name, options, rows, opener, what stays free: the value the label is about]
for (const [name, o, rows, op, free] of [
  ['badge-375', { width: 375, height: 800 }, [row(27, 19.7)], '#aOvrBadge', '#aOvrBadge'],
  ['chip-375', { width: 375, height: 800 }, [row(27, 19.7)], '#aStrip button.mchip', '#aStrip button.mchip'],
  ['chip-four-rows-375', { width: 375, height: 800 }, four, '#aStrip button.mchip', '#aStrip button.mchip'],
  ['glance-card-375', { width: 375, height: 800, design: 'b' }, four, '.stat [data-ovr="flow"] button', '.stat'],
  ['mission-card-375', { width: 375, height: 800, design: 'c' }, four, '.mc-cell [data-ovr="outside"] button', '.mc-cell:nth-child(6)'],
  ['mission-badge-1280', { design: 'c' }, four, '#cOvrBadge', '#cOvrBadge'],
  ['mission-ch-setpoint-1280', { design: 'c' }, four, '.mc-cell [data-ovr="chSet"] button', '.mc-cell:nth-child(8)'],
  ['system-flow-1280', {}, four, '.schem-ovr [data-ovr="flow"] button', '#aFlow'],
  ['system-outside-1280-de-dark', { lang: 'de', dark: true }, four, '.schem-ovr [data-ovr="outside"] button', '#aOut'],
  ['chip-667x320', { width: 667, height: 320 }, four, '#aStrip button.mchip', '#aStrip button.mchip'],
]) {
  test(name + ': next to what opened it, inside the page, and not over the value or the tabs', { skip }, async () => {
    const h = await open(rows, o);
    try {
      await h.evalJs(`document.querySelector(${JSON.stringify(op)}).scrollIntoView({ block: 'nearest' })`); await h.sleep(100);
      await click(h, op);
      assert.ok(await shown(h), 'the panel is open');
      await shot(h, name);
      const p = await box(h, P), b = await box(h, op), f = await box(h, free), tabs = await box(h, '.seg[data-page="home"]'), vw = await h.evalJs('document.documentElement.clientWidth');
      const at = JSON.stringify({ p, b, f });
      assert.ok(p.l >= 7 && p.r <= vw - 7, 'inside the page: ' + at);
      assert.ok(!over(p, b), 'not over the label: ' + at);
      assert.ok(!over(p, f), 'not over the value: ' + at);
      assert.ok(!over(p, tabs), 'not over the tabs: ' + at);
      assert.ok(Math.min(Math.abs(p.t - b.b), Math.abs(b.t - p.b)) < 420 && p.l <= b.r && p.r >= b.l, 'near it: ' + at);
      assert.equal(await h.evalJs('document.documentElement.scrollWidth <= document.documentElement.clientWidth'), true, 'no sideways scroll');
      assert.deepEqual(h.exceptions, []);
    } finally { await h.close(); }
  });
}

test('it moves to another label, scrolls with the page, keeps its place when the label goes, and gives the focus back', { skip }, async () => {
  const h = await open(four, { height: 700 });
  const flow = '.schem-ovr [data-ovr="flow"] button', out = '.schem-ovr [data-ovr="outside"] button';
  const exp = (s) => h.evalJs(`document.querySelector(${JSON.stringify(s)}).getAttribute('aria-expanded')`);
  const key = async (k) => { for (const type of ['keyDown', 'keyUp']) await h.send('Input.dispatchKeyEvent', { type, key: k, code: k, windowsVirtualKeyCode: k === 'Tab' ? 9 : 27 }); await h.sleep(100); };
  try {
    await click(h, flow); const a = await box(h, P);
    assert.equal(await exp(flow), 'true');
    assert.ok(await h.evalJs(`document.activeElement === document.getElementById('ovrPanel')`), 'the panel has the focus, so a screen reader reads it');
    await click(h, out); const b = await box(h, P);
    assert.ok(await shown(h), 'a click on another label moves the panel'); assert.ok(b.l - a.l > 200, JSON.stringify([a, b]));
    assert.deepEqual([await exp(flow), await exp(out)], ['false', 'true']);
    const l0 = await box(h, out);
    await h.evalJs('window.scrollBy(0, 60)'); await h.sleep(100);
    const l1 = await box(h, out), c = await box(h, P);
    assert.ok(l0.t - l1.t > 20, 'the page scrolled'); assert.ok(Math.abs((b.t - c.t) - (l0.t - l1.t)) < 1, 'the panel scrolled with it');
    await click(h, out); assert.ok(!(await shown(h)), 'the same label closes it');
    await click(h, out); await key('Escape');
    assert.ok(!(await shown(h)), 'Escape closes it'); assert.ok(await h.evalJs(`document.activeElement === document.querySelector(${JSON.stringify(out)})`), 'and the label has the focus');
    await click(h, flow); await key('Tab');
    assert.ok(!(await shown(h)), 'Tab closes it');
    assert.ok(await h.evalJs(`!!document.activeElement && document.activeElement !== document.body && document.activeElement !== document.querySelector(${JSON.stringify(flow)})`), 'and goes on from the label');
    await click(h, out); const d = await box(h, P);
    h.dev.rows = [row(1, 45)];
    assert.ok(await h.until(`document.querySelector('.schem-ovr [data-ovr="outside"]').hidden`, 40000), 'the override ended');
    const e = await box(h, P);
    assert.ok(await shown(h)); assert.deepEqual([e.l, e.t], [d.l, d.t], 'the panel stays where it was');
    await key('Escape');
    assert.ok(await h.evalJs(`document.activeElement === document.getElementById('aOvrBadge')`), 'the badge gets the focus');
    assert.deepEqual(h.exceptions, []);
  } finally { await h.close(); }
});

test('above its card, an added row makes the panel grow up, not over the value', { skip }, async () => {
  const h = await open([row(1, 45), row(27, 19.7)], { design: 'c' });
  const op = '.mc-cell [data-ovr="chSet"] button';
  try {
    await h.evalJs(`document.querySelector(${JSON.stringify(op)}).scrollIntoView({ block: 'end' })`); await h.sleep(100);
    await click(h, op); const a = await box(h, P), card = await box(h, '.mc-cell:nth-child(8)');
    assert.ok(a.b <= card.t, 'above the card: ' + JSON.stringify([a, card]));
    h.dev.rows = four;
    assert.ok(await h.until(`document.querySelectorAll('#ovrPanel .ovr-item').length === 4`, 40000), 'two rows more');
    const b = await box(h, P);
    assert.ok(Math.abs(b.b - a.b) < 1 && b.t < a.t - 20, JSON.stringify([a, b]));
  } finally { await h.close(); }
});
