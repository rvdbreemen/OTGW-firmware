// TASK-3282: the SAT opt-in question has its five texts in English (built in) and in the nl/de/el packs, none of them nudging.
// No Chrome: reads v2.js and the packs. Run: node --test tests/webui/onboarding-sat-i18n-3282.test.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
const KEYS = ['step', 'title', 'body', 'no', 'yes'];
const js = fs.readFileSync(new URL('../../src/OTGW-firmware/data/v2.js', import.meta.url), 'utf8');
const en = /"onbsat": \{([^}]*)\}/.exec(js);
const NUDGE = /recommend|best|should|empfohl|beste|aanbevol|συνιστ/i;
test('English texts exist, no nudge, No and Yes both present', () => {
  assert.ok(en, 'onbsat group in I18N_EN');
  for (const k of KEYS) assert.match(en[1], new RegExp('"' + k + '": "[^"]+"'), 'en ' + k);
  assert.doesNotMatch(en[1], NUDGE);
});
for (const l of ['nl', 'de', 'el', 'it']) test(l + ' pack has the same five keys, filled, no nudge', () => {
  const g = JSON.parse(fs.readFileSync(new URL('../../i18n/' + l + '.json', import.meta.url), 'utf8')).onbsat;
  assert.deepEqual(Object.keys(g).sort(), [...KEYS].sort());
  for (const k of KEYS) assert.ok(g[k] && g[k].length > 1, l + ' ' + k);
  assert.doesNotMatch(Object.values(g).join(' '), NUDGE);
  assert.notEqual(g.no, g.yes);
});
