// TASK-3917: while SAT is on, Home and the live graph show the outside temperature that SAT uses (sat/status outside_temp),
// not always the Open-Meteo value; SAT > Control > Outside already did. With SAT off the page shows what it showed before.
// Whether SAT has a valid value is read from outside_temp_age_s (-1: none), because outside_src is also "none" for a value
// that was restored after a restart, which SAT does use (SATcontrol.ino satResolveOutsideTemp(), docs/api/README.md).
// Real v2.html/v2.js in headless Chrome against a fake device. OTGW_DATA_DIR points at an old data/ for the red run.
// OTGW_SHOT_DIR=<dir> also writes screenshots of Home and the graph (synthetic values).
//
// Run: node --test tests/webui/outside-follows-sat-3917.test.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import path from 'node:path';
import { startPage, CHROME } from './lib/page-harness.mjs';

const HEALTH = { health: { otgwconnected: true, mqttconnected: true, boiler_age_s: 3, wifirssi: -60 } };
const SHOTS = process.env.OTGW_SHOT_DIR;
const WX = 8.3, BUS = 3.5;

// The page runs on a clock that is 10x faster (timers and Date.now), so the 30 s SAT poll comes every 3 s. A fake live-log
// socket sends one boiler frame (flow 41.0) every 2 s of that clock, which records the graph slots.
const FAST = `(function () {
  var S = 10, st = window.setTimeout, si = window.setInterval, now = Date.now, t0 = now();
  Date.now = function () { return t0 + (now() - t0) * S; };
  window.setTimeout = function (fn, d) { var a = [].slice.call(arguments, 2); return st.apply(window, [fn, (+d || 0) / S].concat(a)); };
  window.setInterval = function (fn, d) { var a = [].slice.call(arguments, 2); return si.apply(window, [fn, (+d || 0) / S].concat(a)); };
  function FakeWS() {
    var s = this; s.readyState = 0;
    st(function () { s.readyState = 1; if (s.onopen) s.onopen({}); }, 10);
    si(function () { if (s.readyState === 1 && s.onmessage) s.onmessage({ data: '12:00:00.000000 ' + '                   ' + 'B40192900' }); }, 2000 / S);
  }
  FakeWS.prototype.send = function () {}; FakeWS.prototype.close = function () { this.readyState = 3; if (this.onclose) this.onclose({}); };
  FakeWS.OPEN = 1; window.WebSocket = FakeWS;
  URL.createObjectURL = function (b) { window.__blob = b; return '#'; };
  HTMLAnchorElement.prototype.click = function () {};
})();`;

// What the three Home designs show: [value, credit line shown] per design, plus the phone chip strip of design a.
const HOME = `(function () {
  var v = window.OTGWv2, out = {}, credit = function (d) { return !document.querySelector('#design-' + d + ' [data-wx-credit]').hidden; };
  var num = function (s) { var m = /-?\\d+(\\.\\d+)?(?=°)/.exec(s); return m ? +m[0] : (s.indexOf('—') >= 0 ? null : 'unreadable: ' + s); };
  v.showDesign('a'); v.renderActive(); out.a = [num(document.getElementById('aOut').textContent), credit('a')];
  var chips = document.querySelectorAll('#aStrip .mchip'); out.strip = num(chips[chips.length - 1].textContent);
  v.showDesign('b'); v.renderActive(); out.b = [num(document.getElementById('bOut').textContent), credit('b')];
  v.showDesign('c'); v.renderActive();
  var cell = [].filter.call(document.querySelectorAll('#cGrid .mc-cell'), function (e) { return /outside/i.test(e.querySelector('.lbl').textContent); })[0];
  out.c = [num(cell.querySelector('.val').textContent), credit('c')];
  v.showDesign('a'); return JSON.stringify(out);
})()`;

// The outside value of the newest live graph slot, read from the real CSV export; '' is an empty cell.
const LAST_CSV = `(async function () {
  window.__blob = null;
  [].filter.call(document.querySelectorAll('button'), function (b) { return /csv/i.test(b.textContent); })[0].click();
  if (!window.__blob) return null;
  var rows = (await window.__blob.text()).trim().split(/\\r?\\n/), i = rows[0].split(',').indexOf('outside');
  return rows.length < 2 || i < 0 ? null : rows[rows.length - 1].split(',')[i];
})()`;

const same = (v, credit) => ({ a: [v, credit], strip: v, b: [v, credit], c: [v, credit] });
const satOn = (o) => Object.assign({ enabled: true, active: true, target_temp: 20, room_temp: 19.4, room_temp_source: 'thermostat' }, o);

test('Home and the live graph show the outside temperature that SAT uses while SAT is on', { skip: !CHROME && 'no Chrome' }, async (t) => {
  let sat = { enabled: false, active: false, outside_temp: 3.2, outside_src: 'sensor', outside_temp_age_s: 40 };
  const h = await startPage({ beforeScript: FAST, api: (m, p) => {
    if (p.endsWith('/v2/health')) return HEALTH;
    if (p.endsWith('/v2/sat/weather')) return { enabled: true, valid: true, temperature: WX };
    if (p.endsWith('/v2/sat/status')) return { sat };
    if (p.endsWith('/v2/otgw/otmonitor')) return { otmonitor: { outsidetemperature: { value: BUS, unit: '°C', epoch: 100 },
      boilertemperature: { value: 41, unit: '°C', epoch: 100 }, returnwatertemperature: { value: 33, unit: '°C', epoch: 100 } } };
    return undefined;
  } });
  // Polls until the page shows it: the next SAT answer and the next graph slot must both have arrived.
  const expect = async (name, home, csv) => {
    let gotHome = null, gotCsv = null;
    const t0 = Date.now();
    do {
      gotHome = JSON.parse(await h.evalJs(HOME)); gotCsv = await h.evalJs(LAST_CSV);
      if (JSON.stringify(gotHome) === JSON.stringify(home) && gotCsv === csv) break;
      await h.sleep(250);
    } while (Date.now() - t0 < 20000);
    await t.test(name + ': Home', () => assert.deepEqual(gotHome, home));
    await t.test(name + ': graph', () => assert.equal(gotCsv === null || gotCsv === '' ? gotCsv : Number(gotCsv), csv === '' ? '' : Number(csv)));
  };
  const shots = async (name) => {
    if (!SHOTS) return;
    await h.evalJs("window.OTGWv2.showPage('home'); window.OTGWv2.showDesign('a'); window.OTGWv2.renderActive()");
    await h.sleep(300); await h.shot(path.join(SHOTS, name + '-home.png'));
    await h.evalJs("window.OTGWv2.showPage('monitor'); window.OTGWv2.showTab('mgraph'); [].filter.call(document.querySelectorAll('.tchip'), function (c) { return c.textContent.trim() === '10 min'; })[0].click()");
    await h.sleep(8000); await h.shot(path.join(SHOTS, name + '-graph.png'));
    await h.evalJs("window.OTGWv2.showPage('home')");
  };
  try {
    assert.ok(await h.until('window.OTGWv2 && window.OTGWv2.model.wxValid === true', 20000), 'weather valid after start-up');
    await expect('SAT off: Open-Meteo, as before', same(WX, true), '8.3');
    sat = satOn({ outside_temp: 3.2, outside_src: 'sensor', outside_temp_age_s: 40 });
    await expect('SAT on, a sensor value', same(3.2, false), '3.2');
    await shots('sat-on-sensor');
    sat = satOn({ outside_temp: 8.1, outside_src: 'weather', outside_temp_age_s: 300 });
    await expect('SAT on, the Open-Meteo value of SAT', same(8.1, true), '8.1');
    sat = satOn({ outside_temp: 3.4, outside_src: 'none', outside_temp_age_s: -1, outside_temp_missing: true });
    await expect('SAT on, no valid value: the old bus value of the answer is not shown', same(null, false), '');
    await shots('sat-on-none');
    sat = satOn({ outside_temp: 4.4, outside_src: 'none', outside_temp_age_s: 900 });
    await expect('SAT on, a value restored after a restart', same(4.4, false), '4.4');
    sat = satOn({});
    await expect('SAT on, firmware without the outside fields: as before', same(WX, true), '8.3');
    sat = { enabled: false, active: false, outside_temp: 3.2, outside_src: 'sensor', outside_temp_age_s: 40 };
    await expect('SAT switched off again', same(WX, true), '8.3');
    await t.test('no page errors', () => assert.deepEqual(h.exceptions, []));
  } finally { await h.close(); }
});

test('before the first SAT answer Home shows no outside value; a failed request does not keep it empty', { skip: !CHROME && 'no Chrome' }, async () => {
  let held = null;
  const h = await startPage({ beforeScript: FAST, api: (m, p) => {
    if (p.endsWith('/v2/health')) return HEALTH;
    if (p.endsWith('/v2/sat/weather')) return { enabled: true, valid: true, temperature: WX };
    if (p.endsWith('/v2/sat/status')) return held === 'done' ? { __status: 500 } : { __raw: (q, s) => { held = s; } };   // no answer yet
    return undefined;
  } });
  try {
    assert.ok(await h.until('window.OTGWv2 && window.OTGWv2.model.wxValid === true', 20000), 'weather valid after start-up');
    assert.ok(held, 'the SAT request is open');
    assert.deepEqual(JSON.parse(await h.evalJs(HOME)), same(null, false));
    const open = held; held = 'done'; open.writeHead(500); open.end();
    await h.until("/8\\.3/.test(document.getElementById('aOut').textContent)", 5000);
    assert.deepEqual(JSON.parse(await h.evalJs(HOME)), same(WX, true));
  } finally { await h.close(); }
});
