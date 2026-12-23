// TASK-3730: t() in v2.js fills {{name}} only. A text with {name} shows the braces to the user, as the boiler step of the SAT
// wizard did before this test ("Your boiler reports {value} kW"). Every pack must also use the placeholders of the English text.
//
// Run: node --test tests/webui/i18n-placeholders.test.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';

const root = new URL('../../', import.meta.url);
const js = fs.readFileSync(process.env.OTGW_V2_JS || new URL('src/OTGW-firmware/data/v2.js', root), 'utf8');
const start = js.indexOf('{', js.indexOf('var I18N_EN ='));
const EN = new Function('return ' + js.slice(start, js.indexOf('\n  };', start) + 4))();
const flat = (o, pre = '') => Object.entries(o).flatMap(([k, v]) => (v && typeof v === 'object' ? flat(v, pre + k + '.') : [[pre + k, String(v)]]));
const names = (s) => [...new Set([...s.matchAll(/\{\{\s*(\w+)\s*\}\}/g)].map((m) => m[1]))].sort().join();
const single = (list) => list.filter(([, v]) => /(^|[^{])\{\w+\}(?!\})/.test(v)).map(([k]) => k);
const en = flat(EN), byKey = new Map(en);
const pack = (l) => flat(JSON.parse(fs.readFileSync(new URL(`i18n/${l}.json`, root), 'utf8')));

test('no text has a {name} placeholder: t() fills {{name}} only', () => {
  assert.ok(en.length > 1000, 'the English texts were read: ' + en.length);
  assert.deepEqual(single(en), [], 'English');
  for (const l of ['nl', 'de', 'el', 'it']) assert.deepEqual(single(pack(l)), [], l);
});

test('every pack uses the placeholders of the English text', () => {
  for (const l of ['nl', 'de', 'el', 'it']) {
    const bad = pack(l).filter(([k, v]) => byKey.has(k) && names(v) !== names(byKey.get(k))).map(([k]) => k);
    assert.deepEqual(bad, [], l);
  }
});
