// TASK-3732 guard (GitHub #747, ADR-155 amendment 2026-12-23): on OT-Direct the thermostat link reads thermostatconnected, not
// otgwconnected. One case per row of the amendment table, the unknown mode included; PIC is unchanged.
//
// Runs the REAL code of data/v2.js: the link block of fetchConn(), setOtdMode() and the strip roll-up list are cut out and run.
// OTGW_V2_JS=<older v2.js> shows it red.
//
// Run: node --test tests/webui/otd-thermostat-link-3732.test.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const V2JS = process.env.OTGW_V2_JS || path.join(HERE, '..', '..', 'src', 'OTGW-firmware', 'data', 'v2.js');
const SRC = fs.readFileSync(V2JS, 'utf8');

function cut(from, to) {
  const a = SRC.indexOf(from), b = SRC.indexOf(to, a);
  assert.ok(a >= 0 && b > a, 'not found in ' + V2JS + ': ' + from);
  return SRC.slice(a, b);
}
function fn(name, optional) {
  const a = SRC.indexOf('function ' + name + '(');
  if (a < 0 && optional) return '';
  assert.ok(a >= 0, name + ' not found');
  let depth = 0;
  for (let i = SRC.indexOf('{', a); i < SRC.length; i++) {
    if (SRC[i] === '{') depth++;
    else if (SRC[i] === '}' && --depth === 0) return SRC.slice(a, i + 1);
  }
  throw new Error('unbalanced ' + name);
}

function page() {
  const body = `
    var CONN = { therm: { s: 'st-unknown' }, boiler: { s: 'st-unknown' }, ot: { detail: '' }, mode: { value: '' } };
    var otdMode = '', otdTherm = null, otdThermConnected = false, healthSeen = false;   // healthSeen: as in the page, set by the first health answer
    function t(k) { return k; } function applyDiagnoseAvailability() {} function renderConnMap() {}
    function renderConnStrip() { STRIP++; } var STRIP = 0;
    function scheduleRender() {}
    // the real roll-up of renderConnStrip(): which nodes count as an issue
    function issues() { ${cut("var nodes = ['ws', 'mqtt'", 'var cls = worst')} return issues; }
    ${fn('st5ok')}
    var OT_STALE_S = 20;
    ${fn('otLinkState')}
    ${fn('otdThermState', true)}
    function otdRunningRefresh() {}   // TASK-3778: the settings row, not on this page
    function satConfirmHintRefresh() {}   // ADR-439: the hint of a settings row, not on this page
    ${fn('setOtdMode')}
    function health(h) { healthSeen = true; ${cut("var iface = h.otcommandinterface || '';", '// OpenTherm command interface row')}
      CONN.ot.detail = iface || 'none';
    }
    return { health: health, setOtdMode: setOtdMode, conn: CONN, issues: issues };
  `;
  return new Function(body)();
}
const otd = (therm, extra) => Object.assign({ otcommandinterface: 'OT-Direct', otgwconnected: true, thermostatconnected: therm, boilerconnected: true }, extra);
function state(mode, therm) {
  const p = page();
  if (mode) p.setOtdMode(mode);
  p.health(otd(therm));
  return p.conn.therm.s;
}

test('OT-Direct, boiler answers, no thermostat: the link is not green', () => {
  assert.notEqual(state('gateway', false), 'st-ok');
  assert.notEqual(state('', false), 'st-ok');
});

for (const [mode, silent] of [['gateway', 'st-down'], ['monitor', 'st-down'], ['master', 'st-off'], ['bypass', 'st-off'], ['loopback', 'st-off'], ['', 'st-unknown']]) {
  test(`OT-Direct ${mode || 'mode not yet known'}: thermostat frames -> connected, silent -> ${silent}`, () => {
    assert.equal(state(mode, true), 'st-ok');
    assert.equal(state(mode, false), silent);
  });
}

test('the mode that arrives after the first health answer redraws the thermostat link at once', () => {
  const p = page();
  p.health(otd(false));
  assert.equal(p.conn.therm.s, 'st-unknown');
  p.setOtdMode('Gateway');
  assert.equal(p.conn.therm.s, 'st-down');
});

// TASK-3915: which flags the firmware sends in these cases is shown by tests/test_boiler_link_silent_boiler_3915.py.
test('OT-Direct boiler link needs both flags: a talking thermostat does not make a silent boiler connected', () => {
  const p = page(); p.setOtdMode('gateway');
  const boiler = (o) => { p.health(otd(true, o)); return [p.conn.boiler.s, p.conn.therm.s, p.issues()]; };
  assert.deepEqual(boiler({}), ['st-ok', 'st-ok', 0]);
  assert.deepEqual(boiler({ boilerconnected: false }), ['st-down', 'st-ok', 1], 'the boiler is silent for 30 s, the thermostat talks');
  assert.deepEqual(boiler({ otgwconnected: false }), ['st-down', 'st-ok', 1], 'an unanswered status request shows at once');
  assert.deepEqual(boiler({ boilerconnected: undefined })[0], 'st-ok', 'a gateway that does not send the flag');
});

test('PIC unchanged: both links follow their own flag, with the stale step, whatever otdMode says', () => {
  const p = page(); p.setOtdMode('master');
  const pic = (o) => Object.assign({ otcommandinterface: 'PIC', otgwconnected: true, thermostatconnected: true, boilerconnected: true }, o);
  p.health(pic({})); assert.equal(p.conn.therm.s, 'st-ok');
  p.health(pic({ thermostatconnected: false })); p.setOtdMode('master'); assert.equal(p.conn.therm.s, 'st-down'); assert.equal(p.conn.boiler.s, 'st-ok');
  p.health(pic({ thermostat_age_s: 25 })); assert.equal(p.conn.therm.s, 'st-warn');
});

test('words for the grey node: the thermostat is "not connected", MQTT and NTP stay "disabled"', () => {
  const body = `var CONN = { therm: { s: 'st-off' }, mqtt: { s: 'st-off' } }; var STLABEL = { 'st-off': 'conn.st_off' };
    function t(k) { return k; } ${fn('connRecency')} ${fn('connBadgeLabel')}
    return [connRecency(CONN.therm), connBadgeLabel(CONN.therm), connRecency(CONN.mqtt), connBadgeLabel(CONN.mqtt)];`;
  assert.deepEqual(new Function(body)(), ['graph.conn_therm_absent', 'conn.st_not_connected', 'graph.conn_disabled', 'conn.st_off']);
});

test('the round legend icon keeps its width next to a wrapping sentence', () => {
  const css = fs.readFileSync(new URL('../../src/OTGW-firmware/data/v2.css', import.meta.url), 'utf8');
  assert.match(css.match(/\.connlegend \.ic\{[^}]*\}/)[0], /flex:0 0 auto/);
});

test('the strip counts a silent thermostat as an issue in gateway mode only', () => {
  const n = (mode) => { const p = page(); p.setOtdMode(mode); p.health(otd(false)); return p.issues(); };
  assert.deepEqual(['gateway', 'master', 'bypass'].map(n), [1, 0, 0]);
});

test('the detail row says "is talking to the gateway" only for a thermostat that does', () => {
  const body = `var document = { createElement: function () { return { kids: [], appendChild: function (k) { this.kids.push(k); }, addEventListener: function () {} }; } };
    var STICON = {}, STLABEL = {}, wsPaused = false, CONN = { therm: { icon: '', name: 'T', s: S, exp: 'EXP', fix: 'FIX' }, mqtt: { icon: '', name: 'M', s: S, exp: 'EXP', fix: 'FIX' } };
    function t(k) { return k; } ${fn('connRecency')} ${fn('connBadgeLabel')} ${fn('connDetailRow')}
    return JSON.stringify(connDetailRow(KEY)).indexOf('EXP') >= 0;`;
  const says = (key, s) => new Function('KEY', 'S', body)(key, s);
  assert.deepEqual(['st-ok', 'st-off', 'st-unknown', 'st-down'].map((s) => says('therm', s)), [true, false, false, false]);
  assert.equal(says('mqtt', 'st-off'), true, 'other nodes unchanged');
});

test('grey "not connected" and red "down" carry different words in every language (ADR-155)', () => {
  const dir = new URL('../../i18n/', import.meta.url);
  const same = ['nl', 'de', 'it', 'el'].filter((l) => {
    const { conn: c, graph: g, h_mon: m } = JSON.parse(fs.readFileSync(new URL(l + '.json', dir), 'utf8'));
    assert.ok(c.st_not_connected && c.st_down && g.conn_therm_absent && m.conn_lg_down_t, l + ' has the words');
    // the badge, and the line under it that the map shows too; red is the badge word and the legend word
    const red = [c.st_down, m.conn_lg_down_t].map((w) => w.toLowerCase());
    return [c.st_not_connected, g.conn_therm_absent].some((w) => red.includes(w.toLowerCase()));
  });
  assert.deepEqual(same, []);
});
