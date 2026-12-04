// TASK-3125: the Monitor graph on a phone. #gstrip has a 780 unit wide viewBox; at 375 px the card is about 321 px wide, a scale
// of 0.41, so the 10 unit axis text rendered at about 4 px. For a card narrower than 700 px the graph now uses a phone layout:
// text of units = clamp(10.5 x 780 / cardWidth, 12, 32) (10.5 px on screen at any width), with the margin, lanes and gaps scaled by
// the same factor so nothing overlaps; from 700 px the desktop frame (the static markup of v2.html) is restored unchanged.
//
// Runs the REAL graphWantsPhone/graphFrameNodes/graphPhoneFrame/graphApplyLayout cut out of data/v2.js against a fake #gstrip, and
// reads the font rule from data/v2.css. Not covered here: real glyph widths (estimated at 0.6 x font size for the mono font) and
// the real scale (321/780 is the measured card width at 375 px, docs/evidence/2026-12-03_webui-3125); the headless Chrome run
// with synthetic data is in that folder (capture.mjs, overlap check by getBBox, 1 h / 4 h / 24 h).
//
// Red run: OTGW_DATA_DIR=<git show origin/dev:src/OTGW-firmware/data/ saved to a folder>.
// Run: node --test tests/webui/graph-phone-layout-3125.test.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const DATA = process.env.OTGW_DATA_DIR || path.join(HERE, '..', '..', 'src', 'OTGW-firmware', 'data');
const SRC = fs.readFileSync(path.join(DATA, 'v2.js'), 'utf8');
const CSS = fs.readFileSync(path.join(DATA, 'v2.css'), 'utf8');
const HTML = fs.readFileSync(path.join(DATA, 'v2.html'), 'utf8');
const WIDTHS = [266, 321, 360, 505, 613];   // card widths measured at viewports of 320, 375, 414, 559 and 667 px

function balanced(src, start) {
  let i = src.indexOf('{', start), depth = 0;
  for (; i < src.length; i++) {
    const c = src[i];
    if (c === "'" || c === '"') { for (i++; i < src.length && src[i] !== c; i++) if (src[i] === '\\') i++; }
    else if (c === '/' && src[i + 1] === '/') i = src.indexOf('\n', i);
    else if (c === '{') depth++;
    else if (c === '}' && --depth === 0) return src.slice(start, i + 1);
  }
  throw new Error('unbalanced');
}
const fn = (n) => { const s = SRC.indexOf('function ' + n + '('); assert.ok(s >= 0, n + ' not found in v2.js (no phone layout)'); return balanced(SRC, s); };
const lit = (n) => { const s = SRC.indexOf('var ' + n + ' = {'); assert.ok(s >= 0, 'var ' + n + ' not found in v2.js'); return balanced(SRC, s) + ';'; };

const staticFrame = (() => {
  const m = /<svg[^>]*id="gstrip"[^>]*>([\s\S]*?)<g id="gTime">/.exec(HTML); assert.ok(m, '#gstrip frame in v2.html');
  return m[1].replace(/>\s+</g, '><').trim();
})();

// A fake <svg id="gstrip"> that keeps its frame as markup; children are the <line>/<text> elements found in it.
function fakeSvg(initial, width) {
  const svg = { html: initial, attrs: {}, cls: new Set(), vars: {}, width };
  svg.getBoundingClientRect = () => ({ width: svg.width });
  svg.style = { setProperty: (k, v) => { svg.vars[k] = v; }, removeProperty: (k) => { delete svg.vars[k]; } };
  const parse = () => [...svg.html.matchAll(/<(line|text)\b([^>]*?)(?:\/>|>[\s\S]*?<\/text>)/g)].map((m) => ({
    tagName: m[1], outerHTML: m[0],
    getAttribute: (k) => { const a = new RegExp('\\b' + k + '="([^"]*)"').exec(m[2]); return a ? a[1] : null; },
    classList: { contains: (c) => ((/class="([^"]*)"/.exec(m[2]) || [])[1] || '').split(' ').includes(c) },
  }));
  Object.defineProperty(svg, 'children', { get: parse });
  svg.removeChild = (n) => { svg.html = svg.html.replace(n.outerHTML, ''); };
  svg.insertAdjacentHTML = (pos, h) => { assert.equal(pos, 'afterbegin'); svg.html = h + svg.html; };
  svg.setAttribute = (k, v) => { svg.attrs[k] = String(v); };
  svg.classList = { toggle: (c, on) => { if (on) svg.cls.add(c); else svg.cls.delete(c); } };
  return svg;
}
function layout(width, initial = staticFrame) {
  const svg = fakeSvg(initial, width);
  const body = [
    'var C_X0 = 34, C_X1 = 772, gTimeSig = "x", gCursor = null;',
    lit('GPANEL') + ' var GPANEL_DESK = GPANEL;',
    'var GPLOT_TOP = GPANEL.flame.top, GPLOT_BOT = GPANEL.temp.top + GPANEL.temp.h, GTIME_DY = 14, GLANE_H = 14, GTICK_EDGE = 7, GTICK_SP = 0;',
    'var GLANE_Y = { flame: GPANEL.flame.top + GPANEL.flame.h, dhw_on: GPANEL.dhw_on.top + GPANEL.dhw_on.h, ch: GPANEL.ch.top + GPANEL.ch.h };',
    lit('GPHONE'),
    'var GPANEL_PHONE = null, gPhone = false, gFrameDesk = null, gLayoutKey = "";',
    'var document = { getElementById: function () { return SVG; } };',
    'function esc(s) { return String(s); } function t(k) { return { "h_mon.graph_lane_on": "on", "h_mon.graph_lane_off": "off", "h_mon.graph_flame": "flame", "h_mon.graph_dhw": "DHW", "h_mon.graph_ch": "CH", "graph.series_mod": "modulation", "h_mon.graph_temps": "temperatures" }[k]; } function applyI18n() {}',
    fn('graphWantsPhone'), fn('graphPhoneUnits'), fn('graphPhoneSpec'), fn('graphFrameNodes'), fn('graphPhoneFrame'), fn('graphApplyLayout'), fn('graphTimeTicks'),
    'return { apply: function (w) { SVG.width = w; graphApplyLayout(); }, units: graphPhoneUnits, ticks: graphTimeTicks, state: function () { return { C_X0: C_X0, GPANEL: GPANEL, GPLOT_TOP: GPLOT_TOP, GPLOT_BOT: GPLOT_BOT, GTIME_DY: GTIME_DY, GLANE_H: GLANE_H, GLANE_Y: GLANE_Y, gPhone: gPhone }; } };',
  ].join('\n');
  const api = new Function('SVG', body)(svg);
  return { svg, api };
}
const texts = (html) => [...html.matchAll(/<text class="([^"]*)" x="([-\d.]+)" y="([-\d.]+)"[^>]*>([^<]*)<\/text>/g)]
  .map((m) => ({ cls: m[1], x: +m[2], y: +m[3], s: m[4] }));
const FONT_RULE = /#gstrip\.gphone \.axis-txt\{font-size:var\(--gfs,25px\)\}/;

test('width table: text is 10.5 px on screen (within 0.3 px) for a card from 266 px (320 phone) to 613 px (667 landscape)', () => {
  assert.match(CSS, FONT_RULE, 'v2.css has no #gstrip.gphone .axis-txt font rule from --gfs');
  for (const w of WIDTHS) {
    const { svg, api } = layout(w);
    api.apply(w);
    const f = Number(svg.vars['--gfs'].replace('px', ''));
    const px = f * w / 780;
    assert.ok(Math.abs(px - 10.5) <= 0.3 && px >= 10, 'card ' + w + ' px: ' + f + ' units = ' + px.toFixed(2) + ' px on screen');
    assert.equal(api.units(w), f);
  }
});

test('width table: the unit size is clamped to 12..32 and 700 px is the desktop frame', () => {
  const { api } = layout(266);
  assert.equal(api.units(100), 32);
  assert.equal(api.units(699), 12);
  const d = layout(1400);
  d.api.apply(1400);
  assert.equal(d.svg.html, staticFrame, 'a card of 1400 px keeps the static frame');
  const e = layout(700);
  e.api.apply(700);
  assert.equal(e.svg.html, staticFrame, '700 px is already desktop');
  const f = layout(699);
  f.api.apply(699);
  assert.notEqual(f.svg.html, staticFrame, '699 px is the phone layout');
});

test('phone: the frame is the phone frame, the viewBox grows, the plot bounds move', () => {
  for (const w of WIDTHS) {
    const { svg, api } = layout(w);
    api.apply(w);
    const st = api.state();
    assert.equal(st.gPhone, true);
    assert.ok(st.C_X0 > 34, 'the margin grows');
    assert.equal(st.GPLOT_BOT, st.GPANEL.temp.top + st.GPANEL.temp.h);
    assert.ok(+svg.attrs.viewBox.split(' ')[3] >= st.GPLOT_BOT + st.GTIME_DY, 'viewBox holds the time labels');
    assert.ok(svg.cls.has('gphone'));
    for (const id of ['gAxHi', 'gAxMid', 'gAxLo']) assert.ok(svg.html.includes('id="' + id + '"'), id + ' missing: renderGraph writes the axis values there');
  }
});

test('phone: at every width no two texts of the frame, and no label and time label, overlap (box = 0.6 x font per character wide, 1.27 x font high)', () => {
  for (const w of WIDTHS) {
    const { svg, api } = layout(w);
    api.apply(w);
    const st = api.state(), F = Number(svg.vars['--gfs'].replace('px', ''));
    const ts = texts(svg.html);
    // the time labels are drawn below the plot by renderGraphTime at GPLOT_BOT + GTIME_DY, centred on a tick (first tick >= C_X0 + 16)
    ts.push({ cls: 'time', x: st.C_X0 + 16, y: st.GPLOT_BOT + st.GTIME_DY, s: '15:40' });
    const box = (t) => {
      const bw = t.s.length * 0.6 * F, bh = 1.27 * F;
      const x0 = /yl/.test(t.cls) ? t.x - bw : (t.cls === 'time' ? t.x - bw / 2 : t.x);
      return { x0, x1: x0 + bw, y0: t.y - 0.99 * F, y1: t.y - 0.99 * F + bh };
    };
    for (let i = 0; i < ts.length; i++) {
      const a = box(ts[i]);
      if (/yl/.test(ts[i].cls)) assert.ok(a.x0 >= 0, w + ' px: label "' + ts[i].s + '" starts left of the viewBox');
      for (let j = i + 1; j < ts.length; j++) {
        const b = box(ts[j]);
        assert.ok(!(a.x0 < b.x1 && b.x0 < a.x1 && a.y0 < b.y1 && b.y0 < a.y1), w + ' px: "' + ts[i].s + '" overlaps "' + ts[j].s + '"');
      }
    }
    assert.ok(5 * 0.6 * F <= st.C_X0 - 4, w + ' px: the margin holds a 5 character label');
  }
});

test('phone: every time label stays inside the viewBox (right edge of the widest label "15:40" <= 780, left edge >= 0), for every window chip', () => {
  const WINS = [600000, 3600000, 14400000, 86400000, 604800000], now = Date.UTC(2026, 11, 3, 17, 10, 20);
  for (const w of WIDTHS) {
    const { svg, api } = layout(w);
    api.apply(w);
    const F = Number(svg.vars['--gfs'].replace('px', '')), half = 5 * 0.6 * F / 2;
    for (const win of WINS) for (const k of api.ticks(now - win, win)) {
      assert.ok(k.x + half <= 780, w + ' px, window ' + win / 60000 + ' min: label "' + k.label + '" at x ' + k.x.toFixed(1) + ' ends at ' + (k.x + half).toFixed(1) + ' > 780');
      assert.ok(k.x - half >= 0, w + ' px: label "' + k.label + '" starts left of the viewBox');
    }
  }
});

test('desktop: switching back restores the original frame markup and every desktop constant; the same width twice does nothing', () => {
  const { svg, api } = layout(1400);
  api.apply(1400);
  assert.equal(svg.html, staticFrame, 'desktop first call changes nothing');
  api.apply(321);
  api.apply(321);
  api.apply(1400);
  const st = api.state();
  assert.equal(svg.html, staticFrame, 'the desktop frame is restored byte for byte');
  assert.equal(st.C_X0, 34);
  assert.deepEqual(st.GPANEL, { flame: { top: 22, h: 18 }, dhw_on: { top: 54, h: 18 }, ch: { top: 86, h: 18 }, mod: { top: 120, h: 56 }, temp: { top: 192, h: 184 } });
  assert.equal(st.GPLOT_BOT, 376);
  assert.equal(st.GTIME_DY, 14);
  assert.equal(st.GLANE_H, 14);
  assert.equal(svg.attrs.viewBox, '0 0 780 398');
  assert.ok(!svg.cls.has('gphone'));
  assert.equal(svg.vars['--gfs'], undefined);
});

test('a hidden tab (width 0) keeps the layout it has', () => {
  const { svg, api } = layout(321);
  api.apply(321);
  const before = svg.html;
  api.apply(0);
  assert.equal(svg.html, before);
});

test('call sites: renderGraph applies the layout first, the lane step uses GLANE_H, time labels use GTIME_DY, the small charts keep 34', () => {
  const rg = fn('renderGraph');
  assert.ok(rg.indexOf('graphApplyLayout()') >= 0 && rg.indexOf('graphApplyLayout()') < rg.indexOf('gLastRender = Date.now()'), 'renderGraph calls graphApplyLayout() first');
  assert.match(rg, /graphPath\(c, kind, y, GLANE_Y\[k\], GLANE_H\)/);
  assert.match(fn('renderGraphTime'), /GPLOT_BOT \+ GTIME_DY/);
  assert.match(fn('drawPanelChart'), /var C_X0 = 34;/);
  assert.match(fn('graphPath'), /laneH \|\| 14/);
});
