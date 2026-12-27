// TASK-3605 guard: the seven hints in the SAT message panel (#satMsgs) read most severe first.
//
// Severity order (UX review 2026-12-20 finding 6; AC3 confirmed by the coordinator 2026-12-21):
//   1. OT lost and outside missing (SAT is paused, the boiler is under normal control; equal rank)
//      and no flow temperature with no room to ask (TASK-3779: the boiler stays with the thermostat)
//   2. room lost                   (SAT keeps running on the heating curve only)
//      then room old              (TASK-3771: the MQTT/REST value is too old; another room source may still work)
//   3. CS not delivered            (SAT runs, but its flow setpoint never reaches the boiler)
//   4. push refused                (cosmetic: the thermostat keeps its own value)
//
// Host test, no browser. The hints sit in fixed markup order inside #satMsgs and v2.js only
// toggles their .hidden flag (never moves a node), so the order a user sees for ANY set of
// active messages is the markup order. The test therefore checks, for every pair of messages,
// that the more severe one comes first in the markup, and that v2.js does not reorder the
// hints. A pair with equal rank (OT lost, outside missing) may appear in either order.
//
// Run: node --test tests/webui/sat-msg-order-3605.test.mjs
// OTGW_DATA_DIR=<dir> reads another data dir (old-vs-fix runs).
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const DATA = process.env.OTGW_DATA_DIR || path.join(HERE, '..', '..', 'src', 'OTGW-firmware', 'data');
const html = fs.readFileSync(path.join(DATA, 'v2.html'), 'utf8');
const js = fs.readFileSync(path.join(DATA, 'v2.js'), 'utf8');

// id -> severity rank (lower = more severe = must come first)
const RANK = { satOtLost: 1, satOutsideMissing: 1, satFlowNoSlot: 1, satRoomLost: 2, satRoomOld: 2.5, satCsNotDelivered: 3, satPushRefused: 4 };

// ids of the hints inside #satMsgs, in markup order
function panelOrder() {
  const start = html.indexOf('id="satMsgs"');
  assert.ok(start > 0, '#satMsgs exists in v2.html');
  const end = html.indexOf('<div id="satMsgInfo">', start);
  assert.ok(end > start, '#satMsgInfo closes the panel list');
  const ids = [...html.slice(start, end).matchAll(/<div class="sat-hint" id="(\w+)"/g)].map((m) => m[1]);
  return ids;
}

test('the panel holds exactly the seven known hints', () => {
  assert.deepEqual([...panelOrder()].sort(), Object.keys(RANK).sort());
});

test('for every pair of active messages the more severe one is shown first', () => {
  const order = panelOrder();
  const pos = Object.fromEntries(order.map((id, i) => [id, i]));
  const ids = Object.keys(RANK);
  const lines = [];
  const bad = [];
  for (let i = 0; i < ids.length; i++) {
    for (let j = i + 1; j < ids.length; j++) {
      const a = ids[i], b = ids[j];
      const first = pos[a] < pos[b] ? a : b;
      const ok = RANK[a] === RANK[b] || RANK[first] <= RANK[a === first ? b : a];
      lines.push(`${a} + ${b}: shows ${first} first${RANK[a] === RANK[b] ? ' (equal rank)' : ok ? '' : '  <- WRONG'}`);
      if (!ok) bad.push(`${a} + ${b}`);
    }
  }
  console.log('# markup order: ' + order.join(' > '));
  lines.forEach((l) => console.log('# ' + l));
  assert.deepEqual(bad, [], `pairs shown in the wrong order: ${bad.join('; ')}`);
});

test('v2.js only toggles .hidden on the hints, it never moves them', () => {
  const ids = Object.keys(RANK).concat(['satMsgs']);
  const moves = [];
  for (const id of ids) {
    // insertBefore/appendChild/prepend/before/after/replaceWith aimed at one of the hints or at the panel list
    const re = new RegExp(`getElementById\\('${id}'\\)[^;\\n]{0,80}\\.(insertBefore|appendChild|prepend|before|after|replaceWith)\\(`, 'g');
    if (re.test(js)) moves.push(id);
  }
  assert.deepEqual(moves, [], `v2.js moves hint nodes: ${moves.join(', ')}`);
});
