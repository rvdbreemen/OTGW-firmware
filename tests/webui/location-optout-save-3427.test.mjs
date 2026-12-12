// TASK-3427 AC4 and AC5, in the page: the REAL data/v2.html + v2.js in headless Chrome against a fake device that follows the firmware rule
// of TASK-3341 (ADR-336): while a user is opted out every place write is ignored, only an explicit ui_locationoptout=false ends the
// opt-out, and an opt-out empties the stored place. Synthetic data only (52.09 / 5.12 and 52.37 / 4.90). Nothing leaves this machine:
// both third-party services of the dialog are answered with a failure, so the dialog always lands in manual entry.
//
//   T7  (AC4): after "Do not use a location" the Settings card draws "Not used", with exactly one settings GET after the opt-out POST
//              (the read back). The model the card draws from no longer holds the place the gateway just emptied.
//   T7b (AC4): the same opt-out, then the SAT Weather pointer row shows "Not used" as well, without a page reload.
//   T8  (AC5): saving a place while opted out posts ui_locationoptout=false FIRST, then satweatherlat, then satweatherlon, and the card
//              shows the new place.
//   T9  (AC5): when the second coordinate fails after the flag was cleared, the flag is set again and no half-changed place is left.
//   T10 (AC5): when the first coordinate fails after the flag was cleared, the flag is set again as well.
//   T11 (AC5): a user who is not opted out sees the order unchanged: lat, lon, and no ui_locationoptout POST.
//
// Old-vs-fix: OTGW_DATA_DIR=<a copy of data/ whose v2.js is the one of commit 276e14ebb> shows T7 to T9 red (that v2.js has the
// Location card but neither the read back after the opt-out nor the flag-first order).
// Run: node --test tests/webui/location-optout-save-3427.test.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { startPage, CHROME } from './lib/page-harness.mjs';

const skip = !CHROME && 'no Chrome';
const HERE = path.dirname(new URL(import.meta.url).pathname.replace(/^\/([A-Za-z]:)/, '$1'));
const PACKS = path.join(HERE, '..', '..', 'i18n');

// Every test ends with its Chrome closed, also when a step hangs.
const OPEN = [];
async function closeAll() { for (const h of OPEN.splice(0)) { try { await h.close(); } catch { /* already closed */ } } }
function T(name, fn) {
  test(name, { skip, timeout: 170000 }, async () => {
    let to;
    try { await Promise.race([fn(), new Promise((_, rej) => { to = setTimeout(() => rej(new Error('hard limit: test took over 150 s')), 150000); })]); }
    finally { clearTimeout(to); await closeAll(); }
  });
}

// Both third-party services fail at once: the dialog never gets a place from outside and falls back to typing.
const NO_NET = `(function(){ var real = window.fetch.bind(window);
  window.fetch = function (url, init) { var u = '' + url;
    if (u.indexOf('get.geojs.io') >= 0 || u.indexOf('geocoding-api.open-meteo.com') >= 0) return Promise.reject(new TypeError('Failed to fetch'));
    return real(url, init); }; })();`;

// The fake device. failName: the POST of that setting answers 500 once (then works again).
function device({ lat, lon, optout, failName = '', sat = false }) {
  const B = (v) => ({ value: v, type: 'b' });
  const store = {
    hostname: { value: 'otgw', type: 's', maxlen: 32 }, ledblink: B(true),
    satweatherlat: { value: lat, type: 'f' }, satweatherlon: { value: lon, type: 'f' },
    ui_onboarded: B(true), sat_onboarded: B(true), ui_locationoptout: B(optout),
    updatecheck: B(false), updatecheckasked: B(true)
  };
  if (sat) {   // what the SAT Settings view needs to draw its Weather topic (synthetic)
    const I = (v) => ({ value: v, type: 'i' });
    Object.assign(store, { satenabled: B(true), satsource: I(1), satroomsource: I(0), satweatherenable: B(true), satweatherinterval: I(1), satsummersimmer: B(false),
      satsummerthreshold: I(1), satsummerminhours: I(1), satwindowdetect: B(false), satwindowminsec: I(1), satsolargain: B(false), satsolarminrise: I(1),
      satsolaroffset: I(1), satsolarminelev: I(1), satsolarfreezeint: I(1) });
  }
  let failLeft = failName ? 1 : 0;
  const api = (method, p, search, body) => {
    if (p.endsWith('/v2/settings')) {
      if (method === 'POST') {
        const b = JSON.parse(body);
        if (b.name === failName && failLeft > 0) { failLeft--; return { __status: 500 }; }
        if (b.name === 'ui_locationoptout') {
          store.ui_locationoptout.value = !!b.value;
          if (b.value) { store.satweatherlat.value = 0; store.satweatherlon.value = 0; }   // an opt-out empties the stored place
        } else if ((b.name === 'satweatherlat' || b.name === 'satweatherlon') && !store.ui_locationoptout.value) {
          store[b.name].value = b.value;                                                    // while opted out every place write is ignored
        }
        return { status: 'ok' };
      }
      return { settings: store };
    }
    if (p.endsWith('/v2/sat/status')) return sat ? { enabled: true, active: true, boiler_status: 'idle', target_temp: 20, room_temp: 19.5 } : undefined;
    if (p.endsWith('/v2/sat/weather')) return sat ? { enabled: true, latitude: store.satweatherlat.value, longitude: store.satweatherlon.value } : { enabled: false };
    if (p.endsWith('/v2/device/info')) return { device: { hostname: 'otgw', otdirectavailable: false, otcommandinterface: 'PIC' } };
    if (p.endsWith('/v2/health')) return { health: { otcommandinterface: 'PIC', otgwconnected: true, wifirssi: -60 } };
    return undefined;
  };
  return { store, api };
}
// the language packs are not in data/ in the repo (the build copies them); serve them
const asset = (p, q, s) => {
  const m = p.match(/^\/i18n\/([a-z]+)\.json$/);
  if (!m) return false;
  const f = path.join(PACKS, m[1] + '.json');
  if (!fs.existsSync(f)) return false;
  s.writeHead(200, { 'content-type': 'application/json' }); s.end(fs.readFileSync(f)); return true;
};
async function open(dev) {
  const d = device(dev);
  const h = await startPage({ api: d.api, asset, width: 1280, height: 900,
    beforeScript: `try{localStorage.setItem('otgw.lang','en');${dev.sat ? "localStorage.setItem('otgw-v2-satview','settings');" : ''}}catch(e){}` + NO_NET });
  OPEN.push(h);
  assert.ok(await h.until(`!!document.querySelector('.connsum')`, 60000), 'v2.js started');
  return { h, d };
}
const posts = (h) => h.log.filter((l) => l.startsWith('POST ') && l.includes('/v2/settings')).map((l) => JSON.parse(l.slice(l.indexOf('{'))));
const settingsGets = (h) => h.log.filter((l) => l.startsWith('GET ') && l.includes('/v2/settings')).length;
const dlg = (h, expr) => h.evalJs(`(function(){var d=document.getElementById('locDlg');return d?(${expr}):null})()`);
const clickLoc = (h, what) => h.evalJs(`(function(){var b=document.querySelector('#locDlg [data-loc="${what}"]');if(!b)return false;b.click();return true})()`);
const setVal = (h, id, v) => h.evalJs(`(function(){var e=document.getElementById('${id}');e.value=${JSON.stringify(v)};e.dispatchEvent(new Event('input',{bubbles:true}))})()`);
const CARD_TXT = `(function(){var e=document.querySelector('#setcard-location .loc-val-txt');return e?e.textContent:null})()`;
const typeForm = async (h) => {
  if (!(await h.until(`!!document.querySelector('#locDlg #locLat') || !!document.querySelector('#locDlg [data-loc="tab"]')`, 20000))) return false;
  await h.evalJs(`(function(){var b=document.querySelector('#locDlg [data-loc="tab"][data-tab="type"]');if(b&&!document.querySelector('#locDlg #locLat'))b.click();})()`);
  return h.until(`!!document.querySelector('#locDlg #locLat')`, 5000);
};
async function openCard(h, expectedTxt) {
  await h.evalJs(`document.querySelector('button.seg[data-page="settings"]').click()`);
  assert.ok(await h.until(`!!document.querySelector('#setcard-location .srow.loc-row')`, 20000), 'the Location card');
  assert.ok(await h.until(`(${CARD_TXT}) === ${JSON.stringify(expectedTxt)}`, 10000), 'the card starts at ' + expectedTxt + ', now: ' + await h.evalJs(CARD_TXT));
}

T('T7 opt-out: the card draws Not used after the settings were read back', async () => {
  const { h, d } = await open({ lat: 52.09, lon: 5.12, optout: false });
  await openCard(h, '52.09, 5.12');
  await h.evalJs(`document.querySelector('#setcard-location .loc-rowbtn').click()`);
  assert.ok(await h.until(`!!document.querySelector('#locDlg [data-loc="optout"]')`, 20000), 'the opt-out link in the dialog');
  await clickLoc(h, 'optout');
  assert.ok(await h.until(`!!document.querySelector('#locDlg [data-loc="optout-yes"]')`, 5000), 'the confirm step');
  const getsBefore = settingsGets(h);
  await clickLoc(h, 'optout-yes');
  assert.ok(await h.until(`!document.getElementById('locDlg')`, 15000), 'the dialog closed after the opt-out');
  assert.deepEqual(posts(h), [{ name: 'ui_locationoptout', value: true }], 'one POST: the flag');
  assert.equal(settingsGets(h) - getsBefore, 1, 'exactly one settings GET after the opt-out POST: the read back');
  assert.equal(d.store.ui_locationoptout.value, true); assert.equal(d.store.satweatherlat.value, 0, 'the device emptied the place');
  assert.ok(await h.until(`(${CARD_TXT}) === 'Not used'`, 10000),
    'the card draws Not used, not the old place (now: ' + await h.evalJs(CARD_TXT) + ')');
});

T('T8 save while opted out: the flag is cleared first, then lat, then lon, and the card shows the new place', async () => {
  const { h, d } = await open({ lat: 0, lon: 0, optout: true });
  await openCard(h, 'Not used');
  await h.evalJs(`document.querySelector('#setcard-location .loc-rowbtn').click()`);
  assert.ok(await typeForm(h), 'the coordinate form');
  await setVal(h, 'locLat', '52.37'); await setVal(h, 'locLon', '4.90'); await clickLoc(h, 'use-coords');
  assert.ok(await h.until(`/Location saved/.test((document.getElementById('locDlg')||{}).innerText||'')`, 15000), 'the saved line');
  assert.deepEqual(posts(h), [{ name: 'ui_locationoptout', value: false }, { name: 'satweatherlat', value: 52.37 }, { name: 'satweatherlon', value: 4.9 }],
    'flag first, then lat, then lon');
  assert.equal(d.store.ui_locationoptout.value, false); assert.equal(d.store.satweatherlat.value, 52.37); assert.equal(d.store.satweatherlon.value, 4.9);
  assert.ok(await h.until(`!document.getElementById('locDlg')`, 10000), 'the dialog closes by itself after the saved line');
  assert.ok(await h.until(`(${CARD_TXT}) === '52.37, 4.90'`, 10000), 'the card shows the new place (now: ' + await h.evalJs(CARD_TXT) + ')');
});

T('T9 the second coordinate fails after the flag was cleared: the opt-out is set again and no half-changed place is left', async () => {
  const { h, d } = await open({ lat: 0, lon: 0, optout: true, failName: 'satweatherlon' });
  await openCard(h, 'Not used');
  await h.evalJs(`document.querySelector('#setcard-location .loc-rowbtn').click()`);
  assert.ok(await typeForm(h), 'the coordinate form');
  await setVal(h, 'locLat', '52.37'); await setVal(h, 'locLon', '4.90'); await clickLoc(h, 'use-coords');
  assert.ok(await h.until(`!!document.querySelector('#locDlg [data-loc="retry"]') || !!document.querySelector('#locDlg [data-loc="cancel-fail"]')`, 15000), 'the save failure view');
  assert.equal(await dlg(h, `/Location saved/.test(d.innerText)`), false, 'no saved line');
  assert.equal(d.store.ui_locationoptout.value, true, 'the opt-out is set again');
  assert.equal(d.store.satweatherlat.value, 0); assert.equal(d.store.satweatherlon.value, 0, 'no half-changed place');
  const names = posts(h).map((b) => b.name + '=' + b.value);
  assert.equal(names[0], 'ui_locationoptout=false', 'the flag was cleared first');
  assert.equal(names[names.length - 1], 'ui_locationoptout=true', 'and put back last');
});

T('T7b opt-out: the SAT Weather pointer row shows Not used too, without a reload', async () => {
  const { h } = await open({ lat: 52.09, lon: 5.12, optout: false, sat: true });
  await openCard(h, '52.09, 5.12');
  await h.evalJs(`document.querySelector('#setcard-location .loc-rowbtn').click()`);
  assert.ok(await h.until(`!!document.querySelector('#locDlg [data-loc="optout"]')`, 20000), 'the opt-out link in the dialog');
  await clickLoc(h, 'optout'); await clickLoc(h, 'optout-yes');
  assert.ok(await h.until(`!document.getElementById('locDlg')`, 15000), 'the dialog closed after the opt-out');
  await h.evalJs(`document.querySelector('.seg[data-page="sat"]').click()`);
  assert.ok(await h.until(`!!document.querySelector('#satSetL4 .srow')`, 15000), 'SAT settings rendered');
  await h.evalJs(`document.querySelector('#satSetRail .rail-item[data-topic="weather"]').click()`);
  const PTR = `(function(){var e=document.querySelector('#satSetL4 .srow.loc-row .loc-val-txt');return e?e.textContent:null})()`;
  assert.ok(await h.until(`(${PTR}) !== null`, 8000), 'the pointer row on show');
  assert.equal(await h.evalJs(PTR), 'Not used', 'the pointer row follows the opt-out');
});

T('T10 the first coordinate fails after the flag was cleared: the opt-out is set again', async () => {
  const { h, d } = await open({ lat: 0, lon: 0, optout: true, failName: 'satweatherlat' });
  await openCard(h, 'Not used');
  await h.evalJs(`document.querySelector('#setcard-location .loc-rowbtn').click()`);
  assert.ok(await typeForm(h), 'the coordinate form');
  await setVal(h, 'locLat', '52.37'); await setVal(h, 'locLon', '4.90'); await clickLoc(h, 'use-coords');
  assert.ok(await h.until(`!!document.querySelector('#locDlg [data-loc="retry"]') || !!document.querySelector('#locDlg [data-loc="cancel-fail"]')`, 15000), 'the save failure view');
  assert.deepEqual(posts(h).map((b) => b.name + '=' + b.value), ['ui_locationoptout=false', 'satweatherlat=52.37', 'ui_locationoptout=true'], 'flag, the refused lat, the flag again');
  assert.equal(d.store.ui_locationoptout.value, true); assert.equal(d.store.satweatherlat.value, 0); assert.equal(d.store.satweatherlon.value, 0);
});

T('T11 a user who is not opted out: lat, lon, no flag POST', async () => {
  const { h, d } = await open({ lat: 52.09, lon: 5.12, optout: false });
  await openCard(h, '52.09, 5.12');
  await h.evalJs(`document.querySelector('#setcard-location .loc-rowbtn').click()`);
  assert.ok(await typeForm(h), 'the coordinate form');
  await setVal(h, 'locLat', '52.37'); await setVal(h, 'locLon', '4.90'); await clickLoc(h, 'use-coords');
  assert.ok(await h.until(`/Location saved/.test((document.getElementById('locDlg')||{}).innerText||'')`, 15000), 'the saved line');
  assert.deepEqual(posts(h), [{ name: 'satweatherlat', value: 52.37 }, { name: 'satweatherlon', value: 4.9 }], 'lat then lon, nothing else');
  assert.equal(d.store.ui_locationoptout.value, false);
  assert.ok(await h.until(`(${CARD_TXT}) === '52.37, 4.90'`, 10000), 'the card shows the new place (now: ' + await h.evalJs(CARD_TXT) + ')');
});
