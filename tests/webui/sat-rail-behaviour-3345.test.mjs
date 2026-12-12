// TASK-3345 (R4 to R9): how the SAT Settings rail behaves. A click makes no request and rebuilds nothing outside the SAT tab; the
// four deep-link callers land on the right topic; a rebuild keeps the focus and the scroll; an unsaved edit puts a dot on its topic;
// a setting in one topic changes the rows of another; the tab order starts with the rail.
// Real v2.html/v2.js/v2.css in headless Chrome against a fake device (synthetic data, tests/webui/lib/sat-rail-fixture.mjs).
//
// Run: node --test tests/webui/sat-rail-behaviour-3345.test.mjs
// Old-vs-fix: OTGW_DATA_DIR=<an older copy of data/> shows it red (no rail). R4 is a MUTATION check: it is red only against a build
// whose rail handler calls renderSettings() (see the task notes); on the real code it is green.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { startPage } from './lib/page-harness.mjs';
import { TOPICS, makeSettings, device, packAsset, SATVIEW_SETTINGS, openSat, seen, clickTopic } from './lib/sat-rail-fixture.mjs';

async function page(ref, extra = {}) {
  ref.settings = ref.settings || makeSettings();
  const h = await startPage({ api: device(ref), asset: packAsset, width: 1280, height: 900, beforeScript: SATVIEW_SETTINGS, ...extra });
  return h;
}
const active = (h) => h.evalJs(`(function(){ var a = document.querySelector('#satSetRail .rail-item.active'); return a ? a.dataset.topic : null; })()`);
const focused = (h) => h.evalJs(`(function(){ var a = document.activeElement; if (!a || a === document.body) return 'body';
  var row = a.closest && a.closest('.srow[data-key]'); if (row) return 'row:' + row.dataset.key + ':' + a.tagName.toLowerCase(); if (a.dataset && a.dataset.topic) return 'rail:' + a.dataset.topic; return a.tagName; })()`);
const key = (h, type, k, code, vk, text) => h.send('Input.dispatchKeyEvent', { type, key: k, code, windowsVirtualKeyCode: vk, text: type === 'keyDown' ? text : undefined });

test('R4 a rail click makes no request and rebuilds nothing outside the SAT tab', async () => {
  const h = await page({});
  try {
    await openSat(h);
    // Every request the page starts is recorded in the page itself (fetch and XHR); the clicks run in one synchronous call and the
    // counter is read right after.
    await h.evalJs(`window.__req = []; var of = window.fetch; window.fetch = function (u) { window.__req.push(String(u)); return of.apply(this, arguments); };
      var os = XMLHttpRequest.prototype.send; XMLHttpRequest.prototype.send = function () { window.__req.push('xhr'); return os.apply(this, arguments); };
      window.__mut = 0; var o = new MutationObserver(function (r) { window.__mut += r.length; });
      ['setRail', 'setCols'].forEach(function (id) { o.observe(document.getElementById(id), { attributes: true, childList: true, subtree: true }); });
      o.observe(document.getElementById('satBody'), { attributes: true }); 1`);
    await h.evalJs(`['rooms', 'thermostat', 'weather', 'heating', 'extras', 'system'].forEach(function (t) { document.querySelector('#satSetRail .rail-item[data-topic="' + t + '"]').click(); }); 1`);
    // The page polls /otgw/messages/<id> and /otgw/otmonitor on its own timers (a poll landed inside this window in 2 of 3 runs), so the
    // check names what a rail click must not start: the settings GET (fetchSettings) and the SAT page requests (showPage('sat')).
    const reqs = await h.evalJs('window.__req');
    assert.deepEqual(reqs.filter((u) => /\/v2\/(settings|sat\/)/.test(u)), [], 'six clicks started no settings or SAT request (all requests in the window: ' + JSON.stringify(reqs) + ')');
    await h.sleep(300);
    assert.equal(await h.evalJs('window.__mut'), 0, 'nothing in the Settings page and no view change was touched');
    assert.equal(await active(h), 'system'); assert.ok((await seen(h)).rows > 0);
    assert.deepEqual(h.exceptions, [], 'no page exception');
  } finally { await h.close(); }
});

test('R5 deep links: the Technical link, "Set up a source" and the location hint land on the topic that holds the row', async () => {
  // (a) Technical view link "Change in SAT Settings" -> the simulation switch in Extras, from every start topic
  const h = await page({});
  try {
    await openSat(h);
    for (const start of TOPICS.map((t) => t.id)) {
      await clickTopic(h, start);
      await h.evalJs(`document.getElementById('satSimLink').click()`);
      const r = await h.evalJs(`(function(){ var row = document.querySelector('#satSetL4 .srow[data-key="satsimulation"]');
        return JSON.stringify({ topic: (document.querySelector('#satSetRail .rail-item.active') || {}).dataset.topic, visible: !!row && row.offsetParent !== null, focus: document.activeElement && document.activeElement.id }); })()`);
      const v = JSON.parse(r);
      assert.deepEqual(v, { topic: 'extras', visible: true, focus: 'satSim' }, 'from ' + start);
    }
  } finally { await h.close(); }
  // (c) state sub-line "Set up a source" (paused_outside) -> the weather switch in Weather (TASK-3346: the pointer row sits next to it)
  const ref = { status: { outside_temp_missing: true, active: false } };
  const h2 = await page(ref);
  try {
    await openSat(h2);
    assert.ok(await h2.until(`(function(){ var b = document.querySelector('#satStateSub button'); return !!b && b.textContent === 'Set up a source'; })()`, 15000), 'the link shows');
    for (const start of ['system', 'heating']) {
      await clickTopic(h2, start);
      await h2.evalJs(`document.querySelector('#satStateSub button').click()`);
      assert.equal(await active(h2), 'weather', 'Set up a source from ' + start);
      assert.equal(await focused(h2), 'row:satweatherenable:input', 'the weather switch has the focus');
    }
  } finally { await h2.close(); }
  // (d) the Technical hint "Settings > Location" -> the Location card in Settings (TASK-3346)
  const ref3 = { settings: makeSettings({ add: { satweatherlat: { value: '0', type: 'f' }, satweatherlon: { value: '0', type: 'f' }, ui_locationoptout: { value: 'true', type: 'b' } } }),
    status: { sun_elevation_source: 'calc' }, weather: { enabled: true, latitude: 0, longitude: 0 } };
  // on a plain-HTTP page the browser location is unusable, which is when the hint shows (sat-weather-hint-link.test.mjs does the same)
  const h3 = await page(ref3, { beforeScript: SATVIEW_SETTINGS + " try { Object.defineProperty(window, 'isSecureContext', { value: false }); } catch (e) {}" });
  try {
    await openSat(h3);
    assert.ok(await h3.until(`!!document.querySelector('#satLocHint button')`, 15000), 'the hint link shows');
    await clickTopic(h3, 'extras');
    await h3.evalJs(`document.querySelector('#satLocHint button').click()`);
    assert.ok(await h3.until(`document.getElementById('page-settings').classList.contains('active') && document.activeElement === document.querySelector('#setcard-location h3')`, 8000), 'the Location card heading in Settings has the focus');
    assert.deepEqual(h3.exceptions, [], 'no page exception');
  } finally { await h3.close(); }
});

test('R5 (b) the simulation dialog: after a refused enable its "Open the simulation setting" link lands on the Extras topic', async () => {
  // the dialog opens 12 s after load on a PIC bench with nothing on the bus; the enable POST is refused with a 409 and a reason
  const INFO = { device: { otcommandinterface: 'PIC', otgwsimulation: false, boilerconnected: false, thermostatconnected: false, otgwconnected: false, fwversion: '2.0.0-beta.1' } };
  const ref = { extra: (m, p) => {
    if (p.endsWith('/v2/device/info')) return INFO;
    if (p.endsWith('/v2/sat/settings/simulation') && m === 'POST') return { __status: 409, error: { status: 409, message: 'simulation unavailable: boiler hardware detected' } };
    return undefined;
  } };
  const h = await page(ref, { beforeScript: SATVIEW_SETTINGS + " try { localStorage.removeItem('otgw-sim-prompted'); } catch (e) {}" });
  try {
    await openSat(h);
    await clickTopic(h, 'system');                                              // start away from Extras
    assert.ok(await h.until(`!!document.querySelector('#simBackdrop .sim-modal')`, 30000), 'the simulation dialog opened');
    await h.evalJs(`document.querySelectorAll('#simBackdrop .acts button')[1].click()`);
    assert.ok(await h.until(`(function(){ var l = document.querySelector('#simBackdrop .sim-err-link'); return !!l && !l.hidden; })()`, 8000), 'the refusal shows the link');
    await h.evalJs(`document.querySelector('#simBackdrop .sim-err-link').click()`);
    const v = JSON.parse(await h.evalJs(`(function(){ var row = document.querySelector('#satSetL4 .srow[data-key="satsimulation"]');
      return JSON.stringify({ topic: (document.querySelector('#satSetRail .rail-item.active') || {}).dataset.topic, visible: !!row && row.offsetParent !== null,
        focus: document.activeElement && document.activeElement.id, dialog: !!document.getElementById('simBackdrop') }); })()`));
    assert.deepEqual(v, { topic: 'extras', visible: true, focus: 'satSim', dialog: false }, 'the dialog closed and the switch has the focus');
    assert.deepEqual(h.exceptions, [], 'no page exception');
  } finally { await h.close(); }
});

test('R5 while SAT is off the card heading gets the focus; from a cold start the topic is remembered until the settings arrive', async () => {
  // SAT off: the switch is locked, so the heading of its card takes the focus (satOpenSetting)
  const ref = { enabled: false };
  const h = await page(ref);
  try {
    await openSat(h);
    assert.ok(await h.until(`((document.getElementById('satSetL4') || {}).textContent || '').indexOf('SAT is off') >= 0`, 15000), 'SAT is off');
    await clickTopic(h, 'system');
    await h.evalJs(`document.getElementById('satSimLink').click()`);
    assert.equal(await active(h), 'extras');
    assert.equal(await h.evalJs(`(function(){ var a = document.activeElement; return a.tagName + ':' + a.textContent + ':' + (a.closest('.set-group') ? 'card' : 'none'); })()`), 'H3:Simulation:card', 'the card heading has the focus');
  } finally { await h.close(); }
  // cold start: no settings yet (the GET answers 500), the link is used, then the settings arrive: the rail opens on the remembered topic
  const ref2 = { failSettings: true };
  const h2 = await page(ref2);
  try {
    await h2.evalJs(`document.querySelector('.seg[data-page="sat"]').click()`);
    assert.ok(await h2.until(`!!document.getElementById('satSimLink')`, 15000));
    assert.equal(await h2.evalJs(`document.querySelectorAll('#satSetRail .rail-item').length`), 0, 'no rows yet, no rail items');
    await h2.evalJs(`document.getElementById('satSimLink').click()`);
    ref2.failSettings = false;
    const gets = ref2.gets;
    await h2.evalJs(`document.querySelector('.seg[data-page="settings"]').click()`);
    for (let i = 0; i < 100 && ref2.gets === gets; i++) await h2.sleep(100);
    await h2.evalJs(`document.querySelector('.seg[data-page="sat"]').click()`);
    assert.ok(await h2.until(`!!document.querySelector('#satSetL4 .srow')`, 15000), 'the rows arrived');
    assert.equal(await active(h2), 'extras', 'the topic of the link was remembered');
    assert.deepEqual(h2.exceptions, [], 'no page exception');
  } finally { await h2.close(); }
});

test('R6 a rebuild keeps the topic, the focus and the scroll position', async () => {
  const ref = {};
  const h = await page(ref, { height: 500 });
  try {
    await openSat(h);
    // (1) markDirty of satroomsource rebuilds the tab: the focused select, the topic and scrollY stay
    await clickTopic(h, 'rooms');
    await h.evalJs(`window.scrollTo(0, 260); var s = document.querySelector('#satSetL4 .srow[data-key="satroomsource"] select'); window.__old = s; s.focus({ preventScroll: true }); 1`);
    const sy0 = await h.evalJs('window.scrollY');
    assert.ok(sy0 > 100, 'the topic is taller than the window and was scrolled: ' + sy0);
    await h.evalJs(`var s = window.__old; s.value = s.options[1].value; s.dispatchEvent(new Event('change', { bubbles: true })); 1`);
    await h.sleep(300);
    assert.equal(await h.evalJs(`document.activeElement === window.__old`), false, 'the select was rebuilt');
    assert.equal(await focused(h), 'row:satroomsource:select', 'focus is on the new select');
    assert.equal(await active(h), 'rooms');
    assert.ok(Math.abs((await h.evalJs('window.scrollY')) - sy0) <= 2, 'scrollY within 2 px');
    // (2) a language change rebuilds it as well
    await h.evalJs(`window.__old = document.querySelector('#satSetL4 .srow[data-key="satsensormaxage"] input'); window.__old.focus({ preventScroll: true }); 1`);
    await h.evalJs(`document.querySelector('#langMenu li a[data-lang="nl"]').click()`);
    assert.ok(await h.until(`(document.querySelector('#satSetRail .rail-item[data-topic="rooms"] .ri-lbl') || {}).textContent === 'Ruimtes'`, 8000), 'the rail is in Dutch');
    assert.equal(await h.evalJs(`document.activeElement === window.__old`), false, 'the input was rebuilt');
    assert.equal(await focused(h), 'row:satsensormaxage:input'); assert.equal(await active(h), 'rooms');
    assert.deepEqual(h.exceptions, [], 'no page exception');
  } finally { await h.close(); }
  // (3) the SAT lock flipping (SAT switched on) rebuilds it: a focused rail item stays focused
  const ref2 = { enabled: false };
  const h2 = await page(ref2);
  try {
    await openSat(h2);
    assert.ok(await h2.until(`((document.getElementById('satSetL4') || {}).textContent || '').indexOf('SAT is off') >= 0`, 15000), 'SAT is off: the note shows');
    await clickTopic(h2, 'thermostat');
    await h2.evalJs(`document.querySelector('#satSetRail .rail-item[data-topic="thermostat"]').focus(); window.__old = document.activeElement; 1`);
    ref2.enabled = true;
    assert.ok(await h2.until(`((document.getElementById('satSetL4') || {}).textContent || '').indexOf('SAT is off') < 0`, 15000), 'SAT is on: the note is gone');
    assert.equal(await h2.evalJs(`document.activeElement === window.__old`), false, 'the rail was rebuilt');
    assert.equal(await focused(h2), 'rail:thermostat'); assert.equal(await active(h2), 'thermostat');
    // keyboard: Enter and Space activate a rail item and the focus stays on the active item
    await h2.evalJs(`document.querySelector('#satSetRail .rail-item[data-topic="heating"]').focus(); 1`);
    await key(h2, 'keyDown', 'Enter', 'Enter', 13, '\r'); await key(h2, 'keyUp', 'Enter', 'Enter', 13);
    await h2.sleep(200);
    assert.equal(await active(h2), 'heating'); assert.equal(await focused(h2), 'rail:heating');
    await h2.evalJs(`document.querySelector('#satSetRail .rail-item[data-topic="extras"]').focus(); 1`);
    await key(h2, 'keyDown', ' ', 'Space', 32, ' '); await key(h2, 'keyUp', ' ', 'Space', 32);
    await h2.sleep(200);
    assert.equal(await active(h2), 'extras'); assert.equal(await focused(h2), 'rail:extras');
    assert.deepEqual(h2.exceptions, [], 'no page exception');
  } finally { await h2.close(); }
});

test('R7 an unsaved edit puts a dot with a text alternative on its topic; Save, Discard and editing back clear it', async () => {
  const ref = {};
  const h = await page(ref);
  try {
    await openSat(h);
    const dots = () => h.evalJs(`JSON.stringify([].map.call(document.querySelectorAll('#satSetRail .rail-item'), function (b) { var d = b.querySelector('.ri-dirty');
      return d ? b.dataset.topic + ':' + d.getAttribute('role') + ':' + (d.getAttribute('aria-label') || '').length + ':' + (d.title || '').length : null; }).filter(Boolean))`).then(JSON.parse);
    assert.deepEqual(await dots(), [], 'no dot at the start');
    // a text input in System
    await h.evalJs(`var i = document.querySelector('#satSetL4 .srow[data-key="satboilerratedkw"] input'); i.value = '25'; i.dispatchEvent(new Event('input', { bubbles: true })); 1`);
    let d = await dots();
    assert.equal(d.length, 1); const [dt, drole, dlabel, dtitle] = d[0].split(':');
    assert.equal(dt, 'system'); assert.equal(drole, 'img'); assert.ok(+dlabel > 10 && +dtitle > 10, 'a dot on System with an aria-label and a title: ' + d[0]);
    // a switch in Thermostat
    await clickTopic(h, 'thermostat');
    await h.evalJs(`var c = document.querySelector('#satSetL4 .srow[data-key="satpushsetpoint"] input'); c.checked = !c.checked; c.dispatchEvent(new Event('change', { bubbles: true })); 1`);
    assert.deepEqual((await dots()).map((x) => x.split(':')[0]), ['system', 'thermostat']);
    await clickTopic(h, 'weather');
    assert.deepEqual((await dots()).map((x) => x.split(':')[0]), ['system', 'thermostat'], 'the dots stay while another topic is shown');
    // editing back to the stored value clears the dot of System
    await clickTopic(h, 'system');
    await h.evalJs(`var i = document.querySelector('#satSetL4 .srow[data-key="satboilerratedkw"] input'); i.value = '1'; i.dispatchEvent(new Event('input', { bubbles: true })); 1`);
    assert.deepEqual((await dots()).map((x) => x.split(':')[0]), ['thermostat']);
    // Discard clears the rest
    await h.evalJs(`document.getElementById('satBtnDiscard').click()`);
    assert.deepEqual(await dots(), [], 'Discard clears the dots');
    // Save clears them too
    await h.evalJs(`var i = document.querySelector('#satSetL4 .srow[data-key="satboilerratedkw"] input'); i.value = '30'; i.dispatchEvent(new Event('input', { bubbles: true })); 1`);
    assert.equal((await dots()).length, 1);
    await h.evalJs(`document.getElementById('satBtnSave').click()`);
    assert.ok(await h.until(`!document.querySelector('#satSetRail .ri-dirty')`, 8000), 'Save clears the dots');
    assert.ok(ref.posts.some((b) => /satboilerratedkw/.test(b)), 'the edit was posted: ' + JSON.stringify(ref.posts));
    // an edit on the Settings page that is not a SAT key marks no SAT topic
    await h.evalJs(`document.querySelector('.seg[data-page="settings"]').click()`);
    const NONSAT = '#setCols .srow[data-key]:not([data-key^="sat"]) input[type="text"]:not([disabled]), #setCols .srow[data-key]:not([data-key^="sat"]) input[type="number"]:not([disabled])';
    assert.ok(await h.until(`!!document.querySelector('${NONSAT}')`, 8000), 'a non-SAT text row is on screen');
    await h.evalJs(`var i = document.querySelector('${NONSAT}'); i.value = i.value + '1'; i.dispatchEvent(new Event('input', { bubbles: true })); 1`);
    assert.equal(await h.evalJs(`document.getElementById('dirtyCount').textContent`), '1', 'the edit counts in the save bar');
    await h.evalJs(`document.querySelector('.seg[data-page="sat"]').click()`);
    assert.deepEqual(await dots(), [], 'a dirty non-SAT key marks no SAT topic');
    assert.deepEqual(h.exceptions, [], 'no page exception');
  } finally { await h.close(); }
});

test('R8 and R9 the appliance type in System decides the cycle row in Heating; Tab goes through the rail first', async () => {
  const ref = {};
  const h = await page(ref);
  try {
    await openSat(h);
    const cycleRow = async () => { await clickTopic(h, 'heating'); return h.evalJs(`(document.querySelector('#satSetL4 .srow[data-key="sathpcycle"]') ? 'sathpcycle' : '') + (document.querySelector('#satSetL4 .srow[data-key="satcyclesperhour"]') ? 'satcyclesperhour' : '')`); };
    assert.equal(await cycleRow(), 'satcyclesperhour', 'gas: cycles per hour');
    await clickTopic(h, 'system');
    await h.evalJs(`var s = document.querySelector('#satSetL4 .srow[data-key="satsource"] select'); s.value = '2'; s.dispatchEvent(new Event('change', { bubbles: true })); 1`);
    assert.equal(await cycleRow(), 'sathpcycle', 'heat pump: the cycle length row');
    await clickTopic(h, 'system');
    await h.evalJs(`var s = document.querySelector('#satSetL4 .srow[data-key="satsource"] select'); s.value = '1'; s.dispatchEvent(new Event('change', { bubbles: true })); 1`);
    assert.equal(await cycleRow(), 'satcyclesperhour', 'and back');
    // R9: from the rail the next Tab goes to the first control of the topic on show
    await clickTopic(h, 'rooms');
    await h.evalJs(`document.querySelector('#satSetRail .rail-item[data-topic="extras"]').focus(); 1`);
    await key(h, 'keyDown', 'Tab', 'Tab', 9); await key(h, 'keyUp', 'Tab', 'Tab', 9);
    const f = await focused(h);
    assert.ok(/^row:/.test(f) || /^rail:/.test(f) || f === 'BUTTON', 'Tab leaves the last rail item for the content: ' + f);
    const order = JSON.parse(await h.evalJs(`(function(){ var r = document.getElementById('satSetRail'), fo = [].slice.call(document.querySelectorAll('#page-sat button, #page-sat input, #page-sat select, #page-sat a[href]')).filter(function (e) { return e.offsetParent !== null && !e.disabled && e.tabIndex >= 0; });
      var iR = fo.findIndex(function (e) { return r.contains(e); }), iC = fo.findIndex(function (e) { var row = e.closest('#satSetL4'); return !!row; });
      return JSON.stringify({ iR: iR, iC: iC }); })()`));
    assert.ok(order.iR >= 0 && order.iC > order.iR, 'the rail items come before the first control of the topic in the tab order: ' + JSON.stringify(order));
    assert.deepEqual(h.exceptions, [], 'no page exception');
  } finally { await h.close(); }
});
