// TASK-3284: the new SAT Settings texts exist in English (built in) and in the nl, de and el packs; the removed texts are gone everywhere;
// the hint keeps its {{link}} placeholder. No Chrome: reads v2.js and the packs.
// Run: node --test tests/webui/sat-settings-i18n-3284.test.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { i18nEn } from './lib/i18n-en.mjs';
const src = fs.readFileSync(new URL('../../src/OTGW-firmware/data/v2.js', import.meta.url), 'utf8');
const { i18nString } = i18nEn(src);
const pack = (l) => JSON.parse(fs.readFileSync(new URL('../../i18n/' + l + '.json', import.meta.url), 'utf8'));
const get = (o, k) => k.split('.').reduce((a, x) => (a && typeof a === 'object' ? a[x] : undefined), o);
// TASK-3345: the four band titles gave way to six topics behind a rail (title, rail label, description each; Extras has no separate rail label)
const TOPICS = ['system', 'rooms', 'thermostat', 'weather', 'heating', 'extras'];
const TOPIC_KEYS = ['h_mon.sat_rail_aria', 'h_mon.sat_topic_dirty', ...TOPICS.flatMap((t) => ['h_mon.sat_topic_' + t, 'h_mon.sat_topic_' + t + '_desc', ...(t === 'extras' ? [] : ['h_mon.sat_topic_' + t + '_short'])])];
// words that are the same in English and in the language (German 'System', 'Thermostat', 'Extras')
const SAME = { nl: [], de: ['h_mon.sat_topic_system_short', 'h_mon.sat_topic_thermostat_short', 'h_mon.sat_topic_extras'], el: [], it: [] };
const NEW = ['h_mon.sv_settings', 'h_mon.sv_settings_sub', 'h_mon.sat_change_loc', 'h_mon.sat_sim_link', ...TOPIC_KEYS,
  'tools.kv_thermal_coeff', 'tools.sat_geo_hint', 'tools.sat_geo_link', 'tools.sat_sun_ha_weather_loc', 'sat.loc_ptr_btn', 'sat.loc_ptr_btn_aria', 'sat.loc_ptr_hint_set', 'sat.loc_ptr_hint_unset', 'sat.loc_ptr_hint_off', 'loc.tab_gps', 'loc.gps_help', 'loc.gps_btn',
  ...['your_system', 'boiler_data', 'thermostat_behaviour', 'room_temperature', 'summer_and_windows', 'heating_curve', 'burner_cycling_pwm'].map((g) => 'settings.group.' + g)];
const GONE = ['h_mon.sat_band_setup', 'h_mon.sat_band_room', 'h_mon.sat_band_curve', 'h_mon.sat_band_extras', 'h_mon.sat_detect_loc', 'h_mon.sat_settings_head', 'h_mon.sat_tuning_head', 'tools.sat_geo_needs_https', 'tools.sat_geo_save_failed',
  'settings.group.location_weather'];   // TASK-3346: the card is called Weather; the Location is a card in Settings
test('English: every new text is built in, every removed one is gone', () => {
  for (const k of NEW) assert.ok(i18nString(k), 'en ' + k);
  for (const k of GONE) assert.equal(i18nString(k), undefined, 'en still has ' + k);
  assert.match(i18nString('tools.sat_geo_hint'), /\{\{link\}\}/);
});
for (const l of ['nl', 'de', 'el', 'it']) {
  test(l + ': the same keys are filled and differ from English, removed ones are gone, the hint keeps {{link}}', () => {
    const p = pack(l);
    for (const k of NEW) { const v = get(p, k); assert.ok(typeof v === 'string' && v.length > 1, l + ' ' + k); }
    for (const k of NEW.filter((x) => !/sv_settings_sub|group/.test(x) && !SAME[l].includes(x))) assert.notEqual(get(p, k), i18nString(k), l + ' ' + k + ' is still English');
    for (const k of GONE) assert.equal(get(p, k), undefined, l + ' still has ' + k);
    assert.match(get(p, 'tools.sat_geo_hint'), /\{\{link\}\}/);
  });
}
