// TASK-4018: while SAT is on, the Outside tile shows the outside temperature that SAT uses (TASK-3917). An OT= override (MsgID 27)
// replaced it, also when SAT used another value (a value sent over MQTT or REST wins from the bus). The override now has its label on
// the tile only when it is the value that SAT uses: SAT takes the OT= value from the bus when nothing better is there. sat/status does
// not name the source, so the page compares the two values, with room for a sensor on the gateway that moves between two requests.
//
// Runs the REAL functions cut out of data/v2.js, no browser. Point OTGW_V2_JS at an older v2.js to see it red.
// The same on the real page: override-outside-sat-4018.test.mjs.
//
// Run: node --test tests/webui/override-outside-sat-rule-4018.test.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';

const V2JS = process.env.OTGW_V2_JS || new URL('../../src/OTGW-firmware/data/v2.js', import.meta.url);
const SRC = fs.readFileSync(V2JS, 'utf8').replace(/\r\n/g, '\n');
// a function of the page (two spaces of indent), from its first line to its closing brace
function fn(name) {
  const m = SRC.match(new RegExp('^  function ' + name + '\\([^]*?(?:^  \\}$|\\}$(?=\\n  (?:function|var|//)))', 'm'));
  assert.ok(m, name + '() is not in v2.js');
  return m[0];
}
const STALE = Number((SRC.match(/\bSAT_STALE_MS = (\d+)/) || [])[1]);   // how long an answer of SAT counts
// What the tile shows: [value, is there a line of the override, is the override active there]. The bus gave 7.2.
function tile({ sat, row, wx = false }) {
  return new Function('sat', 'model', 'ovrTiles', `var SAT_STALE_MS = ${STALE}; function roomDiffers() { return false; }
    ${['satFresh', 'outsideFromSat', 'outsidePending', 'outsideShown', 'ovrOn', 'ovrActive', 'ovrVal'].map(fn).join('\n')}
    return [ovrVal('outside', outsideShown()), !!ovrOn('outside'), ovrActive('outside')];`)(
    { okAt: Date.now(), asked: true, owns: false, outsideKnown: true, outside: null, outsideWx: false, ...sat }, { outside: 7.2, wxValid: wx }, row ? { outside: row } : {});
}
const ovr = (value, active = true) => ({ id: 27, side: 'answer', value, active });

test('SAT uses another value than the override: its own value, no label', () => {
  assert.deepEqual(tile({ sat: { owns: true, outside: 3.2 }, row: ovr(19.7) }), [3.2, false, false]);
  assert.deepEqual(tile({ sat: { owns: true, outside: 19.4 }, row: ovr(19.7) }), [19.4, false, false], '0.3 apart');
});

test('SAT has no valid value: no value, and not the override', () => {
  assert.deepEqual(tile({ sat: { owns: true, outside: null }, row: ovr(19.7) }), [null, false, false]);
  assert.deepEqual(tile({ sat: { owns: true, outside: null }, row: ovr(0) }), [null, false, false], 'no value is not 0 degrees');
});

test('SAT uses the override itself: the value with the label', () => {
  // 0x13B3 is 19.69921875 in sat/status; the override list gives two decimals
  const got = tile({ sat: { owns: true, outside: 19.69921875 }, row: ovr(19.7) });
  assert.deepEqual([got[0].toFixed(1), got[1], got[2]], ['19.7', true, true]);
  assert.deepEqual(tile({ sat: { owns: true, outside: 0 }, row: ovr(0) }), [0, true, true], 'zero degrees is a value');
});

test('a sensor on the gateway moves, and sat/status is older than the list: the label stays', () => {
  assert.deepEqual(tile({ sat: { owns: true, outside: 7.19 }, row: ovr(7.25) }), [7.25, true, true]);
});

test('SAT uses the weather value: no label, also when it is the same number', () => {
  assert.deepEqual(tile({ sat: { owns: true, outside: 19.7, outsideWx: true }, row: ovr(19.7) }), [19.7, false, false]);
});

test('an override that is only last seen is not put next to the value of SAT', () => {
  assert.deepEqual(tile({ sat: { owns: true, outside: 3.2 }, row: ovr(19.7, false) }), [3.2, false, false]);
  assert.deepEqual(tile({ sat: { owns: true, outside: 19.7 }, row: ovr(19.7, false) }), [19.7, true, false], 'unless SAT still uses it, up to one hour');
});

test('an override without a known number does not claim the value of SAT', () => {
  assert.deepEqual(tile({ sat: { owns: true, outside: 0 }, row: ovr(null) }), [0, false, false]);
});

test('an answer of SAT that is not old yet still counts', () => {
  assert.ok(STALE >= 60000, 'the limit was read: ' + STALE);
  assert.deepEqual(tile({ sat: { owns: true, outside: 3.2, okAt: Date.now() - STALE + 10000 }, row: ovr(19.7) }), [3.2, false, false]);
});

test('SAT off, an old answer of SAT, or a firmware without the outside fields: as before', () => {
  for (const sat of [{ outside: 3.2 }, { owns: true, outsideKnown: false }, { owns: true, outside: 3.2, okAt: Date.now() - STALE - 10000 }]) {
    assert.deepEqual(tile({ sat, row: ovr(19.7) }), [19.7, true, true]);
    assert.deepEqual(tile({ sat, row: ovr(19.7, false) }), [7.2, true, false], 'last seen');
    assert.deepEqual(tile({ sat }), [7.2, false, false]);
    assert.deepEqual(tile({ sat, row: ovr(19.7), wx: true }), [7.2, false, false], 'the weather value');
  }
  assert.deepEqual(tile({ sat: { owns: null, asked: false, okAt: 0 }, row: ovr(19.7) }), [null, false, false], 'before the first answer');
});
