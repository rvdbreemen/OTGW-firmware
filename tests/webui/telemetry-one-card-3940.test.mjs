// TASK-3940: the Remote telemetry card drops the Experimental label and merges with the Gateway registration card.
//   - both shown: ONE card (#setcard-rtel, title Remote telemetry) with the telemetry controls first and the registration
//     block (#setcard-reg) right after; no second card, no Experimental badge or wording
//   - no PSRAM (and the registration keys present): the registration card stays alone, as before, without telemetry controls
//   - the English text and the four packs carry no Experimental wording or key for the Remote telemetry card (SAT labels stay)
//
// Real v2.html/v2.js in headless Chrome against a fake device. Point OTGW_DATA_DIR at an older copy of data/ to see it red.
//
// Run: node --test tests/webui/telemetry-one-card-3940.test.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { startPage, CHROME, sleep, DATA } from './lib/page-harness.mjs';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.join(HERE, '..', '..');
const I18N = process.env.OTGW_I18N_DIR || path.join(ROOT, 'i18n');
const skip = !CHROME && 'no Chrome';
const S = (value, maxlen = 30) => ({ value, type: 's', maxlen });
const b = (v) => ({ value: v, type: 'b' });

function fakeDevice(rt) {
  const settings = {
    hostname: S('otgw'), ledblink: b(true), locationlat: { value: 52.09, type: 'f' }, locationlon: { value: 5.12, type: 'f' },
    ui_onboarded: b(true), ui_locationoptout: b(false), satenabled: b(false), sat_onboarded: b(true), mqttenable: b(false),
    remotetelemetry: b(rt.optin === 1), remotetelemetryasked: b(true), remotetelemetrypsram: b(true),
    statistics: b(false), statisticsasked: b(true), statisticsreported: { value: '', type: 'r', maxlen: 32 },
  };
  return (method, p) => {
    if (p.endsWith('/v2/settings')) return method === 'POST' ? { status: 'ok' } : { settings };
    if (p.endsWith('/v2/device/info')) return { device: { hostname: 'otgw', fwversion: '2.0.0-beta.1', otcommandinterface: 'PIC' } };
    if (p.endsWith('/v2/health')) return { health: { otcommandinterface: 'PIC', otgwconnected: true, wifirssi: -60, remote_telemetry: rt } };
    return undefined;
  };
}
async function openSystem(h) {
  assert.ok(await h.until(`!!document.querySelector('.connsum')`, 40000), 'v2.js started');
  await h.evalJs(`document.querySelector('button.seg[data-page="settings"]').click()`);
  assert.ok(await h.until(`document.querySelectorAll('#setRail .rail-item').length > 0`, 40000), 'settings rail built');
  await h.evalJs(`document.querySelector('#setRail .rail-item[data-cat="system"]').click()`);
  await sleep(500);
}

test('both shown: one Remote telemetry card contains the registration block, no Experimental', { skip, timeout: 120000 }, async () => {
  const rt = { ask: false, optin: 1, psram: true, id: 'a1B2c3D4e5', state: 'connected', consent_at: 1795800000, consent_ver: 1 };
  const h = await startPage({ api: fakeDevice(rt) });
  try {
    await openSystem(h);
    assert.ok(await h.until(`!!document.getElementById('rtelSwitch') && !!document.getElementById('regSwitch')`, 20000), 'both blocks are shown');
    const r = await h.evalJs(`(function () {
      var cards = [].slice.call(document.querySelectorAll('#setCols .set-cards > section.set-group'));
      function owners(id) { return cards.filter(function (c) { return c.contains(document.getElementById(id)); }); }
      var rtelOwners = owners('rtelSwitch'), regOwners = owners('regSwitch');
      var card = document.getElementById('setcard-rtel'), reg = document.getElementById('setcard-reg');
      var ids = ['rtelSwitch', 'rtelStatus', 'rtelMore', 'rtelDelete', 'regSwitch', 'regStatus', 'regId', 'regMore', 'regRemove'];
      return {
        sameCard: rtelOwners.length === 1 && regOwners.length === 1 && rtelOwners[0] === regOwners[0],
        ownerId: rtelOwners.length === 1 ? rtelOwners[0].id : '',
        regInsideCard: !!(card && reg && card.contains(reg)),
        regIsSection: !!(reg && reg.tagName === 'SECTION'),
        standaloneReg: cards.some(function (c) { return c.id === 'setcard-reg' || c.contains(document.getElementById('regSwitch')) && c.id !== 'setcard-rtel'; }),
        idsPresent: ids.filter(function (i) { return !document.getElementById(i); }),
        orderOk: !!(document.getElementById('rtelSwitch') && (document.getElementById('rtelSwitch').compareDocumentPosition(document.getElementById('regSwitch')) & Node.DOCUMENT_POSITION_FOLLOWING)),
        title: card && card.querySelector('h3') ? card.querySelector('h3').textContent : '',
        text: card ? card.textContent : '',
        badge: !!document.getElementById('rtelExperimental'),
      };
    })()`);
    assert.equal(r.sameCard, true, `the telemetry and registration controls are in one card (${JSON.stringify(r)})`);
    assert.equal(r.ownerId, 'setcard-rtel', 'that card is #setcard-rtel');
    assert.equal(r.regInsideCard, true, 'the registration block is inside the Remote telemetry card');
    assert.equal(r.regIsSection, false, 'the registration block is not a card of its own');
    assert.equal(r.standaloneReg, false, 'no separate registration card');
    assert.deepEqual(r.idsPresent, [], 'all element ids stay: ' + JSON.stringify(r.idsPresent));
    assert.equal(r.orderOk, true, 'the telemetry controls come before the registration block');
    assert.equal(r.title, 'Remote telemetry');
    assert.match(r.text, /Gateway registration/, 'the registration block keeps its heading');
    assert.equal(r.badge, false, 'no Experimental badge');
    assert.doesNotMatch(r.text, /experimental/i, 'no Experimental wording in the card');
    assert.deepEqual(h.exceptions, [], 'no page exception');
  } finally { await h.close(); }
});

test('no PSRAM: the registration card stays alone, as before, without telemetry controls', { skip, timeout: 120000 }, async () => {
  const rt = { ask: false, optin: 2, psram: false, id: '' };
  const h = await startPage({ api: fakeDevice(rt) });
  try {
    await openSystem(h);
    assert.ok(await h.until(`!!document.getElementById('regSwitch')`, 20000), 'the registration card is shown');
    await sleep(1200);
    const r = await h.evalJs(`(function () {
      var reg = document.getElementById('setcard-reg');
      var gone = ['setcard-rtel', 'rtelSwitch', 'rtelStatus', 'rtelMore', 'rtelDelete', 'rtelExperimental', 'rtelCopy', 'telIdHint'].filter(function (i) { return !!document.getElementById(i); });
      var heads = [].slice.call(document.querySelectorAll('#setCols h3')).map(function (h) { return h.textContent; });
      return { regIsCard: !!reg && reg.tagName === 'SECTION' && reg.classList.contains('set-group'),
        regSwitch: !!document.getElementById('regSwitch'), regStatus: !!document.getElementById('regStatus'), regMore: !!document.getElementById('regMore'),
        gone: gone, rtelHeading: heads.indexOf('Remote telemetry') >= 0 };
    })()`);
    assert.equal(r.regIsCard, true, 'the registration card is a set-group section of its own');
    assert.equal(r.regSwitch, true); assert.equal(r.regStatus, true); assert.equal(r.regMore, true);
    assert.deepEqual(r.gone, [], 'no Remote telemetry card or control on a board without PSRAM: ' + JSON.stringify(r.gone));
    assert.equal(r.rtelHeading, false, 'no Remote telemetry heading');
    assert.deepEqual(h.exceptions, [], 'no page exception');
  } finally { await h.close(); }
});

test('the Experimental label and key are gone in English and in the four packs; SAT experimental labels stay', () => {
  const js = fs.readFileSync(path.join(DATA, 'v2.js'), 'utf8');
  assert.match(js, /"switch_hint": "Off unless you say yes\./, 'English switch_hint starts without Experimental');
  assert.ok(!/"experimental":\s*"Experimental"/.test(js), 'English rtel.experimental key removed');
  assert.ok(!/rtel\.experimental/.test(js), 'nothing reads rtel.experimental');
  const prefix = { nl: 'Experimenteel.', de: 'Experimentell.', it: 'Sperimentale.', el: 'Πειραματικό.' };
  for (const l of ['nl', 'de', 'it', 'el']) {
    const rtel = JSON.parse(fs.readFileSync(path.join(I18N, l + '.json'), 'utf8')).rtel;
    assert.ok(!('experimental' in rtel), l + ': no rtel.experimental key');
    assert.ok(!rtel.switch_hint.startsWith(prefix[l]), l + ': switch_hint does not start with ' + prefix[l]);
    assert.ok(rtel.switch_hint.length > 20, l + ': switch_hint still has the text');
  }
  assert.match(js, /On\/off heat pump, 3 h cycle \(experimental\): Experimental\./, 'the SAT experimental label is untouched');
});
