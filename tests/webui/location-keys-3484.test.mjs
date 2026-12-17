// TASK-3484: the gateway returns the location under locationlat/locationlon (TASK-3341, ADR-336) and, for older clients, under the
// old names satweatherlat/satweatherlon (same value). The web UI only knew the old pair, so the new pair fell into the generic
// renderer and showed up as raw "Locationlat" / "Locationlon" rows in the Settings > System card, next to the Location card.
//
//   K1  no raw row for the new keys, for every key set a gateway can send (both pairs, only the new pair, only the old pair);
//       the Location card still draws the place.
//   K2  the dialog saves under the new names when the gateway sent them, and under the old names for a firmware that only has them.
//
// Real v2.html/v2.js in headless Chrome against a fake device; coordinates are synthetic (52.09 / 5.12).
// The fake gateway aliases the pairs like the firmware does: a POST under either name sets the same place.
//
// Run: node --test tests/webui/location-keys-3484.test.mjs
// Old-vs-fix: OTGW_DATA_DIR=<an older copy of data/> shows K1 (both, new) and K2 (both, new) red on the old v2.js.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { startPage, CHROME } from './lib/page-harness.mjs';

const skip = !CHROME && 'no Chrome';
const HERE = path.dirname(new URL(import.meta.url).pathname.replace(/^\/([A-Za-z]:)/, '$1'));
const PACKS = path.join(HERE, '..', '..', 'i18n');
const PLACE = { lat: 52.09, lon: 5.12 };

const OPEN = [];
async function closeAll() { for (const h of OPEN.splice(0)) { try { await h.close(); } catch { /* already closed */ } } }
function T(name, fn) {
  test(name, { skip, timeout: 170000 }, async () => {
    let to;
    try { await Promise.race([fn(), new Promise((_, rej) => { to = setTimeout(() => rej(new Error('hard limit: test took over 150 s')), 150000); })]); }
    finally { clearTimeout(to); await closeAll(); }
  });
}

// pairs: 'both' (the firmware of TASK-3341), 'new' (a later firmware that drops the aliases), 'old' (a firmware from before TASK-3341)
function device(pairs, lat, lon) {
  const F = (v) => ({ value: v, type: 'f' });
  const B = (v) => ({ value: v, type: 'b' });
  const place = { lat, lon };
  const store = { hostname: { value: 'otgw', type: 's', maxlen: 32 }, ui_onboarded: B(true), sat_onboarded: B(true), ui_locationoptout: B(false),
    updatecheck: B(false), updatecheckasked: B(true) };
  const sync = () => {
    if (pairs !== 'old') { store.locationlat = F(place.lat); store.locationlon = F(place.lon); }
    if (pairs !== 'new') { store.satweatherlat = F(place.lat); store.satweatherlon = F(place.lon); }
  };
  sync();
  const posts = [];
  const api = (method, p, search, body) => {
    if (p.endsWith('/v2/settings')) {
      if (method === 'POST') {
        const b = JSON.parse(body);
        posts.push(b.name);
        if (b.name === 'locationlat' || b.name === 'satweatherlat') place.lat = b.value;
        if (b.name === 'locationlon' || b.name === 'satweatherlon') place.lon = b.value;
        if (b.name in store) { store[b.name].value = b.value; sync(); }
        return { status: 'ok' };
      }
      return { settings: store };
    }
    if (p.endsWith('/v2/sat/weather')) return { enabled: false };
    if (p.endsWith('/v2/device/info')) return { device: { hostname: 'otgw', otdirectavailable: false, otcommandinterface: 'PIC' } };
    if (p.endsWith('/v2/health')) return { health: { otcommandinterface: 'PIC', otgwconnected: true, wifirssi: -60 } };
    return undefined;
  };
  return { api, posts };
}

// no outside call in these tests: the two named location services fail at once, so the dialog lands in manual entry
const NO_OUTSIDE = `(function(){ var real = window.fetch.bind(window); window.fetch = function (u, i) {
  var s = '' + u; if (s.indexOf('get.geojs.io') >= 0 || s.indexOf('geocoding-api.open-meteo.com') >= 0) return Promise.reject(new TypeError('Failed to fetch'));
  return real(u, i); }; })();`;
const HTTP_ONLY = "try { Object.defineProperty(window, 'isSecureContext', { value: false }); } catch (e) {}";
const asset = (p, q, s) => {
  const m = p.match(/^\/i18n\/([a-z]+)\.json$/);
  if (!m) return false;
  const f = path.join(PACKS, m[1] + '.json');
  if (!fs.existsSync(f)) return false;
  s.writeHead(200, { 'content-type': 'application/json' }); s.end(fs.readFileSync(f)); return true;
};
async function open(pairs, lat, lon) {
  const d = device(pairs, lat, lon);
  const h = await startPage({ api: d.api, asset, beforeScript: HTTP_ONLY + NO_OUTSIDE, width: 1280, height: 1600 });
  OPEN.push(h);
  assert.ok(await h.until(`!!document.querySelector('.connsum')`, 60000), 'v2.js started');
  return { h, d };
}
const setVal = (h, id, v) => h.evalJs(`(function(){var e=document.getElementById('${id}');e.value=${JSON.stringify(v)};e.dispatchEvent(new Event('input',{bubbles:true}))})()`);
const typeForm = async (h) => {
  if (!(await h.until(`!!document.querySelector('#locDlg #locLat') || !!document.querySelector('#locDlg [data-loc="tab"]')`, 20000))) return false;
  await h.evalJs(`(function(){var b=document.querySelector('#locDlg [data-loc="tab"][data-tab="type"]');if(b&&!document.querySelector('#locDlg #locLat'))b.click();})()`);
  return h.until(`!!document.querySelector('#locDlg #locLat')`, 5000);
};

for (const pairs of ['both', 'new', 'old']) {
  T(`K1 ${pairs}: System card shows no raw location row, the Location card draws the place`, async () => {
    const { h } = await open(pairs, PLACE.lat, PLACE.lon);
    await h.evalJs(`document.querySelector('.seg[data-page="settings"]').click()`);
    assert.ok(await h.until(`!!document.getElementById('setcard-location')`, 15000), 'the Location card is in System');
    const r = JSON.parse(await h.evalJs(`(function(){
      var cols = document.getElementById('setCols') || document.getElementById('page-settings');
      var keyed = [].map.call(cols.querySelectorAll('[data-key]'), function (e) { return e.getAttribute('data-key'); });
      return JSON.stringify({ rawRows: keyed.filter(function (k) { return /^location(lat|lon)$|^satweatherl(at|on)$/.test(k); }),
        rawText: /Location(lat|lon)/.test(cols.innerText), val: document.querySelector('#setcard-location .loc-val-txt').textContent,
        sysRows: [].map.call(cols.querySelectorAll('.srow .slbl'), function (e) { return e.firstChild ? e.firstChild.textContent : ''; }) }); })()`));
    assert.deepEqual(r.rawRows, [], 'no row is keyed on a location setting');
    assert.equal(r.rawText, false, 'the text "Locationlat" / "Locationlon" is nowhere on the page');
    assert.equal(r.val, '52.09, 5.12', 'the Location card draws the place');
  });
}

for (const [pairs, kLat, kLon] of [['both', 'locationlat', 'locationlon'], ['new', 'locationlat', 'locationlon'], ['old', 'satweatherlat', 'satweatherlon']]) {
  T(`K2 ${pairs}: a saved place is written as ${kLat} then ${kLon}`, async () => {
    const { h, d } = await open(pairs, 0, 0);   // 0,0 = not set: the dialog asks by itself
    assert.ok(await typeForm(h), 'the dialog shows the coordinate form');
    await setVal(h, 'locLat', '52,0907'); await setVal(h, 'locLon', '5,1214');
    await h.evalJs(`document.querySelector('#locDlg [data-loc="use-coords"]').click()`);
    assert.ok(await h.until(`/Location saved/.test((document.getElementById('locDlg') || {}).innerText || '')`, 10000), 'saved');
    assert.deepEqual(d.posts.filter((n) => /^(location|satweather)l(at|on)$/.test(n)), [kLat, kLon]);
    assert.equal(await h.evalJs(`document.querySelector('#setcard-location') ? document.querySelector('#setcard-location .loc-val-txt').textContent : 'no card yet'`) !== '0.00, 0.00', true, 'the card does not show the old 0,0');
  });
}
