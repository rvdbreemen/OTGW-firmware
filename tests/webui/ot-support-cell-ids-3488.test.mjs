// TASK-3488: Monitor > OT support shows the msgID on every cell, always.
// Before: renderSupport() wrote the id into each cell, but .mcellq had color:transparent, so only :hover and the pinned cell showed it.
//   S1  every cell state (both, thermostat only, boiler only, not supported, never seen) shows its id in a colour that reaches
//       4.5:1 against the cell fill, in the light and in the dark theme
//   S2  every one of the 128 ids is shown as its own number and fits its cell at 375 px (three-digit ids are not clipped)
//   S3  the pinned cell keeps its outline (the selection ring is not lost)
//   S4  TASK-3624: at 320, 375, 720, 900 and 1280 px every id is at least 11 px and its text stays inside its cell
//
// Real v2.html/v2.js/v2.css in headless Chrome against a fake device (synthetic support map, no real unit data).
//
// Run: node --test tests/webui/ot-support-cell-ids-3488.test.mjs
// Old-vs-fix: OTGW_DATA_DIR=<an older copy of data/> shows S1 and S2 red on the old v2.css (transparent id).
import { test } from 'node:test';
import assert from 'node:assert/strict';
import path from 'node:path';
import { startPage, CHROME } from './lib/page-harness.mjs';

const skip = !CHROME && 'no Chrome';
const OPEN = [];
async function closeAll() { for (const h of OPEN.splice(0)) { try { await h.close(); } catch { /* already closed */ } } }
function T(name, fn) {
  test(name, { skip, timeout: 170000 }, async () => {
    let to;
    try { await Promise.race([fn(), new Promise((_, rej) => { to = setTimeout(() => rej(new Error('hard limit: test took over 150 s')), 150000); })]); }
    finally { clearTimeout(to); await closeAll(); }
  });
}

// synthetic support map: one id per state, with two three-digit ids in the grid; every other id was never seen
const ROWS = [
  { id: 5, tsR: 1, blAR: 1 },     // both
  { id: 9, tsR: 1 },              // thermostat only
  { id: 17, blAR: 1 },            // boiler only
  { id: 100, tsR: 1, blAR: 1 },   // both, three digits
  { id: 126, blUR: 1 },           // not supported by the boiler, three digits
  { id: 127, blAR: 1 },           // boiler only, three digits
];
const api = (m, p) => {
  if (p.endsWith('/v2/otgw/ot-support')) return { msgids: ROWS };
  if (p.endsWith('/v2/settings')) return { settings: { hostname: { value: 'otgw', type: 's' }, ui_onboarded: { value: 'true', type: 'b' }, sat_onboarded: { value: 'true', type: 'b' }, updatecheck: { value: 'false', type: 'b' }, updatecheckasked: { value: 'true', type: 'b' } } };
  return undefined;
};
async function open(width) {
  const h = await startPage({ api, width, height: 1400 });
  OPEN.push(h);
  assert.ok(await h.until(`!!document.querySelector('.connsum')`, 60000), 'v2.js started');
  await h.evalJs(`document.querySelector('.seg[data-page="monitor"]').click()`);
  await h.evalJs(`document.querySelector('#page-monitor .subtab[data-tab="msupport"]').click()`);
  assert.ok(await h.until(`document.querySelectorAll('#supMatrix .mcellq').length === 128 && !!document.querySelector('#supMatrix .mcellq.unsup')`, 15000), 'the grid shows all states');
  return h;
}

// WCAG relative luminance and contrast of two css rgb()/rgba() strings
const CONTRAST_FN = `function lum(c){var m=c.match(/[\\d.]+/g).map(Number);var a=m.slice(0,3).map(function(v){v/=255;return v<=0.03928?v/12.92:Math.pow((v+0.055)/1.055,2.4)});return 0.2126*a[0]+0.7152*a[1]+0.0722*a[2]}
function cr(f,b){var x=lum(f),y=lum(b);return (Math.max(x,y)+0.05)/(Math.min(x,y)+0.05)}`;

for (const theme of ['light', 'dark']) {
  T(`S1 ${theme}: the id is readable on every cell state (4.5:1)`, async () => {
    const h = await open(1280);
    await h.evalJs(`document.documentElement.setAttribute('data-theme','${theme}')`);
    const r = JSON.parse(await h.evalJs(`(function(){ ${CONTRAST_FN}
      var out = {}, grid = document.getElementById('supMatrix');
      [['both','.both'],['tonly','.tonly'],['bonly','.bonly'],['unsup','.unsup'],['off',':not(.both):not(.tonly):not(.bonly):not(.unsup)']].forEach(function (s) {
        var cell = grid.querySelector('.mcellq' + s[1] + ':not(.sel)') || grid.querySelector('.mcellq' + s[1]);
        var cs = getComputedStyle(cell);
        out[s[0]] = { id: cell.textContent, color: cs.color, bg: cs.backgroundColor, ratio: Math.round(cr(cs.color, cs.backgroundColor) * 100) / 100 };
      });
      return JSON.stringify(out); })()`));
    for (const [state, v] of Object.entries(r)) {
      assert.ok(!/rgba\(\s*\d+,\s*\d+,\s*\d+,\s*0\s*\)|transparent/.test(v.color), `${state}: the id colour is not transparent (${v.color})`);
      assert.ok(v.ratio >= 4.5, `${state} ${theme}: contrast ${v.ratio} (${v.color} on ${v.bg}) is below 4.5`);
    }
  });
}

T('S2 375 px: every id is its own number and fits its cell', async () => {
  const h = await open(375);
  const r = JSON.parse(await h.evalJs(`(function(){
    var cells = document.querySelectorAll('#supMatrix .mcellq'), bad = [], wrong = [];
    for (var i = 0; i < cells.length; i++) {
      var c = cells[i], cs = getComputedStyle(c);
      if (c.textContent !== String(i)) wrong.push(i);
      if (c.scrollWidth > c.clientWidth || c.scrollHeight > c.clientHeight || parseFloat(cs.fontSize) < 6) bad.push(i + ':' + c.scrollWidth + '>' + c.clientWidth + ',fs' + cs.fontSize);
    }
    return JSON.stringify({ n: cells.length, wrong: wrong, clipped: bad, cellW: Math.round(cells[0].getBoundingClientRect().width * 10) / 10, fs: getComputedStyle(cells[100]).fontSize }); })()`));
  assert.equal(r.n, 128);
  assert.deepEqual(r.wrong, [], 'each cell shows its own id');
  assert.deepEqual(r.clipped, [], `no id is clipped at 375 px (cell ${r.cellW}px, font ${r.fs})`);
});

T('S3 the pinned cell keeps its selection ring', async () => {
  const h = await open(1280);
  await h.evalJs(`document.querySelector('#supMatrix .mcellq[data-id="100"]').click()`);
  assert.ok(await h.until(`document.querySelector('#supMatrix .mcellq.sel') && document.querySelector('#supMatrix .mcellq.sel').dataset.id === '100'`, 5000));
  const o = await h.evalJs(`getComputedStyle(document.querySelector('#supMatrix .mcellq.sel')).outlineStyle + '|' + getComputedStyle(document.querySelector('#supMatrix .mcellq.sel')).outlineWidth`);
  assert.equal(o, 'solid|3px');
});

// TASK-3624: 11 px is the smallest readable size. The text is measured with a Range: a centred text that is too wide sticks out on
// both sides, and scrollWidth only counts the right side. 320 px is the narrowest phone; 720 and 900 px have the narrowest cells of
// the 16-column layout, without and with the detail panel beside it.
for (const width of [320, 375, 720, 900, 1280]) {
  T(`S4 ${width} px: every id is at least 11 px and stays inside its cell`, async () => {
    const h = await open(width);
    const r = JSON.parse(await h.evalJs(`(function () {
      var cells = document.querySelectorAll('#supMatrix .mcellq'), out = [], textW = 0;
      for (var i = 0; i < cells.length; i++) {
        var g = document.createRange(); g.selectNodeContents(cells[i]);
        var t = g.getBoundingClientRect(), c = cells[i].getBoundingClientRect();
        textW = Math.max(textW, t.width);
        if (t.left < c.left + 1 || t.right > c.right - 1 || t.top < c.top || t.bottom > c.bottom) out.push(i + ': text ' + t.width.toFixed(1) + ' in cell ' + c.width.toFixed(1));
      }
      return JSON.stringify({ out: out, fs: parseFloat(getComputedStyle(cells[100]).fontSize), cell: cells[100].getBoundingClientRect().width, textW: textW,
        page: document.documentElement.scrollWidth <= document.documentElement.clientWidth }); })()`));
    console.log(`# ${width} px: id ${r.fs} px, widest id ${r.textW.toFixed(1)} px, cell ${r.cell.toFixed(1)} px`);
    if (process.env.OTGW_SHOT_DIR) {
      await h.evalJs(`document.getElementById('supMatrix').scrollIntoView({ block: 'start' })`);
      await h.shot(path.join(process.env.OTGW_SHOT_DIR, `matrix-${width}.png`));
    }
    assert.deepEqual(r.out, [], 'no id leaves its cell');
    assert.ok(r.fs >= 11, `the id is ${r.fs} px`);
    assert.ok(r.page, 'the page does not scroll sideways');
  });
}
