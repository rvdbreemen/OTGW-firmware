// TASK-3295 (follow-up of TASK-3249 AC4), decision C (Robert's coordinator, 2026-12-07): the SAT weather card credit link
// (#satWeatherCredit, .sat-credit) is a touch target of at least 44 px, at 320 and 375 px, light and dark. The padded box grows into the
// margin (padding-block 16px, margin-block -16px) and the line gets margin-top 16px instead of 8px (+8 px once, only while the weather
// shows), so no other control and no other link sits under the padded box: the bigger target steals no tap, and there is no horizontal
// scroll. The location dialog credit (.loc-credit, two links under the place-search results) stays small: its neighbours are 6 to 8 px
// away and its two sentences wrap onto two lines, so the 3249 form overlaps the last result row, the primary button and the other link
// (measured 8, 6 and 32 px). That test only documents the measurement and checks structure; it does not enforce 44 px (known deviation).
// Real v2.html/v2.js/v2.css in headless Chrome against a fake device; GeoJS and Open-Meteo are mocked, all data is synthetic.
// OTGW_DATA_DIR=<older data dir> shows it red.
//
// Run: node --test tests/webui/credit-hit-area-3295.test.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { startPage, CHROME } from './lib/page-harness.mjs';

const skip = !CHROME && 'no Chrome';
const HERE = path.dirname(new URL(import.meta.url).pathname.replace(/^\/([A-Za-z]:)/, '$1'));
const PACKS = path.join(HERE, '..', '..', 'i18n');
const RESULTS = { results: [
  { name: 'Teststad', admin1: 'Testland', country: 'Netherlands', latitude: 52.0907, longitude: 5.1214 },
  { name: 'Teststad', admin1: 'Other', country: 'Belgium', latitude: 50.8503, longitude: 4.3517 }] };
const SAT = { enabled: true, active: true, curve_self_tune: true, sun_elevation_source: 'none', outside_src: 'weather', outside_temp: 8.3, outside_temp_age_s: 60,
  curve_tune: { running: true, window_hours: 0, window_hours_needed: 12, last_decision: 'none', last_reason: '', excluded_hours: {} } };
const WX = { enabled: true, valid: true, temperature: 6.5, humidity: 80, wind_speed: 10, age_seconds: 120, fetch_errors: 0, latitude: 52.09, longitude: 5.12 };

const mockScript = `(function(){ var real = window.fetch.bind(window);
  window.fetch = function (url, init) { var u = '' + url;
    if (u.indexOf('geocoding-api.open-meteo.com') >= 0) return Promise.resolve(new Response(JSON.stringify(${JSON.stringify(RESULTS)}), { status: 200, headers: { 'content-type': 'application/json' } }));
    if (u.indexOf('get.geojs.io') >= 0) return Promise.reject(new TypeError('Failed to fetch'));
    return real(url, init); }; })();`;
const api = (m, p, s, body) => {
  const B = (v) => ({ value: v, type: 'b' });
  if (p.endsWith('/v2/settings')) return m === 'POST' ? { status: 'ok' } : { settings: { hostname: { value: 'otgw', type: 's', maxlen: 32 }, ui_onboarded: B(true), sat_onboarded: B(true), ui_locationoptout: B(true),
    satweatherlat: { value: 52.09, type: 'f' }, satweatherlon: { value: 5.12, type: 'f' }, updatecheck: B(false), updatecheckasked: B(true) } };
  if (p.endsWith('/v2/sat/weather')) return WX;
  if (p.endsWith('/v2/sat/status')) return SAT;
  if (p.endsWith('/v2/device/info')) return { device: { hostname: 'otgw', otdirectavailable: false, otcommandinterface: 'PIC' } };
  if (p.endsWith('/v2/health')) return { health: { otcommandinterface: 'PIC', otgwconnected: true, wifirssi: -60 } };
  return undefined; };
const asset = (p, q, s) => { const m = p.match(/^\/i18n\/([a-z]+)\.json$/); if (!m) return false; const f = path.join(PACKS, m[1] + '.json');
  if (!fs.existsSync(f)) { s.writeHead(404); s.end('nf'); return true; } s.writeHead(200, { 'content-type': 'application/json' }); s.end(fs.readFileSync(f)); return true; };

// for every link of the credit line(s): its box, and every other control or credit link whose box meets it
const MEASURE = (sel, scopeSel) => `(function(){ var out = [];
  document.querySelectorAll(${JSON.stringify(sel)}).forEach(function (a) { if (a.offsetParent === null) return;
    var L = a.getBoundingClientRect(), hit = [];
    var scope = a.closest(${JSON.stringify(scopeSel)}) || document;
    scope.querySelectorAll('a, button, input, select, textarea, summary, [tabindex], [role=button]').forEach(function (c) {
      if (c === a || a.contains(c) || c.contains(a) || c.offsetParent === null) return;
      var b = c.getBoundingClientRect();
      if (b.width && b.height && b.left < L.right && b.right > L.left && b.top < L.bottom && b.bottom > L.top) hit.push((c.id || c.className || c.tagName) + ':' + Math.round(b.top) + '-' + Math.round(b.bottom));
    });
    out.push({ text: a.textContent, h: Math.round(L.height), top: Math.round(L.top), bottom: Math.round(L.bottom), hit: hit }); });
  return JSON.stringify({ links: out, hscroll: document.documentElement.scrollWidth > document.documentElement.clientWidth }); })()`;

async function theme(h, name) {
  await h.evalJs(`document.documentElement.setAttribute('data-theme','${name}'); document.documentElement.classList.toggle('dark', ${name === 'dark'})`); await h.sleep(300);
}

test('location dialog credit: documented measurement, 44 px is NOT enforced (known deviation, decision C)', { skip, timeout: 170000 }, async (t) => {
  for (const w of [320, 375]) for (const th of ['light', 'dark']) await t.test(`${w} px, ${th}`, async () => {
    const h = await startPage({ api, asset, beforeScript: mockScript, width: w, height: 700 });
    try {
      assert.ok(await h.until(`!!document.querySelector('.connsum')`, 60000), 'v2.js started');
      await theme(h, th);
      await h.evalJs(`window.OTGWv2.showPage('sat'); var b = document.getElementById('satChangeLoc'); if (b) b.click()`);
      assert.ok(await h.until(`!!document.querySelector('#locDlg [data-loc="manual"]') || !!document.querySelector('#locDlg #locQ')`, 20000), 'dialog open');
      await h.evalJs(`var m = document.querySelector('#locDlg [data-loc="manual"]'); if (m) m.click()`);
      assert.ok(await h.until(`!!document.querySelector('#locDlg #locQ')`, 8000), 'search form');
      await h.evalJs(`(function(){ var e = document.getElementById('locQ'); e.value = 'Teststad'; e.dispatchEvent(new Event('input', { bubbles: true }));
        document.querySelector('#locDlg form[data-loc-form="search"]').dispatchEvent(new Event('submit', { cancelable: true, bubbles: true })); })()`);
      assert.ok(await h.until(`document.querySelectorAll('#locDlg .loc-credit a').length === 2`, 10000), 'results and the credit with two links');
      await h.evalJs(`document.querySelector('#locDlg .loc-credit').scrollIntoView({ block: 'center' })`); await h.sleep(300);
      const r = JSON.parse(await h.evalJs(MEASURE('#locDlg .loc-credit a', '#locDlg')));
      assert.equal(r.links.length, 2, JSON.stringify(r));
      assert.deepEqual(r.links.map((l) => l.text), ['Open-Meteo.com', 'GeoNames']);
      assert.equal(r.hscroll, false, 'no horizontal scroll');
      console.log(`# known deviation (3295 decision C): dialog credit links ${w} px ${th}: ` + JSON.stringify(r.links.map((l) => [l.text, l.h])));
      if (process.env.OTGW_SHOT) await h.shot(`${process.env.OTGW_SHOT}-dialog-${th}-${w}.png`);
    } finally { await h.close(); }
  });
});

test('SAT weather card credit link is at least 44 px and steals no tap', { skip, timeout: 170000 }, async (t) => {
  for (const w of [320, 375]) for (const th of ['light', 'dark']) await t.test(`${w} px, ${th}`, async () => {
    const h = await startPage({ api, asset, width: w, height: 800 });
    try {
      assert.ok(await h.until(`!!document.querySelector('.connsum')`, 60000), 'v2.js started');
      await theme(h, th);
      await h.evalJs(`window.OTGWv2.showPage('sat')`);
      // the credit sits on one of the SAT views; open them one by one until it shows
      const shown = `(function(){ var c = document.getElementById('satWeatherCredit'); return !!c && !c.hidden && c.offsetParent !== null && !!c.querySelector('a'); })()`;
      let seen = false;
      for (let i = 0; i < 4 && !seen; i++) {
        await h.evalJs(`(function(){ var b = document.querySelectorAll('.satview-btn')[${i}]; if (b) b.click(); })()`); await h.sleep(500);
        seen = await h.until(shown, 3000);
      }
      assert.ok(seen, 'credit visible on one of the SAT views');
      await h.evalJs(`document.getElementById('satWeatherCredit').scrollIntoView({ block: 'center' })`); await h.sleep(300);
      const r = JSON.parse(await h.evalJs(MEASURE('#satWeatherCredit a', '.card')));
      assert.equal(r.links.length, 1, JSON.stringify(r));
      assert.ok(r.links[0].h >= 44, `link box ${r.links[0].h} px, need >= 44: ${JSON.stringify(r)}`);
      assert.deepEqual(r.links[0].hit, [], 'nothing else under the padded box: ' + JSON.stringify(r));
      assert.equal(r.hscroll, false, 'no horizontal scroll');
      if (process.env.OTGW_SHOT) await h.shot(`${process.env.OTGW_SHOT}-sat-${th}-${w}.png`);
    } finally { await h.close(); }
  });
});
