// TASK-4009: while Flow or Return shows an override, ΔT says "measured", in the System view (from 720 px), At a glance and Mission control.
// The cases of the rule itself, without a browser: dt-measured-rule-4009.test.mjs.
//
// The REAL v2.html/v2.js in headless Chrome against a fake device. OTGW_DATA_DIR points at an old data/ for the red run.
// OTGW_SHOT_DIR=<dir> also writes screenshots.
//
// Run: node --test tests/webui/dt-measured-4009.test.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { startPage, CHROME } from './lib/page-harness.mjs';

const skip = !CHROME && 'no Chrome';
const SHOTS = process.env.OTGW_SHOT_DIR;
const ROOT = new URL('../../', import.meta.url);
const WS = `(function () { window.__ws = []; window.WebSocket = function () { var s = this; s.readyState = 1; s.send = function () {}; s.close = function () {}; window.__ws.push(s);
  setTimeout(function () { if (s.onopen) s.onopen({}); }, 0); }; window.WebSocket.OPEN = 1;
  window.__frames = function (l) { l.forEach(function (raw) { window.__ws.forEach(function (s) { if (s.onmessage) s.onmessage({ data: 'Boiler             ' + raw + '  25 Read-Ack        > x = 0' }); }); }); }; })();`;
const row = (id, value, age_s = 5) => ({ id, label: 'L' + id, friendly: 'Name ' + id, kind: 'answer', value, age_s });
// Flow 45.0, Return 38.0 from the boiler; GATEWAY: only the gateway answers MsgID 25, with 52.0
const BOILER = ['T00190000', 'B40192D00', 'T001C0000', 'B401C2600'], GATEWAY = ['T00190000', 'AC0193400'];
const FLOW = row(25, 52), RET = row(28, 30);

async function open(rows, { width = 1280, height = 1000, lang = 'en', dark = false, frames = BOILER } = {}) {
  const seen = {}, dev = { rows };
  const h = await startPage({ width, height,
    beforeScript: `try{localStorage.setItem('otgw.lang','${lang}');localStorage.setItem('otgw-v2-design','a');localStorage.setItem('otgw-theme','${dark ? 'dark' : 'light'}');localStorage.setItem('theme','${dark ? 'dark' : 'light'}')}catch(e){}${WS}`,
    asset: (p, q, s) => {
      const m = /^\/i18n\/([a-z]+)\.json$/.exec(p); if (!m) return false;
      s.writeHead(200, { 'content-type': 'application/json' }); s.end(fs.readFileSync(new URL(`i18n/${m[1]}.json`, ROOT))); return true;
    },
    api: (m, p) => {
      if (p.endsWith('/v2/health')) return { health: { otgwconnected: true, mqttconnected: true, boiler_age_s: 3, wifirssi: -60, otcommandinterface: 'PIC' } };
      if (p.endsWith('/v2/otgw/overrides')) { seen.ovr = true; return { overrides: dev.rows }; }
      if (p.endsWith('/v2/sat/status')) { seen.sat = true; return {}; }
      return undefined;
    } });
  h.dev = dev;
  assert.ok(await h.until(`document.documentElement.lang === '${lang}' && typeof window.__frames === 'function'`, 20000), 'the page started');
  if (dark) await h.evalJs(`document.documentElement.setAttribute('data-theme','dark')`);
  for (let i = 0; i < 150 && !(seen.ovr && seen.sat); i++) await h.sleep(100);
  assert.ok(seen.ovr && seen.sat, 'the page asked for both: ' + JSON.stringify(seen));
  await h.sleep(500);
  await h.evalJs(`window.__frames(${JSON.stringify(frames)})`); await h.sleep(300);
  return h;
}
const view = async (h, d) => { await h.evalJs(`document.querySelector('.vp-item[data-design="${d}"]').click()`); await h.sleep(200); };
// what the active view shows: [ΔT, the word when it is visible]
const READ = `(function () {
  var d = document.querySelector('.design.active').id.slice(-1), v, w;
  if (d === 'c') { var c = [].filter.call(document.querySelectorAll('#cGrid .mc-cell'), function (e) { return e.children[0].textContent === 'ΔT'; })[0]; v = c.querySelector('.val'); w = c.querySelector('.ovr-own'); }
  else { v = document.getElementById(d + 'Dt'); w = document.getElementById(d + 'DtOwn'); }
  return [v.textContent.replace('ΔT ', ''), w && w.getClientRects().length ? w.textContent : ''];
})()`;
async function all(h) { const out = {}; for (const d of ['a', 'b', 'c']) { await view(h, d); out[d] = await h.evalJs(READ); } return out; }
const same = (v, w) => ({ a: [v, w], b: [v, w], c: [v, w] });

for (const [name, rows, want, frames] of [
  ['an override on Flow', [FLOW], same('7.0°', 'measured')],
  ['an override on Return', [RET], same('7.0°', 'measured')],
  ['an override on both', [FLOW, RET], same('7.0°', 'measured')],
  ['an override that is equal to the own value', [row(25, 45)], same('7.0°', 'measured')],
  ['no override', [], same('7.0°', '')],
  ['an override on another value', [row(27, 19.7)], same('7.0°', '')],
  ['an override of 6 minutes ago', [row(25, 52, 360)], same('7.0°', '')],
  ['a boiler that never answered', [FLOW], same('14.0°', ''), [...GATEWAY, 'T001C0000', 'B401C2600']],
  ['a boiler that answered only Return, both overridden', [FLOW, RET], same('14.0°', ''), [...GATEWAY, 'T001C0000', 'B401C2600']],
  ['a boiler that stopped answering', [FLOW], same('14.0°', ''), [...BOILER, ...GATEWAY]],
  ['Return unknown', [FLOW], same('—', ''), BOILER.slice(0, 2)],
]) {
  test('ΔT in the three views with ' + name, { skip }, async () => {
    const h = await open(rows, { frames });
    try { assert.deepEqual(await all(h), want); assert.deepEqual(h.exceptions, []); } finally { await h.close(); }
  });
}

test('the word comes and goes with the override and follows the language, without a reload', { skip }, async () => {
  const h = await open([]);
  try {
    assert.deepEqual(await all(h), same('7.0°', ''));
    await view(h, 'b'); h.dev.rows = [FLOW];
    assert.ok(await h.until(`!!document.getElementById('bDtOwn') && document.getElementById('bDtOwn').textContent === 'measured'`, 40000), 'the override started');
    await h.evalJs(`document.querySelector('details.lang-menu a[lang="de"]').click()`);
    assert.ok(await h.until(`document.documentElement.lang === 'de'`, 10000)); await h.sleep(300);
    assert.deepEqual(await all(h), same('7.0°', 'gemessen'));
    await view(h, 'b'); h.dev.rows = [];
    assert.ok(await h.until(`document.getElementById('bDtOwn').textContent === ''`, 40000), 'the override ended');
    assert.deepEqual(await all(h), same('7.0°', '')); assert.deepEqual(h.exceptions, []);
  } finally { await h.close(); }
});

// Criterion 4: ΔT and its value stay together, the word is on one line, 11 px or more, inside its view, and covers nothing; the page does not scroll sideways.
const LAYOUT = `(function () {
  var d = document.querySelector('.design.active').id.slice(-1), out = [], w = d === 'c' ? document.querySelector('#cGrid .mc-cell > .ovr-own') : document.getElementById(d + 'DtOwn');
  if (document.documentElement.scrollWidth > document.documentElement.clientWidth) out.push('the page scrolls sideways');
  if (!w || !w.getClientRects().length) return out.concat('no word');
  if (d === 'b' && document.getElementById('bDt').getClientRects().length !== 1) out.push('ΔT and its value are not on one line');
  var r = w.getBoundingClientRect(), box = (d === 'a' ? document.getElementById('schem') : d === 'b' ? w.closest('.stat') : w.parentNode).getBoundingClientRect(), fs = parseFloat(getComputedStyle(w).fontSize);
  if (fs < 11) out.push('font ' + fs); if (r.height > fs * 2) out.push('more than one line');
  if (r.left < box.left - 1 || r.right > box.right + 1 || r.top < box.top - 1 || r.bottom > box.bottom + 1) out.push('leaves its box');
  var others = d === 'a' ? [].slice.call(document.querySelectorAll('#schem text, #schem rect, #radGroup, #schem .pump-body, .schem-ovr [data-ovr]:not([hidden]) > *')) : [].slice.call((d === 'b' ? w.closest('.stat') : w.parentNode).querySelectorAll('*'));
  others.forEach(function (o) {
    if (o === w || o.contains(w) || !o.getClientRects().length || (o.tagName === 'text' && !o.textContent.trim())) return;
    var q = o.getBoundingClientRect(), m = o.tagName === 'text' ? 3 : 1;
    if (q.left <= box.left + 1 && q.right >= box.right - 1 && q.height > box.height * 0.9) return;   // the background
    // line by line: a text that wraps has a bounding box over the full width, also where it has no text
    if ([].some.call(o.getClientRects(), function (l) { return r.left < l.right - 1 && r.right > l.left + 1 && r.top < l.bottom - m && r.bottom > l.top + m; })) out.push('covers ' + (o.id || o.textContent.trim() || o.tagName));
  });
  return out;
})()`;
for (const [lang, widths, dark] of [
  ['en', [320, 375, 768, 1280], false], ['en', [320, 375, 768, 1280], true], ['de', [320, 375, 719, 720, 768, 1280], false], ['de', [320, 375, 768, 1280], true],
  ['el', [320, 375, 768, 1280], false], ['el', [320, 375, 768, 1280], true], ['hu', [320, 375, 768, 1280], false], ['ga', [768, 1280], false],
]) {
  test(`the word fits: ${lang} ${dark ? 'dark' : 'light'}, ${widths.join(', ')} px`, { skip }, async () => {
    const h = await open([FLOW, RET], { lang, dark, width: widths[0], height: 1400 });
    try {
      const bad = {};
      for (const width of widths) {
        await h.resize(width, 1400); await h.sleep(300);
        for (const d of ['a', 'b', 'c']) {
          await view(h, d);
          const got = await h.evalJs(LAYOUT), want = d === 'a' && width < 720 ? ['no word'] : [];
          if (JSON.stringify(got) !== JSON.stringify(want)) bad[`${d}-${width}`] = got;
          if (SHOTS) await h.shot(path.join(SHOTS, `dt-${d}-${width}-${lang}${dark ? '-dark' : ''}.png`));
        }
      }
      assert.deepEqual(bad, {}); assert.deepEqual(h.exceptions, []);
    } finally { await h.close(); }
  });
}
