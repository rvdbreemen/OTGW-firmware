// The telemetry consent text stays English in every language pack until Robert approves
// translations (ADR-302 decision 9, ADR-309). A pack therefore must carry the current
// English rtel.dlg_* values byte for byte: a stale draft would show users text that
// differs from consent text version 1.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.join(HERE, '..', '..');
const V2JS = process.env.OTGW_V2_JS || path.join(ROOT, 'src', 'OTGW-firmware', 'data', 'v2.js');

function englishRtel() {
  const js = fs.readFileSync(V2JS, 'utf8');
  const i = js.indexOf('"rtel": {');
  assert.ok(i > 0, 'rtel block not found in v2.js');
  const j = js.indexOf('\n    },', i);
  return JSON.parse('{' + js.slice(i, j + 6).replace(/,\s*$/, '') + '}').rtel;
}

const en = englishRtel();
const packs = fs.readdirSync(path.join(ROOT, 'i18n')).filter(n => n.endsWith('.json') && n !== 'packs.json');

test('English source has the dlg_* consent keys', () => {
  assert.ok(Object.keys(en).filter(k => k.startsWith('dlg_')).length >= 12);
});

for (const f of packs) {
  test(f + ': every rtel.dlg_* value equals the current English text', () => {
    const pack = JSON.parse(fs.readFileSync(path.join(ROOT, 'i18n', f), 'utf8')).rtel || {};
    const stale = Object.keys(en).filter(k => k.startsWith('dlg_') && pack[k] !== en[k]);
    assert.deepEqual(stale, []);
  });
}

// Card and badge keys are translated in every pack. Kept equal to English on purpose:
// the consent title and dlg_* (above), pure placeholders, and the product name "Remote telemetry" /
// the word "Status" where the language uses them as they are.
const SAME_OK = {
  all: ['title', 'id_hint', 'consent_value_date', 'reason_http'],
  'nl.json': ['step', 'card_title', 'status_label', 'badge_on', 'badge_off'],
  'de.json': ['status_label'],
  'el.json': [],
  // TASK-3933 phase 2: the natural word for the status label is the English one too
  'sv.json': ['status_label'],
  'hr.json': ['status_label'],
  'mt.json': ['status_label'],
};
for (const f of packs) {
  test(f + ': card, badge, status and error keys are translated, not copied from English', () => {
    const pack = JSON.parse(fs.readFileSync(path.join(ROOT, 'i18n', f), 'utf8')).rtel || {};
    const ok = new Set([...SAME_OK.all, ...(SAME_OK[f] || [])]);
    const copied = Object.keys(en).filter(k => !k.startsWith('dlg_') && !ok.has(k) && pack[k] === en[k]);
    assert.deepEqual(copied, []);
  });
}

// The header badge reports the connection of the upload, not the switch: online / offline.
// A pack that says on/off would tell a user telemetry is off while it is sending.
for (const f of packs) {
  test(f + ': badge_on / badge_off keep the online / offline meaning', () => {
    const pack = JSON.parse(fs.readFileSync(path.join(ROOT, 'i18n', f), 'utf8')).rtel || {};
    assert.match(pack.badge_on, /online/i);
    assert.match(pack.badge_off, /offline/i);
  });
}
