// TASK-3248: the desktop time axis is byte-for-byte what it was before the narrow-card thinning.
// The bench run showed 8 labels (run 02:45) and then 7 (run 02:57) for the 4 h window on a desktop width; this test
// fixes 'now' and compares the OLD graphTimeTicks with the NEW one for the same 'now', so time drift cannot hide a regression.
//
// OLD = graphTimeTicks of origin/dev 5eb63dd5f (before TASK-3248), read with `git show`, or from OTGW_OLD_V2JS when set.
// NEW = the shipped data/v2.js. The test is skipped when the old file cannot be read (a shallow clone without that commit).
// Desktop = GTICK_SP 0 (what graphApplyLayout sets for a card of 700 px and wider); phone = the 266 px card (320 px viewport),
// where NEW must differ from OLD (fewer labels) and never print more labels than OLD.
// Run: node --test tests/webui/graph-tick-desktop-unchanged.test.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { execFileSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.join(HERE, '..', '..');
const NEW_SRC = fs.readFileSync(path.join(process.env.OTGW_DATA_DIR || path.join(ROOT, 'src', 'OTGW-firmware', 'data'), 'v2.js'), 'utf8');
let OLD_SRC = null;
try {
  OLD_SRC = process.env.OTGW_OLD_V2JS ? fs.readFileSync(process.env.OTGW_OLD_V2JS, 'utf8')
    : execFileSync('git', ['show', '5eb63dd5f:src/OTGW-firmware/data/v2.js'], { cwd: ROOT, encoding: 'utf8', maxBuffer: 64 * 1024 * 1024 });
} catch { OLD_SRC = null; }

function extractFunction(src, name) {
  const start = src.indexOf('function ' + name + '(');
  assert.ok(start >= 0, name + ' not found');
  let depth = 0;
  for (let i = src.indexOf('{', start); i < src.length; i++) {
    const c = src[i];
    if (c === "'" || c === '"') { for (i++; i < src.length && src[i] !== c; i++) if (src[i] === '\\') i++; }
    else if (c === '{') depth++;
    else if (c === '}' && --depth === 0) return src.slice(start, i + 1);
  }
  throw new Error('unbalanced');
}
const bounds = (src) => src.match(/var C_X0 = \d+, C_X1 = \d+;/)[0];
const build = (src, extra) => new Function(bounds(src) + ' var GTICK_EDGE = 7;' + extra + '\n' + extractFunction(src, 'graphTimeTicks') + '\nreturn graphTimeTicks;')();

const MIN = 60000, HOUR = 3600000;
const WINDOWS = [['10 min', 10 * MIN], ['1 h', HOUR], ['4 h', 4 * HOUR], ['6 h', 6 * HOUR], ['24 h', 24 * HOUR]];
// 'now' at several minutes of the same day, including the bench times 02:45 and 02:57
const NOWS = ['02:45', '02:57', '03:00', '12:07', '23:59', '00:00'].map((hm) => Date.parse('2026-12-04T' + hm + ':00+01:00'));
const skip = OLD_SRC === null ? 'old v2.js (5eb63dd5f) not available' : false;

for (const tz of ['Europe/Amsterdam', 'Asia/Kolkata']) {
  test('desktop (' + tz + '): NEW graphTimeTicks equals OLD for the same now, every window', { skip }, () => {
    process.env.TZ = tz;
    const oldT = build(OLD_SRC, ''), newT = build(NEW_SRC, ' var GTICK_SP = 0;');
    let compared = 0;
    for (const now of NOWS) for (const [name, win] of WINDOWS) {
      assert.deepEqual(newT(now - win, win), oldT(now - win, win), tz + ' window ' + name + ' now ' + new Date(now).toISOString());
      compared++;
    }
    assert.equal(compared, NOWS.length * WINDOWS.length);
  });
}

test('phone card (266 px = 320 px viewport): NEW prints fewer labels than OLD for 4 h and 24 h, never more, and the same for 1 h', { skip }, () => {
  process.env.TZ = 'Europe/Amsterdam';
  const f = 31;   // graphPhoneUnits(266): round(10.5 * 780 / 266 * 2) / 2
  const oldT = build(OLD_SRC, ''), newT = build(NEW_SRC, ' var GTICK_SP = ' + Math.ceil(3.8 * f) + ';');
  const now = NOWS[0], res = {};
  for (const [name, win] of WINDOWS) res[name] = [oldT(now - win, win).length, newT(now - win, win).length];
  for (const [name, [o, n]] of Object.entries(res)) assert.ok(n <= o, name + ' NEW ' + n + ' > OLD ' + o);
  assert.ok(res['4 h'][1] < res['4 h'][0], '4 h thinned: ' + res['4 h']);
  assert.ok(res['24 h'][1] < res['24 h'][0], '24 h thinned: ' + res['24 h']);
  assert.deepEqual(res['1 h'][0], res['1 h'][1], '1 h unchanged: ' + res['1 h']);
  console.log('phone old/new label counts', JSON.stringify(res));
});
