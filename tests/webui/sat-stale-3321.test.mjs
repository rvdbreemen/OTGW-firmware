// TASK-3321: after a failed sat/status poll (503 'low heap', network error) the browser must not keep drawing the last
// good SAT room and SAT target as live data: the Monitor graph's 5 s slots (pushGraphSlot) and the room tile (roomFromSat)
// read sat.room / sat.target, which fetchSatStatus() only overwrites on a 200 (field capture 566 -> 577: the graph showed
// SAT room 18.3 / target 19.0 flat for hours while the unit regulated on 19.4 / 19.5).
//
// Runs the REAL fetchSatStatus(), pushGraphSlot(), graphRoomLost(), roomFromSat() and roomShown() cut out of data/v2.js
// and evaluated against stubs (a scripted fetch, a fake clock), the harness of graph-sat-room.test.mjs. The fresh-answer
// window is sat.okAt (time of the last 200) against SAT_STALE_MS. OTGW_V2_JS=<older v2.js> shows it red.
//
// Not covered: the drawn line and the tile in a browser (bench screenshot).
//
// Run: node --test tests/webui/sat-stale-3321.test.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.join(HERE, '..', '..');
const V2JS = process.env.OTGW_V2_JS || path.join(ROOT, 'src', 'OTGW-firmware', 'data', 'v2.js');
const SRC = fs.readFileSync(V2JS, 'utf8');

function extractFunction(src, name) {
  const start = src.indexOf('function ' + name + '(');
  if (start < 0) throw new Error(name + ' not found in ' + V2JS);
  let i = src.indexOf('{', start), depth = 0;
  for (; i < src.length; i++) {
    const c = src[i];
    if (c === "'" || c === '"' || c === '`') {
      for (i++; i < src.length && src[i] !== c; i++) if (src[i] === '\\') i++;
    } else if (c === '/' && src[i + 1] === '/') {
      i = src.indexOf('\n', i);
    } else if (c === '/' && src[i + 1] === '*') {
      i = src.indexOf('*/', i) + 1;
    } else if (c === '{') depth++;
    else if (c === '}' && --depth === 0) return src.slice(start, i + 1);
  }
  throw new Error('unbalanced braces in ' + name);
}

// TASK-3854: the sample store and the helpers of the slot recorder and the merge; absent in an older page.
const STORE = ['gStoreSlot', 'gStoreSet', 'gStoreSince', 'graphDropOld', 'graphFillEmpty', 'noteSensors', 'outsideFromSat', 'outsidePending']
  .filter((n) => SRC.includes('function ' + n + '(')).map((n) => extractFunction(SRC, n)).join('\n') + '\n';

function load() {
  const body =
    STORE + 'function graphBusSilent() { return false; } var gDallasAt = 0, wxAt = 0, gSens = null, gSensAt = {}, GBREAK_MS = 150000;\n' +
    'var clock = 0, fakeDate = { now: function () { return clock; } }, answers = [];\n' +
    'var model = { flow: 50, ret: 35, dhw: null, outside: 8, room: 20.1, roomAt: 0, roomSet: 19.0, chSet: 45,' +
    ' mod: 30, pressure: null, flame: false, ch: false, dhw_on: false };\n' +
    'var GSLOT = 5000, gHist = [], gDallas = null, gLastRender = 0, gTrimN = 0, GROOM_STALE_MS = 270000;\n' +
    'var sat = { source: 0, detected: 1, target: null, room: null, active: false, roomLost: false, tank: false, owns: null, roomSrc: null, okAt: 0 }, satEnabledLive = null;\n' +
    'var SAT_ROOM_SRC = { thermostat: 1 }, APIGW = "/api/", SAT_STALE_MS = ' + (SRC.match(/var SAT_STALE_MS = (\d+)/) || [0, 0])[1] + ';\n' +
    'var document = { hidden: false };\n' +
    'function fetch() { var a = answers.shift(); return Promise.resolve(a); }\n' +
    'function applyDialMode() {} function noteSatEnabled(e) { if (e !== undefined) satEnabledLive = !!e; } function applyApplianceToggle() {}\n' +
    'function activeDesign() { return "b"; } function renderA() {}\n' +
    'function scheduleRender() {} function isMonitorVisible() { return false; } function renderGraph() {} function renderHomeFrost() {}\n' +
    [extractFunction(SRC, 'fetchSatStatus'), extractFunction(SRC, 'graphRoomLost'), extractFunction(SRC, 'pushGraphSlot'),
     extractFunction(SRC, 'roomFromSat'), extractFunction(SRC, 'roomThermostat'), extractFunction(SRC, 'roomShown')]
      .concat(/function satFresh\(/.test(SRC) ? [extractFunction(SRC, 'satFresh')] : [])
      .join('\n').replace(/\bDate\.now\b/g, 'fakeDate.now') + '\n' +
    'return { sat: sat, model: model, setClock: function (t) { clock = t; }, gHist: function () { return gHist; },' +
    ' answer: function (a) { answers.push(a); }, poll: function () { fetchSatStatus(); return new Promise(function (r) { setTimeout(r, 20); }); },' +
    ' slot: function () { pushGraphSlot(); }, shown: function () { return roomShown(); }, fromSat: function () { return roomFromSat(); } };';
  return new Function(body)();
}

const BASE = 1_700_000_000_000 - (1_700_000_000_000 % 5000);
const OK = { ok: true, json: () => Promise.resolve({ enabled: true, active: true, room_temp: 19.4, target_temp: 19.5, room_temp_source: 'thermostat' }) };
const BUSY = { ok: false, status: 503, json: () => Promise.resolve({ error: { message: 'low heap' } }) };

test('a 200 answer feeds the live slot and the room tile (the baseline that must stay)', async () => {
  const h = load();
  h.setClock(BASE); h.answer(OK); await h.poll(); h.slot();
  assert.equal(h.gHist()[0].satRoom, 19.4); assert.equal(h.gHist()[0].satTarget, 19.5);
  assert.equal(h.fromSat(), true); assert.equal(h.shown(), 19.4);
});

test('a few seconds after a failed poll the last good values still show (no flicker on one busy answer)', async () => {
  const h = load();
  h.setClock(BASE); h.answer(OK); await h.poll();
  h.setClock(BASE + 35000); h.answer(BUSY); await h.poll(); h.slot();
  assert.equal(h.gHist()[0].satRoom, 19.4, 'one missed 30 s poll is not stale yet');
  assert.equal(h.fromSat(), true);
});

test('after a long run of failed polls the slots carry no SAT room and no SAT target, and the tile falls back to MsgID 24', async () => {
  const h = load();
  h.setClock(BASE); h.answer(OK); await h.poll(); h.slot();
  assert.equal(h.gHist()[0].satRoom, 19.4);
  for (let m = 1; m <= 20; m++) { h.setClock(BASE + m * 30000); h.answer(BUSY); await h.poll(); }   // ten minutes of 503
  h.setClock(BASE + 600000); h.slot();
  const last = h.gHist()[h.gHist().length - 1];
  assert.equal(last.satRoom, null, 'stale SAT room drawn as live (' + last.satRoom + ')');
  assert.equal(last.satTarget, null, 'stale SAT target drawn as live (' + last.satTarget + ')');
  assert.equal(h.fromSat(), false, 'the room tile still reads the stale SAT room');
  assert.equal(h.shown(), 20.1, 'the tile shows the thermostat room (MsgID 24) again');
});

test('a network error counts as a failed poll too, and the next 200 makes the values live again', async () => {
  const h = load();
  h.setClock(BASE); h.answer(OK); await h.poll();
  h.setClock(BASE + 600000); h.answer(Promise.reject(new Error('net'))); await h.poll(); h.slot();
  assert.equal(h.gHist()[0].satRoom, null);
  h.setClock(BASE + 605000); h.answer(OK); await h.poll(); h.slot();
  const last = h.gHist()[h.gHist().length - 1];
  assert.equal(last.satRoom, 19.4); assert.equal(h.fromSat(), true);
});
