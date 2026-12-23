// TASK-3227 (ADR-318): the location dialog. The REAL data/v2.html + v2.js in headless Chrome against a fake device (settings and
// health answered by the test) and a mocked get.geojs.io / geocoding-api.open-meteo.com (the page's fetch is wrapped before v2.js
// runs; nothing leaves this machine). All data is synthetic (TEST-NET address, a made-up place).
//
// Proves: the lookup starts without a click only while satweatherlat and satweatherlon are both 0 and the user has not opted
// out; both services get credentials 'omit', referrerPolicy 'no-referrer', cache 'no-store'; nothing is saved before a click;
// every failure (429, timeout, blocked, malformed, a 0,0 answer, no search results) lands in manual entry and never POSTs a
// coordinate; saved values are 2 decimals, posted lat then lon, then read back; a failed second POST puts the first back; the
// opt-out is a deliberate two-step choice stored on the gateway; the wizard has a location step; the Settings row and the
// phone layout (320, 375: no horizontal scroll, targets >= 44 px, the primary button on the first screen).
// OTGW_DATA_DIR=<older data dir> shows it red.
//
// Run: node --test tests/webui/location-dialog-3227.test.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { startPage, CHROME, sleep, DATA } from './lib/page-harness.mjs';

const skip = !CHROME && 'no Chrome';
const HERE = path.dirname(new URL(import.meta.url).pathname.replace(/^\/([A-Za-z]:)/, '$1'));
const PACKS = path.join(HERE, '..', '..', 'i18n');

const GEO_OK = { ip: '203.0.113.9', latitude: '52.0907', longitude: '5.1214', city: 'Teststad', region: 'Testland', country: 'Netherlands', country_code: 'NL', accuracy: 20 };
const RESULTS = { results: [
  { name: 'Teststad', admin1: 'Testland', country: 'Netherlands', latitude: 52.0907, longitude: 5.1214 },
  { name: 'Teststad', admin1: 'Other', country: 'Belgium', latitude: 50.8503, longitude: 4.3517 }] };

// Every test ends: a hard limit per test, and every Chrome it opened is closed in a finally, also when a step hangs
// (a hung run once held the shared test-Chrome slot for 75 minutes).
const OPEN = [];
async function closeAll() { for (const h of OPEN.splice(0)) { try { await h.close(); } catch { /* already closed */ } } }
function T(name, fn) {
  test(name, { skip, timeout: 170000 }, async () => {
    let to;
    try { await Promise.race([fn(), new Promise((_, rej) => { to = setTimeout(() => rej(new Error('hard limit: test took over 150 s')), 150000); })]); }
    finally { clearTimeout(to); await closeAll(); }
  });
}

function mockScript(plan) {
  return `(function(){
    var plan=${JSON.stringify(plan)}, real=window.fetch.bind(window); window.__ext=[];
    window.fetch=function(url,init){
      var u=''+url, kind=u.indexOf('get.geojs.io')>=0?'geo':(u.indexOf('geocoding-api.open-meteo.com')>=0?'search':null);
      if(!kind) return real(url,init);
      window.__ext.push({kind:kind,url:u,credentials:init&&init.credentials,referrerPolicy:init&&init.referrerPolicy,cache:init&&init.cache});
      var p=plan[kind]||{throw:true};
      if(p.hang) return new Promise(function(res,rej){ if(init&&init.signal) init.signal.addEventListener('abort',function(){rej(new DOMException('aborted','AbortError'));}); });
      if(p.throw) return Promise.reject(new TypeError('Failed to fetch'));
      return Promise.resolve(new Response(p.raw!==undefined?p.raw:JSON.stringify(p.body),{status:p.status||200,headers:{'content-type':'application/json'}}));
    };})();`;
}

function device({ lat = 0, lon = 0, optout = false, onboarded = true, failName = '', weather = null } = {}) {
  const B = (v) => ({ value: v, type: 'b' });
  const store = {
    hostname: { value: 'otgw', type: 's', maxlen: 32 }, ledblink: B(true),
    satweatherlat: { value: lat, type: 'f' }, satweatherlon: { value: lon, type: 'f' },
    ui_onboarded: B(onboarded), sat_onboarded: B(true), ui_locationoptout: B(optout),
    updatecheck: B(false), updatecheckasked: B(true)
  };
  const api = (method, p, search, body) => {
    if (p.endsWith('/v2/settings')) {
      if (method === 'POST') {
        const b = JSON.parse(body);
        if (b.name === failName) return { __status: 500 };
        if (store[b.name]) store[b.name].value = b.value;
        return { status: 'ok' };
      }
      return { settings: store };
    }
    if (p.endsWith('/v2/sat/weather')) return weather || { enabled: false };
    if (p.endsWith('/v2/device/info')) return { device: { hostname: 'otgw', otdirectavailable: false, otcommandinterface: 'PIC' } };
    if (p.endsWith('/v2/health')) return { health: { otcommandinterface: 'PIC', otgwconnected: true, wifirssi: -60, remote_telemetry: { ask: false, optin: 0, psram: true, id: '', state: 'off' } } };   // TASK-3342 M11
    return undefined;
  };
  return { store, api };
}

// the packs are not in data/ in the repo (the build copies them); serve them, and optionally the page with the place search switched on
function assetFor({ search = true, packDelay = 0 } = {}) {
  return (p, q, s) => {
    const m = p.match(/^\/i18n\/([a-z]+)\.json$/);
    if (m) { const f = path.join(PACKS, m[1] + '.json'); if (fs.existsSync(f)) { const send = () => { s.writeHead(200, { 'content-type': 'application/json' }); s.end(fs.readFileSync(f)); }; if (packDelay) setTimeout(send, packDelay); else send(); return true; } return false; }
    if (!search && p === '/v2.js') {
      const js = fs.readFileSync(path.join(DATA, 'v2.js'), 'utf8').replace('var LOC_SEARCH_ENABLED = true;', 'var LOC_SEARCH_ENABLED = false;');
      s.writeHead(200, { 'content-type': 'application/javascript' }); s.end(js); return true;
    }
    return false;
  };
}

async function open({ plan = {}, dev = {}, width = 1400, search = true, lang, packDelay = 0 } = {}) {
  const d = device(dev);
  const pre = (lang ? `try{localStorage.setItem('otgw.lang','${lang}')}catch(e){}` : '') + mockScript(plan);
  const h = await startPage({ api: d.api, asset: assetFor({ search, packDelay }), beforeScript: pre, width, height: width > 800 ? 900 : 700 });
  OPEN.push(h);
  assert.ok(await h.until(`!!document.querySelector('.connsum')`, 60000), 'v2.js started');
  return { h, d };
}
const posts = (h) => h.log.filter((l) => l.startsWith('POST ') && l.includes('/v2/settings')).map((l) => JSON.parse(l.slice(l.indexOf('{'))));
const locPosts = (h) => posts(h).filter((b) => b.name === 'satweatherlat' || b.name === 'satweatherlon');
const dlg = (h, expr) => h.evalJs(`(function(){var d=document.getElementById('locDlg');return d?(${expr}):null})()`);
const clickLoc = (h, what) => h.evalJs(`(function(){var b=document.querySelector('#locDlg [data-loc="${what}"]');if(!b)return false;b.click();return true})()`);
const ext = (h) => h.evalJs(`window.__ext`);
// with the place search on, the coordinate form sits behind the second tab
const typeForm = async (h) => {
  if (!(await h.until(`!!document.querySelector('#locDlg #locLat') || !!document.querySelector('#locDlg [data-loc="tab"]')`, 20000))) return false;
  await h.evalJs(`(function(){var b=document.querySelector('#locDlg [data-loc="tab"][data-tab="type"]');if(b&&!document.querySelector('#locDlg #locLat'))b.click();})()`);
  return h.until(`!!document.querySelector('#locDlg #locLat')`, 5000);
};
const setVal = (h, id, v) => h.evalJs(`(function(){var e=document.getElementById('${id}');e.value=${JSON.stringify(v)};e.dispatchEvent(new Event('input',{bubbles:true}))})()`);

T('0,0: the lookup starts without a click, shows the place, saves nothing before the click', async () => {
  const { h } = await open({ plan: { geo: { body: GEO_OK } } });
  try {
    assert.ok(await h.until(`!!document.querySelector('#locDlg [data-loc="use-geo"]')`, 20000), 'found state with the Use this location button');
    const txt = await dlg(h, 'd.innerText');
    assert.match(txt, /Teststad/); assert.match(txt, /52\.09, 5\.12/); assert.match(txt, /accurate to about 20 km/);
    assert.match(txt, /outdoor temperature/); assert.ok(await h.until(`/0\\.1 degree/.test(document.getElementById('locDlg').innerText)`, 10000), '0.1 degree, after the health answer'); assert.match(txt, /geojs\.io/);
    assert.match(txt, /open-meteo.com/, 'the search is on, so the text names Open-Meteo');
    assert.equal(await dlg(h, `!!d.querySelector('.loc-credit')`), false, 'no credit in the GeoJS state: no Open-Meteo or GeoNames data is shown');
    const e = await ext(h);
    assert.equal(e.length, 1); assert.equal(e[0].kind, 'geo');
    assert.equal(e[0].url, 'https://get.geojs.io/v1/ip/geo.json');
    assert.deepEqual([e[0].credentials, e[0].referrerPolicy, e[0].cache], ['omit', 'no-referrer', 'no-store']);
    assert.deepEqual(locPosts(h), [], 'nothing saved before the click');
    assert.equal(await h.evalJs(`document.activeElement && document.activeElement.id`), 'locUse', 'focus moved to the primary button');
    await clickLoc(h, 'use-geo');
    assert.ok(await h.until(`/Location saved/.test((document.getElementById('locDlg')||{}).innerText||'')`, 10000), 'saved line');
    assert.deepEqual(locPosts(h), [{ name: 'satweatherlat', value: 52.09 }, { name: 'satweatherlon', value: 5.12 }], 'lat then lon, 2 decimals');
    const order = h.log.filter((l) => l.includes('/v2/settings')).map((l) => l.split(' ')[0]);
    assert.equal(order[order.length - 1], 'GET', 'a read back follows the POSTs');
    assert.match(await dlg(h, 'd.innerText'), /52\.1, 5\.1/, 'telemetry would get 0.1 degree');
    assert.ok(await h.until(`!document.getElementById('locDlg')`, 5000), 'the dialog closes after 1.5 s');
    assert.deepEqual(h.exceptions, []);
  } finally { await h.close(); }
});

T('GeoJS failures (429, blocked, malformed, a 0,0 answer) land in manual entry and never save', async () => {
  const cases = { rate: { status: 429, body: {} }, blocked: { throw: true }, malformed: { raw: '<html>not json</html>' }, zero: { body: { latitude: '0', longitude: '0', country: 'x' } }, junk: { body: { latitude: 'abc', longitude: 5 } } };
  for (const [name, geo] of Object.entries(cases)) {
    const { h } = await open({ plan: { geo } });
    try {
      assert.ok(await typeForm(h), name + ': the coordinate form is shown');
      const txt = await dlg(h, 'd.innerText');
      assert.match(txt, /Could not look up your location/, name);
      assert.equal(await dlg(h, `!!d.querySelector('[data-loc="use-geo"]')`), false, name + ': no Use this location');
      assert.deepEqual(locPosts(h), [], name + ': nothing saved');
    } finally { await h.close(); }
  }
});

T('GeoJS timeout after 6 s falls through to manual entry', async () => {
  const { h } = await open({ plan: { geo: { hang: true } } });
  try {
    assert.equal(await dlg(h, `!!d.querySelector('.loc-ring')`) || await h.until(`!!document.querySelector('#locDlg .loc-ring')`, 5000), true, 'looking up first');
    assert.ok(await typeForm(h), 'the form after the limit');
    assert.deepEqual(locPosts(h), []);
  } finally { await h.close(); }
});

T('a stored location, or the opt-out, means no dialog and no service call', async () => {
  for (const dev of [{ lat: 52.09, lon: 5.12 }, { optout: true }]) {
    const { h } = await open({ plan: { geo: { body: GEO_OK } }, dev });
    try {
      await sleep(3000);
      assert.equal(await h.evalJs(`!!document.getElementById('locDlg')`), false, JSON.stringify(dev));
      assert.deepEqual(await ext(h), [], 'no request to either service');
    } finally { await h.close(); }
  }
});

T('typed coordinates: comma accepted, ranges and 0,0 refused, saved as 2 decimals', async () => {
  const { h } = await open({ plan: { geo: { throw: true } } });
  try {
    assert.ok(await typeForm(h));
    for (const [la, lo, re] of [['95', '5', /between -90 and 90/], ['52', '200', /between -180 and 180/], ['0', '0', /point in the ocean/], ['', '5', /both numbers/], ['abc', '5', /both numbers/]]) {
      await setVal(h, 'locLat', la); await setVal(h, 'locLon', lo); await clickLoc(h, 'use-coords');
      assert.match(await dlg(h, `(d.querySelector('#locErr')||{}).innerText||''`), re, la + ',' + lo);
      assert.equal(await dlg(h, `d.querySelector('#locLat').getAttribute('aria-invalid')`), 'true');
    }
    assert.deepEqual(locPosts(h), [], 'nothing saved while invalid');
    assert.equal(await dlg(h, `!!d.querySelector('.loc-credit')`), false, 'no credit in the typed-coordinates state');
    await setVal(h, 'locLat', '52,0907'); await setVal(h, 'locLon', '5,1214'); await clickLoc(h, 'use-coords');
    assert.ok(await h.until(`/Location saved/.test((document.getElementById('locDlg')||{}).innerText||'')`, 10000));
    assert.deepEqual(locPosts(h), [{ name: 'satweatherlat', value: 52.09 }, { name: 'satweatherlon', value: 5.12 }]);
  } finally { await h.close(); }
});

T('a failed second POST puts the first value back and never leaves a half-changed location', async () => {
  const { h, d } = await open({ plan: { geo: { body: GEO_OK } }, dev: { failName: 'satweatherlon' } });
  try {
    assert.ok(await h.until(`!!document.querySelector('#locDlg [data-loc="use-geo"]')`, 20000));
    await clickLoc(h, 'use-geo');
    assert.ok(await h.until(`/Could not save the location/.test((document.getElementById('locDlg')||{}).innerText||'')`, 10000), 'save failed message');
    assert.deepEqual(locPosts(h), [{ name: 'satweatherlat', value: 52.09 }, { name: 'satweatherlon', value: 5.12 }, { name: 'satweatherlat', value: 0 }], 'lat put back to the old 0');
    assert.equal(d.store.satweatherlat.value, 0); assert.equal(d.store.satweatherlon.value, 0);
    assert.match(await dlg(h, 'd.innerText'), /earlier location is unchanged/);
  } finally { await h.close(); }
});

T('opt-out is a deliberate two-step choice stored on the gateway; Esc goes back; a saved location clears it', async () => {
  const { h, d } = await open({ plan: { geo: { body: GEO_OK } } });
  try {
    assert.ok(await h.until(`!!document.querySelector('#locDlg [data-loc="optout"]')`, 20000));
    await clickLoc(h, 'optout');
    assert.match(await dlg(h, 'd.innerText'), /Do not use a location\?/);
    assert.equal(await h.evalJs(`document.activeElement && document.activeElement.id`), 'locBack', 'focus on the safe choice');
    assert.equal(posts(h).filter((b) => b.name === 'ui_locationoptout').length, 0, 'asking is not choosing');
    await h.evalJs(`document.getElementById('locDlg').dispatchEvent(new Event('cancel',{cancelable:true}))`);
    assert.equal(await dlg(h, `!!d.querySelector('[data-loc="use-geo"]')`), true, 'Esc went back to the result');
    await clickLoc(h, 'optout'); await clickLoc(h, 'optout-yes');
    assert.ok(await h.until(`!document.getElementById('locDlg')`, 10000));
    assert.deepEqual(posts(h).filter((b) => b.name === 'ui_locationoptout'), [{ name: 'ui_locationoptout', value: true }]);
    assert.equal(d.store.ui_locationoptout.value, true);
    // the Settings row now says Not used and the button opens the dialog again; saving clears the flag
    await h.evalJs(`document.querySelector('button.seg[data-page="settings"]').click()`);
    assert.ok(await h.until(`document.querySelectorAll('#setRail .rail-item').length > 0`, 40000));
    await h.evalJs(`document.querySelector('#setRail .rail-item[data-cat="system"]').click()`);   // TASK-3346: the Location card is in System
    assert.ok(await h.until(`!!document.querySelector('#setcard-location .srow.loc-row')`, 20000), 'the Location row');
    assert.match(await h.evalJs(`document.querySelector('#setcard-location .srow.loc-row').innerText`), /Not used/);
    await h.evalJs(`document.querySelector('#setcard-location .srow.loc-row .loc-rowbtn').click()`);
    assert.ok(await h.until(`!!document.querySelector('#locDlg')`, 5000));
    assert.ok(await h.until(`!!document.querySelector('#locDlg [data-loc="tab"][data-tab="type"]')`, 20000), 'the form, no lookup (TASK-3342)');
    await h.evalJs(`document.querySelector('#locDlg [data-loc="tab"][data-tab="type"]').click()`);
    await h.evalJs(`(function(){ [['locLat','52.09'],['locLon','5.12']].forEach(function (x) { var e = document.getElementById(x[0]); e.value = x[1]; e.dispatchEvent(new Event('input', { bubbles: true })); }); document.querySelector('#locDlg [data-loc="use-coords"]').click(); })()`);
    assert.ok(await h.until(`/Location saved/.test((document.getElementById('locDlg')||{}).innerText||'')`, 10000));
    assert.deepEqual(posts(h).filter((b) => b.name === 'ui_locationoptout').pop(), { name: 'ui_locationoptout', value: false }, 'the flag is cleared by the saved location');
  } finally { await h.close(); }
});

T('Settings row on a unit without a location: Not set, one button, the dialog opens', async () => {
  const { h } = await open({ plan: { geo: { throw: true } }, dev: { optout: true } });   // opted out: no page-load dialog, the row is the way in
  try {
    await h.evalJs(`document.querySelector('button.seg[data-page="settings"]').click()`);
    assert.ok(await h.until(`document.querySelectorAll('#setRail .rail-item').length > 0`, 40000));
    await h.evalJs(`document.querySelector('#setRail .rail-item[data-cat="system"]').click()`);   // TASK-3346: the Location card is in System
    assert.ok(await h.until(`!!document.querySelector('#setcard-location .srow.loc-row')`, 20000));
    assert.match(await h.evalJs(`document.querySelector('#setcard-location .srow.loc-row').innerText`), /Location[\s\S]*Not used[\s\S]*Set location/);
    // TASK-3284 (Robert 2026-12-05): latitude and longitude are set through the Location row only, no direct edit rows
    assert.equal(await h.evalJs(`!!document.querySelector('.srow[data-key="satweatherlat"]') || !!document.querySelector('.srow[data-key="satweatherlon"]')`), false, 'Latitude and longitude have no direct edit row (set through the Location row)');
    assert.equal(await h.evalJs(`!!document.querySelector('.srow[data-key="ui_locationoptout"]')`), false, 'the flag is a hidden row');
  } finally { await h.close(); }
});

T('first-time wizard: a Location step after Appliance, Continue only after a saved location, no page-load dialog behind it', async () => {
  const { h } = await open({ plan: { geo: { body: GEO_OK } }, dev: { onboarded: false } });
  try {
    assert.ok(await h.until(`!!document.getElementById('onbBack')`, 20000), 'wizard open');
    await h.evalJs(`document.querySelector('#onbBack [data-act="begin"]').click()`);
    await h.evalJs(`document.querySelector('#onbBack [data-act="to-mqtt"]').click()`);
    assert.ok(await h.until(`!!document.getElementById('onbLocHost')`, 5000), 'the location step');
    assert.match(await h.evalJs(`document.getElementById('onbBack').innerText`), /STEP 2 OF 3|2 of 3/i);
    assert.equal(await h.evalJs(`document.querySelector('#onbBack [data-act="loc-next"]').disabled`), true, 'Continue disabled');
    assert.ok(await h.until(`!!document.querySelector('#onbLocHost [data-loc="use-geo"]')`, 20000));
    assert.equal(await h.evalJs(`!!document.getElementById('locDlg')`), false, 'no dialog over the wizard');
    await h.evalJs(`document.querySelector('#onbLocHost [data-loc="use-geo"]').click()`);
    assert.ok(await h.until(`!document.querySelector('#onbBack [data-act="loc-next"]').disabled`, 10000), 'Continue enabled after the save');
    assert.deepEqual(locPosts(h), [{ name: 'satweatherlat', value: 52.09 }, { name: 'satweatherlon', value: 5.12 }]);
    await h.evalJs(`document.querySelector('#onbBack [data-act="loc-next"]').click()`);
    assert.match(await h.evalJs(`document.getElementById('onbBack').innerText`), /Home Assistant/);
    assert.deepEqual(h.exceptions, []);
  } finally { await h.close(); }
});

T('first-time wizard after the opt-out (reload before the wizard ends): the location step shows, GeoJS is not called', async () => {
  const { h } = await open({ plan: { geo: { body: GEO_OK } }, dev: { onboarded: false, optout: true } });
  try {
    assert.ok(await h.until(`!!document.getElementById('onbBack')`, 20000), 'wizard open');
    await h.evalJs(`document.querySelector('#onbBack [data-act="begin"]').click()`);
    await h.evalJs(`document.querySelector('#onbBack [data-act="to-mqtt"]').click()`);
    assert.ok(await h.until(`/You chose not to use a location/.test(document.getElementById('onbBack').innerText)`, 5000), 'the location step says so (TASK-3342 M5)');
    assert.equal(await h.evalJs(`!!document.getElementById('locDlg')`), false, 'no dialog');
    await new Promise((r) => setTimeout(r, 1500));
    assert.deepEqual(await ext(h), [], 'no call to GeoJS or Open-Meteo: the user opted out');
    await h.evalJs(`document.querySelector('#onbBack [data-act="loc-keep"]').click()`);
    assert.ok(await h.until(`/Home Assistant/.test(document.getElementById('onbBack').innerText)`, 5000), 'on to the MQTT step');
    assert.deepEqual(locPosts(h), []);
    assert.deepEqual(h.exceptions, []);
  } finally { await h.close(); }
});

T('place search (switched on): up to 8 results, country filter from stage 1, postcode digits, no results, failure; credit link', async () => {
  const { h } = await open({ plan: { geo: { body: GEO_OK }, search: { body: RESULTS } } });
  try {
    assert.ok(await h.until(`!!document.querySelector('#locDlg [data-loc="manual"]')`, 20000));
    await clickLoc(h, 'manual');
    assert.ok(await h.until(`!!document.querySelector('#locDlg #locQ')`, 5000));
    assert.equal(await dlg(h, `d.querySelector('#locCc').value`), 'NL', 'country prefilled from stage 1');
    assert.equal(await dlg(h, `!!d.querySelector('.loc-credit')`), false, 'no credit before a search ran');
    await setVal(h, 'locQ', '3811AB');
    await h.evalJs(`document.querySelector('#locDlg form[data-loc-form="search"]').dispatchEvent(new Event('submit',{cancelable:true,bubbles:true}))`);
    assert.ok(await h.until(`document.querySelectorAll('#locDlg .loc-r').length === 2`, 10000), 'results');
    const q = (await ext(h)).filter((x) => x.kind === 'search');
    assert.equal(q.length, 1);
    assert.match(q[0].url, /name=3811&count=8&language=en&format=json&countryCode=NL$/, 'postcode trimmed to its digits');
    assert.deepEqual([q[0].credentials, q[0].referrerPolicy, q[0].cache], ['omit', 'no-referrer', 'no-store']);
    assert.match(await dlg(h, 'd.innerText'), /Searched for 3811/);
    assert.equal(await dlg(h, `d.querySelector('.loc-credit').innerText`), 'Place search by Open-Meteo.com. Location data based on GeoNames.', 'the credit sits under the results');
    assert.deepEqual(await dlg(h, `[].map.call(d.querySelectorAll('.loc-credit a'), function(a){return [a.textContent, a.getAttribute('href'), a.getAttribute('rel'), a.getAttribute('target')]})`),
      [['Open-Meteo.com', 'https://open-meteo.com/', 'noopener noreferrer', '_blank'], ['GeoNames', 'https://www.geonames.org/', 'noopener noreferrer', '_blank']]);
    assert.equal(await dlg(h, `d.querySelector('.loc-credit').nextElementSibling.querySelector('[data-loc="use-pick"]') !== null`), true, 'directly above the buttons');
    assert.deepEqual(locPosts(h), [], 'searching saves nothing');
    await h.evalJs(`document.querySelectorAll('#locDlg .loc-r')[1].click()`);
    await clickLoc(h, 'use-pick');
    assert.ok(await h.until(`/Location saved/.test((document.getElementById('locDlg')||{}).innerText||'')`, 10000));
    assert.deepEqual(locPosts(h), [{ name: 'satweatherlat', value: 50.85 }, { name: 'satweatherlon', value: 4.35 }]);
  } finally { await h.close(); }
  for (const [name, search, re] of [['none', { body: {} }, /Nothing found for/], ['429', { status: 429, body: {} }, /Could not look up your location/], ['junk', { body: { results: 'x' } }, /Could not look up your location/]]) {
    const { h: h2 } = await open({ plan: { geo: { throw: true }, search } });
    try {
      assert.ok(await h2.until(`!!document.querySelector('#locDlg #locQ') || !!document.querySelector('#locDlg #locLat')`, 20000));
      await h2.evalJs(`(function(){var b=document.querySelector('#locDlg [data-loc="tab"][data-tab="search"]');if(b)b.click();})()`);
      assert.ok(await h2.until(`!!document.querySelector('#locDlg #locQ')`, 5000), name);
      await setVal(h2, 'locQ', 'Nowhere');
      await h2.evalJs(`document.querySelector('#locDlg form[data-loc-form="search"]').dispatchEvent(new Event('submit',{cancelable:true,bubbles:true}))`);
      assert.ok(await h2.until(`${re}.test((document.getElementById('locDlg')||{}).innerText||'')`, 10000), name);
      assert.deepEqual(locPosts(h2), [], name + ': nothing saved');
      if (name === 'none') assert.equal(await h2.evalJs(`!!document.querySelector('#locDlg .loc-credit')`), true, 'the credit stays under nothing found');
    } finally { await h2.close(); }
  }
});

T('phone widths 320 and 375: no horizontal scroll, every target >= 44 px, the primary button on the first screen', async () => {
  for (const width of [320, 375]) {
    const { h } = await open({ plan: { geo: { body: GEO_OK } }, width });
    try {
      assert.ok(await h.until(`!!document.querySelector('#locDlg [data-loc="use-geo"]')`, 20000), width + ': found');
      const m = await h.evalJs(`(function(){var d=document.getElementById('locDlg'),b=d.querySelector('[data-loc="use-geo"]').getBoundingClientRect();
        var small=[].slice.call(d.querySelectorAll('button')).filter(function(x){var r=x.getBoundingClientRect();return r.height>0&&r.height<43.5;}).map(function(x){return x.textContent+':'+Math.round(x.getBoundingClientRect().height);});
        var fs=[].slice.call(d.querySelectorAll('p,button,label,small,h2,h3,h4,div')).map(function(x){return parseFloat(getComputedStyle(x).fontSize);}).filter(function(n){return n>0;});
        return {docOver:document.documentElement.scrollWidth>window.innerWidth+1,dlgOver:d.scrollWidth>d.clientWidth+1,small:small,primaryBottom:Math.round(b.bottom),minFont:Math.min.apply(null,fs)};})()`);
      assert.equal(m.docOver, false, width + ' doc overflow'); assert.equal(m.dlgOver, false, width + ' dialog overflow');
      assert.deepEqual(m.small, [], width + ' targets under 44 px');
      assert.ok(m.primaryBottom <= 700, width + ': primary button ends at ' + m.primaryBottom);
      assert.ok(m.minFont >= 12, width + ': smallest text ' + m.minFont);
      if (process.env.OTGW_SHOT) await h.shot(process.env.OTGW_SHOT + '-' + width + '.png');
    } finally { await h.close(); }
  }
});

// Evidence screenshots (AC8): only when OTGW_SHOT_DIR is set. Synthetic data (TEST-NET address, a made-up place), the real v2.html + v2.js.
// The IP result (stage 1) and the search/type form (stage 2), 320, 375 and 1400 px, light and dark.
if (process.env.OTGW_SHOT_DIR) {
  T('screenshots: stage 1 and stage 2 at 320, 375 and 1400 px, light and dark', async () => {
    fs.mkdirSync(process.env.OTGW_SHOT_DIR, { recursive: true });
    for (const width of [320, 375, 1400]) {
      for (const theme of ['light', 'dark']) {
        const { h } = await open({ plan: { geo: { body: GEO_OK }, search: { body: RESULTS } }, width });
        try {
          await h.evalJs(`document.documentElement.setAttribute('data-theme','${theme}')`);
          assert.ok(await h.until(`!!document.querySelector('#locDlg [data-loc="use-geo"]')`, 20000), width + ' ' + theme + ': stage 1');
          await sleep(400);
          await h.shot(path.join(process.env.OTGW_SHOT_DIR, `stage1-${width}-${theme}.png`));
          await h.evalJs(`(function(){var b=document.querySelector('#locDlg [data-loc="manual"]');if(b)b.click();})()`);
          assert.ok(await h.until(`!!document.querySelector('#locDlg #locQ') || !!document.querySelector('#locDlg #locLat')`, 10000), width + ' ' + theme + ': stage 2');
          await sleep(400);
          await h.shot(path.join(process.env.OTGW_SHOT_DIR, `stage2-${width}-${theme}.png`));
        } finally { await h.close(); }
      }
    }
  });
}

T('SAT weather card: credit as the last line when it shows weather, in English and Dutch, hidden when weather is off', async () => {
  const WX = { enabled: true, valid: true, temperature: 6.5, humidity: 80, wind_speed: 10, age_seconds: 120, fetch_errors: 0, latitude: 52.09, longitude: 5.12 };
  for (const [lang, want] of [[undefined, 'Weather data by Open-Meteo.com'], ['nl', 'Weergegevens van Open-Meteo.com']]) {
    const { h } = await open({ plan: { geo: { throw: true } }, dev: { optout: true, lat: 52.09, lon: 5.12, weather: WX }, lang });
    try {
      await h.evalJs(`document.querySelector('.seg[data-page="sat"]').click()`);
      assert.ok(await h.until(`(function(){var c=document.getElementById('satWeatherCredit');return !!c && !c.hidden && c.textContent==='${want}';})()`, 20000), (lang || 'en') + ': credit text');
      assert.deepEqual(await h.evalJs(`(function(){var c=document.getElementById('satWeatherCredit'),a=c.querySelector('a'),card=c.closest('.card');return [a.textContent,a.getAttribute('href'),a.getAttribute('rel'),a.getAttribute('target'),card.lastElementChild===c];})()`),
        ['Open-Meteo.com', 'https://open-meteo.com/', 'noopener noreferrer', '_blank', true], 'link and last line of the card');
      assert.equal(await h.evalJs(`getComputedStyle(document.getElementById('satWeatherCredit')).fontSize`), '12px');
    } finally { await h.close(); }
  }
  const { h } = await open({ plan: { geo: { throw: true } }, dev: { optout: true, weather: { enabled: false } } });
  try {
    await h.evalJs(`document.querySelector('.seg[data-page="sat"]').click()`);
    await h.until(`!!document.getElementById('satWeatherCredit')`, 20000);
    await sleep(2500);
    assert.equal(await h.evalJs(`document.getElementById('satWeatherCredit').hidden`), true, 'weather off: no values, no credit');
  } finally { await h.close(); }
});

T('map link: OpenStreetMap only, opened by click, follows the typed coordinates, nothing fetched before the click', async () => {
  const { h } = await open({ plan: { geo: { throw: true } } });
  try {
    assert.ok(await typeForm(h));
    const href = () => dlg(h, `d.querySelector('#locMap').getAttribute('href')`);
    assert.equal(await href(), 'https://www.openstreetmap.org/', 'plain map before coordinates are typed');
    await setVal(h, 'locLat', '52,0907'); await setVal(h, 'locLon', '5,1214');
    assert.equal(await href(), 'https://www.openstreetmap.org/?mlat=52.09&mlon=5.12#map=12/52.09/5.12');
    assert.equal(new URL(await href()).host, 'www.openstreetmap.org', 'host exactly www.openstreetmap.org');
    assert.deepEqual(await dlg(h, `[d.querySelector('#locMap').getAttribute('target'), d.querySelector('#locMap').getAttribute('rel')]`), ['_blank', 'noopener noreferrer']);
    await setVal(h, 'locLon', 'abc');
    assert.equal(await href(), 'https://www.openstreetmap.org/', 'invalid input falls back to the plain map');
    const e = await ext(h);
    assert.deepEqual(e.map((x) => x.kind), ['geo'], 'only the GeoJS lookup was requested; no map request from our code');
    const net = await h.evalJs(`performance.getEntriesByType('resource').filter(function(r){return r.name.indexOf('openstreetmap')>=0}).length`);
    assert.equal(net, 0, 'no openstreetmap request before a click');
  } finally { await h.close(); }
});

// The language pack can arrive after the first render (a busy gateway answers 503 and the page retries after 3 s; bench .76, beta.542:
// 4 of 4 runs showed the dialog in English on a Dutch page). The open dialog and the wizard step are rebuilt when the pack arrives.
const nlPack = () => JSON.parse(fs.readFileSync(path.join(PACKS, 'nl.json'), 'utf8'));
const nlTitle = () => { const o = nlPack(); return 'loc' in o && o.loc.title; };

T('language pack arrives after the dialog is shown: the open dialog turns Dutch, one GeoJS call, no extra click', async () => {
  const { h } = await open({ plan: { geo: { body: GEO_OK } }, dev: {}, lang: 'nl', packDelay: 2500 });
  assert.ok(await h.until(`!!document.querySelector('#locDlg [data-loc="use-geo"]')`, 20000), 'found state shown');
  assert.equal(await dlg(h, `d.querySelector('#locTitle').textContent`), 'Set your location', 'English while the pack is on its way');
  assert.ok(await h.until(`document.documentElement.lang === 'nl'`, 20000), 'pack applied');
  assert.ok(await h.until(`(document.querySelector('#locDlg #locTitle')||{}).textContent === ${JSON.stringify(nlTitle())}`, 5000), 'dialog title in Dutch after the pack arrived: ' + await dlg(h, `d.querySelector('#locTitle').textContent`));
  assert.match(await dlg(h, 'd.innerText'), /Teststad/, 'the found place is still shown');
  assert.equal((await ext(h)).length, 1, 'the re-render did not start a second lookup');
  assert.equal(locPosts(h).length, 0, 'nothing saved');
});

T('language pack arrives after the wizard location step: the step turns Dutch, the lookup is not repeated', async () => {
  const { h } = await open({ plan: { geo: { body: GEO_OK } }, dev: { onboarded: false }, lang: 'nl', packDelay: 2500 });
  assert.ok(await h.until(`!!document.getElementById('onbBack')`, 30000), 'wizard shown');
  await h.evalJs(`document.querySelector('[data-act="begin"]').click()`);
  await h.evalJs(`(function(){var b=document.querySelector('[data-act="to-loc"],[data-act="to-mqtt"]'); if(b) b.click();})()`);
  assert.ok(await h.until(`!!document.querySelector('#onbLocHost [data-loc="use-geo"]')`, 20000), 'location step with the found place');
  assert.ok(await h.until(`document.documentElement.lang === 'nl'`, 20000), 'pack applied');
  assert.ok(await h.until(`(document.querySelector('#onbLocHost #locTitle')||document.querySelector('#onbBack h1')||{}).textContent === ${JSON.stringify(nlTitle())}`, 5000), 'step title in Dutch');
  assert.ok(await h.until(`!!document.querySelector('#onbLocHost [data-loc="use-geo"]')`, 3000), 'found state kept');
  assert.equal((await ext(h)).length, 1, 'one GeoJS call, not two');
});

// TASK-3273 (coordinator, review 2026-12-05_geolocation-helper-page): an IP result is a rough guess unless its radius is known and small.
// A radius of exactly 50 km and an answer without a radius used to get no warning, while the real risk is a wrong city.
const FOUND = `!!document.querySelector('#locDlg [data-loc="use-geo"]')`;
const ROUGH = `(function(){ var d=document.getElementById('locDlg'); var w=/rough guess/.test(d.innerText); var b=[].slice.call(d.querySelectorAll('.loc-btns button')).map(function(x){return x.getAttribute('data-loc');}); return {warn:w, first:b[0]}; })()`;
for (const [name, acc, warn] of [['radius 50 km (the GeoJS typical answer)', 50, true], ['no radius at all', undefined, true], ['radius 20 km', 20, false], ['radius 49 km', 49, false]]) {
  T('IP result with ' + name + ': the rough-guess warning is ' + (warn ? 'shown, Change first' : 'not shown, Use first'), async () => {
    const body = Object.assign({}, GEO_OK); if (acc === undefined) delete body.accuracy; else body.accuracy = acc;
    const { h } = await open({ plan: { geo: { body } } });
    try {
      assert.ok(await h.until(FOUND, 20000), 'found state');
      const r = await h.evalJs(ROUGH);
      assert.equal(r.warn, warn, 'warning shown: ' + r.warn);
      assert.equal(r.first, warn ? 'manual' : 'use-geo', 'first button: ' + r.first);
      assert.deepEqual(h.exceptions, []);
    } finally { await h.close(); }
  });
}
