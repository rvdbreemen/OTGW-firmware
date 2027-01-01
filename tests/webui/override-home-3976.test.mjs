// TASK-3976: an overridden value on Home shows the value of the gateway with the label "Override", and the own value under it.
// Without an override nothing is labelled. The label, the chip on a phone and the badge open the panel.
//
// The REAL v2.html/v2.js in headless Chrome against a fake device. OTGW_DATA_DIR points at an old data/ for the red run.
// OTGW_SHOT_DIR=<dir> also writes screenshots.
//
// Run: node --test tests/webui/override-home-3976.test.mjs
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
const row = (id, kind, value, age_s = 5) => ({ id, label: 'L' + id, friendly: { 27: 'Outside Temperature', 9: 'Remote Override Room Setpoint', 1: 'Control Setpoint', 25: 'Boiler Flow Temperature' }[id] || 'Name ' + id, kind, value, age_s });
const FRAMES = ['T001B0000', 'B401B0733', 'AC01B13B3', 'T90101400', 'B40192D00', 'B401C2600', 'B4012018C', 'T90181480', 'B401A3000', 'T90013C00', 'R90012D00', 'B40110A00'];

async function open(dev, { width = 1280, height = 900, lang = 'en', dark = false, design = 'a' } = {}) {
  const seen = {};
  const h = await startPage({ width, height,
    beforeScript: `try{localStorage.setItem('otgw.lang','${lang}');localStorage.setItem('otgw-v2-design','${design}');localStorage.setItem('otgw-theme','${dark ? 'dark' : 'light'}');localStorage.setItem('theme','${dark ? 'dark' : 'light'}')}catch(e){}${WS}`,
    asset: (p, q, s) => {
      const m = /^\/i18n\/([a-z]+)\.json$/.exec(p); if (!m) return false;
      s.writeHead(200, { 'content-type': 'application/json' }); s.end(fs.readFileSync(new URL(`i18n/${m[1]}.json`, ROOT))); return true;
    },
    api: (m, p) => {
      if (p.endsWith('/overrides')) seen.ovr = Date.now(); if (p.endsWith('/v2/sat/status')) seen.sat = Date.now();
      if (p.endsWith('/v2/health')) return { health: { otgwconnected: true, mqttconnected: true, boiler_age_s: 3, wifirssi: -60, otcommandinterface: dev.otd ? 'OT-Direct' : 'PIC' } };
      if (p.endsWith(dev.otd ? '/v2/otdirect/overrides' : '/v2/otgw/overrides')) return { overrides: dev.rows };
      if (p.endsWith('/v2/sat/weather')) return dev.weather || {};
      if (p.endsWith('/v2/sat/status')) return dev.sat || {};
      return undefined;
    } });
  assert.ok(await h.until(`document.documentElement.lang === '${lang}' && typeof window.__frames === 'function'`, 20000), 'the page started');
  if (dark) await h.evalJs(`document.documentElement.setAttribute('data-theme','dark')`);
  // Home holds the outside value back until the first sat/status answer (TASK-3917), and the overrides come later in the same start-up.
  for (let i = 0; i < 150 && !(seen.ovr && seen.sat); i++) await h.sleep(100);
  assert.ok(seen.ovr && seen.sat, 'the page asked for the overrides and for sat/status: ' + JSON.stringify(seen));
  await h.sleep(500);
  await h.evalJs(`window.__frames(${JSON.stringify(dev.frames || FRAMES)})`);
  await h.sleep(300);
  return h;
}
const home = (h) => h.evalJs(`(function () {
  function vis(e) { return !!e && !e.hidden && e.getClientRects().length > 0; }
  function tx(id) { var e = document.getElementById(id); return e ? e.textContent : null; }
  var notes = {};
  [].forEach.call(document.querySelectorAll('.design.active [data-ovr]'), function (n) { if (vis(n)) notes[n.getAttribute('data-ovr')] = [n.firstChild.textContent, n.lastChild.textContent]; });
  var b = document.querySelector('.design.active .ovr-badge');
  return { out: tx('aOut'), set: tx('aRoomSet'), flow: tx('aFlow'), bOut: tx('bOut'), notes: notes, badge: vis(b) ? b.textContent.trim() : null, badgeOld: !!b && b.classList.contains('old'),
    cells: [].map.call(document.querySelectorAll('#cGrid .mc-cell'), function (c) { return c.children[0].textContent + '=' + c.children[1].textContent; }),
    chips: [].map.call(document.querySelectorAll('#aStrip .mchip'), function (c) { return c.tagName + ':' + c.textContent; }) };
})()`);
const panel = (h) => h.evalJs(`(function () { var p = document.getElementById('ovrPanel'); return p.classList.contains('show') ? p.textContent : null; })()`);
const view = async (h, d) => { await h.evalJs(`document.querySelector('.vp-item[data-design="${d}"]').click()`); await h.sleep(200); };
const shot = async (h, name) => { if (SHOTS) await h.shot(path.join(SHOTS, name + '.png')); };

test('without an override nothing is labelled', { skip }, async () => {
  const h = await open({ rows: [row(9, 'answer', 0)] });
  try {
    for (const d of ['a', 'b', 'c']) {
      await view(h, d); const s = await home(h);
      assert.deepEqual([s.notes, s.badge], [{}, null], 'view ' + d);
    }
    const s = await home(h);
    assert.equal(s.out, '7.2°'); assert.equal(s.set, 'set 20.0°');
    assert.ok(s.chips.every((c) => c.startsWith('SPAN:') && !/Override/.test(c)), s.chips.join());
    assert.deepEqual(h.exceptions, []);
  } finally { await h.close(); }
});

test('an answered and a substituted value: value of the gateway, label and own value in all three views; the panel says who sees what', { skip }, async () => {
  const h = await open({ rows: [row(27, 'answer', 19.7), row(9, 'answer', 21.5), row(1, 'substituted', 45), row(57, 'substituted', 60)] });
  try {
    let s = await home(h);
    assert.equal(s.out, '19.7°'); assert.equal(s.set, 'set 21.5°');
    assert.deepEqual(s.notes, { outside: ['Override', 'measured 7.2°'], roomSet: ['Override', 'thermostat asks 20.0°'] });
    assert.equal(s.badge, '4 overrides');
    await shot(h, 'a-1280-light');
    await view(h, 'b'); s = await home(h);
    assert.match(s.bOut, /19\.7°/); assert.deepEqual(Object.keys(s.notes).sort(), ['outside', 'roomSet']); assert.equal(s.badge, '4 overrides');
    await shot(h, 'b-1280-light');
    await view(h, 'c'); s = await home(h);
    assert.deepEqual(s.notes.chSet, ['Override', 'thermostat asks 60.0°']); assert.ok(s.cells.includes('T OUTSIDE=19.7°'), s.cells.join()); assert.equal(s.badge, '4 overrides');
    await shot(h, 'c-1280-light');
    await h.evalJs(`document.querySelector('#cGrid [data-ovr="outside"] button').click()`);
    const p = await panel(h);
    for (const re of [/Thermostat sees 19\.7°/, /Thermostat sees 21\.5°/, /Boiler gets 45\.0°/, /MsgID 57 · Boiler gets 60\.0°/]) assert.match(p, re);
    await shot(h, 'panel-1280-light');
    assert.deepEqual(h.exceptions, []);
  } finally { await h.close(); }
});

test('an old row: the normal value is back, a muted line and badge, not counted', { skip }, async () => {
  const h = await open({ rows: [row(27, 'answer', 19.7, 360)] });
  try {
    const s = await home(h);
    assert.equal(s.out, '7.2°');
    assert.deepEqual(s.notes, { outside: ['Override 19.7°, last seen 6 min ago', ''] });
    assert.deepEqual([s.badge, s.badgeOld], ['Last seen override', true]);
    await h.evalJs(`document.getElementById('aOvrBadge').click()`);
    assert.match(await panel(h), /No active overrides.*Last seen.*MsgID 27 · 19\.7° · 6 min ago/);
    await shot(h, 'old-1280-light');
  } finally { await h.close(); }
});

test('the weather value on the Outside tile is not the overridden one: no label there, the row is in the panel', { skip }, async () => {
  const h = await open({ rows: [row(27, 'answer', 19.7)], weather: { enabled: true, valid: true, temperature: 3.5 } });
  try {
    assert.ok(await h.until(`document.getElementById('aOut').textContent === '3.5°'`, 20000));
    const s = await home(h);
    assert.deepEqual(s.notes, {}); assert.equal(s.badge, '1 override');
  } finally { await h.close(); }
});

test('OT-Direct: a stored response has no age and is active', { skip }, async () => {
  const h = await open({ otd: true, rows: { write: [], response: [{ msgid: 27, value: 0x13B3 }], modify: [], unknown: [5], remote: null } });
  try {
    const s = await home(h);
    assert.equal(s.out, '19.7°'); assert.deepEqual(s.notes, { outside: ['Override', 'measured 7.2°'] }); assert.equal(s.badge, '1 override');
  } finally { await h.close(); }
});

test('375 px: the overridden chip is the first one, a button of 44 px, and it survives new frames with the focus on it', { skip }, async () => {
  const h = await open({ rows: [row(27, 'answer', 19.7)] }, { width: 375, height: 800 });
  try {
    const s = await home(h);
    assert.equal(s.chips[0], 'BUTTON:Outside 19.7°Override');
    assert.deepEqual(s.notes, {}, 'the labels over the drawing are hidden here');
    const r = await h.evalJs(`(function () { var b = document.querySelector('#aStrip button.mchip'); b.focus(); window.__chip = b; return b.getBoundingClientRect().height; })()`);
    assert.ok(r >= 44, 'height ' + r);
    await h.evalJs(`window.__frames(['B40193000','B401C2900'])`); await h.sleep(300);
    assert.ok(await h.evalJs(`document.activeElement === window.__chip && window.__chip.isConnected`), 'the same node still has the focus');
    assert.match((await home(h)).chips.join(), /48\.0°/, 'and the other chips were updated');
    await shot(h, 'a-375-light');
    await h.evalJs(`window.__chip.click()`);
    assert.match(await panel(h), /Thermostat sees 19\.7° · measured 7\.2°/, 'the own value is here on a phone');
    await shot(h, 'panel-375-light');
    await h.evalJs(`document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape' }))`);
    assert.equal(await panel(h), null);
    assert.ok(await h.evalJs(`document.activeElement === window.__chip`), 'Escape gives the focus back to the chip');
    assert.deepEqual(h.exceptions, []);
  } finally { await h.close(); }
});

// The other two views on a phone, light and dark: the notes stay inside the page.
for (const dark of [false, true]) {
  test(`375 px ${dark ? 'dark' : 'light'}: At a glance and Mission control keep their labels inside the page`, { skip }, async () => {
    const h = await open({ rows: [row(27, 'answer', 19.7), row(9, 'answer', 21.5), row(17, 'answer', 40)] }, { width: 375, height: 1600, dark, lang: 'de' });
    try {
      for (const d of ['b', 'c']) {
        await view(h, d);
        const out = await h.evalJs(`[].filter.call(document.querySelectorAll('.design.active [data-ovr]:not([hidden]) > *'), function (e) { var r = e.getBoundingClientRect(); return e.textContent && (r.right > 376 || r.left < -1); }).map(function (e) { return e.textContent; })`);
        await shot(h, `${d}-375-${dark ? 'dark' : 'light'}`);
        assert.deepEqual(out, [], 'view ' + d);
        assert.ok(Object.keys((await home(h)).notes).length >= 2, 'view ' + d + ' shows labels');
      }
    } finally { await h.close(); }
  });
}

test('System view names the values under the boiler, and every label says to a screen reader which value it is', { skip }, async () => {
  const all = [27, 25, 26, 28, 24, 16, 18].map((id) => row(id, 'answer', id === 18 ? 2.6 : 88.8));
  const h = await open({ rows: [row(17, 'answer', 40)], frames: ['B40192D00'] });
  try {
    assert.deepEqual((await home(h)).notes, { mod: ['Override', 'Modulation'] }, 'without a measured value: the name');
    await shot(h, 'a-1280-only-modulation');
  } finally { await h.close(); }
  const g = await open({ rows: all.concat(row(17, 'answer', 40)) });
  try {
    const n = (await home(g)).notes;
    assert.deepEqual([n.mod[1], n.pressure[1]], ['Modulation · measured 10%', 'Pressure · measured 1.55 bar']);
    const names = await g.evalJs(`[].map.call(document.querySelectorAll('.schem-ovr [data-ovr]:not([hidden]) button'), function (b) { return b.getAttribute('aria-label'); })`);
    assert.deepEqual(names.sort(), ['Override, DHW', 'Override, Flow', 'Override, Modulation', 'Override, Outside', 'Override, Pressure', 'Override, ROOM SET', 'Override, Return', 'Override, Room']);
  } finally { await g.close(); }
});

// Every language. Each label over the drawing stays inside it and covers no text, no other label and no radiator.
for (const lang of ['en', ...JSON.parse(fs.readFileSync(new URL('i18n/packs.json', ROOT))).remote]) {
  test(`1280 and 768 px ${lang}: the labels over the drawing stay inside and cover no text`, { skip }, async () => {
    const all = [27, 25, 26, 28, 24, 16, 17, 18].map((id) => row(id, id === 16 || id === 24 ? 'substituted' : 'answer', id === 18 ? 2.6 : 88.8));
    const h = await open({ rows: all }, { lang, dark: lang === 'de' });
    try {
      for (const width of [1280, 768]) {
      if (width === 768) { await h.resize(768, 1000); await h.sleep(300); }
      const bad = await h.evalJs(`(function () {
        var box = document.getElementById('schem').getBoundingClientRect(), out = [], n = [].filter.call(document.querySelectorAll('.schem-ovr [data-ovr]:not([hidden]) > *'), function (e) { return e.textContent && e.getClientRects().length; });
        if (n.length !== 16) out.push('labels and own values: ' + n.length);
        var all = [].filter.call(document.querySelectorAll('#schem text'), function (e) { return e.textContent.trim() && e.getClientRects().length; }).concat(n, [document.querySelector('#radGroup')], [].filter.call(document.querySelectorAll('#schem rect'), function (e) { return e.parentNode.querySelector('#aFlow,#aRet,#aDhw') && e.getBoundingClientRect().width > 60 && e.getBoundingClientRect().width < 200; }));
        n.forEach(function (e) { var r = e.getBoundingClientRect(), id = e.parentNode.getAttribute('data-ovr') + ' ' + e.textContent; if (e.scrollWidth > e.clientWidth + 1 && getComputedStyle(e).overflow === 'hidden') out.push(id + ' is cut off');
          if (r.left < box.left - 1 || r.right > box.right + 1 || r.top < box.top - 1 || r.bottom > box.bottom + 1) out.push(id + ' leaves the drawing');
          all.forEach(function (o) { if (o === e) return; var q = o.getBoundingClientRect();
            var m = o.tagName === 'rect' || o.id === 'radGroup' ? 1 : 3;   // a text box is higher than its letters, a tile is not
            if (r.left < q.right - 1 && r.right > q.left + 1 && r.top < q.bottom - m && r.bottom > q.top + m) out.push(id + ' covers ' + (o.id === 'radGroup' ? 'the radiator' : o.textContent.trim() || 'the box of a value')); }); });
        return out; })()`);
      await shot(h, `all-${width}-${lang}${lang === 'de' ? '-dark' : ''}`);
      assert.deepEqual(bad, [], width + ' px');
      }
    } finally { await h.close(); }
  });
}

// TASK-4010: in German the text broke in two beside the badge and the dot was squeezed to an oval.
for (const width of [375, 320]) {
  test(`${width} px de: the status line of At a glance keeps its dot round and its text beside it, short and long, with and without the link`, { skip }, async () => {
    const h = await open({ rows: [row(27, 'answer', 19.7), row(9, 'answer', 21.5), row(17, 'answer', 40)] }, { width, height: 900, lang: 'de' });
    try {
      await view(h, 'b');
      const long = JSON.parse(fs.readFileSync(new URL('i18n/de.json', ROOT))).home.status_idle_compressor;   // the longest German status
      // before the checks, so a red run has pictures too; the page cannot write its own text over this one while the picture is made
      for (const [name, text] of SHOTS ? [['short', 'Kein Kessel verbunden'], ['long', long]] : []) {
        await h.evalJs(`(function () { var tx = document.getElementById('bStatusTxt'); delete tx.textContent; tx.textContent = ${JSON.stringify(text)};
          Object.defineProperty(tx, 'textContent', { configurable: true, get: function () { return ''; }, set: function () {} }); })()`);
        await shot(h, `b-status-${width}-de-${name}`);
      }
      await h.evalJs(`delete document.getElementById('bStatusTxt').textContent`);
      for (const text of ['Kein Kessel verbunden', long]) for (const link of [false, true]) {
        // set and measured in one call, so a render cannot come in between
        const m = await h.evalJs(`(function () {
          function r(e) { var b = e.getBoundingClientRect(); return { l: b.left, r: b.right, t: b.top, b: b.bottom, w: b.width, h: b.height }; }
          var tx = document.getElementById('bStatusTxt'), ln = document.getElementById('bStatusLink'), g = document.createRange();
          tx.textContent = ${JSON.stringify(text)}; ln.hidden = ${!link}; g.selectNodeContents(tx);
          var tops = {}; [].forEach.call(g.getClientRects(), function (c) { tops[Math.round(c.top)] = 1; });
          return { dot: r(document.querySelector('#bStatus .dot')), txt: r(tx), link: r(ln), badge: r(document.getElementById('bOvrBadge')), lines: Object.keys(tops).length, page: document.documentElement.clientWidth, scroll: document.documentElement.scrollWidth };
        })()`);
        const at = `'${text}', link ${link}: ${JSON.stringify(m)}`;
        assert.deepEqual([Math.round(m.dot.w), Math.round(m.dot.h)], [10, 10], 'round dot, ' + at);
        if (text !== long) assert.equal(m.lines, 1, 'text on one line, ' + at);
        else if (width === 320) assert.ok(m.lines > 1, 'the long text is longer than one line here, ' + at);
        assert.ok(m.scroll <= m.page, 'no sideways scroll, ' + at);
        assert.ok(m.txt.l >= m.dot.r && m.txt.t < m.dot.b && m.txt.b > m.dot.t, 'text beside the dot, ' + at);
        assert.ok(m.badge.w > 0 && m.badge.r <= m.page, 'badge inside the page, ' + at);
        for (const o of link ? [m.txt, m.link] : [m.txt]) assert.ok(m.badge.l >= o.r || m.badge.t >= o.b || o.t >= m.badge.b, 'badge covers nothing, ' + at);
        if (link) assert.ok(m.link.w > 0 && m.link.r <= m.page, 'link inside the page, ' + at);
      }
      assert.deepEqual(h.exceptions, []);
    } finally { await h.close(); }
  });
}
