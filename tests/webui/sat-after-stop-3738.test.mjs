// TASK-3738 (ADR-374): the experimental setting "After a heating stop" (satafterstop) in the web UI. Checked on the real v2.js,
// settingsHelp.h and the language packs: a choice of two in the Burner cycling (PWM) card, marked experimental in every language.
// A firmware without the key shows no row: tests/webui/sat-settings-tab-3284.test.mjs builds cards from the keys the device sends.
//
// Run: node --test tests/webui/sat-after-stop-3738.test.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
const root = new URL('../../', import.meta.url);
const read = (p) => fs.readFileSync(new URL(p, root), 'utf8');
const V2 = read('src/OTGW-firmware/data/v2.js');
const MARK = { nl: /\(experimenteel\)$/, de: /\(experimentell\)$/, it: /\(sperimentale\)$/, el: /\(πειραματικό\)$/ };
const find = (o, k) => Object.entries(o).flatMap(([n, v]) => (n === k && typeof v === 'string' ? [v] : v && typeof v === 'object' ? find(v, k) : []));

test('the row sits in the Burner cycling (PWM) card and offers 0 = PWM (default), 1 = continuous', () => {
  assert.match(V2, /\['Burner cycling \(PWM\)', \[[^\]]*'satafterstop'/);
  assert.match(V2, /satafterstop: \[\[0, enumLabel\('values\.enum_after_pwm'\)\], \[1, enumLabel\('values\.enum_after_cont'\)\]\]/);
  assert.match(V2, /"enum_after_pwm": "Continue in PWM \(default\)"/);
  assert.match(V2, /"enum_after_cont": "Start in continuous"/);
});

test('the label says experimental in every language, the help starts with it', () => {
  assert.match(V2, /"satafterstop": "After a heating stop \(experimental\)"/);
  assert.match(read('src/OTGW-firmware/settingsHelp.h'), /"satafterstop":"Experimental\. /);
  for (const l of Object.keys(MARK)) {
    const p = JSON.parse(read(`i18n/${l}.json`)), texts = find(p, 'satafterstop');
    assert.equal(texts.length, 2, l + ': help and label');
    assert.ok(texts.some((x) => MARK[l].test(x)), l + ' label: ' + texts);
    assert.ok(p.values.enum_after_pwm && p.values.enum_after_cont, l + ': both choices');
  }
});
