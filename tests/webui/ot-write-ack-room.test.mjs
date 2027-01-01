// OpenTherm audit B8 and B9 (Robert 2026-12-25: "Hele voorstel").
// B8: MsgID 24 (room temperature) is a Write-Data message. The value in the boiler's Write-Ack has no meaning, and a boiler
//     that answers 50180000 made the page show 0.0 °C. MsgID 27 (outside temperature) can be read and written: the same for its Write-Ack.
// B9: MsgID 5 bit 4 is "Air pressure fault" (OpenTherm v4.2, 6.3). The page called it "Air Temperature".
//
// Runs the REAL f88() and applyFrame(), cut out of data/v2.js. Point OTGW_V2_JS at an older v2.js to see it red.
// Not covered: a real boiler, and the drawing in a browser.
//
// Run: node --test tests/webui/ot-write-ack-room.test.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const ROOT = path.join(path.dirname(fileURLToPath(import.meta.url)), '..', '..');
const SRC = fs.readFileSync(process.env.OTGW_V2_JS || path.join(ROOT, 'src', 'OTGW-firmware', 'data', 'v2.js'), 'utf8');

function page() {
  const a = SRC.indexOf('  function f88('), b = SRC.indexOf('  // Column offsets mirror parseLogLine');
  assert.ok(a > 0 && b > a, 'f88() and applyFrame() found');
  const clock = { now: 1000000 }, model = { room: null, outside: null, wxValid: false }, calls = { n: 0 };
  // TASK-3976: applyFrame() also keeps the own value of an overridden message; the two declarations come from the page itself.
  const OVR_VARS = (SRC.match(/^  var (?:busOwn|OVR_HOME) = [^\n]*$/gm) || []).join('\n') + '\n';
  const apply = new Function('model', 'Date', 'pushSample', 'scheduleRender', OVR_VARS + SRC.slice(a, b) + '\nreturn applyFrame;')(
    model, { now: () => clock.now }, () => { calls.n++; }, () => {});
  return { model, calls, frame: (raw) => { clock.now += 1000; apply(raw); return clock.now; } };
}

for (const [who, ack] of [['the boiler (B)', 'B50180000'], ['the gateway to the thermostat (A)', 'A50180000']]) {
  test('a Write-Ack of ' + who + ' does not change the room temperature or its time', () => {
    const p = page(), at = p.frame('T10181480');
    assert.equal(p.model.room, 20.5);
    const samples = p.calls.n;
    p.frame(ack);
    assert.equal(p.model.room, 20.5);
    assert.equal(p.model.roomAt, at);
    assert.equal(p.calls.n, samples, 'no new graph sample either');
  });
}

test('a Write-Ack alone gives no room temperature', () => {
  const p = page();
  p.frame('B50181480');
  assert.equal(p.model.room, null);
});

test('Write-Data of the thermostat and the changed value of the gateway (R) are shown', () => {
  const p = page();
  p.frame('T10181480'); assert.equal(p.model.room, 20.5);
  const at = p.frame('R10181380');
  assert.equal(p.model.room, 19.5); assert.equal(p.model.roomAt, at);
  p.frame('T1018FF80'); assert.equal(p.model.room, -0.5, 'below zero');
});

test('outside temperature (MsgID 27): a Write-Ack does not change it, the Read-Ack and Write-Data do', () => {
  const p = page();
  p.frame('B401B0480'); assert.equal(p.model.outside, 4.5, 'Read-Ack of the boiler');
  const samples = p.calls.n;
  p.frame('B501B0000'); p.frame('A501B0000');
  assert.equal(p.model.outside, 4.5); assert.equal(p.calls.n, samples, 'no new graph sample either');
  p.frame('T101B0580'); assert.equal(p.model.outside, 5.5, 'written by the thermostat');
  p.frame('R101BFF80'); assert.equal(p.model.outside, -0.5, 'written by the gateway, below zero');
  p.frame('T001B0000'); assert.equal(p.model.outside, -0.5, 'the question (Read-Data) carries no value');
  p.model.wxValid = true; p.frame('B401B0480'); assert.equal(p.model.outside, -0.5, 'a valid weather value goes first');
});

test('the fault flag of MsgID 5 bit 4 is called an air pressure fault, in every language', () => {
  assert.equal((SRC.match(/["']?airtemp["']?: ["']Air Pressure Fault["']/g) || []).length, 2, 'both places in v2.js');
  assert.ok(!/Air Temperature/.test(SRC), 'the old name is gone');
  const want = { nl: 'Luchtdrukstoring', de: 'Luftdruckstörung', it: 'Anomalia pressione aria', el: 'Σφάλμα πίεσης αέρα' };
  for (const l of Object.keys(want)) {
    const t = fs.readFileSync(path.join(ROOT, 'i18n', l + '.json'), 'utf8').match(/"airtemp": "([^"]*)"/);
    assert.equal(t && t[1], want[l], l);
  }
});
