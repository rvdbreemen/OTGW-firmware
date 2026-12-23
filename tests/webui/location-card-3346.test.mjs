// TASK-3346 (ADR-336, step 2 of the SAT navigation proposal): the Location leaves SAT Settings.
//   - Settings > System gets a Location card (the one place to change it; the dialog stays global, ADR-318).
//   - The SAT Weather topic keeps the weather switches and gets ONE pointer row: value, one hint, a 'Settings' button (aria-label 'Open in Settings').
//   - Two destinations: 'Set up a source' lands on the weather switch, every location link lands on the Settings card heading.
// Real v2.html/v2.js in headless Chrome against a fake device (synthetic data, 52.09 / 5.12).
//
// Run: node --test tests/webui/location-card-3346.test.mjs
// Old-vs-fix: OTGW_DATA_DIR=<an older copy of data/> shows it red (the origin/dev build before this task fails every test here).
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { startPage, CHROME, DATA } from './lib/page-harness.mjs';

const skip = !CHROME && 'no Chrome';
const S = (value, type) => ({ value, type });
const WEATHER_KEYS = ['satweatherenable', 'satweatherinterval', 'satsummersimmer', 'satsummerthreshold', 'satsummerminhours', 'satwindowdetect', 'satwindowminsec',
  'satsolargain', 'satsolarminrise', 'satsolaroffset', 'satsolarminelev', 'satsolarfreezeint'];
const BOOLS = new Set(['satweatherenable', 'satsummersimmer', 'satwindowdetect', 'satsolargain']);
// The fake device is mutable: dev.lat / dev.lon / dev.optout are read on every GET, so a test can change the location between renders.
const mkDev = (lat, lon, optout) => ({ lat, lon, optout, status: { enabled: true, active: true, boiler_status: 'idle', target_temp: 20, room_temp: 19.5 } });
const settingsOf = (dev) => {
  const o = { hostname: S('otgw', 's'), satenabled: S('true', 'b'), satsource: S(1, 'i'), satroomsource: S(0, 'i'),
    satweatherlat: S(dev.lat, 'f'), satweatherlon: S(dev.lon, 'f'), ui_locationoptout: S(dev.optout ? 'true' : 'false', 'b'),
    ui_onboarded: S('true', 'b'), sat_onboarded: S('true', 'b') };
  for (const k of WEATHER_KEYS) o[k] = S(BOOLS.has(k) ? 'false' : '1', BOOLS.has(k) ? 'b' : 'i');
  o.satweatherenable = S('true', 'b');
  return o;
};
const api = (dev) => (m, p) => {
  if (p.endsWith('/v2/settings') && m === 'GET') return { settings: settingsOf(dev) };
  if (p.endsWith('/v2/health')) return { health: { otcommandinterface: 'PIC', otgwconnected: true, wifirssi: -60, remote_telemetry: { ask: false, optin: 0, psram: true, id: '', state: 'off' } } };   // TASK-3342 M11: telemetry text needs a board that reports it
  if (p.endsWith('/v2/sat/status')) return dev.status;
  if (p.endsWith('/v2/sat/weather')) return { enabled: true, latitude: dev.lat, longitude: dev.lon };
  return undefined;
};
// Delays every settings GET after the first by 700 ms: the Settings page refetches when it opens and that render replaces #setCols,
// so a focus set before it lands would be lost (PROPOSAL 13.6, L3).
const SLOW_REFETCH = `(function(){ var of = window.fetch, n = 0; window.fetch = function (u, o) {
  if (/\\/v2\\/settings$/.test(String(u)) && !(o && o.method && o.method !== 'GET') && ++n > 1) return new Promise(function (r) { setTimeout(function () { r(of(u, o)); }, 700); });
  return of.apply(this, arguments); }; })();`;
const HTTP_ONLY = "try { Object.defineProperty(window, 'isSecureContext', { value: false }); } catch (e) {}";
const start = (dev, view, extra) => startPage({ api: api(dev), width: 1280, height: 1600,
  beforeScript: `try { localStorage.setItem('otgw-v2-satview', '${view}'); } catch (e) {}` + (extra || '') });
const openWeather = async (h) => {
  await h.evalJs(`document.querySelector('.seg[data-page="sat"]').click()`);
  assert.ok(await h.until(`!!document.querySelector('#satSetL4 .srow')`, 15000), 'SAT settings rendered');
  await h.evalJs(`document.querySelector('#satSetRail .rail-item[data-topic="weather"]').click()`);
  assert.ok(await h.until(`!!document.querySelector('#satSetL4 .srow[data-key="satweatherenable"]')`, 8000), 'Weather topic on show');
};
const POINTER = `(function(){ var rows = document.querySelectorAll('#satSetL4 .srow.loc-row'); if (rows.length !== 1) return JSON.stringify({ n: rows.length });
  var r = rows[0], card = r.closest('.set-group');
  return JSON.stringify({ n: 1, key: r.dataset.key || null, label: r.querySelector('.slbl').firstChild.textContent, hint: r.querySelector('.shint').textContent,
    val: r.querySelector('.loc-val-txt').textContent, btn: r.querySelector('.loc-rowbtn').textContent, aria: r.querySelector('.loc-rowbtn').getAttribute('aria-label'), card: card.querySelector('h3').textContent,
    locRowKey: !!document.querySelector('#satSetL4 .srow[data-key="location"]'), dlg: !!document.getElementById('locDlg'),
    cards: [].map.call(document.querySelectorAll('#satSetL4 .set-group h3'), function (x) { return x.textContent; }),
    cnt: document.querySelector('#satSetRail .rail-item[data-topic="weather"] .cnt').textContent, rows: document.querySelectorAll('#satSetL4 .srow:not(.loc-row)').length }); })()`;

test('L1 set: the Weather topic has no Location setting row, one pointer row, 12 rows, no dialog button', { skip }, async () => {
  const h = await start(mkDev(52.09, 5.12, false), 'settings');
  try {
    await openWeather(h);
    const p = JSON.parse(await h.evalJs(POINTER));
    assert.equal(p.n, 1, 'exactly one pointer row');
    assert.equal(p.key, null, 'the pointer row is not a setting: no data-key');
    assert.equal(p.locRowKey, false, 'no .srow[data-key=location] in the SAT view');
    assert.equal(p.card, 'Weather', 'the card is named Weather');
    assert.deepEqual(p.cards, ['Weather', 'Summer and windows', 'Solar gain']);
    assert.equal(p.val, '52.09, 5.12'); assert.equal(p.label, 'Location');
    assert.equal(p.hint, 'Set under Settings › Location.');
    assert.equal(p.btn, 'Settings'); assert.equal(p.aria, 'Open in Settings', 'the accessible name holds the visible word (WCAG 2.5.3)');
    assert.equal(p.cnt, '12', 'the rail count stays 12: the pointer row is not a setting'); assert.equal(p.rows, 12);
    assert.equal(p.dlg, false, 'no dialog opened by the render');
    assert.equal(await h.evalJs(`document.querySelectorAll('#satSetL4 .loc-rowbtn').length`), 1, 'one button in the SAT view, and it is the pointer');
    await h.evalJs(`document.querySelector('#satSetL4 .loc-rowbtn').click()`);   // the pointer opens the Settings card, never the dialog
    assert.ok(await h.until(`document.getElementById('page-settings').classList.contains('active') && !!document.getElementById('setcard-location')`, 8000));
    assert.equal(await h.evalJs(`!!document.getElementById('locDlg')`), false, 'the pointer button does not open the dialog');
  } finally { await h.close(); }
});

test('L2 states: Not set and Opted out say where to change it; a change on the Settings card shows on the next SAT render', { skip }, async () => {
  const dev = mkDev(0, 0, false);
  const h = await start(dev, 'settings', "try { Object.defineProperty(window, 'isSecureContext', { value: false }); } catch (e) {}");
  try {
    await openWeather(h);
    let p = JSON.parse(await h.evalJs(POINTER));
    assert.equal(p.val, 'Not set'); assert.equal(p.hint, 'Weather and sun position need it. Set it under Settings › Location.'); assert.equal(p.btn, 'Settings'); assert.equal(p.aria, 'Open in Settings');
    await h.evalJs(`var d = document.getElementById('locDlg'); if (d) d.dispatchEvent(new Event('cancel', { cancelable: true }))`);
    await h.until(`!document.getElementById('locDlg')`, 5000);
    dev.optout = true;   // the user chose not to use a location
    await h.evalJs(`window.OTGWv2.showPage('settings')`);
    assert.ok(await h.until(`!!document.getElementById('setcard-location')`, 8000));
    await h.evalJs(`window.OTGWv2.showPage('sat')`);
    assert.ok(await h.until(`(function(){ var r = document.querySelector('#satSetL4 .srow.loc-row .loc-val-txt'); return !!r && r.textContent === 'Not used'; })()`, 8000), 'Not used after opting out');
    p = JSON.parse(await h.evalJs(POINTER));
    assert.equal(p.hint, 'You chose not to use a location. Change it under Settings › Location.');
    dev.optout = false; dev.lat = 51.5; dev.lon = 4.25;   // set on the Settings card, then back to SAT
    await h.evalJs(`window.OTGWv2.showPage('settings')`);
    await h.until(`document.querySelector('#setcard-location .loc-val-txt').textContent === '51.50, 4.25'`, 8000);
    await h.evalJs(`window.OTGWv2.showPage('sat')`);
    assert.ok(await h.until(`(function(){ var r = document.querySelector('#satSetL4 .srow.loc-row .loc-val-txt'); return !!r && r.textContent === '51.50, 4.25'; })()`, 8000), 'the new value shows on the next render');
  } finally { await h.close(); }
});

test('Settings > System has a Location card: heading, the row, the dialog on plain HTTP, found by search', { skip }, async () => {
  const dev = mkDev(52.09, 5.12, false);
  const h = await start(dev, 'settings', "try { Object.defineProperty(window, 'isSecureContext', { value: false }); } catch (e) {}");
  try {
    await h.evalJs(`document.querySelector('.seg[data-page="settings"]').click()`);
    assert.ok(await h.until(`!!document.getElementById('setcard-location')`, 15000), 'the Location card is in System');
    assert.ok(await h.until(`!!document.querySelector('#setcard-location .shint')`, 20000), 'the telemetry hint appears once the health answer is in (TASK-3342: no telemetry text before it)');
    const c = JSON.parse(await h.evalJs(`(function(){ var c = document.getElementById('setcard-location');
      return JSON.stringify({ tag: c.tagName, cls: c.className, h3: c.querySelector('h3').textContent, tab: c.querySelector('h3').getAttribute('tabindex'),
        val: c.querySelector('.loc-val-txt').textContent, hint: c.querySelector('.shint').textContent, btn: c.querySelector('.loc-rowbtn').textContent,
        cat: document.querySelector('#setRail .rail-item.active').dataset.cat }); })()`));
    assert.equal(c.tag, 'SECTION'); assert.match(c.cls, /\bset-group\b/); assert.equal(c.h3, 'Location'); assert.equal(c.tab, '-1', 'the heading can take the focus');
    assert.equal(c.val, '52.09, 5.12'); assert.equal(c.btn, 'Change'); assert.equal(c.cat, 'system');
    assert.match(c.hint, /0\.1 degree/, 'the telemetry rounding text moved with the card');
    await h.evalJs(`document.querySelector('#setcard-location .loc-rowbtn').click()`);
    assert.ok(await h.until(`!!document.getElementById('locDlg')`, 8000), 'Change opens the global dialog on a plain-HTTP page');
    await h.evalJs(`var d = document.getElementById('locDlg'); if (d) d.dispatchEvent(new Event('cancel', { cancelable: true }))`);
    await h.until(`!document.getElementById('locDlg')`, 5000);
    await h.evalJs(`var i = document.getElementById('setSearch'); i.value = 'location'; i.dispatchEvent(new Event('input', { bubbles: true }))`);
    assert.ok(await h.until(`!!document.getElementById('setcard-location')`, 8000), 'the search for "location" shows the card');
    await h.evalJs(`var i = document.getElementById('setSearch'); i.value = 'zzzz'; i.dispatchEvent(new Event('input', { bubbles: true }))`);
    assert.ok(await h.until(`!document.getElementById('setcard-location')`, 8000), 'an unrelated search hides it');
  } finally { await h.close(); }
});

test('L3a: Set up a source lands on the weather switch, with the pointer row in view', { skip }, async () => {
  const dev = mkDev(52.09, 5.12, false);
  dev.status = Object.assign({}, dev.status, { active: false, outside_temp_missing: true });
  const h = await start(dev, 'simple');
  try {
    await h.evalJs(`document.querySelector('.seg[data-page="sat"]').click()`);
    assert.ok(await h.until(`(function(){ var b = document.querySelector('#satStateSub button'); return !!b && b.textContent === 'Set up a source'; })()`, 12000));
    await h.evalJs(`document.querySelector('#satStateSub button').click()`);
    assert.ok(await h.until(`!!document.querySelector('#satSetL4 .srow[data-key="satweatherenable"]')`, 8000));
    const r = JSON.parse(await h.evalJs(`(function(){ var a = document.activeElement, row = a && a.closest('.srow'), ptr = document.querySelector('#satSetL4 .srow.loc-row');
      return JSON.stringify({ view: document.getElementById('satBody').className, key: row ? row.dataset.key : (a || {}).tagName, ptr: !!ptr && !!ptr.offsetParent,
        page: document.getElementById('page-sat').classList.contains('active') }); })()`));
    assert.equal(r.page, true); assert.equal(r.view, 'sv-settings');
    assert.equal(r.key, 'satweatherenable', 'focus on the weather switch'); assert.equal(r.ptr, true, 'the pointer row is visible next to it');
  } finally { await h.close(); }
});

test('L3b: the Technical hint link and the pointer button land on the Settings card heading, also after the settings refetch lands', { skip }, async () => {
  const dev = mkDev(0, 0, true);   // opted out: no page-load dialog over the page; the hint 'Set your location' shows on a plain-HTTP page without a sun source
  dev.status = Object.assign({}, dev.status, { sun_elevation_source: 'calc' });
  const h = await start(dev, 'control', SLOW_REFETCH + HTTP_ONLY);
  try {
    await h.evalJs(`document.querySelector('.seg[data-page="sat"]').click()`);
    assert.ok(await h.until(`(function(){ var b = document.querySelector('#satLocHint button'); return !!b && !document.getElementById('satLocHint').hidden; })()`, 15000), 'the hint link shows');
    assert.equal(await h.evalJs(`document.querySelector('#satLocHint button').textContent`), 'Settings › Location');
    await h.evalJs(`document.querySelector('#satLocHint button').click()`);
    assert.ok(await h.until(`document.getElementById('page-settings').classList.contains('active') && !!document.getElementById('setcard-location')`, 8000));
    // the refetch started by showPage('settings') lands 700 ms later and rebuilds #setCols: the focus must be on the heading AFTER that
    await new Promise((r) => setTimeout(r, 1800));
    const f = await h.evalJs(`(function(){ var h3 = document.querySelector('#setcard-location h3'); return JSON.stringify({ on: document.activeElement === h3, tag: (document.activeElement || {}).tagName,
      cat: document.querySelector('#setRail .rail-item.active').dataset.cat }); })()`);
    assert.deepEqual(JSON.parse(f), { on: true, tag: 'H3', cat: 'system' }, 'card heading focused after the refetch');
  } finally { await h.close(); }
  // from a cold start: the Settings page was never opened, setData comes from the first fetch
  const h2 = await start(mkDev(52.09, 5.12, false), 'settings', SLOW_REFETCH);
  try {
    await openWeather(h2);
    await h2.evalJs(`document.querySelector('#satSetL4 .loc-rowbtn').click()`);
    assert.ok(await h2.until(`document.getElementById('page-settings').classList.contains('active') && !!document.getElementById('setcard-location')`, 8000));
    await new Promise((r) => setTimeout(r, 1800));
    assert.equal(await h2.evalJs(`document.activeElement === document.querySelector('#setcard-location h3')`), true, 'pointer button: heading focused after the refetch');
  } finally { await h2.close(); }
});

test('L4 guard: the direct dialog buttons stay (banner, tune, Technical Change location), and nothing opens the SAT Location row any more', () => {
  const src = fs.readFileSync(path.join(DATA, 'v2.js'), 'utf8');
  assert.doesNotMatch(src, /satOpenSetting\('location'\)/, "no caller opens a SAT 'location' row");
  assert.match(src, /function satOpenWeatherSettings\(\) \{ satOpenSetting\('satweatherenable'\); \}/, 'the source link opens the weather switch');
  assert.match(src, /function satOpenLocation\(\) \{ openLocationCard\(\); \}/, 'the location links open the Settings card');
  assert.match(src, /addEventListener\('click', pointer \? satOpenLocation : locOpenDialog\)/, 'the Settings card button opens the dialog, the pointer opens the card');
  assert.equal((src.match(/addEventListener\('click', locOpenDialog\)/g) || []).length, 4, 'four direct dialog buttons stay: no-location banner, tune needs location, Change location, hint Set location');
});

const readJson = (f) => JSON.parse(fs.readFileSync(path.join(path.dirname(DATA), '..', '..', 'i18n', f), 'utf8'));
test('L5 texts: four new keys in en, nl, de, el; no pack says "Location & weather"; the links name Settings › Location', () => {
  const en = fs.readFileSync(path.join(DATA, 'v2.js'), 'utf8');
  for (const k of ['loc_ptr_btn', 'loc_ptr_btn_aria', 'loc_ptr_hint_set', 'loc_ptr_hint_unset', 'loc_ptr_hint_off']) assert.match(en, new RegExp('"' + k + '": "[^"]+"'), 'en has sat.' + k);
  for (const code of ['nl', 'de', 'el', 'it']) {
    const pack = readJson(code + '.json');
    for (const k of ['loc_ptr_btn', 'loc_ptr_btn_aria', 'loc_ptr_hint_set', 'loc_ptr_hint_unset', 'loc_ptr_hint_off']) {
      assert.ok(pack.sat && typeof pack.sat[k] === 'string' && pack.sat[k].length > 3, code + ' has sat.' + k);
    }
    assert.ok(pack.sat.loc_ptr_btn_aria.toLowerCase().includes(pack.sat.loc_ptr_btn.toLowerCase()), code + ': the accessible name holds the visible button text (WCAG 2.5.3)');
    const text = JSON.stringify(pack);
    assert.doesNotMatch(text, /Location & weather|Locatie en weer|Standort und Wetter|Τοποθεσία και καιρός/, code + ': no pack keeps the old card name');
    assert.match(pack.tools.sat_geo_link, /›/, code + ' link has the Settings › Location separator');
    assert.doesNotMatch(pack.tools.sat_geo_link, /SAT/, code + ' link no longer names SAT Settings');
  }
  assert.doesNotMatch(en, /Location & weather/, 'en: no "Location & weather"');
  assert.match(en, /"sat_geo_link": "Settings › Location"/);
});
