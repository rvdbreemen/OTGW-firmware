// TASK-3858: the gateway leaves "temp" out for a Bluetooth sensor that has not sent a temperature yet. The sensor list then
// shows a dash in its place and keeps the humidity; a sensor that really measures 0 degrees shows 0°.
// A sensor that has sent nothing yet shows the dash too, not an empty row (found on a unit, 2026-12-25).
// TASK-3863: the same for "hum", which then does not show at all; a real 0 % shows 0%.
//
// Drives the REAL v2.html/v2.js in headless Chrome against a fake device. OTGW_DATA_DIR at an older copy of data/ shows it red.
//
// Run: node --test tests/webui/ble-no-temperature-yet.test.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { startPage, CHROME } from './lib/page-harness.mjs';

const sensor = (slot, extra) => ({ slot, mac: 'AA:AA:AA:AA:AA:0' + slot, label: 'S' + slot, name: '', hum: 55, battery: 80, rssi: -60, age_ms: 10, valid: true, selected: false, ...extra });
const api = (method, p) => {
  if (p.endsWith('/v2/settings')) return { settings: { hostname: { value: 'otgw', type: 's', maxlen: 32 }, satbleenable: { value: true, type: 'b' } } };
  if (p.endsWith('/v2/sat/ble/discovery')) return { psram: 1, ble_enable: true, active: true, scanning: true, populated_slots: 6, sensors: [sensor(1, {}), sensor(2, { temp: 0 }), sensor(3, { temp: 21.5 }), sensor(4, { temp: 20, hum: undefined }), sensor(5, { temp: 20, hum: 0 }), sensor(6, { hum: undefined, battery: undefined, valid: false })] };
  return undefined;
};

test('a Bluetooth sensor without a temperature shows a dash, 0 degrees stays 0°', { skip: !CHROME && 'no Chrome' }, async () => {
  const h = await startPage({ api });
  try {
    assert.ok(await h.until(`!!document.querySelector('.connsum')`, 20000), 'v2.js started');
    await h.evalJs(`document.querySelector('button.seg[data-page="settings"]').click()`);
    assert.ok(await h.until(`!!document.querySelector('#setRail .rail-item')`, 15000), 'settings rail rendered');
    await h.evalJs(`(function(){ var r = Array.from(document.querySelectorAll('#setRail .rail-item')).find(function (x) { return /sensor/i.test(x.textContent); }); if (r) r.click(); return !!r; })()`);
    assert.ok(await h.until(`document.querySelectorAll('#setcard-ble .ble-mac').length === 6`, 15000), 'six sensors are listed');
    const shown = await h.evalJs(`Array.from(document.querySelectorAll('#setcard-ble .ble-val')).map(function (e) { return e.textContent.replace(/\\s+/g, ' '); })`);
    assert.deepEqual(shown, ['\u2014 55%', '0° 55%', '21.5° 55%', '20°', '20° 0%', '\u2014']);
    assert.deepEqual(h.exceptions, []);
  } finally { await h.close(); }
});
