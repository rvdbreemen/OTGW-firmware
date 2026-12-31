// TASK-3284: the SAT page gets a fourth tab 'SAT Settings' (gear). Every SAT setting is on it, once, clustered in set-group cards
// (TASK-3345: six topics behind a rail, one topic on show; the rows of a topic are read after clicking its rail item);
// ONE simulation switch (Technical keeps the read-only values and a link); ONE 'Weather' card (the Location is a pointer row; its card is in Settings, TASK-3346) with a Change location
// dialog that has a device-location tab on a secure page; the four settings no code reads are left out; the thermal-drop
// coefficient is a read-only value on Technical. Real v2.html/v2.js in headless Chrome against a fake device (synthetic data).
//
// Run: node --test tests/webui/sat-settings-tab-3284.test.mjs
// Old-vs-fix: OTGW_DATA_DIR=<an older copy of data/> shows it red.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { startPage, CHROME } from './lib/page-harness.mjs';

const BOOL = new Set(['satsimulation', 'satweatherenable', 'satcurveselftune', 'satovershootprotection', 'satpvboostenabled', 'satmultiarea',
  'satpushsetpoint', 'satfollowthermostat', 'satfireplace', 'satmqttfallback', 'satpresetsync', 'satwindowdetect', 'satsummersimmer', 'saterrormon']);
const CARDS = {
  'System & boiler': {
    'Your system': ['satsystem', 'satsource', 'satmanufacturer', 'satheatingmode'],
    'Boiler data': ['satboilerratedkw', 'satboilerefficiency', 'satminconsumption', 'satmaxconsumption', 'satboilercapacity', 'satboilerminpower', 'satdhwcapacity',
      'satmaxsetpoint', 'satminstartsetpoint', 'satminpressure', 'satmaxpressure', 'satmaxpressdrop'] },
  'Rooms & sensors': {
    'Room temperature': ['satroomsource', 'satexternaltemp', 'satsensormaxage'],
    'Averaged room sensors': ['satmultiarea', 'satmultiareacount', 'satsensorarea0', 'satareaweight0', 'satsensorarea1', 'satareaweight1', 'satsensorarea2', 'satareaweight2', 'satsensorarea3', 'satareaweight3'],
    'Zones': ['satzonecount', 'satzonetimeout'] },
  'Thermostat & presets': {
    'Thermostat behaviour': ['satpushsetpoint', 'satfollowthermostat', 'satfireplace', 'satmqttfallback', 'satconfirmtimeout'],
    'Presets': ['satpresetcomfort', 'satpreseteco', 'satpresetaway', 'satpresetsleep', 'satpresetactivity', 'satpresethome', 'satpresetsync', 'satpresetsynctopic'] },
  'Weather & sun': {
    'Weather': ['satweatherenable', 'satweatherinterval'],
    'Summer and windows': ['satsummersimmer', 'satsummerthreshold', 'satsummerminhours', 'satwindowdetect', 'satwindowminsec'],
    'Solar gain': ['satsolargain', 'satsolarminrise', 'satsolaroffset', 'satsolarminelev', 'satsolarfreezeint'] },
  'Heating curve & burner': {
    'Heating curve': ['satcoefficient', 'satcurveselftune'],
    'Burner cycling (PWM)': ['satpwmswitchmargin', 'satovershootprotection', 'satcyclesperhour', 'satafterstop', 'satinterval', 'satflameoffset', 'satflowoffset', 'satmodsupdelay', 'satmodsupoffset'],
    'PV boost': ['satpvboostenabled', 'satpvboostthresholdw', 'satpvboostholds', 'satpvboostdeltac', 'satpvboostmaxindoorc', 'satpvboostmaxdurationmin', 'satpvsurplusmaxage'] },
  'Extras': { 'Simulation': ['satsimulation', 'satsimheatrate', 'satsimcoolrate'] },
};
const TOPIC_IDS = ['system', 'rooms', 'thermostat', 'weather', 'heating', 'extras'];
const LEFT_OUT = ['sattempstep', 'satvalveoffset', 'saterrormon', 'satflushtreshold', 'satweatherlat', 'satweatherlon', 'satthermalcoeff', 'sathpcycle'];   // sathpcycle: hidden for a gas source
const SHOWN = Object.values(CARDS).flatMap((b) => Object.values(b).flat()).filter((k) => k !== 'location');
const SETTINGS = {};
for (const k of [...new Set([...SHOWN, ...LEFT_OUT])]) SETTINGS[k] = { value: BOOL.has(k) ? 'false' : '1', type: BOOL.has(k) ? 'b' : 'i' };
SETTINGS.satsource = { value: 1, type: 'i' }; SETTINGS.satweatherlat = { value: 52.09, type: 'f' }; SETTINGS.satweatherlon = { value: 5.12, type: 'f' };
SETTINGS.satthermalcoeff = { value: '0.42', type: 'f' }; SETTINGS.satenabled = { value: 'true', type: 'b' };
SETTINGS.satroomsource = { value: 0, type: 'i' };
SETTINGS.hostname = { value: 'otgw', type: 's' };   // a System setting: without one the System category is empty and the Location card has no page
const STATUS = { enabled: true, active: true, boiler_status: 'idle', target_temp: 20, room_temp: 19.5, simulation: false, sim_available: true };
const device = (extra) => (m, p, s, body) => {
  if (p.endsWith('/v2/settings') && m === 'GET') return { settings: SETTINGS };
  if (p.endsWith('/v2/sat/status')) return Object.assign({}, STATUS, extra && extra.status);
  if (p.endsWith('/v2/sat/settings/simulation') && m === 'POST' && extra && extra.sim) return extra.sim();
  return undefined;
};
const openSat = async (h, view) => {
  await h.evalJs(`document.querySelector('.seg[data-page="sat"]').click()`);
  assert.ok(await h.until(`!!document.querySelector('#satSetL4 .srow')`, 15000), 'settings rendered');
  if (view) await h.evalJs(`document.querySelector('.satview-btn[data-sv="${view}"]').click()`);
};
const skip = !CHROME && 'no Chrome';
const topic = (h, id) => h.evalJs(`document.querySelector('#satSetRail .rail-item[data-topic="${id}"]').click()`);

test('a fourth tab SAT Settings with a gear: persisted, aria-current, shows the settings only', { skip }, async () => {
  const h = await startPage({ api: device(), beforeScript: "try { localStorage.setItem('otgw-v2-satview', 'technical'); } catch (e) {}" });
  try {
    await openSat(h);
    const r = await h.evalJs(`(function(){ var b = [].slice.call(document.querySelectorAll('.satview-btn')); return JSON.stringify({ n: b.length, sv: b.map(function (x) { return x.dataset.sv; }),
      gear: !!(b[3] && b[3].querySelector('svg.satview-ic[aria-hidden="true"]')), native: b.every(function (x) { return x.tagName === 'BUTTON' && x.tabIndex >= 0; }) }); })()`);
    const o = JSON.parse(r);
    // TASK-3607 (821b90528): the gear emoji became an aria-hidden SVG icon
    assert.deepEqual(o.sv, ['simple', 'control', 'technical', 'settings']); assert.equal(o.gear, true, 'gear icon'); assert.equal(o.native, true, 'real buttons: keyboard Tab/Enter/Space work');
    await h.evalJs(`document.querySelector('.satview-btn[data-sv="settings"]').click()`);
    const s = JSON.parse(await h.evalJs(`JSON.stringify({ cls: document.getElementById('satBody').className, cur: [].map.call(document.querySelectorAll('.satview-btn'), function (b) { return b.getAttribute('aria-current') || ''; }),
      stored: localStorage.getItem('otgw-v2-satview'), l4: !!document.querySelector('.sat-l4').offsetParent, l1: !!document.querySelector('.sat-l1').offsetParent, l2: !!document.querySelector('.sat-l2').offsetParent, l3: !!document.querySelector('.sat-l3').offsetParent })`));
    assert.equal(s.cls, 'sv-settings'); assert.deepEqual(s.cur, ['', '', '', 'true'], 'aria-current only on the active tab'); assert.equal(s.stored, 'settings');
    assert.deepEqual([s.l4, s.l1, s.l2, s.l3], [true, false, false, false], 'only the settings are shown');
  } finally { await h.close(); }
  const h2 = await startPage({ api: device(), beforeScript: "try { localStorage.setItem('otgw-v2-satview', 'settings'); } catch (e) {}" });   // a reload
  try {
    await openSat(h2);
    assert.equal(await h2.evalJs(`document.getElementById('satBody').className`), 'sv-settings', 'the choice survives a reload');
  } finally { await h2.close(); }
});

test('six topics, 14 cards; every setting once; the four dead settings, Latitude and Longitude are not rows', { skip }, async () => {
  const h = await startPage({ api: device() });
  try {
    await openSat(h, 'settings');
    const out = {}, ids = [];
    for (const id of TOPIC_IDS) {
      await topic(h, id);
      const got = JSON.parse(await h.evalJs(`(function(){ var out = {}, ids = [];
        [].forEach.call(document.querySelectorAll('#satSetL4 .set-group'), function (g) {
          out[g.querySelector('h3').textContent] = [].map.call(g.querySelectorAll('.srow:not(.loc-row)'), function (r) { ids.push(r.dataset.key); return r.dataset.key; }); });   // TASK-3346: the pointer row is not a setting
        return JSON.stringify({ title: document.querySelector('#satSetL4 .set-cat-title').textContent, out: out, ids: ids }); })()`));
      out[got.title.slice(got.title.indexOf(' ') + 1)] = got.out; ids.push(...got.ids);
    }
    assert.deepEqual(out, CARDS);
    assert.equal(new Set(ids).size, ids.length, 'no row twice: ' + ids.join());
    for (const k of LEFT_OUT) assert.ok(!ids.includes(k), k + ' is not a row');
    assert.equal(Object.values(out).reduce((n, b) => n + Object.keys(b).length, 0), 14, '14 cards');
    assert.equal(ids.length, 77, 'the 72 rows of the old page without the Location row (the Settings Location card since TASK-3346), plus the minimum start setpoint (TASK-3269) the minimum boiler power (TASK-3730), the behaviour after a heating stop (TASK-3738) and the confirmation timeout (ADR-439)');
    // the old blocks are gone from Control and Technical
    assert.equal(await h.evalJs(`!!document.getElementById('satSetL2') || !!document.getElementById('satSetL3') || !!document.querySelector('.sat-l2 .set-cards, .sat-l3 .set-cards')`), false);
  } finally { await h.close(); }
});

test('thermal-drop coefficient: a read-only learned value on Technical, no row anywhere', { skip }, async () => {
  const h = await startPage({ api: device() });
  try {
    await openSat(h, 'technical');
    const r = JSON.parse(await h.evalJs(`JSON.stringify({ kv: (document.getElementById('satLearnedKv') || {}).textContent || '', input: !!document.querySelector('.srow[data-key="satthermalcoeff"]') })`));
    assert.match(r.kv, /Thermal-drop coefficient \(learned\)0\.42/); assert.equal(r.input, false);
  } finally { await h.close(); }
});

test('ONE simulation switch, on SAT Settings; Technical links to it; it posts to the SAT route', { skip }, async () => {
  const h = await startPage({ api: device({ sim: () => ({ ok: true }) }) });
  try {
    await openSat(h, 'technical');
    assert.equal(await h.evalJs(`document.querySelectorAll('#satSim').length`), 0, 'no switch in the page while another topic is on show');
    assert.equal(await h.evalJs(`!!document.querySelector('.sat-l3 #satSim')`), false, 'not on Technical');
    assert.equal(await h.evalJs(`!!document.querySelector('.sat-l3 #satSimLink')`), true, 'Technical has the link');
    assert.equal(await h.evalJs(`!!document.querySelector('.sat-l3 #satSimKv')`), true, 'and keeps the read-only values');
    await h.sleep(1500);   // the first status poll may still rebuild the rows once (lock state)
    await h.evalJs(`document.getElementById('satSimLink').click()`);
    assert.equal(await h.evalJs(`document.getElementById('satBody').className + '|' + (document.activeElement || {}).id`), 'sv-settings|satSim', 'the link opens the tab and focuses the switch');
    assert.equal(await h.evalJs(`document.querySelectorAll('#satSim').length`), 1, 'one switch in the page once Extras is shown');
    assert.equal(await h.evalJs(`document.getElementById('satSim').closest('.set-group').querySelector('h3').textContent`), 'Simulation');
    await h.evalJs(`document.getElementById('satSim').click()`);
    await h.sleep(400);
    assert.ok(h.log.some((l) => /^POST \/api\/v2\/sat\/settings\/simulation\s+1$/.test(l)), 'posted 1 to the SAT route: ' + h.log.filter((l) => l.startsWith('POST')).join(' | '));
    assert.ok(!h.log.some((l) => l.startsWith('POST /api/v2/settings')), 'no write through the unguarded generic route');
  } finally { await h.close(); }
});

test('boiler on the bus: the switch refuses (409), reverts and says why', { skip }, async () => {
  const h = await startPage({ api: device({ sim: () => ({ __status: 409, error: { message: 'simulation unavailable: boiler hardware detected' } }) }) });
  try {
    await openSat(h, 'settings');
    await topic(h, 'extras');
    await h.evalJs(`document.getElementById('satSim').click()`);
    assert.ok(await h.until(`document.getElementById('satSim').checked === false && /real boiler/i.test(document.getElementById('satSimHint').textContent)`, 5000), 'reverted with the boiler-present message');
    assert.ok(h.log.some((l) => /^POST \/api\/v2\/sat\/settings\/simulation\s+1$/.test(l)), 'the click really posted 1 (not a no-op on a disabled switch)');
  } finally { await h.close(); }
  const h2 = await startPage({ api: device({ status: { sim_available: false } }) });
  try {
    await openSat(h2, 'settings');
    await topic(h2, 'extras');
    assert.ok(await h2.until(`document.getElementById('satSim').disabled === true && /real boiler/i.test(document.getElementById('satSimRowHint').textContent)`, 5000), 'disabled with the reason on the row');
  } finally { await h2.close(); }
});

test('Location: Change location opens the dialog; a secure page has the device-location tab (2 decimals, lat then lon)', { skip }, async () => {
  const GEO = "try { Object.defineProperty(window, 'isSecureContext', { value: true }); Object.defineProperty(navigator, 'geolocation', { value: { getCurrentPosition: function (ok) { ok({ coords: { latitude: 52.0907, longitude: 5.1214 } }); } } }); } catch (e) {}";
  const h = await startPage({ api: (m, p, s, b) => (p.endsWith('/v2/settings') && m === 'POST') ? {} : device()(m, p, s, b), beforeScript: GEO });
  try {
    await openSat(h, 'control');
    assert.equal(await h.evalJs(`document.getElementById('satChangeLoc').textContent`), 'Change location');
    await h.evalJs(`document.getElementById('satChangeLoc').click()`);
    assert.ok(await h.until(`!!document.querySelector('#locDlg')`, 5000), 'dialog opens');
    assert.ok(await h.until(`!!document.querySelector('#locDlg [data-tab="gps"]')`, 5000), 'device-location tab on a secure page');
    await h.evalJs(`document.querySelector('#locDlg [data-tab="gps"]').click()`);
    await h.evalJs(`document.getElementById('locGps').click()`);
    await h.sleep(800);
    const w = h.log.filter((l) => l.startsWith('POST /api/v2/settings')).map((l) => JSON.parse(l.slice(l.indexOf('{'))));
    assert.deepEqual(w.slice(0, 2), [{ name: 'satweatherlat', value: 52.09 }, { name: 'satweatherlon', value: 5.12 }], 'two coordinates, one after the other, 2 decimals');
  } finally { await h.close(); }
  const h2 = await startPage({ api: device(), beforeScript: "try { Object.defineProperty(window, 'isSecureContext', { value: false }); } catch (e) {}" });
  try {
    await openSat(h2, 'control');
    await h2.evalJs(`document.getElementById('satChangeLoc').click()`);
    assert.ok(await h2.until(`!!document.querySelector('#locDlg [data-tab="search"]')`, 5000));
    assert.equal(await h2.evalJs(`!!document.querySelector('#locDlg [data-tab="gps"]')`), false, 'no device-location tab on plain HTTP');
  } finally { await h2.close(); }
});

test('Settings Location card opens the same dialog; the SAT Weather card has no Latitude row, only the pointer', { skip }, async () => {
  const h = await startPage({ api: device() });
  try {
    await openSat(h, 'settings');
    await topic(h, 'weather');
    assert.equal(await h.evalJs(`document.querySelectorAll('#satSetL4 .loc-row').length`), 1, 'one pointer row');
    await h.evalJs(`window.OTGWv2.showPage('settings')`);
    assert.ok(await h.until(`!!document.querySelector('#setRail .rail-item[data-cat="system"]')`, 8000), 'the System category is listed');
    await h.evalJs(`document.querySelector('#setRail .rail-item[data-cat="system"]').click()`);
    assert.ok(await h.until(`!!document.querySelector('#setcard-location .loc-rowbtn')`, 8000));
    await h.evalJs(`document.querySelector('#setcard-location .loc-rowbtn').click()`);
    assert.ok(await h.until(`!!document.querySelector('#locDlg')`, 5000), 'dialog opens from the card');
    assert.equal(await h.evalJs(`!!document.querySelector('.srow[data-key="satweatherlat"], .srow[data-key="satweatherlon"]')`), false);
  } finally { await h.close(); }
});

// the error branch of the device-location tab (the deleted sat-detect-location test covered codes 1, 2 and 3)
for (const [code, re] of [[1, /denied/i], [2, /unavailable/i], [3, /timed out/i]]) {
  test('device location, error code ' + code + ': the tab says why and saves nothing', { skip }, async () => {
    const GEO = `try { Object.defineProperty(window, 'isSecureContext', { value: true }); Object.defineProperty(navigator, 'geolocation', { value: { getCurrentPosition: function (ok, fail) { fail({ code: ${code} }); } } }); } catch (e) {}`;
    const h = await startPage({ api: device(), beforeScript: GEO });
    try {
      await openSat(h, 'control');
      await h.evalJs(`document.getElementById('satChangeLoc').click()`);
      assert.ok(await h.until(`!!document.querySelector('#locDlg [data-tab="gps"]')`, 5000));
      await h.evalJs(`document.querySelector('#locDlg [data-tab="gps"]').click()`);
      await h.evalJs(`document.getElementById('locGps').click()`);
      assert.ok(await h.until(`!!document.getElementById('locGpsMsg') && document.getElementById('locGpsMsg').textContent !== 'Detecting…'`, 3000), 'a message shows');
      const msg = await h.evalJs(`document.getElementById('locGpsMsg').textContent`);
      assert.match(msg, re); assert.notEqual(msg, 'Location error');
      assert.equal(h.log.filter((l) => l.startsWith('POST /api/v2/settings')).length, 0, 'nothing saved');
    } finally { await h.close(); }
  });
}
