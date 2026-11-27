// Remote telemetry in the v2 web UI (ADR-299, otgw-poc-dev's telemetry_optin_contract.md):
//  - the question (header chip, TASK-2937) appears when health.remote_telemetry.ask is true (the device decides, the UI does not
//    recompute it), shows the approved draft-2 text, and a No posts {name, value:false, source:'prompt'}, a Yes {value:true, consentVersion:1};
//  - Settings > System has a Remote telemetry card: switch (off posts source 'settings'), status, the 10-character ID with a copy button,
//    consent date and release, a "What is sent" link, a deletion hint;
//  - a board without PSRAM gets the card with a disabled switch and a one-line reason, and never a dialog;
//  - a build without health.remote_telemetry shows no card.
// Drives the REAL v2.html/v2.js in headless Chrome against a fake device. OTGW_DATA_DIR=<older data dir> shows it red.
// OTGW_SHOT=<prefix> saves screenshots (synthetic data).
//
// Run: node --test tests/webui/remote-telemetry-ui.test.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { startPage, CHROME, sleep } from './lib/page-harness.mjs';

const skip = !CHROME && 'no Chrome';
const S = (value, maxlen = 30) => ({ value, type: 's', maxlen });

function fakeDevice(rt, posts) {
  const settings = { hostname: S('otgw'), ledblink: { value: true, type: 'b' } };
  return (method, p, search, body) => {
    if (p.endsWith('/v2/settings')) {
      if (method === 'POST') {
        let j = {}; try { j = JSON.parse(body); } catch (e) { /* keep {} */ }
        posts.push(j);
        if (j.name === 'remotetelemetry' && rt) { rt.optin = j.value ? 1 : 0; rt.ask = false; }
        return { status: 'ok' };
      }
      return settings;
    }
    if (p.endsWith('/v2/device/info')) return { device: { hostname: 'otgw', otdirectavailable: false, otcommandinterface: 'PIC' } };
    if (p.endsWith('/v2/health')) return { health: Object.assign({ otcommandinterface: 'PIC', otgwconnected: true, wifirssi: -60 }, rt ? { remote_telemetry: rt } : {}) };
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

test('ask true: the header question shows the approved text; No posts source prompt and is final', { skip }, async () => {
  const posts = [];
  const rt = { ask: true, optin: 2, psram: true, id: '' };
  const h = await startPage({ api: fakeDevice(rt, posts) });
  try {
    assert.ok(await h.until(`!!document.getElementById('telAsk')`, 60000), 'question chip shown');
    await h.evalJs(`document.querySelector('#telAsk > button').click()`);
    const txt = await h.evalJs(`document.getElementById('telAskPop').textContent`);
    assert.match(txt, /Help improve the firmware\? \(optional\)/);
    assert.match(txt, /a NAS at the maker's home/);
    assert.match(txt, /Cloudflare's network/);
    assert.match(txt, /Data is deleted from the server after 30 days\./);
    assert.match(txt, /Settings > System > Remote telemetry/);
    assert.doesNotMatch(txt, /in the Netherlands|never sent/i);
    if (process.env.OTGW_SHOT) await h.shot(process.env.OTGW_SHOT + '-question.png');
    assert.deepEqual(posts, [], 'nothing posted before an answer');
    await h.evalJs(`[].forEach.call(document.querySelectorAll('#telAskPop button'), function (b) { if (b.textContent === 'No, keep it off') b.click(); })`);
    assert.ok(await h.until(`!document.getElementById('telAsk')`, 10000), 'chip gone after the answer');
    assert.deepEqual(posts, [{ name: 'remotetelemetry', value: false, source: 'prompt' }]);
    assert.deepEqual(h.exceptions, []);
  } finally { await h.close(); }
});

test('ask true: Yes posts value true with the consent text version', { skip }, async () => {
  const posts = [];
  const rt = { ask: true, optin: 2, psram: true, id: '' };
  const h = await startPage({ api: fakeDevice(rt, posts) });
  try {
    assert.ok(await h.until(`!!document.getElementById('telAsk')`, 60000));
    await h.evalJs(`document.querySelector('#telAsk > button').click()`);
    await h.evalJs(`[].forEach.call(document.querySelectorAll('#telAskPop button'), function (b) { if (b.textContent === 'Yes, help out') b.click(); })`);
    assert.ok(await h.until(`!document.getElementById('telAsk')`, 10000));
    assert.deepEqual(posts, [{ name: 'remotetelemetry', value: true, consentVersion: 1 }]);
  } finally { await h.close(); }
});

test('Settings > System card: switch off posts source settings; ID, copy button, status, consent, links', { skip }, async () => {
  const posts = [];
  const rt = { ask: false, optin: 1, psram: true, id: 'a1B2c3D4e5', state: 'connected', last_upload_s: 120, last_error: '', consent_at: 1795800000, consent_ver: 1 };
  const h = await startPage({ api: fakeDevice(rt, posts) });
  try {
    await openSystem(h);
    assert.ok(await h.evalJs(`!document.getElementById('telAsk')`), 'no question when ask is false');
    const card = await h.evalJs(`(function(){ var c = document.getElementById('setcard-rtel'); if (!c) return null;
      return { text: c.textContent, sw: document.getElementById('rtelSwitch').checked, swDis: document.getElementById('rtelSwitch').disabled,
        id: document.getElementById('telIdHint').textContent, copy: !!document.getElementById('rtelCopy'),
        status: document.getElementById('rtelStatus').textContent, last: (document.getElementById('rtelLast') || {}).textContent,
        consent: (document.getElementById('rtelConsent') || {}).textContent, more: !!document.getElementById('rtelMore'), del: !!document.getElementById('rtelDelete'),
        raw: !!document.querySelector('.srow[data-key="remotetelemetry"]') }; })()`);
    assert.ok(card, 'the Remote telemetry card exists in Settings > System');
    assert.equal(card.sw, true); assert.equal(card.swDis, false);
    assert.equal(card.id, 'a1B2c3D4e5'); assert.equal(card.copy, true);
    assert.equal(card.status, 'On, connected');
    assert.match(card.last, /^2 min ago$/);
    assert.match(card.consent, /text version 1$/);
    assert.equal(card.more, true); assert.equal(card.del, true);
    assert.equal(card.raw, false, 'no generic row for the raw key');
    if (process.env.OTGW_SHOT) await h.shot(process.env.OTGW_SHOT + '-card-on.png');
    await h.evalJs(`document.getElementById('rtelCopy').click()`);
    await sleep(300);
    const cp = await h.evalJs(`document.getElementById('rtelCopy').textContent`);
    assert.notEqual(cp, 'Copy', 'the copy button answers (Copied, or the by-hand hint when the browser refuses): ' + cp);
    await h.evalJs(`document.getElementById('rtelMore').click()`);
    assert.ok(await h.until(`!!document.getElementById('rtelBackdrop')`, 5000), 'What is sent opens the read-only text');
    await h.evalJs(`document.querySelector('#rtelBackdrop .primary').click()`);
    await h.evalJs(`document.getElementById('rtelSwitch').click()`);
    assert.ok(await h.until(`true`, 100));
    await sleep(600);
    assert.deepEqual(posts, [{ name: 'remotetelemetry', value: false, source: 'settings' }]);
    await sleep(2500);
    assert.equal(await h.evalJs(`document.getElementById('rtelSwitch').checked`), false, 'the switch follows the health answer');
    if (process.env.OTGW_SHOT) await h.shot(process.env.OTGW_SHOT + '-card-off.png');
    assert.deepEqual(h.exceptions, []);
  } finally { await h.close(); }
});

test('no PSRAM: card with a disabled switch and a one-line reason, no dialog', { skip }, async () => {
  const posts = [];
  const rt = { ask: false, optin: 2, psram: false, id: '' };
  const h = await startPage({ api: fakeDevice(rt, posts), width: 390 });
  try {
    await openSystem(h);
    const r = await h.evalJs(`({ dlg: !!document.getElementById('rtelBackdrop') || !!document.getElementById('telAsk'), sw: document.getElementById('rtelSwitch') && document.getElementById('rtelSwitch').disabled,
      why: (document.getElementById('rtelNoPsram') || {}).textContent, id: !!document.getElementById('telIdHint') })`);
    assert.equal(r.dlg, false); assert.equal(r.sw, true);
    assert.match(r.why, /needs a board with PSRAM/);
    assert.equal(r.id, false, 'no ID row on a board that never sends');
    if (process.env.OTGW_SHOT) await h.shot(process.env.OTGW_SHOT + '-nopsram-390.png');
    assert.deepEqual(posts, []);
  } finally { await h.close(); }
});

test('a build without remote telemetry: no card, no dialog', { skip }, async () => {
  const h = await startPage({ api: fakeDevice(null, []) });
  try {
    await openSystem(h);
    assert.equal(await h.evalJs(`!!document.getElementById('setcard-rtel') || !!document.getElementById('rtelBackdrop') || !!document.getElementById('telAsk')`), false);
  } finally { await h.close(); }
});
