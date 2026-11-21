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
  focus() { this.focused = true; }
  click() { this.listeners.click && this.listeners.click({ target: this }); }
}
function makeDoc() {
  const body = new El('body');
  const doc = {
    body,
    createElement: (tag) => new El(tag),
    createDocumentFragment: () => { const f = new El('#frag'); f.isFragment = true; return f; },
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

function makeFetch(posts) {
  return (url, opts) => {
    if (opts && opts.method === 'POST') posts.push(JSON.parse(opts.body));
    return Promise.resolve({ ok: true, status: 200, json: () => Promise.resolve({}) });
  };
}
const TEL_FUNCS = ['telFlag', 'telOffered', 'telAskNeeded', 'telBadgeState', 'applyTelBadge', 'telInfoNodes', 'telPost', 'telAsk',
  'maybeTelAsk', 'updHdrGroup', 'updPost'];
function telSandbox(setData) {
  const doc = makeDoc(); const posts = []; const timers = [];
  const body = [extractLine(SRC, '  var TEL_BADGE = ')].concat(TEL_FUNCS.map((n) => extractFunction(SRC, n))).join('\n') +
    '\nreturn { ' + TEL_FUNCS.map((n) => n + ': ' + n).join(', ') + ' };';
  const api = new Function('document', 'fetch', 'APIGW', 'setData', 't', 'setTimeout', body)(
    doc, makeFetch(posts), '/api/', setData, t, (fn, ms) => { timers.push({ fn, ms }); });
  return { api, doc, posts, timers };
}
const B = (v) => ({ value: v, type: 'b' });
function settings({ on = false, asked = false, psram = true, onboarded = true } = {}) {
  return { remotetelemetry: B(on), remotetelemetryasked: B(asked), remotetelemetrypsram: B(psram), ui_onboarded: B(onboarded) };
}

// ---------------- badge ----------------
test('badge state: hidden unless opted in; green up, yellow recording while probing/backoff, red otherwise', () => {
  const { api } = telSandbox({});
  const S = api.telBadgeState;
  assert.equal(S(undefined), 'hidden', 'firmware without remote_telemetry');
  assert.equal(S({ optin: 0, svc: 1, capturing: true }), 'hidden', 'off');
  assert.equal(S({ optin: 2, svc: 1, capturing: true }), 'hidden', 'never asked');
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
  for (const k of ['rtel.title', 'rtel.body', 'rtel.what', 'rtel.how', 'rtel.retention', 'rtel.purpose', 'rtel.footer'])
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
  assert.deepEqual(sb.posts, [{ name: 'remotetelemetry', value: false }]);
  assert.equal(sb.doc.getElementById('telAsk'), null, 'answered: chip gone');
  assert.equal(sd.remotetelemetryasked.value, true);
  assert.equal(sd.remotetelemetry.value, false);
});

test('Yes in the standalone question posts remotetelemetry=true', async () => {
  const sd = settings();
  const sb = telSandbox(sd);
  sb.api.maybeTelAsk();
  const chip = sb.doc.getElementById('telAsk');
  find(chip, (n) => n.tagName === 'button' && n.textContent === t('rtel.yes')).click();
  await flush(); await flush();
  assert.deepEqual(sb.posts, [{ name: 'remotetelemetry', value: true }]);
  assert.equal(sd.remotetelemetry.value, true);
});

// ---------------- first-time wizard ----------------
function wizardSandbox(setData) {
  const doc = makeDoc(); const posts = [];
  const fns = ['telFlag', 'telOffered', 'startOnboarding'];
  const body = extractToClose(SRC, 'satH') + '\n' + fns.map((n) => extractFunction(SRC, n)).join('\n') +'\nreturn { startOnboarding: startOnboarding };';
  const setDirty = {};
  const api = new Function('document', 'fetch', 'APIGW', 'setData', 'setDirty', 't', 'fetchSettings', 'showPage', 'setTimeout', body)(
    doc, makeFetch(posts), '/api/', setData, setDirty, t, () => {}, () => {}, setTimeout);
  api.startOnboarding();
  const back = doc.getElementById('onbBack');
  const act = (a) => back.listeners.click({ target: { closest: () => ({ getAttribute: () => a }) } });
  return { back, act, posts };
}
const tick = async () => { for (let i = 0; i < 10; i++) await flush(); };

test('wizard: remote telemetry is the last step, nothing preselected, No posts false before ui_onboarded', async () => {
  const sd = Object.assign({ satsource: { value: 1 }, mqttenable: B(false) }, settings({ onboarded: false }));
  const w = wizardSandbox(sd);
  w.act('begin'); w.act('to-mqtt');
  assert.match(w.back.innerHTML, /Step 2 of 3/);
  w.act('finish');
  assert.deepEqual(w.posts, [], 'Continue on the MQTT step does not save yet');
  assert.ok(w.back.innerHTML.includes(t('rtel.title')), 'telemetry step shown');
  assert.match(w.back.innerHTML, /Step 3 of 3/);
  assert.ok(w.back.innerHTML.includes(t('rtel.footer')));
  // Robert 2026-11-21 (A): an active choice; Yes highlighted, No as visible, neither preselected, Finish waits for it
  assert.match(w.back.innerHTML, /data-act="tel-yes" aria-pressed="false" style="[^"]*background:var\(--accent\)/, 'Yes is highlighted');
  assert.match(w.back.innerHTML, /data-act="tel-no" aria-pressed="false" style="[^"]*border:1px solid var\(--border\)/, 'No is a visible button');
  assert.match(w.back.innerHTML, /data-act="finish-tel" disabled/, 'Finish disabled until a choice is made');
  w.act('finish-tel');
  await tick();
  assert.deepEqual(w.posts, [], 'no choice: nothing is saved, nothing is opted in');
  w.act('tel-no');
  assert.match(w.back.innerHTML, /data-act="tel-no" aria-pressed="true"/);
  assert.doesNotMatch(w.back.innerHTML, /data-act="finish-tel" disabled/);
  w.act('finish-tel');
  await tick();
  assert.deepEqual(w.posts.map((p) => p.name), ['satsource', 'mqttenable', 'remotetelemetry', 'ui_onboarded']);
  assert.deepEqual(w.posts[2], { name: 'remotetelemetry', value: false }, 'No = off');
  assert.ok(w.back.innerHTML.includes(t('sat.setup_done_title')), 'done screen');
});

test('wizard: choosing Yes posts remotetelemetry=true', async () => {
  const sd = Object.assign({ satsource: { value: 1 }, mqttenable: B(false) }, settings({ onboarded: false }));
  const w = wizardSandbox(sd);
  w.act('begin'); w.act('to-mqtt'); w.act('finish'); w.act('tel-yes');
  assert.match(w.back.innerHTML, /data-act="tel-yes" aria-pressed="true"/);
  w.act('finish-tel');
  await tick();
  assert.deepEqual(w.posts.slice(-2), [{ name: 'remotetelemetry', value: true }, { name: 'ui_onboarded', value: true }]);
});

test('wizard without PSRAM (or without the feature) has no telemetry step and posts no remotetelemetry', async () => {
  for (const sd of [Object.assign({ satsource: { value: 1 }, mqttenable: B(false) }, settings({ psram: false, onboarded: false })),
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
test('settings: remotetelemetry in General, the two flags are hidden rows, PSRAM lock in settingRow', () => {
  assert.match(SRC, /\{ id: 'general',\s+title: 'General'/);
  assert.match(SRC, /remotetelemetry: \{ cat: 'general', label: 'Remote telemetry'/);
  const hide = extractLine(SRC, '  var SET_HIDE_ROW = ');
  assert.match(hide, /remotetelemetryasked: 1/);
  assert.match(hide, /remotetelemetrypsram: 1/);
  const row = extractFunction(SRC, 'settingRow');
  assert.match(row, /k === 'remotetelemetry' && !telOffered\(setData\)[\s\S]{0,80}input\.disabled = true/);
  assert.match(row, /t\('rtel\.needs_psram'\)/);
  assert.equal(t('rtel.needs_psram'), 'Needs a board with PSRAM');
});
