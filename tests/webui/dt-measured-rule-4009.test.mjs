// TASK-4009: ΔT is made from the values of the boiler, also while Flow or Return shows an override (Flow 52.0°, Return 38.0°, ΔT 7.0°).
// The word "measured" next to ΔT says so, but only when it is true: the boiler itself gave the value that ΔT uses.
//
// Runs the REAL functions cut out of data/v2.js, no browser. Point OTGW_V2_JS at an older v2.js to see it red.
// The same on the real page, in all views: dt-measured-4009.test.mjs.
//
// Run: node --test tests/webui/dt-measured-rule-4009.test.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';

const ROOT = new URL('../../', import.meta.url);
const SRC = fs.readFileSync(process.env.OTGW_V2_JS || new URL('src/OTGW-firmware/data/v2.js', ROOT), 'utf8').replace(/\r\n/g, '\n');
// a function of the page (two spaces of indent), from its first line to its closing brace
function fn(name) {
  const m = SRC.match(new RegExp('^  function ' + name + '\\([^]*?(?:^  \\}$|\\}$(?=\\n  (?:function|var|//)))', 'm'));
  assert.ok(m, name + '() is not in v2.js');
  return m[0];
}
function line(re) { const m = SRC.match(re); assert.ok(m, re + ' is not in v2.js'); return m[0]; }
const ENGLISH = line(/^ +"ovr_measured": "([^"]*)",$/m).match(/: "([^"]*)"/)[1];

// The word and the value of ΔT after these frames and with these rows; an older page has no dtOwnWord() and shows no word.
function dt(frames, tiles, { text = ENGLISH, later = 0 } = {}) {
  return new Function('frames', 'ovrTiles', 'TEXT', 'later', `var clock = 1000000000, Date = { now: function () { return clock; } };
    var model = { flow: null, ret: null, dhw: null, outside: null, room: null, roomSet: null, chSet: null, mod: null, pressure: null, wxValid: false };
    function pushSample() {} function scheduleRender() {} function outsidePending() { return false; } function outsideFromSat() { return false; } function roomDiffers() { return false; }
    function t(k, p) { return k === 'home.ovr_measured' ? TEXT.replace('{{value}}', p.value) : 'wrong key ' + k; }
    ${line(/^  var busOwn[^\n]*$/m)}\n${line(/^  var OVR_HOME = \{[^]*?\};/m)}\n${line(/^  var OVR_OWN = [^\n]*$/m)}
    ${['f88', 'applyFrame', 'ovrOn', 'ovrActive'].map(fn).join('\n')}
    ${SRC.includes('function dtOwnWord(') ? fn('dtOwnWord') : "var dtOwnWord = function () { return ''; };"}
    frames.forEach(function (f) { clock += 100; applyFrame(f); }); clock += later;
    return [dtOwnWord(), model.flow === null || model.ret === null ? null : +(model.flow - model.ret).toFixed(1)];`)(frames, tiles, text, later);
}
const FLOW45 = ['T00190000', 'B40192D00'], RET38 = ['T001C0000', 'B401C2600'], GATEWAY52 = ['T00190000', 'AC0193400'];
const over = (id, value, active = true) => ({ id, side: 'answer', value, active });

test('an override on Flow, on Return or on both: the word, and ΔT stays the difference of the measured values', () => {
  const both = [...FLOW45, ...RET38];
  assert.deepEqual(dt(both, { flow: over(25, 52) }), ['measured', 7]);
  assert.deepEqual(dt(both, { ret: over(28, 30) }), ['measured', 7]);
  assert.deepEqual(dt(both, { flow: over(25, 52), ret: over(28, 30) }), ['measured', 7]);
  assert.deepEqual(dt(both, { flow: over(25, 45) }), ['measured', 7], 'an override that is equal to the own value');
  assert.deepEqual(dt([...FLOW45, 'AC0193400', ...RET38], { flow: over(25, 52) }), ['measured', 7], 'the gateway answers after the boiler');
});

test('no override on Flow or Return, or one that is only last seen: no word', () => {
  const both = [...FLOW45, ...RET38];
  assert.deepEqual(dt(both, {}), ['', 7]);
  assert.deepEqual(dt(both, { outside: over(27, 19.7), dhw: over(26, 60) }), ['', 7]);
  assert.deepEqual(dt(both, { flow: over(25, 52, false) }), ['', 7]);
});

test('the boiler did not give the value that ΔT uses: no word', () => {
  assert.deepEqual(dt([...GATEWAY52, ...RET38], { flow: over(25, 52) }), ['', 14], 'the boiler never answered');
  assert.deepEqual(dt([...GATEWAY52, ...RET38], { flow: over(25, 52), ret: over(28, 30) }), ['', 14], 'it answered only one of the two');
  assert.deepEqual(dt([...FLOW45, ...RET38, ...GATEWAY52], { flow: over(25, 52) }), ['', 14], 'it answered, and later only the gateway did');
  assert.deepEqual(dt([...FLOW45, ...RET38], { flow: over(25, 52) }, { later: 601000 }), ['', 7], 'more than 10 minutes ago');
  assert.deepEqual(dt([...FLOW45, ...RET38], { flow: over(25, 52) }, { later: 590000 }), ['measured', 7], 'less than 10 minutes ago');
});

test('without ΔT there is no word', () => {
  assert.deepEqual(dt(FLOW45, { flow: over(25, 52) }), ['', null]);
});

test('every language: one word or two, without a placeholder, a colon or a space at the end', () => {
  const langs = JSON.parse(fs.readFileSync(new URL('i18n/packs.json', ROOT), 'utf8')).remote;
  assert.ok(langs.length >= 20, 'the packs were read: ' + langs.length);
  for (const l of langs) {
    const text = JSON.parse(fs.readFileSync(new URL(`i18n/${l}.json`, ROOT), 'utf8')).home.ovr_measured;
    const [word] = dt([...FLOW45, ...RET38], { flow: over(25, 52) }, { text });
    assert.match(String(word), /^[^\s:{}][^:{}]*[^\s:{}]$/, l);
    assert.ok(text.startsWith(word), l);
  }
});

test('System view: a screen reader does not get the word alone, because the drawing hides ΔT from it', () => {
  const html = fs.readFileSync(new URL('src/OTGW-firmware/data/v2.html', ROOT), 'utf8');
  const tag = (id) => (html.match(new RegExp('<span[^>]*id="' + id + '"[^>]*>')) || [''])[0];
  assert.match(tag('aDtOwn'), / aria-hidden="true"/);
  assert.ok(tag('bDtOwn') && !/aria-hidden/.test(tag('bDtOwn')), 'At a glance: ΔT is text there, so the word is read with it');
});
