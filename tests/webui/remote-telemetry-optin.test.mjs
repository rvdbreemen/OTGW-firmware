// TASK-2937 guard: the remote telemetry opt-in in the v2 web UI (default off, the user opts in actively).
//
// Runs the REAL code cut out of data/v2.js by brace matching, against a small DOM stub and a fetch stub:
//   - telFlag, telOffered, telAskNeeded, telBadgeState, applyTelBadge, telInfoNodes, telPost, telAsk, maybeTelAsk,
//     updHdrGroup and updPost (the standalone question and the header badge);
//   - startOnboarding with satH (the first-time wizard: the question is its last step).
// Built-in English of I18N_EN. Point OTGW_V2_JS at an older copy (git show HEAD:src/OTGW-firmware/data/v2.js > file)
// to see it red: the tel* functions do not exist there and the wizard never posts remotetelemetry.
//
// Not covered: real layout and the phone width of the popover (needs a browser on the bench).
//
// Run: node --test tests/webui/remote-telemetry-optin.test.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { i18nEn } from './lib/i18n-en.mjs';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const DATA = path.join(HERE, '..', '..', 'src', 'OTGW-firmware', 'data');
const V2JS = process.env.OTGW_V2_JS || path.join(DATA, 'v2.js');
const SRC = fs.readFileSync(V2JS, 'utf8');
const { t } = i18nEn(SRC);

function extractFunction(src, name) {
  const start = src.indexOf('function ' + name + '(');
  if (start < 0) throw new Error(name + ' not found in ' + V2JS);
  let i = src.indexOf('{', start), depth = 0;
  for (; i < src.length; i++) {
    const c = src[i];
    if (c === "'" || c === '"' || c === '`') {
      for (i++; i < src.length && src[i] !== c; i++) if (src[i] === '\\') i++;
    } else if (c === '/' && src[i + 1] === '/') {
      i = src.indexOf('\n', i);
    } else if (c === '/' && src[i + 1] === '*') {
      i = src.indexOf('*/', i) + 1;
    } else if (c === '{') depth++;
    else if (c === '}' && --depth === 0) return src.slice(start, i + 1);
  }
  throw new Error('unbalanced braces in ' + name);
}
// satH holds a regex with a quote, which the brace matcher reads as a string: cut it up to its closing line instead.
function extractToClose(src, name) {
  const a = src.indexOf('function ' + name + '(');
  const m = /\r?\n  \}\r?\n/.exec(src.slice(a));
  if (a < 0 || !m) throw new Error(name + ' not found in ' + V2JS);
  return src.slice(a, a + m.index + m[0].length);
}
function extractLine(src, startsWith) {
  const a = src.indexOf(startsWith);
  if (a < 0) throw new Error(startsWith + ' not found in ' + V2JS);
  return src.slice(a, src.indexOf('\n', a));
}

// ---- tiny DOM ----
class ClassList {
  constructor() { this.s = new Set(); }
  add(...c) { c.forEach((x) => this.s.add(x)); }
  remove(...c) { c.forEach((x) => this.s.delete(x)); }
  toggle(c, on) { if (on === undefined) on = !this.s.has(c); if (on) this.s.add(c); else this.s.delete(c); return on; }
  contains(c) { return this.s.has(c); }
}
class El {
  constructor(tag) {
    this.tagName = tag; this.children = []; this.attrs = {}; this.listeners = {}; this.parentNode = null;
    this.textContent = ''; this.id = ''; this.className = ''; this.title = ''; this.innerHTML = '';
    this.classList = new ClassList();
  }
  appendChild(c) {
    if (c && c.isFragment) { c.children.forEach((x) => this.appendChild(x)); return c; }
    c.parentNode = this; this.children.push(c); return c;
  }
  removeChild(c) { this.children = this.children.filter((x) => x !== c); c.parentNode = null; return c; }
  insertBefore(c, ref) {
    c.parentNode = this;
    const i = ref ? this.children.indexOf(ref) : -1;
    if (i < 0) this.children.push(c); else this.children.splice(i, 0, c);
    return c;
  }
  get nextSibling() {
    if (!this.parentNode) return null;
    const s = this.parentNode.children; const i = s.indexOf(this);
    return i >= 0 && i + 1 < s.length ? s[i + 1] : null;
  }
  setAttribute(k, v) { this.attrs[k] = v; }
  getAttribute(k) { return this.attrs[k]; }
  addEventListener(e, f) { this.listeners[e] = f; }
  querySelector() { return null; }
  contains(n) { for (let x = n; x; x = x.parentNode) if (x === this) return true; return false; }
  focus() { this.focused = true; }
  click() { this.listeners.click && this.listeners.click({ target: this }); }
}
function makeDoc() {
  const body = new El('body');
  const doc = {
    body,
    createElement: (tag) => new El(tag),
    createDocumentFragment: () => { const f = new El('#frag'); f.isFragment = true; return f; },
    _l: {},
    addEventListener(e, f) { (doc._l[e] = doc._l[e] || []).push(f); },
    removeEventListener(e, f) { doc._l[e] = (doc._l[e] || []).filter((x) => x !== f); },
    getElementById(id) {
      const walk = (n) => { if (n.id === id) return n; for (const c of n.children) { const r = walk(c); if (r) return r; } return null; };
      return walk(body);
    }
  };
  // header: <span class="hdr-net"><span id="hdrHost"></span></span>
  const row = new El('div'); const net = new El('span'); net.className = 'hdr-net';
  const host = new El('span'); host.id = 'hdrHost';
  net.appendChild(host); row.appendChild(net); body.appendChild(row);
  return doc;
}
function allText(n) { return [n.textContent].concat(n.children.map(allText)).join(' '); }
function find(n, pred) { if (pred(n)) return n; for (const c of n.children) { const r = find(c, pred); if (r) return r; } return null; }
const flush = () => new Promise((r) => setTimeout(r, 0));

function makeFetch(posts, failName) {
  return (url, opts) => {
    let name = null;
    if (opts && opts.method === 'POST') { const b = JSON.parse(opts.body); posts.push(b); name = b.name; }
    const ok = !(failName && name === failName);
    return Promise.resolve({ ok, status: ok ? 200 : 500, json: () => Promise.resolve({}) });
  };
}
const TEL_FUNCS = ['telFlag', 'telOffered', 'telAskNeeded', 'telBadgeState', 'applyTelBadge', 'telInfoNodes', 'telPost', 'telAsk', 'telAccepted',
  'maybeTelAsk', 'updHdrGroup', 'updPost', 'telBody', 'telParas', 'telRegLine', 'telOnText', 'rtelReason'];
// TASK-3137: the consent text version and the paragraph list are plain vars next to the functions
const LOC_KNOWN = 'function telNeedsLoc() { return false; } function telOnNow() { return false; } function locGate(ok) { ok(); }\n' +
  // TASK-3913: the registration goes first; that order is tested in a browser in registration-telemetry-3913.test.mjs
  'function regByTel() { return false; } function telOnFirst(post) { return post().then(function () { return { reg: true }; }, function (e) { throw { http: e && e.http, reg: false }; }); }\n';   // TASK-3342: these tests are about a gateway with a location
const TEL_VARS = () => [extractLine(SRC, '  var TEL_PARAS = '), extractLine(SRC, '  var RTEL_CONSENT_VERSION = ')];
function telSandbox(setData, failName, rtelHealth = null) {
  const doc = makeDoc(); const posts = []; const timers = []; const toasts = [];
  const body = LOC_KNOWN + [extractLine(SRC, '  var TEL_BADGE = ')].concat(TEL_VARS()).concat(TEL_FUNCS.map((n) => extractFunction(SRC, n))).join('\n') +
    '\nreturn { ' + TEL_FUNCS.map((n) => n + ': ' + n).join(', ') + ' };';
  const api = new Function('document', 'fetch', 'APIGW', 'setData', 't', 'setTimeout', 'bleToast', 'rtel', body)(
    doc, makeFetch(posts, failName), '/api/', setData, t, (fn, ms) => { timers.push({ fn, ms }); },
    (msg, err) => { toasts.push({ msg, err }); }, rtelHealth);
  return { api, doc, posts, timers, toasts };
}
const B = (v) => ({ value: v, type: 'b' });
function settings({ on = false, asked = false, psram = true, onboarded = true, place = true } = {}) {
  const s = { remotetelemetry: B(on), remotetelemetryasked: B(asked), remotetelemetrypsram: B(psram), ui_onboarded: B(onboarded) };
  // TASK-3342: no question before the location keys arrived. The wizard cases leave them out: its location step has its own test.
  if (place) { s.locationlat = { value: 52.09, type: 'f' }; s.locationlon = { value: 5.12, type: 'f' }; }
  return s;
}

// ---------------- badge ----------------
test('badge state: hidden unless opted in; green up, yellow recording while probing/backoff, red otherwise', () => {
  const { api } = telSandbox({});
  const S = api.telBadgeState;
  assert.equal(S(undefined), 'hidden', 'firmware without remote_telemetry');
  assert.equal(S({ optin: 0, svc: 1, capturing: true }), 'hidden', 'off');
  assert.equal(S({ optin: 2, svc: 1, capturing: true }), 'hidden', 'never asked');
  // TASK-3214: a board without PSRAM has no remote telemetry, so no chip that implies a service that could be online
  for (const optin of [0, 1, 2]) for (const svc of [0, 1, 2, 3, 4]) assert.equal(S({ optin, svc, capturing: true, psram: false }), 'hidden', 'no PSRAM: optin ' + optin + ' svc ' + svc);
  assert.equal(S({ optin: 1, svc: 1, capturing: true, psram: true }), 'ok', 'PSRAM present: unchanged');
  assert.equal(S({ optin: 1, svc: 1, capturing: true }), 'ok');
  assert.equal(S({ optin: 1, svc: 1, capturing: false }), 'ok', 'svc up is green');
  assert.equal(S({ optin: 1, svc: 0, capturing: true }), 'warn', 'probe + capturing');
  assert.equal(S({ optin: 1, svc: 2, capturing: true }), 'warn', 'backoff + capturing');
  assert.equal(S({ optin: 1, svc: 0, capturing: false }), 'alert', 'on but not capturing');
  assert.equal(S({ optin: 1, svc: 2, capturing: false }), 'alert', 'backoff, not capturing');
  assert.equal(S({ optin: 1, svc: 3, capturing: true }), 'alert', 'uid taken');
  assert.equal(S({ optin: 1, svc: 4, capturing: false }), 'alert', 'svc off while opted in');
});

test('applyTelBadge sets class, i18n key and English text per state, and hides it again', () => {
  const { api, doc } = telSandbox({});
  const el = new El('span'); el.id = 'hdrTel'; el.classList.add('hdr-sim', 'hdr-tel', 'hidden'); doc.body.appendChild(el);
  const cases = [
    [{ optin: 1, svc: 1, capturing: true }, 'tel-ok', 'rtel.badge_on', 'Telemetry online'],
    [{ optin: 1, svc: 2, capturing: true }, 'tel-warn', 'rtel.badge_paused', 'Telemetry paused'],
    [{ optin: 1, svc: 3, capturing: true }, 'tel-alert', 'rtel.badge_off', 'Telemetry offline']
  ];
  for (const [rt, cls, key, text] of cases) {
    api.applyTelBadge({ remote_telemetry: rt });
    assert.equal(el.classList.contains('hidden'), false, cls);
    assert.equal(el.classList.contains(cls), true, cls);
    assert.equal(['tel-ok', 'tel-warn', 'tel-alert'].filter((c) => el.classList.contains(c)).length, 1, 'one colour at a time');
    assert.equal(el.attrs['data-i18n'], key);
    assert.equal(el.textContent, text);
  }
  api.applyTelBadge({ remote_telemetry: { optin: 0, svc: 4, capturing: false } });
  assert.equal(el.classList.contains('hidden'), true);
  api.applyTelBadge({});
  assert.equal(el.classList.contains('hidden'), true, 'no remote_telemetry object: hidden');
});

test('the badge rides the existing health poll (fetchConn), no new fetch', () => {
  const fc = extractFunction(SRC, 'fetchConn');
  assert.match(fc, /applyTelBadge\(h\)/);
  const ab = extractFunction(SRC, 'applyTelBadge');
  assert.ok(!/fetch\(/.test(ab), 'applyTelBadge must not fetch');
  const html = fs.readFileSync(path.join(DATA, 'v2.html'), 'utf8');
  assert.match(html, /id="hdrTel"[^>]*/);
  assert.match(html, /class="hdr-sim hdr-tel hidden" id="hdrTel"/, 'starts hidden');
});

// ---------------- standalone question ----------------
test('standalone question only when psram=true and asked=false on an onboarded device', () => {
  const ask = (sd) => telSandbox(sd).api.telAskNeeded(sd);
  assert.equal(ask(settings()), true);
  assert.equal(ask(settings({ psram: false })), false, 'no PSRAM: never ask');
  assert.equal(ask(settings({ asked: true })), false, 'already answered');
  assert.equal(ask(settings({ onboarded: false })), false, 'the wizard asks it instead');
  assert.equal(ask({ ui_onboarded: B(true) }), false, 'firmware without the feature');
});

test('TASK-3342: no question while the settings have not arrived, also when health says ask', () => {
  for (const sd of [{}, { ui_onboarded: B(true) }]) {
    const sb = telSandbox(sd, null, { ask: true, psram: true, optin: 2 });
    sb.api.maybeTelAsk();
    assert.equal(sb.doc.getElementById('telAsk'), null, 'location unknown: no chip');
  }
  const sb = telSandbox(settings(), null, { ask: true, psram: true, optin: 2 });
  sb.api.maybeTelAsk();
  assert.ok(sb.doc.getElementById('telAsk'), 'location known: the chip is there');
});

test('maybeTelAsk shows one chip, not over the update chip; No posts remotetelemetry=false; closing posts nothing', async () => {
  let sb = telSandbox(settings({ psram: false }));
  sb.api.maybeTelAsk();
  assert.equal(sb.doc.getElementById('telAsk'), null, 'no PSRAM: no chip');

  sb = telSandbox(settings({ asked: true }));
  sb.api.maybeTelAsk();
  assert.equal(sb.doc.getElementById('telAsk'), null, 'asked: no chip');

  sb = telSandbox(settings());
  const upd = new El('span'); upd.id = 'updAsk'; sb.doc.body.appendChild(upd);
  sb.api.maybeTelAsk();
  assert.equal(sb.doc.getElementById('telAsk'), null, 'waits while the update question is up');
  assert.equal(sb.timers.length, 1, 'looks again later (a DOM check, no request)');
  assert.deepEqual(sb.posts, []);
  sb.doc.body.removeChild(upd);
  sb.timers[0].fn();
  assert.ok(sb.doc.getElementById('telAsk'), 'shown once the update question is gone');

  const sd = settings();
  sb = telSandbox(sd);
  sb.api.maybeTelAsk();
  const chip = sb.doc.getElementById('telAsk');
  assert.ok(chip, 'chip shown');
  const txt = allText(chip);
  for (const k of ['rtel.title', 'rtel.dlg_intro', 'rtel.dlg_sent', 'rtel.dlg_where', 'rtel.dlg_choice'])
    assert.ok(txt.includes(t(k)), k + ' in the popover');
  const q = find(chip, (n) => n.tagName === 'button' && n.textContent === t('rtel.step'));
  q.click();   // open
  const no = find(chip, (n) => n.tagName === 'button' && n.textContent === t('rtel.no'));
  assert.equal(no.focused, true, 'No has the focus');
  q.click();   // close again = not now
  await flush();
  assert.deepEqual(sb.posts, [], 'closing sends nothing');
  assert.ok(sb.doc.getElementById('telAsk'), 'chip stays');
  q.click(); no.click();
  await flush(); await flush();
  assert.deepEqual(sb.posts, [{ name: 'remotetelemetry', value: false, source: 'prompt' }], 'a No from the question is final: source prompt');
  assert.equal(sb.doc.getElementById('telAsk'), null, 'answered: chip gone');
  assert.equal(sd.remotetelemetryasked.value, true);
  assert.equal(sd.remotetelemetry.value, false);
});

test('standalone question: No and Yes look the same, No first (Robert 2026-11-21)', () => {
  const sb = telSandbox(settings());
  sb.api.maybeTelAsk();
  const chip = sb.doc.getElementById('telAsk');
  const btns = [];
  (function walk(n) { if (n.tagName === 'button' && (n.textContent === t('rtel.no') || n.textContent === t('rtel.yes'))) btns.push(n); n.children.forEach(walk); })(chip);
  assert.deepEqual(btns.map((b) => b.textContent), [t('rtel.no'), t('rtel.yes')], 'No first');
  assert.equal(btns[0].className || '', btns[1].className || '', 'same class');
  assert.equal(btns[0].getAttribute ? btns[0].getAttribute('style') : btns[0].style, btns[1].getAttribute ? btns[1].getAttribute('style') : btns[1].style, 'same style');
});

test('standalone question: a failed save is shown, not swallowed', async () => {
  const sb = telSandbox(settings(), 'remotetelemetry');
  sb.api.maybeTelAsk();
  find(sb.doc.getElementById('telAsk'), (n) => n.tagName === 'button' && n.textContent === t('rtel.yes')).click();
  await flush(); await flush(); await flush();
  assert.deepEqual(sb.toasts, [{ msg: t('rtel.save_failed', { reason: sb.api.rtelReason({ http: 500 }) }), err: true }]);
});

test('Yes in the standalone question posts remotetelemetry=true', async () => {
  const sd = settings();
  const sb = telSandbox(sd);
  sb.api.maybeTelAsk();
  const chip = sb.doc.getElementById('telAsk');
  find(chip, (n) => n.tagName === 'button' && n.textContent === t('rtel.yes')).click();
  await flush(); await flush();
  assert.deepEqual(sb.posts, [{ name: 'remotetelemetry', value: true, consentVersion: 1 }], 'a Yes carries the consent text version');
  assert.equal(sd.remotetelemetry.value, true);
});

// TASK-4027: buttons, guide link and registration line follow a language change in the open question, in place. The title
// and the consent text stay English in every pack until Robert approves a translation (ADR-302 decision 9, ADR-309).
const NL = JSON.parse(fs.readFileSync(path.join(HERE, '..', '..', 'i18n', 'nl.json'), 'utf8'));
const nl = (key) => key.split('.').reduce((o, k) => o[k], NL);
function toDutch(doc) {   // the shipped applyI18n(), which every language change runs over the whole page
  doc.querySelectorAll = (q) => { const a = q.slice(1, -1), hit = []; (function walk(n) { if (a in n.attrs) hit.push(n); n.children.forEach(walk); })(doc.body); return hit; };
  new Function('document', 't', 'i18nLang', extractFunction(SRC, 'applyI18n') + '\napplyI18n(document);')(doc, nl, 'nl');
}
const CONSENT = ['rtel.title', 'rtel.dlg_intro', 'rtel.dlg_sent', 'rtel.dlg_where', 'rtel.dlg_choice'];
test('an open question follows a language change, stays open and sends nothing', async () => {
  const sb = telSandbox(settings());
  sb.api.maybeTelAsk();
  const chip = sb.doc.getElementById('telAsk'), pop = sb.doc.getElementById('telAskPop');
  const no = find(chip, (n) => n.textContent === t('rtel.no')), yes = find(chip, (n) => n.textContent === t('rtel.yes')), line = find(chip, (n) => n.className === 'rtel-reg');
  chip.children[0].click();   // open
  toDutch(sb.doc); await flush();
  assert.deepEqual([no.textContent, yes.textContent, line.textContent], [nl('rtel.no'), nl('rtel.yes'), nl('rtel.registers')]);
  assert.notEqual(no.textContent, t('rtel.no'), 'the sample differs from English');
  for (const k of CONSENT) assert.ok(allText(pop).includes(t(k)), k + ' stays English');
  assert.equal(sb.doc.getElementById('telAsk'), chip, 'the same question');
  assert.match(pop.getAttribute('style'), /display:block$/, 'still open');
  assert.deepEqual(sb.posts, [], 'no answer sent');
});
test('the consent dialog of the Settings switch follows it too, with the guide link', () => {
  const doc = makeDoc(); let yesses = 0;
  const fns = ['showRtelConsent', 'telInfoNodes', 'telParas', 'telRegLine', 'telGuideLink'];
  new Function('document', 't', 'onYes', TEL_VARS().join('\n') + '\n' + extractLine(SRC, '  var TEL_GUIDE_URL = ') + '\n' + fns.map((n) => extractFunction(SRC, n)).join('\n') + '\nshowRtelConsent(onYes);')(doc, t, () => { yesses++; });
  toDutch(doc);
  assert.deepEqual(['rtelConsentNo', 'rtelConsentYes', 'rtelGuide'].map((i) => doc.getElementById(i).textContent), ['rtel.no', 'rtel.yes', 'rtel.guide_link'].map(nl));
  const all = allText(doc.getElementById('rtelBackdrop'));
  for (const k of CONSENT) assert.ok(all.includes(t(k)), k + ' stays English');
  assert.equal(yesses, 0);
});

// ---------------- first-time wizard ----------------
function wizardSandbox(setData, failName) {
  const doc = makeDoc(); const posts = [];
  const fns = ['telAccepted', 'telFlag', 'telOffered', 'telBody', 'telParas', 'satOffered', 'regKnown', 'regOwn', 'regShared', 'startOnboarding'];   // TASK-3282: the wizard's SAT step calls satOffered(); TASK-3835: regKnown() is false here, so no registration step
  // TASK-3227: this sandbox tests the telemetry step; the wizard's location step has its own test (location-dialog-3227)
  const locStub = 'var locAskedThisView = false; function locIsUnset() { return false; } function locMount() { return { destroy() {} }; }\n' +
    "function locIsSet() { return true; } function locOptedOut() { return false; } function locKey(a) { return 'location' + a; } function rtelCardShown() { return true; } var rtel = null;\n" + LOC_KNOWN;
  const body = extractToClose(SRC, 'satH') + '\n' + locStub + TEL_VARS().join('\n') + '\n' + fns.map((n) => extractFunction(SRC, n)).join('\n') +'\nreturn { startOnboarding: startOnboarding };';
  const setDirty = {};
  const api = new Function('document', 'fetch', 'APIGW', 'setData', 'setDirty', 't', 'fetchSettings', 'showPage', 'setTimeout', body)(
    doc, makeFetch(posts, failName), '/api/', setData, setDirty, t, () => {}, () => {}, setTimeout);
  api.startOnboarding();
  const back = doc.getElementById('onbBack');
  back.querySelector = (sel) => {   // what render() wrote is HTML text here: find a button by its data-act
    const m = /data-act="([^"]+)"/.exec(sel);
    return m && back.innerHTML.includes('data-act="' + m[1] + '"') ? { focus() { back.focused = m[1]; } } : null;
  };
  const act = (a) => back.listeners.click({ target: { closest: () => ({ getAttribute: () => a }) } });
  return { back, act, posts };
}
const tick = async () => { for (let i = 0; i < 10; i++) await flush(); };

const btnTag = (html, act) => (new RegExp('<button data-act="' + act + '"[^>]*>')).exec(html)[0];
const styleOf = (tag) => /style="([^"]*)"/.exec(tag)[1];

test('wizard: remote telemetry is the last step; No and Yes look the same, No first, nothing preselected', async () => {
  const sd = Object.assign({ satsource: { value: 1 }, mqttenable: B(false) }, settings({ place: false, onboarded: false }));
  const w = wizardSandbox(sd);
  w.act('begin'); w.act('to-mqtt');
  assert.match(w.back.innerHTML, /Step 2 of 3/);
  w.act('finish');
  assert.deepEqual(w.posts, [], 'Continue on the MQTT step does not save yet');
  assert.ok(w.back.innerHTML.includes(t('rtel.title')), 'telemetry step shown');
  assert.match(w.back.innerHTML, /Step 3 of 3/);
  assert.ok(w.back.innerHTML.includes(t('rtel.dlg_choice').replace(/"/g, '&quot;')));
  // Robert 2026-11-21 (DM 1573608896529047634): the same look, the same order as the header question, no fading
  const h = w.back.innerHTML;
  assert.match(h, /role="radiogroup"/);
  assert.ok(h.indexOf('data-act="tel-no"') < h.indexOf('data-act="tel-yes"'), 'No first');
  const no0 = btnTag(h, 'tel-no'), yes0 = btnTag(h, 'tel-yes');
  assert.match(no0, /role="radio" aria-checked="false"/); assert.match(yes0, /role="radio" aria-checked="false"/);
  assert.equal(styleOf(no0), styleOf(yes0), 'identical style while nothing is chosen');
  assert.match(h, /data-act="finish-tel" disabled aria-describedby="telChooseHint"/, 'Finish waits, and says why');
  assert.ok(h.includes('id="telChooseHint"') && h.includes(t('rtel.choose_hint')));
  w.act('finish-tel');
  await tick();
  assert.deepEqual(w.posts, [], 'no choice: nothing is saved, nothing is opted in');
  w.act('tel-no');
  assert.equal(w.back.focused, 'tel-no', 'focus stays on the chosen option');
  const h2 = w.back.innerHTML;
  assert.match(btnTag(h2, 'tel-no'), /aria-checked="true"/);
  assert.equal(styleOf(btnTag(h2, 'tel-yes')), styleOf(yes0), 'the other option is not faded or changed');
  assert.doesNotMatch(h2, /opacity/);
  assert.doesNotMatch(h2, /data-act="finish-tel" disabled/);
  w.act('finish-tel');
  await tick();
  assert.deepEqual(w.posts.map((p) => p.name), ['satsource', 'mqttenable', 'remotetelemetry', 'ui_onboarded']);
  assert.deepEqual(w.posts[2], { name: 'remotetelemetry', value: false, source: 'prompt' }, 'No = off, final');
  assert.ok(w.back.innerHTML.includes(t('sat.setup_done_title')), 'done screen');
  assert.ok(w.back.innerHTML.includes(t('rtel.step')) && w.back.innerHTML.includes(t('rtel.no')), 'Done shows the choice');
});

test('wizard: choosing Yes posts remotetelemetry=true; the chosen styles mirror each other', async () => {
  const sd = Object.assign({ satsource: { value: 1 }, mqttenable: B(false) }, settings({ place: false, onboarded: false }));
  const w = wizardSandbox(sd);
  w.act('begin'); w.act('to-mqtt'); w.act('finish'); w.act('tel-no');
  const noChosen = styleOf(btnTag(w.back.innerHTML, 'tel-no'));
  w.act('tel-yes');
  assert.equal(w.back.focused, 'tel-yes');
  assert.match(btnTag(w.back.innerHTML, 'tel-yes'), /aria-checked="true"/);
  assert.equal(styleOf(btnTag(w.back.innerHTML, 'tel-yes')), noChosen, 'chosen Yes looks like chosen No');
  w.act('finish-tel');
  await tick();
  assert.deepEqual(w.posts.slice(-2), [{ name: 'remotetelemetry', value: true, consentVersion: 1 }, { name: 'ui_onboarded', value: true }]);
});

test('wizard: a failed save is shown on the Done screen', async () => {
  const sd = Object.assign({ satsource: { value: 1 }, mqttenable: B(false) }, settings({ place: false, onboarded: false }));
  const w = wizardSandbox(sd, 'remotetelemetry');
  w.act('begin'); w.act('to-mqtt'); w.act('finish'); w.act('tel-yes'); w.act('finish-tel');
  await tick();
  assert.deepEqual(w.posts.map((p) => p.name), ['satsource', 'mqttenable', 'remotetelemetry', 'ui_onboarded'], 'every key still posted');
  assert.match(w.back.innerHTML, /role="alert"[^>]*>[^<]*/);
  assert.ok(w.back.innerHTML.includes(t('settings.save_failed')));
});

test('wizard without PSRAM (or without the feature) has no telemetry step and posts no remotetelemetry', async () => {
  for (const sd of [Object.assign({ satsource: { value: 1 }, mqttenable: B(false) }, settings({ place: false, psram: false, onboarded: false })),
                    { satsource: { value: 1 }, mqttenable: B(false), ui_onboarded: B(false) }]) {
    const w = wizardSandbox(sd);
    w.act('begin'); w.act('to-mqtt');
    assert.match(w.back.innerHTML, /Step 2 of 2/);
    w.act('finish');
    await tick();
    assert.deepEqual(w.posts.map((p) => p.name), ['satsource', 'mqttenable', 'ui_onboarded']);
    assert.ok(!w.back.innerHTML.includes(t('rtel.title')));
  }
});

// ---------------- settings ----------------
test('settings: the switch lives in its own card in System, the flags and the raw key are hidden rows, the card is built only on a board with PSRAM', () => {
  assert.doesNotMatch(SRC, /remotetelemetry: \{ cat: 'general'/);
  const hide = extractLine(SRC, '  var SET_HIDE_ROW = ');
  for (const k of ['remotetelemetry', 'remotetelemetryasked', 'remotetelemetrypsram']) assert.match(hide, new RegExp(k + ': 1'));
  assert.match(extractFunction(SRC, 'renderSettings'), /id === 'system' && rtelCardShown\(\)\) wrap\.appendChild\(rtelCard\(\)\)/);
  assert.match(extractFunction(SRC, 'rtelCardShown'), /rtel\.psram !== false/, 'no PSRAM: no card (Robert, 2026-12-10)');
  assert.equal(t('rtel.needs_psram'), 'rtel.needs_psram', 'no Needs-a-board-with-PSRAM text for the card any more (a missing key shows the key)');
});

// ---------------- ADR-299: the device decides when to ask ----------------
test('health ask decides: ask true shows the chip, ask false hides it, no PSRAM never asks; without health the old flags decide', () => {
  const ask = (sd, rt) => telSandbox(sd, null, rt).api.telAskNeeded(sd);
  assert.equal(ask(settings({ asked: true }), { ask: true, psram: true }), true, 'ask true wins over the answered flag');
  assert.equal(ask(settings(), { ask: false, psram: true }), false, 'ask false wins over the unanswered flag');
  assert.equal(ask(settings(), { ask: true, psram: false }), false, 'no PSRAM never asks');
  assert.equal(ask(settings({ onboarded: false }), { ask: true, psram: true }), false, 'the wizard asks it first');
  assert.equal(ask(settings(), {}), true, 'a health object without ask falls back to the settings flags');
});

test('the consent body: draft-2 text, no promise the approved text does not make', () => {
  const body = [extractLine(SRC, '  var TEL_PARAS = '), extractFunction(SRC, 'telParas'), 'return telParas();'].join('\n');
  const paras = new Function('t', body)(t);
  const all = paras.map((p) => p.join(' ')).join(' ');
  assert.match(all, /a NAS at the maker's home/);
  assert.match(all, /Cloudflare's network/);
  assert.match(all, /Data is deleted from the server after 30 days\./);
  assert.doesNotMatch(all, /in the Netherlands/);
  assert.doesNotMatch(all, /never sent/i);
});

test('question popover: dialog semantics, focus without scrolling, Esc and a click outside close it as not now', async () => {
  const sb = telSandbox(settings());
  sb.api.maybeTelAsk();
  const chip = sb.doc.getElementById('telAsk');
  const q = find(chip, (n) => n.tagName === 'button' && n.textContent === t('rtel.step'));
  const pop = sb.doc.getElementById('telAskPop');
  assert.equal(pop.attrs.role, 'dialog'); assert.equal(pop.attrs['aria-labelledby'], 'telAskTitle');
  const title = find(pop, (n) => n.id === 'telAskTitle');
  assert.equal(title.tagName, 'h3'); assert.equal(title.textContent, t('rtel.title'));
  assert.equal(q.attrs['aria-haspopup'], 'dialog'); assert.equal(q.attrs['aria-controls'], 'telAskPop');
  let focusArg = null;
  const no = find(chip, (n) => n.tagName === 'button' && n.textContent === t('rtel.no'));
  no.focus = (o) => { focusArg = o; no.focused = true; };
  pop.scrollTop = 99;
  q.click();
  assert.deepEqual(focusArg, { preventScroll: true }, 'No takes the focus without dragging the scroll position');
  assert.equal(pop.scrollTop, 0, 'the question starts at the top');
  assert.equal(q.attrs['aria-expanded'], 'true');
  const keys = sb.doc._l.keydown || [], clicks = sb.doc._l.click || [];
  assert.equal(keys.length, 1); assert.equal(clicks.length, 1);
  clicks[0]({ target: pop.children[0] });   // a click inside does nothing
  assert.equal(q.attrs['aria-expanded'], 'true');
  keys[0]({ key: 'Escape' });                // Esc from anywhere closes
  assert.equal(q.attrs['aria-expanded'], 'false'); assert.ok(sb.doc.getElementById('telAsk'), 'not now: the chip stays');
  assert.equal((sb.doc._l.keydown || []).length, 0, 'listeners removed again');
  q.click();
  (sb.doc._l.click || [])[0]({ target: new El('div') });   // a click outside closes
  assert.equal(q.attrs['aria-expanded'], 'false');
  assert.deepEqual(sb.posts, [], 'closing sends nothing');
});
