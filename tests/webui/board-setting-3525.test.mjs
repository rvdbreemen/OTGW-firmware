// TASK-3525 (ADR-357 items 1 and 5): the Hardware board setting.
//  - Settings > System shows "Hardware board" with five options in the ADR-357 order: Auto-detect (0),
//    Original OTGW (LOLIN S3 Mini) (1), Original OTGW (LOLIN S3 Mini Pro) (3), OTGW32 (2), DIYLESS shields on LOLIN S3 Mini (4).
//    The values keep their meaning; only labels and order are new.
//  - A note under the row when the board is ambiguous for auto-detect: boardmode 0, no PIC (device/info
//    otcommandinterface not PIC) and a LOLIN module by eFuse (device/info module_kind 'flash-psram', TASK-3529).
//    No note on an OTGW32 module, on a PIC board, or once a board is chosen; no note while module_kind is unknown.
//
// Drives the REAL v2.html/v2.js in headless Chrome against a fake device. OTGW_DATA_DIR=<older data dir> shows it red.
// OTGW_SHOT=<prefix> saves screenshots (synthetic data).
//
// Run: node --test tests/webui/board-setting-3525.test.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { startPage, CHROME, sleep } from './lib/page-harness.mjs';

const skip = !CHROME && 'no Chrome';
const S = (value, maxlen = 30) => ({ value, type: 's', maxlen });

function fakeDevice({ boardmode = 0, pic = false, moduleKind } = {}) {
  const settings = { hostname: S('otgw'), boardmode: { value: boardmode, type: 'i', min: 0, max: 4 } };
  const device = { hostname: 'otgw', otdirectavailable: !pic, otcommandinterface: pic ? 'PIC' : 'OT-Direct' };
  if (moduleKind !== undefined) device.module_kind = moduleKind;
  const health = { otcommandinterface: pic ? 'PIC' : 'OT-Direct', otgwconnected: true, wifirssi: -60 };
  return (method, p) => {
    if (p.endsWith('/v2/settings')) return method === 'POST' ? { status: 'ok' } : settings;
    if (p.endsWith('/v2/device/info')) return { device };
    if (p.endsWith('/v2/health')) return { health };
    if (p.endsWith('/v2/otdirect/status')) return { otdirect_status: { mode: 'gateway' } };
    if (p.endsWith('/v2/otdirect/overrides')) return { overrides: [] };
    return undefined;
  };
}

async function look(opts, shotName) {
  const h = await startPage({ api: fakeDevice(opts) });
  try {
    assert.ok(await h.until(`!!document.querySelector('.connsum')`, 40000), 'v2.js started');
    await sleep(1500);   // the device answer (applyPicTabGate) and the first settings render
    await h.evalJs(`document.querySelector('button.seg[data-page="settings"]').click()`);
    assert.ok(await h.until(`document.querySelectorAll('#setRail .rail-item').length > 0`, 40000), 'settings rail built');
    await h.evalJs(`(function(){ var r = document.querySelector('#setRail .rail-item[data-cat="system"]'); if (r) r.click(); })()`);
    await sleep(500);
    const r = await h.evalJs(`(function(){
      var row = document.querySelector('.srow[data-key="boardmode"]');
      var sel = row && row.querySelector('select');
      var opts = sel ? [].map.call(sel.options, function (o) { return [o.value, o.textContent.trim()]; }) : null;
      var note = document.querySelector('#setCols .board-banner');
      return { row: row ? row.textContent : null, opts: opts, note: note ? note.textContent : null };
    })()`);
    if (process.env.OTGW_SHOT && shotName) await h.shot(process.env.OTGW_SHOT + '-' + shotName + '.png');
    assert.deepEqual(h.exceptions, []);
    return r;
  } finally { await h.close(); }
}

const OPTIONS = [
  ['0', 'Auto-detect'],
  ['1', 'Original OTGW (LOLIN S3 Mini)'],
  ['3', 'Original OTGW (LOLIN S3 Mini Pro)'],
  ['2', 'OTGW32'],
  ['4', 'DIYLESS shields on LOLIN S3 Mini'],
];

test('Hardware board: label and the five options in the ADR-357 order', { skip }, async () => {
  const r = await look({ boardmode: 0, moduleKind: 'flash' }, 'otgw32');
  assert.ok(r.row && r.row.includes('Hardware board'), 'row label: ' + r.row);
  assert.deepEqual(r.opts, OPTIONS);
  assert.equal(r.note, null, 'no note on an OTGW32 module');
});

test('Auto, LOLIN module, no PIC: the note names both possibilities', { skip }, async () => {
  const r = await look({ boardmode: 0, moduleKind: 'flash-psram' }, 'lolin-nopic');
  assert.ok(r.note, 'note shown');
  assert.match(r.note, /LOLIN S3 Mini/);
  assert.match(r.note, /PIC does not respond/);
  assert.match(r.note, /DIYLESS/);
});

test('no note on a PIC board, with a chosen board, or with an unknown module', { skip }, async () => {
  assert.equal((await look({ boardmode: 0, pic: true, moduleKind: 'flash-psram' })).note, null, 'PIC board');
  assert.equal((await look({ boardmode: 4, moduleKind: 'flash-psram' }, 'diyless')).note, null, 'DIYLESS chosen');
  assert.equal((await look({ boardmode: 0 })).note, null, 'older firmware without module_kind');
});
