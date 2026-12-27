// TASK-3779 criterion 2, ADR-383 point 6: the SAT card says why SAT cannot regulate when the thermostat never asks for the
// flow temperature and leaves the gateway no room to ask.
//
// Host test, no browser: it runs the REAL statement and the REAL satRenderMessages() out of v2.js on a small document.
// Shown with SAT on, flow_temp_missing AND pm25_no_slot. With flow_temp_missing alone the boiler gives no valid value, and
// this text would be wrong. On a PIC board pm25_no_slot also stands for "there was a slot, but SAT's last question got no answer"
// (pm25_last_unanswered); then the thermostat is not the reason, so nothing shows (ADR-383, Must 4).
//
// Run: node --test tests/webui/sat-flow-no-slot-3779.test.mjs
// OTGW_DATA_DIR=<dir> reads another data dir (old-vs-fix runs).
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const ROOT = path.join(path.dirname(fileURLToPath(import.meta.url)), '..', '..');
const DATA = process.env.OTGW_DATA_DIR || path.join(ROOT, 'src', 'OTGW-firmware', 'data');
const js = fs.readFileSync(path.join(DATA, 'v2.js'), 'utf8').replace(/\r\n/g, '\n');
const html = fs.readFileSync(path.join(DATA, 'v2.html'), 'utf8');

function cut(start) {
  const from = js.indexOf(start);
  assert.ok(from > 0, start + ' is in v2.js');
  let depth = 0;
  for (let i = js.indexOf('{', from); i < js.length; i++) {
    if (js[i] === '{') depth++;
    if (js[i] === '}' && --depth === 0) return js.slice(from, i + 1);
  }
  throw new Error(start + ' has no end');
}

function show(enabled, d) {
  const line = js.split('\n').find((l) => l.includes("getElementById('satFlowNoSlot')")) || '';
  const els = {};
  const doc = {
    getElementById: (id) => (els[id] = els[id] || { hidden: true, setAttribute() {}, appendChild() {} }),
    createElement: () => ({}),
  };
  new Function('document', 'enabled', 'd', 't', 'txt', 'satWhyReasons', 'satMsgUserOpen',
    line + '\n' + cut('function satRenderMessages(') + '\nsatRenderMessages(d, enabled);')(
    doc, enabled, d, (k, v) => k + (v ? v.count : ''), () => {}, () => [], false);
  return { line: !doc.getElementById('satFlowNoSlot').hidden, panel: !els.satMsgs.hidden, button: !els.satMsgBtn.hidden };
}

test('the line shows, and opens the panel, only when all three hold', () => {
  for (const enabled of [true, false]) for (const missing of [true, false]) for (const noSlot of [true, false]) {
    const want = enabled && missing && noSlot;
    assert.deepEqual(show(enabled, { flow_temp_missing: missing, pm25_no_slot: noSlot }), { line: want, panel: want, button: want },
      `SAT on ${enabled}, flow_temp_missing ${missing}, pm25_no_slot ${noSlot}`);
  }
});

test('no line when there was a slot and only the answer stayed away', () => {
  const d = { flow_temp_missing: true, pm25_no_slot: true, pm25_last_unanswered: true };
  assert.deepEqual(show(true, d), { line: false, panel: false, button: false });
  assert.equal(show(true, { ...d, pm25_last_unanswered: false }).line, true);
});

test('an older firmware without the two fields shows nothing', () => {
  assert.deepEqual(show(true, {}), { line: false, panel: false, button: false });
});

test('the text is the one of ADR-383, and every language has its own', () => {
  const en = 'This thermostat never asks for the flow temperature and leaves the gateway no room to ask, so SAT cannot regulate here.';
  assert.ok(html.includes('data-i18n="h_mon.sat_flow_no_slot">' + en + '<'), 'v2.html');
  assert.ok(js.includes('"sat_flow_no_slot": "' + en + '"'), 'v2.js');
  const seen = new Set([en]);
  for (const lang of ['nl', 'de', 'el', 'it']) {
    const text = JSON.parse(fs.readFileSync(path.join(ROOT, 'i18n', lang + '.json'), 'utf8')).h_mon.sat_flow_no_slot;
    assert.ok(text && !seen.has(text), lang);
    seen.add(text);
  }
});
