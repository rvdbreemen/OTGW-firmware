// TASK-3976 with TASK-3981 (ADR-438): the OT log marks a value that the gateway put in with '*' in the place of '>'.
// Monitor > Statistics read only '>', so it would lose every value on such a line.
//
// Runs the REAL rawFromLine(), eventLineClass() and updateStats(), cut out of data/v2.js. Point OTGW_V2_JS at an older v2.js to see it red.
// REAL holds lines of the real processOT(); the other lines are built with the same columns.
// Not covered: a real gateway, and the drawing in a browser.
//
// Run: node --test tests/webui/ot-log-override-mark-3976.test.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const ROOT = path.join(path.dirname(fileURLToPath(import.meta.url)), '..', '..');
const SRC = fs.readFileSync(process.env.OTGW_V2_JS || path.join(ROOT, 'src', 'OTGW-firmware', 'data', 'v2.js'), 'utf8');
const cut = (from, to) => {
  const a = SRC.indexOf(from), b = SRC.indexOf(to, a);
  assert.ok(a > 0 && b > a, from + ' found');
  return SRC.slice(a, b);
};

// The log lines of the real processOT() of TASK-3981, made on a laptop by Claude-dev; the spaces at the end belong to them.
// [case, lines, what Statistics shows after the last line: MsgID -> [label, value]]
const REAL = [
  ["MsgID 0, CH= changes the flags: '*' on R; A gives the thermostat its own flags back, '>'", [
    "12:00:00.000000 Thermostat         T80000200   0 Read-Data       -  Status = Master [-D---W--] <ignored> ",
    "12:00:00.000000 Request Boiler     R00000300   0 Read-Data       *  Status = Master [CD---W--]",
    "12:00:00.000000 Boiler             B40000302   0 Read-Ack        -  Status = Slave  [-C------] <ignored> ",
    "12:00:00.000000 Answer Thermostat  AC0000202   0 Read-Ack        >  Status = Slave  [-C------]",
  ], {"0": ["Status", "Slave  [-C------]"]}],
  ["MsgID 0, normal exchange, no command", [
    "12:00:00.000000 Thermostat         T00000300   0 Read-Data       >  Status = Master [CD---W--]",
    "12:00:00.000000 Boiler             B4000030A   0 Read-Ack        >  Status = Slave  [-C-F----]",
  ], {"0": ["Status", "Slave  [-C-F----]"]}],
  ["MsgID 27, OT=, the boiler has an outside sensor: '*' on A, B is ignored", [
    "12:00:00.000000 Thermostat         T801B0000  27 Read-Data         Toutside",
    "12:00:00.000000 Boiler             B401B0580  27 Read-Ack        - Toutside = 5.50 °C <ignored> ",
    "12:00:00.000000 Answer Thermostat  AC01B0AB3  27 Read-Ack        * Toutside = 10.70 °C",
  ], {"27": ["Toutside", "10.70 °C"]}],
  ["MsgID 27, OT=, the gateway made a write of the read: '*' on R and on A", [
    "12:00:00.000000 Thermostat         T001B0000  27 Read-Data       - Toutside <ignored> ",
    "12:00:00.000000 Request Boiler     R901B0603  27 Write-Data      * Toutside = 6.01 °C",
    "12:00:00.000000 Boiler             BF01B0603  27 Unk-DataId      - Toutside <ignored>  (boiler rejected write)",
    "12:00:00.000000 Answer Thermostat  AC01B0603  27 Read-Ack        * Toutside = 6.01 °C",
  ], {"27": ["Toutside", "6.01 °C"]}],
  ["MsgID 27, OT=, no B of 27, the PIC used the turn for MsgID 116: '*' on A", [
    "12:00:00.000000 Thermostat         T001B0000  27 Read-Data         Toutside",
    "12:00:00.000000 Request Boiler     R00740000 116 Read-Data         BurnerStarts",
    "12:00:00.000000 Boiler             B40744336 116 Read-Ack        > BurnerStarts = 17206 ",
    "12:00:00.000000 Answer Thermostat  AC01B0AB3  27 Read-Ack        * Toutside = 10.70 °C",
  ], {"27": ["Toutside", "10.70 °C"], "116": ["BurnerStarts", "17206"]}],
  ["MsgID 27, the same frames with an outside sensor on the PIC: a measurement, '>'", [
    "12:00:00.000000 Thermostat         T001B0000  27 Read-Data         Toutside",
    "12:00:00.000000 Request Boiler     R00740000 116 Read-Data         BurnerStarts",
    "12:00:00.000000 Boiler             B40744336 116 Read-Ack        > BurnerStarts = 17206 ",
    "12:00:00.000000 Answer Thermostat  AC01B0AB3  27 Read-Ack        > Toutside = 10.70 °C",
  ], {"27": ["Toutside", "10.70 °C"], "116": ["BurnerStarts", "17206"]}],
  ["MsgID 27, normal exchange, no command", [
    "12:00:00.000000 Thermostat         T801B0000  27 Read-Data         Toutside",
    "12:00:00.000000 Boiler             B401B0580  27 Read-Ack        > Toutside = 5.50 °C",
  ], {"27": ["Toutside", "5.50 °C"]}],
  ["MsgID 1, CS=36 while the thermostat asks 33: '*' on R; the A line has '>' and no value", [
    "12:00:00.000000 Thermostat         T10012100   1 Write-Data      - TSet <ignored> ",
    "12:00:00.000000 Request Boiler     R10012400   1 Write-Data      * TSet = 36.00 °C",
    "12:00:00.000000 Boiler             BD0012400   1 Write-Ack       - TSet <ignored> ",
    "12:00:00.000000 Answer Thermostat  AD0012100   1 Write-Ack       > TSet",
  ], {"1": ["TSet", "36.00 °C"]}],
  ["MsgID 14, MM=0: '*' on R; the A line has '>' and no value", [
    "12:00:00.000000 Thermostat         T900E6400  14 Write-Data      - MaxRelModLevelSetting <ignored> ",
    "12:00:00.000000 Request Boiler     R100E0000  14 Write-Data      * MaxRelModLevelSetting = 0.00 %",
    "12:00:00.000000 Boiler             BD00E0000  14 Write-Ack       - MaxRelModLevelSetting <ignored> ",
    "12:00:00.000000 Answer Thermostat  A500E6400  14 Write-Ack       > MaxRelModLevelSetting",
  ], {"14": ["MaxRelModLevelSetting", "0.00 %"]}],
  ["MsgID 56, SW=50", [
    "12:00:00.000000 Thermostat         T10383C00  56 Write-Data      - TdhwSet <ignored> ",
    "12:00:00.000000 Request Boiler     R10383200  56 Write-Data      * TdhwSet = 50.00 °C",
    "12:00:00.000000 Boiler             B50383200  56 Write-Ack       - TdhwSet <ignored> ",
    "12:00:00.000000 Answer Thermostat  A50383C00  56 Write-Ack       > TdhwSet",
  ], {"56": ["TdhwSet", "50.00 °C"]}],
  ["MsgID 57, SH=45, a read made into a write: '*' on R and on A", [
    "12:00:00.000000 Thermostat         T00390000  57 Read-Data       - MaxTSet <ignored> ",
    "12:00:00.000000 Request Boiler     R90392D00  57 Write-Data      * MaxTSet = 45.00 °C",
    "12:00:00.000000 Boiler             B50392D00  57 Write-Ack       - MaxTSet <ignored> ",
    "12:00:00.000000 Answer Thermostat  AC0392D00  57 Read-Ack        * MaxTSet = 45.00 °C",
  ], {"57": ["MaxTSet", "45.00 °C"]}],
  ["MsgID 9, TT=21.5: '*' on A", [
    "12:00:00.000000 Thermostat         T00090000   9 Read-Data         TrOverride",
    "12:00:00.000000 Request Boiler     R001B0000  27 Read-Data         Toutside",
    "12:00:00.000000 Boiler             BC01B05F3  27 Read-Ack        > Toutside = 5.95 °C",
    "12:00:00.000000 Answer Thermostat  AC0091580   9 Read-Ack        * TrOverride = 21.50 °C",
  ], {"9": ["TrOverride", "21.50 °C"], "27": ["Toutside", "5.95 °C"]}],
  ["MsgID 9 with 0: no override, '>'", [
    "12:00:00.000000 Thermostat         T00090000   9 Read-Data         TrOverride",
    "12:00:00.000000 Answer Thermostat  AC0090000   9 Read-Ack        > TrOverride = 0.00 °C",
  ], {"9": ["TrOverride", "0.00 °C"]}],
];

const SOURCE = { T: 'Thermostat', B: 'Boiler', R: 'Request Boiler', A: 'Answer Thermostat' };
const TYPE = ['Read-Data', 'Write-Data', 'Invalid-Data', 'Reserved', 'Read-Ack', 'Write-Ack', 'Data-Invalid', 'Unknown-Data-Id'];
function line(raw, mark, text, ts = '12:00:00.000000 ') {
  const id = parseInt(raw.slice(3, 5), 16), type = (parseInt(raw.slice(1, 3), 16) >> 4) & 7;
  return ts + SOURCE[raw[0]].padEnd(18) + ' ' + raw + ' ' + String(id).padStart(3) + ' ' + TYPE[type].padEnd(16) + mark + ' ' + text;
}

function page() {
  const body = cut('  function rawFromLine(', '  function onWsMessage(') + cut('  var stats = {};', '  function isMonitorVisible(');
  const api = new Function('isMonitorVisible', 'renderStats', 'renderSupport',
    body + '\nreturn { stats: stats, raw: rawFromLine, cls: eventLineClass, update: updateStats };')(() => false, () => {}, () => {});
  const feed = (...a) => { const l = line(...a), raw = api.raw(l); assert.equal(raw, a[0], 'read as a frame: ' + l); api.update(l, raw); };
  return { ...api, feed };
}

for (const [name, lines, want] of REAL) {
  test('real lines, ' + name, () => {
    const p = page(), labels = new Set();
    for (const l of lines) {
      const raw = p.raw(l); assert.ok(raw, 'read as a frame: ' + l); assert.equal(p.cls(l), '', 'no event line: ' + l);
      p.update(l, raw);
      for (const id of Object.keys(p.stats)) labels.add(p.stats[id].label);
    }
    for (const id of Object.keys(want)) assert.deepEqual([p.stats[id].label, p.stats[id].value], want[id], 'MsgID ' + id);
    for (const label of labels) assert.ok(!/ignored|rejected|[<>*]/.test(label), 'never a remark as the name: ' + label);
  });
}

test('the override started and ended: the value follows at once', () => {
  const p = page();
  p.feed('B401B0580', '>', 'Toutside = 5.50 °C'); assert.equal(p.stats[27].value, '5.50 °C');
  p.feed('B401B0580', '-', 'Toutside = 5.50 °C <ignored> '); p.feed('AC01B0AB3', '*', 'Toutside = 10.70 °C');
  assert.equal(p.stats[27].value, '10.70 °C');
  p.feed('T801B0000', ' ', 'Toutside'); p.feed('B401B0580', '-', 'Toutside = 5.50 °C <ignored> ');
  assert.equal(p.stats[27].value, '10.70 °C', 'the ignored value of the boiler does not show in between');
  p.feed('AC01B0AB3', '*', 'Toutside = 10.70 °C');
  p.feed('T801B0000', ' ', 'Toutside'); p.feed('B401B0600', '>', 'Toutside = 6.00 °C');
  assert.equal(p.stats[27].value, '6.00 °C');
});

test('a normal line and a line that does not count are read as before', () => {
  const p = page();
  p.feed('B40192D00', '>', 'Tboiler = 45.00 °C');
  assert.deepEqual([p.stats[25].label, p.stats[25].value], ['Tboiler', '45.00 °C']);
  p.feed('B40192E00', '-', 'Tboiler = 46.00 °C <ignored>');
  assert.equal(p.stats[25].value, '45.00 °C', '<ignored> gives no value');
  p.feed('B40192E00', ' ', 'Tboiler * x = 3');
  assert.equal(p.stats[25].value, '45.00 °C', "a '*' further on in the text is no mark");
  for (const end of ['\r', '\r\n', '\n', ' ']) {
    const q = page(); q.feed('B40192D00', '>', 'Tboiler = 45.00 °C' + end); q.feed('R10012400', '*', 'TSet = 36.00 °C' + end);
    assert.deepEqual([q.stats[25].value, q.stats[1].value], ['45.00 °C', '36.00 °C'], 'with ' + JSON.stringify(end) + ' at the end');
  }
});

test('MsgID 101 has line ends in its text', () => {
  const p = page();
  p.feed('B40650000', '>', '\r\nSolarStorageMaster = Slave Solar Fault Indicator [0] \r\nSolarStorageMaster = Slave Solar Mode Status [0] ');
  assert.equal(p.stats[101].label, 'SolarStorageMaster');
  assert.match(p.stats[101].value, /^Slave Solar Fault Indicator \[0\]/);
});

test("MsgID 0 has two spaces after the mark; without a time stamp it works too", () => {
  const p = page();
  p.feed('R00000300', '*', ' Status = Master [CD------]');
  assert.deepEqual([p.stats[0].label, p.stats[0].value], ['Status', 'Master [CD------]']);
  p.feed('R10012400', '*', 'TSet = 36.00 °C', '');
  assert.equal(p.stats[1].value, '36.00 °C');
});

test("a frame with '*' is no system event, and a system event is no frame", () => {
  const p = page();
  assert.equal(p.cls(line('R10012400', '*', 'TSet = 36.00 °C')), '');
  assert.equal(p.raw('12:00:00.000000 * PIC reset by the watchdog, all is well again'), null);
  assert.equal(p.cls('12:00:00.000000 * PIC reset'), 'evt');
});
