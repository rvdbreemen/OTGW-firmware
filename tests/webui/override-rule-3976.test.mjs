// TASK-3976: which rows of the override list count as an override, which tile they belong to, and which value is the
// thermostat's or the boiler's own. The gateway's answer (A) came after the boiler's (B) and replaced it on the Outside tile
// and in the graph, so an override was shown as a measured value.
//
// Runs the REAL functions cut out of data/v2.js, no browser. Point OTGW_V2_JS at an older v2.js to see it red.
//
// Run: node --test tests/webui/override-rule-3976.test.mjs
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
function line(re) { const m = SRC.match(re); assert.ok(m, re + ' is not in v2.js'); return m[0]; }

function bus() {
  const own = SRC.includes('var busOwn') ? line(/^  var busOwn[^\n]*$/m) + '\n' + line(/^  var OVR_HOME = \{[^]*?\};/m) : 'var busOwn = {};';
  return new Function(`var model = { flow: null, ret: null, dhw: null, outside: null, room: null, roomSet: null, chSet: null, mod: null, pressure: null, wxValid: false };
    function pushSample() {} function scheduleRender() {}
    ${own}\n${fn('f88')}\n${fn('applyFrame')}
    return { model, own: function (id) { return busOwn[id] ? busOwn[id].v : undefined; }, frames: function () { [].forEach.call(arguments, applyFrame); } };`)();
}
function rule() {
  return new Function(`${line(/^  var OVR_ACTIVE_S = \d+;/m)}\n${line(/^  var OVR_HOME = \{[^]*?\};/m)}\n${line(/^  var OVR_ZERO_IS_NONE = [^\n]*;/m)}
    var OTMSG = []; OTMSG[27] = OTMSG[9] = { type: 'f8.8' }; OTMSG[2] = { type: 'flag8/u8' };
    function t(k) { return k; }
    ${fn('f88')}\n${fn('otdHex')}\n${fn('normPicOvr')}\n${fn('normOtdOvr')}\n${fn('ovrView')}\n${fn('ovrHome')}
    return { pic: normPicOvr, otd: normOtdOvr, view: ovrView, home: ovrHome, limit: OVR_ACTIVE_S };`)();
}
const row = (id, kind, value, age_s = 5) => ({ id, label: 'L' + id, friendly: 'Name ' + id, kind, value, age_s });
const NOW = 1000000;
const view = (r, rows, now = NOW, satOwns = false) => r.view(r.pic({ overrides: rows }, NOW), now, satOwns);

// 7.2 = 0x0733, 19.7 = 0x13B3
test('the answer of the gateway (A) after the answer of the boiler (B) leaves the measured outside temperature alone', () => {
  const b = bus();
  b.frames('T001B0000', 'B401B0733', 'AC01B13B3');
  assert.equal(b.model.outside.toFixed(1), '7.2');
});

test('the same for flow, DHW, return, modulation and pressure', () => {
  for (const [id, field] of [[25, 'flow'], [26, 'dhw'], [28, 'ret'], [17, 'mod'], [18, 'pressure']]) {
    const b = bus(), h = id.toString(16).padStart(2, '0').toUpperCase();
    b.frames(`T00${h}0000`, `B40${h}2800`, `AC0${h}3C00`);
    assert.equal(b.model[field], 40, field);
  }
});

test('an A without a B of its own still counts, and so does the next A after another MsgID', () => {
  const b = bus();
  b.frames('T001B0000', 'AC01B13B3');
  assert.equal(b.model.outside.toFixed(1), '19.7', 'no B at all');
  b.frames('B40190000', 'T001B0000', 'AC01B0733');
  assert.equal(b.model.outside.toFixed(1), '7.2', 'the B was for MsgID 25');
});

test('the own value comes from the boiler or the thermostat, never from the gateway', () => {
  const b = bus();
  b.frames('T90101400', 'R90101800');   // MsgID 16: asks 20, the gateway sends 24
  assert.equal(b.own(16), 20);
  b.frames('T801B0000', 'R901B13B3', 'BD01B13B3', 'AC01B13B3');                // OT=19.7: a write to the boiler, its Write-Ack is no measurement
  assert.equal(b.own(27), undefined);
  b.frames('B401B0733', 'AC01B13B3');
  assert.equal(b.own(27).toFixed(1), '7.2');
});

// TASK-4013: 'Boiler gets 35.00 %' on the panel and Statistics, which both take this text from ovrMeta(). The table of units is the real one.
test('a percentage and a temperature are written as on Home, other units keep two decimals', () => {
  const meta = new Function(`${line(/^  var OVR_HOME = \{[^]*?\};/m)}\n${line(/^  var OTMSG = \[[^]*?^  \];/m)}
    function t(k, p) { return k + ' ' + p.value; } function ovrOwnText() { return ''; }
    ${fn('fmt')}\n${fn('ovrFmt')}\n${fn('ovrMeta')}
    return function (id, value, side) { return ovrMeta({ id: id, value: value, side: side || 'substituted', active: true, age: null }); };`)();
  assert.equal(meta(14, 35), 'settings.ovr_gets 35%');
  assert.equal(meta(14, 35.5), 'settings.ovr_gets 35.5%');
  assert.equal(meta(14, 0), 'settings.ovr_gets 0%');
  assert.equal(meta(7, 100), 'settings.ovr_gets 100%');
  assert.equal(meta(38, 45.3 + 1 / 256, 'answer'), 'settings.ovr_sees 45.3%');
  assert.equal(meta(17, 35), 'settings.ovr_gets 35%', 'modulation, as on Home');
  // TASK-4010: a temperature is written as on Home, with one decimal and without the C; MsgID 58 is a ratio
  assert.equal(meta(57, 60), 'settings.ovr_gets 60.0°');
  assert.equal(meta(56, 52.5), 'settings.ovr_gets 52.5°');
  assert.equal(meta(33, 85, 'answer'), 'settings.ovr_sees 85.0°');
  assert.equal(meta(18, 1.55), 'settings.ovr_gets 1.55 bar');
  assert.equal(meta(19, 12), 'settings.ovr_gets 12.00 L/min');
  assert.match(meta(58, 1.55), /^settings\.ovr_gets 1\.55/, 'the heat curve ratio keeps two decimals');
  assert.equal(meta(1, 45), 'settings.ovr_gets 45.0°');
});

// TASK-4014: the gateway sends its names in English, so the panel and Statistics were half English in every other language.
test('the name of a value is in the language of the page', () => {
  const nameOf = (lang) => {
    const pack = lang && JSON.parse(fs.readFileSync(new URL('../../i18n/' + lang + '.json', import.meta.url), 'utf8'));
    return new Function('pack', `${line(/^  var OTMON_LABELS = \{[^]*?\};/m)}\n${SRC.includes('var OVR_TEXT') ? line(/^  var OVR_TEXT = \{[^]*?\};/m) : ''}
      function t(k) { var v = k.split('.').reduce(function (o, x) { return o && o[x]; }, pack); return v === undefined || v === null ? k : v; }
      ${fn('isDallasEntry')}\n${fn('valDisplayName')}\n${fn('ovrName')}
      return function (id, name) { return ovrName({ id: id, name: name }); };`)(pack);
  };
  const de = nameOf('de'), DE = { 1: 'Vorlauf-Sollwert', 7: 'Kühlsteuerung', 8: 'Sollwert Heizkreis 2', 9: 'Raum-Solltemperatur (Fernvorgabe)', 14: 'Max. Modulationsgrad',
    16: 'Raum-Solltemperatur', 17: 'Modulationsgrad', 18: 'Wasserdruck Heizung', 24: 'Raumtemperatur', 25: 'Vorlauf', 26: 'Warmwassertemperatur',
    27: 'Außentemperatur', 28: 'Rücklauftemperatur', 56: 'Warmwasser-Solltemperatur', 57: 'Max. Vorlauf-Sollwert' };
  assert.deepEqual(Object.fromEntries(Object.keys(DE).map((id) => [id, de(+id, 'English ' + id)])), DE);
  const packs = fs.readdirSync(new URL('../../i18n/', import.meta.url)).filter((f) => f.endsWith('.json') && f !== 'packs.json');
  assert.equal(packs.length, 21);
  for (const f of packs) for (const id of Object.keys(DE)) {
    const n = nameOf(f.slice(0, -5))(+id, 'English ' + id);
    assert.ok(n && !/^English|\w\.\w+\.\w|otd_what/.test(n), f + ' ' + id + ': ' + n);
    assert.equal(n[0], n[0].toLocaleUpperCase(), f + ' ' + id + ' starts with a capital: ' + n);
  }
  assert.equal(de(19, 'DHW flow rate'), 'DHW flow rate', 'a value without a translation keeps the name of the gateway');
  assert.equal(de(9, () => 'TT='), 'TT=', 'OT-Direct names its own rows');
  assert.equal(nameOf(null)(27, 'x'), 'Outside Temperature', 'without a pack: the English label of Monitor > Values');
});

test('a row of the list: side, value and tile', () => {
  const r = rule(), v = view(r, [row(27, 'answer', 19.7), row(1, 'substituted', 45), row(57, 'substituted', 60)]);
  assert.deepEqual(v.map((o) => [o.id, o.side, o.value, o.field, o.active]),
    [[27, 'answer', 19.7, 'outside', true], [1, 'substituted', 45, 'chSet', true], [57, 'substituted', 60, null, true]]);
});

test('0 on MsgID 9, 39, 99 and 100 means no override; 0 on another MsgID is a value', () => {
  const r = rule();
  assert.deepEqual(view(r, [9, 39, 99, 100].map((id) => row(id, 'answer', 0))), []);
  assert.equal(view(r, [row(27, 'answer', 0)]).length, 1);
});

test('active until the age limit, also when the list is not refreshed; the limit is wider than the slowest thermostat', () => {
  const r = rule();
  assert.ok(r.limit >= 293 && r.limit < 600, 'limit ' + r.limit);   // measured: MsgID 27 every 139 s at most (median); one read missed plus a 15 s poll = 293 s; the firmware drops a row at 600 s
  assert.equal(view(r, [row(27, 'answer', 19.7, r.limit - 1)])[0].active, true);
  assert.equal(view(r, [row(27, 'answer', 19.7, r.limit)])[0].active, false);
  assert.equal(view(r, [row(27, 'answer', 19.7, r.limit - 10)], NOW + 11000)[0].active, false);
});

test('one tile: an active row goes before an old one, and MsgID 9 before 16', () => {
  const r = rule();
  assert.equal(r.home(view(r, [row(16, 'substituted', 20), row(9, 'answer', 21.5)])).roomSet.id, 9);
  assert.equal(r.home(view(r, [row(9, 'answer', 21.5), row(16, 'substituted', 20)])).roomSet.id, 9);
  assert.equal(r.home(view(r, [row(9, 'answer', 21.5, 500), row(16, 'substituted', 20)])).roomSet.id, 16);
});

test('SAT controls the boiler: MsgID 1 has no label on Home, the row stays in the list', () => {
  const r = rule(), v = view(r, [row(1, 'substituted', 45), row(27, 'answer', 19.7)], NOW, true);
  assert.deepEqual(v.map((o) => o.field), [null, 'outside']);
});

test('OT-Direct: no age is active, a value only for an f8.8 message, an unknown id has no value and no tile', () => {
  const r = rule();
  const v = r.view(r.otd({ overrides: { write: [{ msgid: 2, value: 256 }], response: [{ msgid: 27, value: 0x13B3 }], modify: [], unknown: [27],
    remote: { mode: 'temporary', value: 21.5 } } }, NOW), NOW + 9e9, false);
  assert.deepEqual(v.map((o) => [o.id, o.side, o.value === null ? null : +o.value.toFixed(1), o.field, o.active]),
    [[9, 'answer', 21.5, 'roomSet', true], [2, 'substituted', null, null, true], [27, 'answer', 19.7, 'outside', true], [27, null, null, null, true]]);
});
