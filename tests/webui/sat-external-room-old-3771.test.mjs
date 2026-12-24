// TASK-3771: the SAT page says that the room temperature sent over MQTT or REST is too old (sat/status external_temp_expired).
// The real page in a real browser against a simulated gateway; the firmware side is tests/test_room_temp_five_minutes_3771.py.
// OTGW_DATA_DIR=<dir> runs it against another tree (old-vs-fix).
// Run: node --test tests/webui/sat-external-room-old-3771.test.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { startPage } from './lib/page-harness.mjs';

const S = (value, type) => ({ value, type });
const BASE = { enabled: true, active: true, target_temp: 20, room_temp: 20, room_temp_source: 'thermostat', external_temp_valid: false, external_temp_expired: true };
const HINT = `(function () { var e = document.getElementById('satRoomOld'); return e && e.offsetParent !== null ? e.textContent : null; })()`;

async function openSat(sat) {
  const ref = { sat };
  const h = await startPage({
    api: (m, p) => {
      if (p.endsWith('/v2/sat/status')) return ref.sat;
      if (p.endsWith('/v2/settings') && m === 'GET') return { satsensormaxage: S('300', 'i') };
      return undefined;
    },
  });
  await h.evalJs(`document.querySelector('.seg[data-page="sat"]').click()`);
  return { h, ref };
}

test('the message shows while the value is too old and goes when a new one comes in', async () => {
  const { h, ref } = await openSat(BASE);
  try {
    assert.ok(await h.until(`!!${HINT}`, 12000), 'the message is visible');
    assert.match(await h.evalJs(HINT), /sent over MQTT or REST is too old and is not used/);
    ref.sat = Object.assign({}, BASE, { external_temp_valid: true, external_temp_expired: false });
    assert.ok(await h.until(`!${HINT}`, 12000), 'the message goes');
  } finally { await h.close(); }
});

test('with SAT off it shows too: the frost guard uses the same temperature', async () => {
  const { h } = await openSat(Object.assign({}, BASE, { enabled: false, active: false }));
  try { assert.ok(await h.until(`!!${HINT}`, 12000)); } finally { await h.close(); }
});

test('a firmware without the field shows nothing', async () => {
  const old = Object.assign({}, BASE); delete old.external_temp_expired;
  const { h } = await openSat(old);
  try {
    assert.ok(await h.until(`document.getElementById('satRoom').textContent !== '—'`, 12000));
    assert.equal(await h.evalJs(HINT), null);
  } finally { await h.close(); }
});
