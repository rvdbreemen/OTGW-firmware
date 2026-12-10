// TASK-3058 AC1 + AC2 on the REAL page: the real v2.html, v2.js, v2.css in headless Chrome against a fake device (synthetic
// values). The SAT page > SAT Settings tab > 'Room temperature' card has the (i) icon of 'Room temperature source'
// (satroomsource); its pinned help popover must stay inside its own card and must not touch any other card, and must stay inside
// the viewport, at 375, 390 and 1400 px, light and dark. (polish-3058-3052-browser.test.mjs checks the same rule on a
// three-card synthetic fixture, light only.) OTGW_SHOT_DIR=<dir> saves a screenshot per combination.
// OTGW_V2_JS is not used here: run against an older data dir with OTGW_DATA_DIR=<dir> to see it red.
//
// Run: node --test tests/webui/help-popover-real-page-3058.test.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import path from 'node:path';
import { startPage, CHROME } from './lib/page-harness.mjs';

const skip = !CHROME && 'no Chrome';
const shotDir = process.env.OTGW_SHOT_DIR;
const HELP = 'Which room temperature SAT regulates on first: auto (pinned BLE sensor, then areas, then the MQTT/REST sensor, then the thermostat), or thermostat, external, ble or areas first. Without a fresh value SAT tries the next one in the auto order; with none it heats on the heating curve only.';

const KEYS = ['satsystem', 'satsource', 'satmanufacturer', 'satheatingmode', 'satroomsource', 'satexternaltemp', 'satsensormaxage', 'satmultiarea',
  'satzonecount', 'satzonetimeout', 'satweatherenable', 'satweatherinterval', 'satsummersimmer', 'satsummerthreshold', 'satwindowdetect',
  'satcoefficient', 'satcurveselftune', 'satpwmswitchmargin', 'satovershootprotection', 'satcyclesperhour', 'satsolargain', 'satpvboostenabled', 'satsimulation'];
const BOOL = new Set(['satmultiarea', 'satweatherenable', 'satsummersimmer', 'satwindowdetect', 'satcurveselftune', 'satovershootprotection', 'satpvboostenabled', 'satsimulation']);
const SETTINGS = {};
for (const k of KEYS) SETTINGS[k] = { value: BOOL.has(k) ? 'false' : '1', type: BOOL.has(k) ? 'b' : 'i' };
SETTINGS.satsource = { value: 1, type: 'i' }; SETTINGS.satroomsource = { value: 0, type: 'i' }; SETTINGS.satenabled = { value: 'true', type: 'b' };
SETTINGS.ui_onboarded = { value: true, type: 'b' }; SETTINGS.sat_onboarded = { value: true, type: 'b' }; SETTINGS.ui_locationoptout = { value: true, type: 'b' };   // no onboarding modal over the page
SETTINGS.satweatherlat = { value: 52.09, type: 'f' }; SETTINGS.satweatherlon = { value: 5.12, type: 'f' };
const STATUS = { enabled: true, active: true, boiler_status: 'idle', target_temp: 20, room_temp: 19.5, simulation: false, sim_available: true };
const api = (m, p) => {
  if (p.endsWith('/v2/settings') && m === 'GET') return { settings: SETTINGS };
  if (p.endsWith('/v2/sat/status')) return STATUS;
  return undefined;
};
const asset = (p, q, s) => {
  if (p === '/settings-help.json') { s.writeHead(200, { 'content-type': 'application/json' }); s.end(JSON.stringify({ satroomsource: HELP })); return true; }
  return false;
};

for (const width of [375, 390, 1400]) for (const theme of ['light', 'dark']) {
  test(`${width} px ${theme}: the satroomsource help popover stays in its own card on the real SAT settings page`, { skip, timeout: 120000 }, async () => {
    const h = await startPage({ api, asset, width, height: width > 800 ? 900 : 800 });
    try {
      assert.ok(await h.until(`!!document.querySelector('.connsum')`, 60000), 'v2.js started');
      await h.evalJs(`document.documentElement.setAttribute('data-theme','${theme}'); document.documentElement.classList.toggle('dark', ${theme === 'dark'})`);
      await h.evalJs(`document.querySelector('.seg[data-page="sat"]').click()`);
      assert.ok(await h.until(`!!document.querySelector('#satSetL4 .srow')`, 20000), 'settings rendered');
      await h.evalJs(`document.querySelector('.satview-btn[data-sv="settings"]').click()`);
      await h.evalJs(`document.querySelector('#satSetRail .rail-item[data-topic="rooms"]').click()`);   // TASK-3345: the Room temperature card is in the Rooms topic
      assert.ok(await h.until(`!!document.querySelector('.srow[data-key="satroomsource"] .sinfo')`, 10000), 'the icon is there');
      await h.evalJs(`(function(){ var r = document.querySelector('.srow[data-key="satroomsource"]'); r.scrollIntoView({ block: 'center' }); r.querySelector('.sinfo').click(); })()`);
      assert.ok(await h.until(`(function(){ var p = document.getElementById('shelp'); return !!p && p.classList.contains('show') && p.textContent.indexOf('Which room temperature SAT regulates on first') === 0; })()`, 10000), 'popover open with the help text');
      await h.sleep(300);
      const r = JSON.parse(await h.evalJs(`(function(){
        var row = document.querySelector('.srow[data-key="satroomsource"]'), card = row.closest('.set-group'), p = document.getElementById('shelp').getBoundingClientRect(), c = card.getBoundingClientRect();
        var others = [].filter.call(document.querySelectorAll('.set-group'), function (g) { return g !== card && g.offsetParent !== null; }).map(function (g) { var b = g.getBoundingClientRect();
          var ox = Math.min(p.right, b.right) - Math.max(p.left, b.left), oy = Math.min(p.bottom, b.bottom) - Math.max(p.top, b.top);
          return { title: (g.querySelector('h3,h4') || g).textContent.trim().slice(0, 30), ox: Math.round(ox), oy: Math.round(oy) }; })
          .filter(function (o) { return o.ox > 0 && o.oy > 0; });
        return JSON.stringify({ pl: Math.round(p.left), pr: Math.round(p.right), pt: Math.round(p.top), pb: Math.round(p.bottom), cl: Math.round(c.left), cr: Math.round(c.right),
          vw: document.documentElement.clientWidth, vh: window.innerHeight, w: Math.round(p.width), title: (card.querySelector('h3,h4') || card).textContent.trim().slice(0, 40), others: others, hscroll: document.documentElement.scrollWidth > document.documentElement.clientWidth });
      })()`));
      if (shotDir) await h.shot(path.join(shotDir, `real-popover-${width}-${theme}.png`));
      assert.ok(r.pl >= r.cl - 0.5 && r.pr <= r.cr + 0.5, `popover ${r.pl}-${r.pr} outside its card ${r.cl}-${r.cr} (${r.title}): ${JSON.stringify(r)}`);
      assert.deepEqual(r.others, [], `popover overlaps another card: ${JSON.stringify(r)}`);
      assert.ok(r.pl >= 0 && r.pr <= r.vw && r.pt >= 0 && r.pb <= r.vh, `popover inside the viewport: ${JSON.stringify(r)}`);
      assert.ok(r.w >= 160, `popover ${r.w} px wide`);
      assert.equal(r.hscroll, false, 'no horizontal scroll');
      assert.deepEqual(h.exceptions, []);
    } finally { await h.close(); }
  });
}
