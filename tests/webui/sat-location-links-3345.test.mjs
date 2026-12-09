// TASK-3345: the two callers of the old satOpenWeatherSettings get their own, intent-named function. 'Set up a source' (state
// paused_outside) keeps satOpenWeatherSettings; the Technical hint 'Set your location under {{link}}' uses the new satOpenLocation.
// Both still end on the Location row of the SAT Settings tab, so nothing a user sees changes in this step; TASK-3346 then edits
// the bodies. No Chrome: the wiring is read from v2.js. The behaviour of both links is covered by sat-display-states.test.mjs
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

test('satOpenWeatherSettings and satOpenLocation are two functions, both opening the Location row', () => {
  assert.match(src, /function satOpenWeatherSettings\(\) \{ satOpenSetting\('location'\); \}/, 'satOpenWeatherSettings opens the Location row');
  assert.match(src, /function satOpenLocation\(\) \{ satOpenSetting\('location'\); \}/, 'satOpenLocation opens the Location row');
});

test("'Set up a source' uses satOpenWeatherSettings and the Technical hint link uses satOpenLocation", () => {
  assert.match(src, /paused_outside: \['sat_sub_source_link', satOpenWeatherSettings\]/, 'the source link keeps the weather function');
  assert.match(src, /a\.textContent = t\('tools\.sat_geo_link'\); a\.addEventListener\('click', satOpenLocation\);/, 'the hint link uses the location function');
  assert.equal((src.match(/satOpenWeatherSettings/g) || []).length, 2, 'satOpenWeatherSettings: its definition and the source link, nothing else');
  assert.equal((src.match(/satOpenLocation/g) || []).length, 2, 'satOpenLocation: its definition and the hint link, nothing else');
});
