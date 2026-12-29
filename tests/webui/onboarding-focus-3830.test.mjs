// TASK-3830: the first-time setup wizard loses the keyboard focus at every step. render() replaces the whole page, so
// the focus falls to the page body and a screen reader does not announce the new step.
//   #1  a new step (Begin, Continue, Back, the SAT answer, "Do not use a location", "Later", Finish) has the focus on
//       the heading of that step; the SAT step keeps its focus on No
//   #2  within a step the focus stays on the control that was pressed (appliance choice, MQTT switch, connection test);
//       a connection-test answer that comes in later does not take the focus from a field in which the user types
//   #3  keep / change location and the telemetry choice stay right
//   #4  a late language pack does not move the focus
//
// Real v2.html/v2.js in headless Chrome against a fake device; the user presses Enter with CDP key events.
// Point OTGW_DATA_DIR at an older copy of data/ to see it red.
//
// Run: node --test tests/webui/onboarding-focus-3830.test.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { startPage, CHROME } from './lib/page-harness.mjs';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.join(HERE, '..', '..');
const skip = !CHROME && 'no Chrome';
const b = (v) => ({ value: v, type: 'b' });
const S = (value) => ({ value, type: 's' });

const packAsset = (slow) => (p, q, s) => {
  const m = /^\/i18n\/([a-z]+)\.json$/.exec(p);
  if (!m) return false;
  const f = path.join(ROOT, 'i18n', m[1] + '.json');
  if (!fs.existsSync(f)) { s.writeHead(404); s.end('nf'); return true; }
  const send = () => { s.writeHead(200, { 'content-type': 'application/json' }); s.end(fs.readFileSync(f)); };
  if (slow === m[1]) setTimeout(send, 1500); else send();
  return true;
};
const BEFORE = `try { localStorage.removeItem('otgw.lang'); } catch (e) {}
(function(){ var real = window.fetch.bind(window); window.fetch = function (u, i) {
  return ('' + u).indexOf('get.geojs.io') >= 0 ? Promise.reject(new TypeError('blocked')) : real(u, i); }; })();`;
const key = async (h, k) => { for (const type of ['keyDown', 'keyUp']) await h.send('Input.dispatchKeyEvent', { type, key: k, code: k, windowsVirtualKeyCode: k === 'Enter' ? 13 : 27, text: type === 'keyDown' && k === 'Enter' ? '\r' : undefined }); };
const ACTIVE = `(function(){ var a = document.activeElement; if (!a || a === document.body) return { tag: 'BODY' };
  var bk = document.getElementById('onbBack');
  return { tag: a.tagName, id: a.id || '', act: a.getAttribute('data-act') || '', loc: a.getAttribute('data-loc') || '',
    heading: !!bk && a === bk.querySelector('h1') && a.tagName === 'H1', inWizard: !!bk && bk.contains(a) }; })()`;
const focusIsHeading = `(function(){ var a = document.activeElement, bk = document.getElementById('onbBack'); return !!bk && a === bk.querySelector('h1') && a.tagName === 'H1'; })()`;

// as a user does it: the control has the focus and Enter is pressed on it
async function pressKey(h, sel) {
  assert.equal(await h.evalJs(`(function(){ var e = document.querySelector(${JSON.stringify(sel)}); if (!e) return false; e.focus(); return document.activeElement === e; })()`), true, 'focus ' + sel);
  await key(h, 'Enter');
}
const wait = (h, expr, ms = 8000) => h.until(expr, ms);

function settingsFor({ known = true, satOn = false, mqttOn = false } = {}) {
  return {
    ui_onboarded: b(false), satenabled: b(satOn), sat_onboarded: b(satOn), ui_locationoptout: b(false), mqttenable: b(mqttOn),
    satsource: { value: 1, type: 'i' }, satsystem: { value: 0, type: 'i' }, satmanufacturer: { value: 0, type: 'i' }, satcoefficient: { value: 2, type: 'f' },
    satweatherlat: { value: known ? 52.1 : 0, type: 'f' }, satweatherlon: { value: known ? 6.2 : 0, type: 'f' },
    mqttbroker: S('homeassistant.local'), mqttbrokerport: S('1883'), mqttuser: S(''), mqtttoptopic: S('otgw'),
  };
}

async function fresh({ known = true, satOn = false, mqttOn = false, slowPack = null, slowInfo = 0 } = {}) {
  const set = settingsFor({ known, satOn, mqttOn });
  let infoCalls = 0;
  const h = await startPage({
    api: (m, p, s, body) => {
      if (p.endsWith('/v2/settings')) {
        if (m === 'POST') { try { const j = JSON.parse(body); if (set[j.name]) set[j.name].value = j.value; } catch { /* ignore */ } return { status: 'ok' }; }
        return { settings: set };
      }
      if (p.endsWith('/v2/device/info')) {
        infoCalls++;
        if (slowInfo) return { __raw: (q, res) => setTimeout(() => { res.writeHead(200, { 'content-type': 'application/json' }); res.end(JSON.stringify({ device: { mqttconnected: true } })); }, slowInfo) };
        return { device: { mqttconnected: true } };
      }
      return undefined;
    },
    asset: packAsset(slowPack),
    beforeScript: BEFORE,
  });
  assert.ok(await wait(h, `!!document.getElementById('onbBack')`, 20000), 'first-run wizard open');
  h.infoCalls = () => infoCalls;
  return h;
}

test('the wizard keeps the focus: step heading on a new step, the pressed control within a step', { skip, timeout: 120000 }, async () => {
  const h = await fresh({ slowInfo: 1000 });
  try {
    // welcome: the heading of the first step has the focus
    assert.equal(await h.evalJs(focusIsHeading), true, 'welcome heading focused on open');

    // Begin: new step -> heading of the appliance step
    await pressKey(h, '[data-act="begin"]');
    assert.ok(await wait(h, `!!document.querySelector('#onbBack [data-act="pick-gas"]')`), 'appliance step');
    assert.equal(await h.evalJs(focusIsHeading), true, `Begin: focus on the heading of the step (${JSON.stringify(await h.evalJs(ACTIVE))})`);

    // within the appliance step the focus stays on the choice that was pressed
    await pressKey(h, '[data-act="pick-gas"]');
    await h.sleep(250);
    let a = await h.evalJs(ACTIVE);
    assert.equal(a.act, 'pick-gas', `appliance choice keeps the focus (${JSON.stringify(a)})`);
    await pressKey(h, '[data-act="pick-hp"]');
    await h.sleep(250);
    a = await h.evalJs(ACTIVE);
    assert.equal(a.act, 'pick-hp', `the other appliance choice keeps the focus (${JSON.stringify(a)})`);
    await pressKey(h, '[data-act="pick-gas"]');
    await h.sleep(250);

    // Continue: new step (location, known place) -> heading
    await pressKey(h, '[data-act="to-mqtt"]');
    assert.ok(await wait(h, `!!document.querySelector('#onbBack [data-act="loc-keep"]')`), 'location step (known place)');
    assert.equal(await h.evalJs(focusIsHeading), true, `Continue: focus on the heading of the location step (${JSON.stringify(await h.evalJs(ACTIVE))})`);

    // Back: new step -> heading of the appliance step again
    await pressKey(h, '[data-act="back-appliance"]');
    assert.ok(await wait(h, `!!document.querySelector('#onbBack [data-act="pick-gas"]')`), 'back on the appliance step');
    assert.equal(await h.evalJs(focusIsHeading), true, `Back: focus on the heading (${JSON.stringify(await h.evalJs(ACTIVE))})`);
    await pressKey(h, '[data-act="to-mqtt"]');
    assert.ok(await wait(h, `!!document.querySelector('#onbBack [data-act="loc-keep"]')`), 'location step again');

    // keeping place right: Change location puts the focus on the place field (TASK-3819 stays right)
    await pressKey(h, '[data-act="loc-change"]');
    assert.ok(await wait(h, `!!document.getElementById('locQ')`), 'location form');
    assert.equal((await h.evalJs(ACTIVE)).id, 'locQ', 'Change location: focus on the place field');

    // "Do not use a location": the confirm view, then the MQTT step with the focus on its heading
    await pressKey(h, '[data-loc="optout"]');
    assert.ok(await wait(h, `!!document.querySelector('#onbBack [data-loc="optout-yes"]')`), 'opt-out confirmation');
    await pressKey(h, '[data-loc="optout-yes"]');
    assert.ok(await wait(h, `!!document.querySelector('#onbBack [data-act="toggle-mqtt"]')`), 'MQTT step after the opt-out');
    assert.equal(await h.evalJs(focusIsHeading), true, `"Do not use a location": focus on the MQTT heading (${JSON.stringify(await h.evalJs(ACTIVE))})`);

    // within the MQTT step the switch keeps the focus
    await pressKey(h, '[data-act="toggle-mqtt"]');
    assert.ok(await wait(h, `!!document.getElementById('onbBroker')`), 'MQTT fields shown');
    a = await h.evalJs(ACTIVE);
    assert.equal(a.act, 'toggle-mqtt', `MQTT switch keeps the focus (${JSON.stringify(a)})`);

    // the connection test keeps the focus; its answer comes 1 s later, while the user types in a field
    await pressKey(h, '[data-act="test"]');
    await wait(h, `document.querySelector('#onbBack [data-act="test"]') && /test/i.test(document.querySelector('#onbBack [data-act="test"]').textContent)`);
    assert.equal((await h.evalJs(ACTIVE)).act, 'test', 'connection test keeps the focus while it runs');
    const testingText = await h.evalJs(`document.querySelector('#onbBack [data-act="test"]').textContent`);
    await h.evalJs(`(function(){ var e = document.getElementById('onbBroker'); e.focus(); e.setSelectionRange(e.value.length, e.value.length); })()`);
    await h.send('Input.insertText', { text: '.lan' });
    assert.ok(await wait(h, `document.querySelector('#onbBack [data-act="test"]').textContent !== ${JSON.stringify(testingText)}`, 8000), 'the test answer came in and redrew the step');
    assert.equal((await h.evalJs(ACTIVE)).id, 'onbBroker', 'the answer does not take the focus from the field being typed in');
    assert.equal(await h.evalJs(`document.getElementById('onbBroker').value`), 'homeassistant.local.lan', 'what was typed is kept (' + await h.evalJs(`document.getElementById('onbBroker').value`) + ')');

    // Continue from the MQTT step -> the SAT question with the focus on No
    await pressKey(h, '[data-act="finish"]');
    assert.ok(await wait(h, `!!document.querySelector('#onbBack [data-act="sat-no"]')`), 'SAT step');
    a = await h.evalJs(ACTIVE);
    assert.equal(a.act, 'sat-no', `the SAT step keeps its focus on No (${JSON.stringify(a)})`);

    // the SAT answer (Enter on No) -> the Done step with the focus on its heading
    await key(h, 'Enter');
    assert.ok(await wait(h, `!!document.querySelector('#onbBack [data-act="go"]')`), 'Done step');
    assert.equal(await h.evalJs(focusIsHeading), true, `SAT answer: focus on the Done heading (${JSON.stringify(await h.evalJs(ACTIVE))})`);
    assert.deepEqual(h.exceptions, [], 'no page exception');
  } finally { await h.close(); }
});

test('unknown place: "Later" and "Do not use a location" put the focus on the MQTT heading', { skip, timeout: 120000 }, async () => {
  for (const act of ['later', 'optout']) {
    const h = await fresh({ known: false });
    try {
      await pressKey(h, '[data-act="begin"]');
      assert.ok(await wait(h, `!!document.querySelector('#onbBack [data-act="to-mqtt"]')`), 'appliance step');
      await pressKey(h, '[data-act="to-mqtt"]');
      assert.ok(await wait(h, `!!document.querySelector('#onbBack [data-loc="${act}"]')`), `location step asks (${act})`);
      assert.equal(await h.evalJs(focusIsHeading), true, `location step heading focused before ${act}`);
      await pressKey(h, `[data-loc="${act}"]`);
      if (act === 'optout') {
        assert.ok(await wait(h, `!!document.querySelector('#onbBack [data-loc="optout-yes"]')`), 'opt-out confirmation');
        await pressKey(h, '[data-loc="optout-yes"]');
      }
      assert.ok(await wait(h, `!!document.querySelector('#onbBack [data-act="toggle-mqtt"]')`), `MQTT step after ${act}`);
      assert.equal(await h.evalJs(focusIsHeading), true, `${act}: focus on the MQTT heading (${JSON.stringify(await h.evalJs(ACTIVE))})`);
      assert.deepEqual(h.exceptions, [], 'no page exception');
    } finally { await h.close(); }
  }
});

test('keep location stays right and Finish puts the focus on the Done heading', { skip, timeout: 120000 }, async () => {
  const h = await fresh({ satOn: true, mqttOn: false });
  try {
    await pressKey(h, '[data-act="begin"]');
    assert.ok(await wait(h, `!!document.querySelector('#onbBack [data-act="to-mqtt"]')`), 'appliance step');
    await pressKey(h, '[data-act="to-mqtt"]');
    assert.ok(await wait(h, `!!document.querySelector('#onbBack [data-act="loc-keep"]')`), 'location step');
    await pressKey(h, '[data-act="loc-keep"]');
    assert.ok(await wait(h, `!!document.querySelector('#onbBack [data-act="toggle-mqtt"]')`), 'MQTT step');
    assert.equal((await h.evalJs(ACTIVE)).act, 'toggle-mqtt', 'Keep stays right: focus on the MQTT switch');
    await pressKey(h, '[data-act="finish"]');
    assert.ok(await wait(h, `!!document.querySelector('#onbBack [data-act="go"]')`), 'Done step');
    assert.equal(await h.evalJs(focusIsHeading), true, `Finish: focus on the Done heading (${JSON.stringify(await h.evalJs(ACTIVE))})`);
    assert.deepEqual(h.exceptions, [], 'no page exception');
  } finally { await h.close(); }
});

test('a late language pack does not move the focus', { skip, timeout: 120000 }, async () => {
  const h = await fresh({ slowPack: 'nl', mqttOn: true });
  try {
    await pressKey(h, '[data-act="begin"]');
    assert.ok(await wait(h, `!!document.querySelector('#onbBack [data-act="pick-gas"]')`), 'appliance step');
    await pressKey(h, '[data-act="to-mqtt"]');
    assert.ok(await wait(h, `!!document.querySelector('#onbBack [data-act="loc-keep"]')`), 'location step');
    await pressKey(h, '[data-act="loc-keep"]');
    assert.ok(await wait(h, `!!document.getElementById('onbBroker')`), 'MQTT step with fields');
    await h.evalJs(`(function(){ var e = document.getElementById('onbBroker'); e.focus(); e.setSelectionRange(e.value.length, e.value.length); })()`);
    const en = await h.evalJs(`document.querySelector('#onbBack h1').textContent`);
    await h.evalJs(`document.querySelector('details.lang-menu a[lang="nl"]').click()`);
    assert.ok(await wait(h, `document.querySelector('#onbBack h1') && document.querySelector('#onbBack h1').textContent !== ${JSON.stringify(en)}`, 8000), 'language pack arrived and the wizard redrew');
    assert.equal((await h.evalJs(ACTIVE)).id, 'onbBroker', 'the focus stays in the field');
    assert.equal(await h.evalJs(`document.getElementById('onbBroker').value`), 'homeassistant.local', 'the field value is kept');
    assert.deepEqual(h.exceptions, [], 'no page exception');
  } finally { await h.close(); }
});
