// Remote telemetry in the v2 web UI (ADR-299, otgw-poc-dev's telemetry_optin_contract.md):
//  - the question (header chip, TASK-2937) appears when health.remote_telemetry.ask is true (the device decides, the UI does not
//    recompute it), shows the approved draft-2 text, and a No posts {name, value:false, source:'prompt'}, a Yes {value:true, consentVersion:1};
//  - Settings > System has a Remote telemetry card: switch (off posts source 'settings'), status, the 10-character ID with a copy button,
//    consent date and release, a "What is sent" link, a deletion hint;
//  - a board without PSRAM gets a card with only its title and a one-line reason (TASK-3214), and never a dialog;
//  - a build without health.remote_telemetry shows no card.
// Drives the REAL v2.html/v2.js in headless Chrome against a fake device. OTGW_DATA_DIR=<older data dir> shows it red.
// OTGW_SHOT=<prefix> saves screenshots (synthetic data).
//
// Run: node --test tests/webui/remote-telemetry-ui.test.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { startPage, CHROME, sleep } from './lib/page-harness.mjs';

const skip = !CHROME && 'no Chrome';
const S = (value, maxlen = 30) => ({ value, type: 's', maxlen });

function fakeDevice(rt, posts, extra = {}) {
  const settings = Object.assign({ hostname: S('otgw'), ledblink: { value: true, type: 'b' } }, extra);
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
  const rt = { ask: false, optin: 1, psram: true, id: 'a1B2c3D4e5', state: 'connected', consent_at: 1795800000, consent_ver: 1 };
  const h = await startPage({ api: fakeDevice(rt, posts) });
  try {
    await openSystem(h);
    assert.ok(await h.evalJs(`!document.getElementById('telAsk')`), 'no question when ask is false');
    const card = await h.evalJs(`(function(){ var c = document.getElementById('setcard-rtel'); if (!c) return null;
      return { text: c.textContent, sw: document.getElementById('rtelSwitch').checked, swDis: document.getElementById('rtelSwitch').disabled,
        id: document.getElementById('telIdHint').textContent, copy: !!document.getElementById('rtelCopy'),
        status: document.getElementById('rtelStatus').textContent, last: !!document.getElementById('rtelLast') || !!document.getElementById('rtelErr'),
        consent: (document.getElementById('rtelConsent') || {}).textContent, more: !!document.getElementById('rtelMore'), del: !!document.getElementById('rtelDelete'),
        raw: !!document.querySelector('.srow[data-key="remotetelemetry"]') }; })()`);
    assert.ok(card, 'the Remote telemetry card exists in Settings > System');
    assert.equal(card.sw, true); assert.equal(card.swDis, false);
    assert.equal(card.id, 'a1B2c3D4e5'); assert.equal(card.copy, true);
    assert.equal(card.status, 'On, connected');
    assert.equal(card.last, false, 'no last-upload rows: the firmware has no such fields');
    assert.match(card.consent, /^\d{4}-\d{2}-\d{2}, text version 1$/, 'ISO date: ' + card.consent);
    assert.equal(card.more, true); assert.equal(card.del, true);
    assert.match(card.text, /does not delete data already sent/, 'ADR-302: switching off does not delete what was sent');
    assert.match(card.text, /quote the ID shown on this page\. The maintainer deletes all data under that ID within 7 days/, 'ADR-302: deletion on request');
    assert.equal(card.raw, false, 'no generic row for the raw key');
    if (process.env.OTGW_SHOT) await h.shot(process.env.OTGW_SHOT + '-card-on.png');
    await h.evalJs(`document.getElementById('rtelCopy').click()`);
    await sleep(300);
    const cp = await h.evalJs(`({ aria: document.getElementById('rtelCopy').getAttribute('aria-label'), label: document.getElementById('rtelCopy').textContent, h: document.getElementById('rtelCopy').offsetHeight,
      status: document.getElementById('rtelCopyStatus').textContent, role: document.getElementById('rtelCopyStatus').getAttribute('role') })`);
    assert.equal(cp.aria, 'Copy gateway ID'); assert.equal(cp.label, 'Copy'); assert.ok(cp.h >= 44, 'touch target ' + cp.h);
    assert.equal(cp.role, 'status');
    assert.match(cp.status, /^(Copied|Select the ID and copy it by hand)$/, 'the result is announced in the status region: ' + cp.status);
    await h.evalJs(`document.getElementById('rtelMore').click()`);
    assert.ok(await h.until(`!!document.getElementById('rtelBackdrop')`, 5000), 'What is sent opens the read-only text');
    await h.evalJs(`document.querySelector('#rtelBackdrop .primary').click()`);
    await h.evalJs(`document.getElementById('rtelSwitch').click()`);
    assert.ok(await h.until(`true`, 100));
    await sleep(600);
    assert.deepEqual(posts, [{ name: 'remotetelemetry', value: false, source: 'settings' }]);
    await sleep(2500);
    assert.equal(await h.evalJs(`document.getElementById('rtelSwitch').checked`), false, 'the switch follows the health answer');
    assert.equal(await h.evalJs(`!!document.getElementById('rtelConsent')`), false, 'no consent row after a switch-off');
    if (process.env.OTGW_SHOT) await h.shot(process.env.OTGW_SHOT + '-card-off.png');
    assert.deepEqual(h.exceptions, []);
  } finally { await h.close(); }
});

test('no PSRAM: the card shows its title and the one-line reason only, no switch, rows or links, no dialog', { skip }, async () => {
  const posts = [];
  // optin: 1 models a stored opt-in on a board without PSRAM: the card must still not offer or show anything
  for (const rt of [{ ask: false, optin: 2, psram: false, id: '' }, { ask: false, optin: 1, svc: 3, capturing: true, psram: false, id: 'a1B2c3D4e5', state: 'connected', consent_at: 1795800000, consent_ver: 1 }]) {
    const h = await startPage({ api: fakeDevice(rt, posts), width: 390 });
    try {
      await openSystem(h);
      const r = await h.evalJs(`(function () { var c = document.getElementById('setcard-rtel'); var ids = ['rtelSwitch', 'rtelStatus', 'telIdHint', 'rtelCopy', 'rtelConsent', 'rtelMore', 'rtelDelete', 'rtelExperimental'];
        return { chip: !document.getElementById('hdrTel').classList.contains('hidden'), dlg: !!document.getElementById('rtelBackdrop') || !!document.getElementById('telAsk'), present: ids.filter(function (i) { return !!document.getElementById(i); }),
          kids: c.children.length, title: c.querySelector('h3').textContent.trim(), why: (document.getElementById('rtelNoPsram') || {}).textContent }; })()`);
      assert.equal(r.chip, false, 'no header chip (Telemetry offline) on a board without PSRAM, also with a stored opt-in');
      assert.equal(r.dlg, false);
      assert.deepEqual(r.present, [], 'no switch, status, ID, consent, link or hint on a board without PSRAM');
      assert.equal(r.kids, 2, 'only the title and the reason');
      assert.equal(r.title, 'Remote telemetry');
      assert.match(r.why, /needs a board with PSRAM/);
      if (process.env.OTGW_SHOT) await h.shot(process.env.OTGW_SHOT + '-nopsram-390-' + rt.optin + '.png');
      assert.deepEqual(posts, []);
    } finally { await h.close(); }
  }
});

test('a build without remote telemetry: no card, no dialog', { skip }, async () => {
  const h = await startPage({ api: fakeDevice(null, []) });
  try {
    await openSystem(h);
    assert.equal(await h.evalJs(`!!document.getElementById('setcard-rtel') || !!document.getElementById('rtelBackdrop') || !!document.getElementById('telAsk')`), false);
  } finally { await h.close(); }
});

test('the open question: no scroll jump, dialog semantics, 390 px and light mode, Esc and outside click close it as not now', { skip }, async () => {
  const posts = [];
  const rt = { ask: true, optin: 2, psram: true, id: '' };
  const h = await startPage({ api: fakeDevice(rt, posts), width: 390 });
  try {
    assert.ok(await h.until(`!!document.getElementById('telAsk')`, 60000));
    await h.evalJs(`document.querySelector('#telAsk > button').click()`);
    await sleep(300);
    const r = await h.evalJs(`(function(){ var p = document.getElementById('telAskPop'); var b = p.getBoundingClientRect();
      return { top: p.scrollTop, role: p.getAttribute('role'), lab: p.getAttribute('aria-labelledby'), h3: p.querySelector('h3#telAskTitle') && p.querySelector('h3#telAskTitle').textContent,
        exp: document.querySelector('#telAsk > button').getAttribute('aria-expanded'), pop: document.querySelector('#telAsk > button').getAttribute('aria-haspopup'),
        w: b.width, vw: document.documentElement.clientWidth, right: b.right, left: b.left, sw: document.documentElement.scrollWidth }; })()`);
    assert.equal(r.top, 0, 'the question starts at the top, not at the buttons'); assert.equal(r.role, 'dialog'); assert.equal(r.lab, 'telAskTitle');
    assert.equal(r.h3, 'Help improve the firmware? (optional)'); assert.equal(r.exp, 'true'); assert.equal(r.pop, 'dialog');
    assert.ok(r.left >= 0 && r.right <= r.vw, 'inside the 390 px viewport: ' + JSON.stringify(r)); assert.ok(r.sw <= r.vw, 'no sideways scroll');
    if (process.env.OTGW_SHOT) await h.shot(process.env.OTGW_SHOT + '-question-390-top.png');
    await h.evalJs(`document.getElementById('telAskPop').scrollTop = 99999`);
    await sleep(200);
    if (process.env.OTGW_SHOT) await h.shot(process.env.OTGW_SHOT + '-question-390-buttons.png');
    await h.evalJs(`document.documentElement.setAttribute('data-theme', 'light')`);
    await sleep(200);
    if (process.env.OTGW_SHOT) await h.shot(process.env.OTGW_SHOT + '-question-390-light.png');
    await h.evalJs(`document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true }))`);
    assert.equal(await h.evalJs(`document.querySelector('#telAsk > button').getAttribute('aria-expanded')`), 'false', 'Esc closes it');
    await h.evalJs(`document.querySelector('#telAsk > button').click()`);
    await h.evalJs(`document.body.click()`);
    assert.equal(await h.evalJs(`document.querySelector('#telAsk > button').getAttribute('aria-expanded')`), 'false', 'a click outside closes it');
    assert.ok(await h.evalJs(`!!document.getElementById('telAsk')`), 'not now: the chip stays');
    assert.deepEqual(posts, [], 'closing sends nothing');
    assert.deepEqual(h.exceptions, []);
  } finally { await h.close(); }
});

test('"What is sent": Tab stays inside, Esc closes and focus returns to the link; card in light mode', { skip }, async () => {
  const rt = { ask: false, optin: 1, psram: true, id: 'a1B2c3D4e5', state: 'connected', consent_at: 1795800000, consent_ver: 1 };
  const h = await startPage({ api: fakeDevice(rt, []) });
  try {
    await openSystem(h);
    await h.evalJs(`document.getElementById('rtelMore').focus(); document.getElementById('rtelMore').click()`);
    assert.ok(await h.until(`!!document.getElementById('rtelBackdrop')`, 5000));
    const m = `document.querySelector('#rtelBackdrop .sim-modal')`;
    await h.evalJs(`${m}.dispatchEvent(new KeyboardEvent('keydown', { key: 'Tab', bubbles: true, cancelable: true }))`);
    assert.ok(await h.evalJs(`document.getElementById('rtelBackdrop').contains(document.activeElement)`), 'focus stays inside after Tab');
    await h.evalJs(`${m}.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true }))`);
    assert.ok(await h.evalJs(`!document.getElementById('rtelBackdrop')`), 'Esc closes');
    assert.equal(await h.evalJs(`document.activeElement && document.activeElement.id`), 'rtelMore', 'focus returns to the link that opened it');
    await h.evalJs(`document.documentElement.setAttribute('data-theme', 'light')`);
    await sleep(300);
    const badge = await h.evalJs(`(document.getElementById('rtelExperimental') || {}).textContent`);
    assert.equal(badge, 'Experimental');
    if (process.env.OTGW_SHOT) await h.shot(process.env.OTGW_SHOT + '-card-light.png');
  } finally { await h.close(); }
});

test('no PSRAM: the card in light mode (390 px)', { skip }, async () => {
  const h = await startPage({ api: fakeDevice({ ask: false, optin: 2, psram: false, id: '' }, []), width: 390 });
  try {
    await openSystem(h);
    await h.evalJs(`document.documentElement.setAttribute('data-theme', 'light')`);
    await sleep(300);
    if (process.env.OTGW_SHOT) await h.shot(process.env.OTGW_SHOT + '-nopsram-390-light.png');
  } finally { await h.close(); }
});

test('the no-PSRAM reason is translated in nl, de and el', () => {
  const en = /Not available on this board/;
  for (const l of ['nl', 'de', 'el']) {
    const v = JSON.parse(fs.readFileSync(new URL('../../i18n/' + l + '.json', import.meta.url), 'utf8')).rtel.no_psram;
    assert.ok(v && !en.test(v) && v.includes('PSRAM'), l + ' has its own text that still names PSRAM');
  }
});

test('wizard: the telemetry step shows the approved text, No and Yes equal, nothing preselected (390 px)', { skip }, async () => {
  const flags = { ui_onboarded: { value: false, type: 'b' }, remotetelemetry: { value: false, type: 'b' }, remotetelemetryasked: { value: false, type: 'b' }, remotetelemetrypsram: { value: true, type: 'b' } };
  const h = await startPage({ api: fakeDevice({ ask: false, optin: 2, psram: true, id: '' }, [], flags), width: 390 });
  try {
    assert.ok(await h.until(`!!document.getElementById('onbBack')`, 60000), 'wizard opened');
    const click = (act) => h.evalJs(`(function(){ var b = document.querySelector('#onbBack [data-act="${act}"]'); if (b) b.click(); return !!b; })()`);
    assert.ok(await click('begin'));
    await sleep(300);
    assert.ok(await click('to-mqtt'));
    await sleep(300);
    assert.ok(await click('finish'));
    await sleep(400);
    const txt = await h.evalJs(`document.getElementById('onbBack').textContent`);
    assert.match(txt, /Help improve the firmware\? \(optional\)/);
    assert.match(txt, /a NAS at the maker's home/);
    assert.match(txt, /Choose Yes or No to finish\./);
    assert.equal(await h.evalJs(`[].map.call(document.querySelectorAll('#onbBack [role=radio]'), function (b) { return b.getAttribute('aria-checked'); }).join()`), 'false,false');
    if (process.env.OTGW_SHOT) await h.shot(process.env.OTGW_SHOT + '-wizard-390.png');
  } finally { await h.close(); }
});
