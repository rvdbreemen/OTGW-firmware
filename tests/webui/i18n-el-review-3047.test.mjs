// TASK-3047: findings of the two adversarial reviews of the EL strings (and the NL/DE "external" source name)
// that a rule can check. OTGW_I18N_DIR points the test at another copy of the packs (red run on the old packs).
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const here = path.dirname(fileURLToPath(import.meta.url));
const dir = process.env.OTGW_I18N_DIR || path.join(here, '..', '..', 'i18n');
const pack = (l) => JSON.parse(fs.readFileSync(path.join(dir, l + '.json'), 'utf8'));
const get = (o, k) => k.split('.').reduce((a, p) => a && a[p], o);

test('EL: the idle badge keeps the "Σε αδράνεια" pattern and the glossary term for anti-cycling', () => {
  const s = get(pack('el'), 'tools.sat_big_idle_anti_cycling');
  assert.ok(s.startsWith(get(pack('el'), 'tools.sat_big_idle') + ' · '), 'same prefix as the sibling idle badges: ' + s);
  assert.ok(s.includes('προστασία από συχνές εκκινήσεις'), 'glossary row 22 term: ' + s);
  assert.ok(!s.includes('αντι-κύκλωσ'), 'no calque: ' + s);
});

test('EL: the SAT source name sits after a colon, never after "μέσω" (source names are nominative)', () => {
  const s = get(pack('el'), 'home.room_thermostat_sub');
  assert.ok(s.includes('{{source}}'), s);
  assert.ok(!/μέσω\s*\{\{source\}\}/.test(s), s);
});

test('the "external" room-source name names a source in every language (EL bare "εξωτερική" reads as the outdoor temperature)', () => {
  assert.match(get(pack('el'), 'tools.sat_room_src_other'), /πηγή/);
  assert.match(get(pack('nl'), 'tools.sat_room_src_other'), /bron/);
  assert.match(get(pack('de'), 'tools.sat_room_src_other'), /Quelle/);
});

test('EL: the room legend pairs "Εσωτερική (SAT)" with the sibling "Εσωτερική"', () => {
  const el = pack('el');
  assert.equal(get(el, 'tools.legend_room_sat'), get(el, 'tools.legend_room') + ' (SAT)');
});
