// TASK-3345: the two callers of the old satOpenWeatherSettings get their own, intent-named function. 'Set up a source' (state
// paused_outside) keeps satOpenWeatherSettings; the Technical hint 'Set your location under {{link}}' uses the new satOpenLocation.
// TASK-3346 then gave them two destinations: the source link opens the weather switch of the SAT Weather topic, the location link opens
// the Location card in Settings. No Chrome: the wiring is read from v2.js. The behaviour of both links is covered by sat-display-states.test.mjs
// ('Set up a source ...') and sat-weather-hint-link.test.mjs, which must stay green next to this file.
//
// Run: node --test tests/webui/sat-location-links-3345.test.mjs
// Old-vs-fix: OTGW_DATA_DIR=<an older copy of data/> shows it red.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { DATA } from './lib/page-harness.mjs';

const src = fs.readFileSync(path.join(DATA, 'v2.js'), 'utf8');

test('satOpenWeatherSettings opens the weather switch, satOpenLocation opens the Settings Location card', () => {
  assert.match(src, /function satOpenWeatherSettings\(\) \{ satOpenSetting\('satweatherenable'\); \}/, 'satOpenWeatherSettings opens the weather switch');
  assert.match(src, /function satOpenLocation\(\) \{ openLocationCard\(\); \}/, 'satOpenLocation opens the Location card');
});

test("'Set up a source' uses satOpenWeatherSettings and the Technical hint link uses satOpenLocation", () => {
  assert.match(src, /paused_outside: \['sat_sub_source_link', satOpenWeatherSettings\]/, 'the source link keeps the weather function');
  assert.match(src, /a\.textContent = t\('tools\.sat_geo_link'\); a\.addEventListener\('click', satOpenLocation\);/, 'the hint link uses the location function');
  assert.equal((src.match(/satOpenWeatherSettings/g) || []).length, 2, 'satOpenWeatherSettings: its definition and the source link, nothing else');
  assert.equal((src.match(/satOpenLocation/g) || []).length, 3, 'satOpenLocation: its definition, the hint link and the pointer button, nothing else');
});
