// TASK-2023 guard: the web UI shows 'New version available' from the GitHub releases API, checked in the BROWSER.
// The gateway makes no outbound request (it stays HTTP-only, ADR-003).
//
// Runs the REAL update-check code cut out of data/v2.js by brace matching:
//   - the UPD_* constants and updParse, updCmp, updPickNewer, updFlag, updHdrGroup, updShowNotice, updPost, updAsk, maybeUpdateCheck;
//   - the page's ADR-184 /api/ queue (the first IIFE of v2.js), wrapped around a native-fetch stub, so the test also
//     shows that the GitHub request never takes one of the device's 2 REST slots.
// Built-in English of I18N_EN, against a small DOM stub and a localStorage stub.
// Point OTGW_V2_JS at an older copy (git show origin/dev:src/OTGW-firmware/data/v2.js > file) to see it red.
//
// Run: node --test tests/webui/update-check-github.test.mjs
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
function updConstants(src) {
  const a = src.indexOf('  var UPD_API = ');
  const b = src.indexOf('UPD_MAX_AGE_MS = ', a);
  if (a < 0 || b < 0) throw new Error('UPD_* constants not found in ' + V2JS);
  return src.slice(a, src.indexOf('\n', b));
}
function apiQueue(src) {
  const a = src.indexOf('(function () {');
  const b = src.indexOf('})();', a);
  const q = src.slice(a, b + 5);
  if (q.indexOf('__otgwApiQueue') < 0) throw new Error('ADR-184 queue IIFE not found in ' + V2JS);
  return q;
}

const { t } = i18nEn(SRC);

// ---- tiny DOM ----
class El {
  constructor(tag) {
    this.tagName = tag; this.children = []; this.attrs = {}; this.listeners = {}; this.parentNode = null;
    this.textContent = ''; this.id = ''; this.className = ''; this.href = ''; this.title = '';
  }
  appendChild(c) { c.parentNode = this; this.children.push(c); return c; }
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
  addEventListener(e, f) { this.listeners[e] = f; }
  click() { this.listeners.click && this.listeners.click({ target: this }); }
}
function makeDoc() {
  const body = new El('body');
  const row = new El('div'); body.appendChild(row);   // the header row
  const net = new El('span'); row.appendChild(net);   // .hdr-net, hidden at <= 480 px
  const host = new El('span'); host.id = 'hdrHost'; net.appendChild(host);
  const hnet = new El('span'); hnet.id = 'hdrNet'; net.appendChild(hnet);
  function walk(n, id) {
    if (n.id === id) return n;
    for (const c of n.children) { const r = walk(c, id); if (r) return r; }
    return null;
  }
  return { body, createElement: (tag) => new El(tag), getElementById: (id) => walk(body, id) };
}
function makeStorage(init) {
  const m = new Map(Object.entries(init || {}));
  return { getItem: (k) => (m.has(k) ? m.get(k) : null), setItem: (k, v) => m.set(k, '' + v), _m: m };
}
const flush = async () => { for (let i = 0; i < 20; i++) await new Promise((r) => setImmediate(r)); };

const REL = (tag, extra) => Object.assign({ tag_name: tag, draft: false, prerelease: /-beta\./.test(tag) }, extra || {});
const GITHUB_LIST = [
  REL('v2.0.0-beta.390'), REL('v1.7.9'), REL('v2.0.0-beta.374'), REL('v1.8.0'), REL('v2.0.0-beta.395', { draft: true }),
];

// Sets up the real code with stubs. net: (url, init) -> Promise<Response-like> for the NATIVE fetch.
function page({ settings, fw = '2.0.0-beta.382+e562f82', storage = {}, net }) {
  const doc = makeDoc();
  const ls = makeStorage(storage);
  const calls = [];
  const nativeFetch = (url, init) => { calls.push({ url: '' + url, init: init || {} }); return net(url, init); };
  const window = { fetch: nativeFetch, location: { href: 'http://otgw.local/', pathname: '/', origin: 'http://otgw.local' } };
  window.fetch.bind = () => nativeFetch;
  new Function('window', 'URL', apiQueue(SRC))(window, URL);
  const setData = {};
  Object.entries(settings).forEach(([k, v]) => { setData[k] = { value: v, type: 'b' }; });
  const body = updConstants(SRC) + '\n' +
    'var powerCut = null;\n' +   // TASK-3709: updShowNotice reads it
    ['updParse', 'updCmp', 'updPickNewer', 'updLabel', 'updLabelOf', 'updFlag', 'updHdrGroup', 'updShowNotice', 'updPost', 'updAsk', 'maybeUpdateCheck', 'i18nText']
      // updHdrGroup arrived with TASK-2918; an older v2.js (OTGW_V2_JS) runs without it, so its red run fails on behaviour.
      .filter((n) => !/^(updHdrGroup|updLabel|updLabelOf|i18nText)$/.test(n) || SRC.indexOf('function ' + n + '(') >= 0)
      .map((n) => extractFunction(SRC, n)).join('\n') +
    '\nreturn { maybeUpdateCheck: maybeUpdateCheck, updPickNewer: updPickNewer };';
  const api = new Function('document', 'localStorage', 'fetch', 'setData', 'withDeviceInfo', 't', 'APIGW', 'BASE', body)(
    doc, ls, window.fetch, setData, (cb) => cb({ fwversion: fw }), t, 'http://otgw.local/api/', '/');
  return { api, doc, ls, calls, setData, queue: window.__otgwApiQueue };
}
const ok = (json) => Promise.resolve({ ok: true, status: 200, json: () => Promise.resolve(json), clone() { return { arrayBuffer: () => Promise.resolve(new ArrayBuffer(0)) }; } });
const status = (code) => Promise.resolve({ ok: false, status: code, json: () => Promise.resolve({ message: 'rate limit' }), clone() { return { arrayBuffer: () => Promise.resolve(new ArrayBuffer(0)) }; } });
const gh = (calls) => calls.filter((c) => c.url.indexOf('https://api.github.com/') === 0);
const notice = (doc) => doc.getElementById('hdrUpd');
// TASK-2918: the one-time question is a header chip (#updAsk) next to the version chip, not a modal. Its text and
// buttons sit in a popover (#updAskPop) that opens only when the user clicks the chip.
const ask = (doc) => doc.getElementById('updAsk');
function askButtons(doc) {
  const chip = ask(doc);
  chip.children[0].click();   // open the popover
  const pop = doc.getElementById('updAskPop');
  return pop.children[1].children;   // [No, Yes]
}

test('updPickNewer: semver, major filter, beta/stable rule, drafts', () => {
  const { api } = page({ settings: { updatecheck: false, updatecheckasked: true }, net: () => ok([]) });
  const p = api.updPickNewer;
  assert.equal(p(GITHUB_LIST, '2.0.0-beta.382+e562f82', false), 'v2.0.0-beta.390', 'beta user: newest 2.x beta, draft 395 ignored');
  assert.equal(p(GITHUB_LIST, '2.0.0-beta.390', false), null, 'equal: no notice');
  assert.equal(p(GITHUB_LIST, '2.0.0-beta.391', false), null, 'alpha newer than the latest release: no notice');
  assert.equal(p([REL('v2.0.0')].concat(GITHUB_LIST), '2.0.0-beta.382', false), 'v2.0.0', 'stable 2.0.0 ranks above every beta');
  assert.equal(p(GITHUB_LIST, '2.0.0', false), null, 'stable user: betas ignored');
  assert.equal(p(GITHUB_LIST.concat([REL('v2.0.1-beta.1')]), '2.0.0', true), 'v2.0.1-beta.1', 'stable user who opted in sees betas');
  assert.equal(p([REL('v2.0.1')].concat(GITHUB_LIST), '2.0.0', false), 'v2.0.1', 'stable user sees a newer stable');
  assert.equal(p([REL('v1.9.0'), REL('v3.0.0-beta.1')], '2.0.0-beta.5', false), null, 'other majors (1.x, 3.x) ignored');
  assert.equal(p([REL('v2.0.0-beta.10')], '2.0.0-beta.9', false), 'v2.0.0-beta.10', 'beta.N compares numerically');
  assert.equal(p([REL('v2.0.0-beta.400<img>'), { tag_name: 7 }, null], '2.0.0-beta.1', false), null, 'odd tags ignored');
  assert.equal(p(GITHUB_LIST, 'garbage', false), null, 'unparsable running version: nothing');
});

test('setting off and question answered: no request to GitHub, no dialog', async () => {
  const s = page({ settings: { updatecheck: false, updatecheckasked: true, ui_onboarded: true }, net: () => ok(GITHUB_LIST) });
  s.api.maybeUpdateCheck(); await flush();
  assert.equal(gh(s.calls).length, 0);
  assert.equal(s.calls.length, 0, 'no request at all');
  assert.equal(ask(s.doc), null);
  assert.equal(notice(s.doc), null);
});

test('setting off, not asked yet: the one-time question, still no request to GitHub', async () => {
  const s = page({ settings: { updatecheck: false, updatecheckasked: false, ui_onboarded: true }, net: () => ok({}) });
  s.api.maybeUpdateCheck(); await flush();
  assert.ok(ask(s.doc), 'the question is shown');
  assert.equal(gh(s.calls).length, 0, 'no GitHub request before consent');
  // "No": the setting stays off and the asked flag is written, one POST at a time, in this order.
  askButtons(s.doc)[0].click(); await flush();
  const posts = s.calls.map((c) => JSON.parse(c.init.body));
  assert.deepEqual(posts, [{ name: 'updatecheck', value: false }, { name: 'updatecheckasked', value: true }]);
  assert.equal(gh(s.calls).length, 0);
});

test('the question waits for the first-time wizard', async () => {
  const s = page({ settings: { updatecheck: false, updatecheckasked: false, ui_onboarded: false }, net: () => ok({}) });
  s.api.maybeUpdateCheck(); await flush();
  assert.equal(ask(s.doc), null);
});

test('the question covers nothing: a header chip next to the version, the text only after a click (TASK-2918)', async () => {
  const s = page({ settings: { updatecheck: false, updatecheckasked: false, ui_onboarded: true }, net: () => ok({}) });
  s.api.maybeUpdateCheck(); await flush();
  assert.equal(s.doc.getElementById('updBackdrop'), null, 'no modal backdrop over the page');
  const chip = ask(s.doc);
  assert.ok(chip, 'the question is a chip');
  // After the identity group (#hdrHost's parent, .hdr-net), not inside it: v2.css hides .hdr-net at <= 480 px.
  const grp = s.doc.getElementById('hdrHost').parentNode;
  assert.equal(grp.nextSibling, chip, 'the chip sits right after the identity group, outside it (phones hide that group)');
  assert.equal(chip.children[0].textContent, 'Check for new versions?');
  const pop = s.doc.getElementById('updAskPop');
  assert.ok(pop && /display:\s*none/.test(pop.attrs.style || ''), 'the text and buttons are hidden until the chip is clicked');
  chip.children[0].click();
  assert.doesNotMatch(pop.attrs.style || '', /display:\s*none/, 'a click opens them');
  assert.match(pop.children[0].textContent, /api\.github\.com/, 'the popover says who is contacted before the user says yes');
  chip.children[0].click();
  assert.match(pop.attrs.style || '', /display:\s*none/, 'a second click closes them again (not now)');
  assert.ok(ask(s.doc), 'closing is "not now": the chip stays');
  assert.equal(s.calls.length, 0, 'opening and closing writes nothing');
  s.api.maybeUpdateCheck(); await flush();
  assert.equal(s.doc.body.children[0].children.filter((c) => c.id === 'updAsk').length, 1, 'a second check adds no second chip');
  assert.equal(grp.children.filter((c) => c.id === 'updAsk').length, 0, 'never inside the hidden-on-phones group');
});

test('"Yes" switches it on and checks at once', async () => {
  const s = page({ settings: { updatecheck: false, updatecheckasked: false, ui_onboarded: true },
    net: (url) => ok(('' + url).indexOf('api.github.com') >= 0 ? GITHUB_LIST : {}) });
  s.api.maybeUpdateCheck(); await flush();
  askButtons(s.doc)[1].click(); await flush();
  assert.equal(gh(s.calls).length, 1, 'one GitHub request after consent');
  assert.equal(notice(s.doc).children[0].textContent, 'New version available: v2.0.0-beta.390');
});

test('setting on: one GitHub request, outside the device queue, privacy-safe; the notice links the release', async () => {
  let seenInFlight = -1, s;
  s = page({ settings: { updatecheck: true, updatecheckasked: true },
    net: (url) => { if (('' + url).indexOf('api.github.com') >= 0) seenInFlight = s.queue.inFlight(); return ok(GITHUB_LIST); } });
  s.api.maybeUpdateCheck(); await flush();
  const g = gh(s.calls);
  assert.equal(g.length, 1);
  assert.equal(g[0].url, 'https://api.github.com/repos/rvdbreemen/OTGW-firmware/releases?per_page=30', 'not /releases/latest (that is the 1.x line)');
  assert.equal(g[0].init.credentials, 'omit');
  assert.equal(g[0].init.referrerPolicy, 'no-referrer', 'the gateway address is not sent to GitHub');
  assert.equal(seenInFlight, 0, 'the GitHub request takes no device REST slot (ADR-184 queue untouched)');
  const n = notice(s.doc);
  assert.ok(n, 'notice shown');
  assert.equal(n.children[0].textContent, 'New version available: v2.0.0-beta.390');
  assert.equal(n.children[0].href, 'https://github.com/rvdbreemen/OTGW-firmware/releases/tag/v2.0.0-beta.390');
  assert.equal(n.children[0].rel, 'noopener noreferrer');
  // Cached: a second page start within 6 h makes no request.
  const s2 = page({ settings: { updatecheck: true, updatecheckasked: true }, storage: Object.fromEntries(s.ls._m), net: () => ok(GITHUB_LIST) });
  s2.api.maybeUpdateCheck(); await flush();
  assert.equal(gh(s2.calls).length, 0, 'cached for 6 h');
  assert.ok(notice(s2.doc), 'notice from the cache');
});

test('dismiss hides this version only', async () => {
  const s = page({ settings: { updatecheck: true, updatecheckasked: true }, net: () => ok(GITHUB_LIST) });
  s.api.maybeUpdateCheck(); await flush();
  notice(s.doc).children.filter((c) => c.tagName === 'BUTTON' || c.textContent === '×')[0].click();
  assert.equal(notice(s.doc), null);
  const s2 = page({ settings: { updatecheck: true, updatecheckasked: true }, storage: Object.fromEntries(s.ls._m), net: () => ok(GITHUB_LIST) });
  s2.api.maybeUpdateCheck(); await flush();
  assert.equal(notice(s2.doc), null, 'the dismissed tag stays hidden');
  const newer = [REL('v2.0.0-beta.391')];
  const s3 = page({ settings: { updatecheck: true, updatecheckasked: true }, storage: { 'otgw-upd-dismissed': 'v2.0.0-beta.390' }, net: () => ok(newer) });
  s3.api.maybeUpdateCheck(); await flush();
  assert.ok(notice(s3.doc), 'a newer one shows again');
});

for (const [name, net] of [['rate-limited (403)', () => status(403)], ['rate-limited (429)', () => status(429)],
  ['unreachable', () => Promise.reject(new TypeError('Failed to fetch'))], ['not a list', () => ok({ message: 'x' })]]) {
  test('GitHub ' + name + ': quiet, no notice, no retry before 6 h', async () => {
    const s = page({ settings: { updatecheck: true, updatecheckasked: true }, net });
    s.api.maybeUpdateCheck(); await flush();
    assert.equal(notice(s.doc), null);
    assert.equal(gh(s.calls).length, 1);
    const s2 = page({ settings: { updatecheck: true, updatecheckasked: true }, storage: Object.fromEntries(s.ls._m), net });
    s2.api.maybeUpdateCheck(); await flush();
    assert.equal(gh(s2.calls).length, 0, 'the failure is remembered for 6 h');
  });
}

test('switched on in Settings: the question is marked answered once', async () => {
  const s = page({ settings: { updatecheck: true, updatecheckasked: false }, net: (url) => ok(('' + url).indexOf('github') >= 0 ? [] : {}) });
  s.api.maybeUpdateCheck(); await flush();
  const posts = s.calls.filter((c) => c.url.indexOf('/api/v2/settings') >= 0).map((c) => JSON.parse(c.init.body));
  assert.deepEqual(posts, [{ name: 'updatecheckasked', value: true }]);
});

test('a firmware without the setting: nothing happens', async () => {
  const s = page({ settings: {}, net: () => ok(GITHUB_LIST) });
  s.api.maybeUpdateCheck(); await flush();
  assert.equal(s.calls.length, 0);
});

test('TASK-3242: the notice has an Install link to the update page; it adds no request and no tag', async () => {
  const s = page({ settings: { updatecheck: true, updatecheckasked: true }, net: () => ok(GITHUB_LIST) });
  s.api.maybeUpdateCheck(); await flush();
  const n = notice(s.doc);
  const inst = n.children.filter((c) => c.id === 'hdrUpdInstall')[0];
  assert.ok(inst, 'an Install link is in the notice');
  assert.equal(inst.textContent, 'Install');
  assert.equal(inst.href, '/update#github', 'goes to the update page, which fetches and checks the release itself');
  assert.equal(gh(s.calls).length, 1, 'still one GitHub request: the link adds none');
  assert.equal(n.children[0].href, 'https://github.com/rvdbreemen/OTGW-firmware/releases/tag/v2.0.0-beta.390', 'the release link stays');
});

test('TASK-3242: no newer release, no notice and so no Install link; a dismissed tag hides Install too', async () => {
  const none = page({ settings: { updatecheck: true, updatecheckasked: true }, fw: '2.0.0-beta.390', net: () => ok(GITHUB_LIST) });
  none.api.maybeUpdateCheck(); await flush();
  assert.equal(notice(none.doc), null);
  const dis = page({ settings: { updatecheck: true, updatecheckasked: true }, storage: { 'otgw-upd-dismissed': 'v2.0.0-beta.390' }, net: () => ok(GITHUB_LIST) });
  dis.api.maybeUpdateCheck(); await flush();
  assert.equal(dis.doc.getElementById('hdrUpdInstall'), null);
});

test('TASK-3242: stable build with "Show beta releases" off gets no beta; on, it does; a beta build always does', async () => {
  const list = [REL('v2.0.0-beta.400'), REL('v2.0.0-beta.390')];
  const off = page({ settings: { updatecheck: true, updatecheckasked: true, updatecheckbeta: false }, fw: '2.0.0', net: () => ok(list) });
  off.api.maybeUpdateCheck(); await flush();
  assert.equal(notice(off.doc), null, 'stable build, beta setting off: no beta offered');
  const on = page({ settings: { updatecheck: true, updatecheckasked: true, updatecheckbeta: true }, fw: '2.0.0', net: () => ok(list.concat([REL('v2.0.1-beta.1')])) });
  on.api.maybeUpdateCheck(); await flush();
  assert.equal(notice(on.doc).children[0].textContent, 'New version available: v2.0.1-beta.1');
  const run = page({ settings: { updatecheck: true, updatecheckasked: true, updatecheckbeta: false }, fw: '2.0.0-beta.382', net: () => ok(list) });
  run.api.maybeUpdateCheck(); await flush();
  assert.equal(notice(run.doc).children[0].textContent, 'New version available: v2.0.0-beta.400', 'a beta build is told about betas without the setting');
});

test('TASK-3242: the settings row is labelled "Show beta releases" in the built-in English, and nl, de, el have the Install key and a label', () => {
  assert.match(SRC, /"updatecheckbeta": "Show beta releases"/);
  assert.match(SRC, /updatecheckbeta: \{ cat: 'behavior', label: 'Show beta releases' \}/);
  assert.doesNotMatch(SRC, /Also tell about beta versions/);
  assert.match(SRC, /"upd_install": "Install"/);
  for (const l of ['nl', 'de', 'el', 'it']) {
    const raw = fs.readFileSync(new URL('../../i18n/' + l + '.json', import.meta.url), 'utf8');
    const d = JSON.parse(raw);
    assert.ok(d.conn && d.conn.upd_install && d.conn.upd_install !== 'Install', l + ': conn.upd_install is translated');
    const lab = raw.match(/"updatecheckbeta": "([^"]*)"/g);
    assert.equal(lab.length, 2, l + ': hint and label both present');
  }
});

// ---- TASK-3824: the notice names a release candidate ----
const NAMED = (name) => [REL('v2.0.0-beta.850', { name }), REL('v2.0.0-beta.390')];
const seen = async (list, storage) => {
  const s = page({ settings: { updatecheck: true, updatecheckasked: true }, storage, net: () => ok(list) });
  s.api.maybeUpdateCheck(); await flush();
  return { s, text: notice(s.doc).children[0].textContent, tag: notice(s.doc).getAttribute ? notice(s.doc).getAttribute('data-tag') : notice(s.doc).attrs['data-tag'] };
};

test('TASK-3824: a release titled (RC3, theme) is named in the notice, now and from the cached answer', async () => {
  const a = await seen(NAMED('v2.0.0-beta.850 (RC3, more free memory)'));
  assert.equal(a.text, 'New version available: RC3 (2.0.0-beta.850)');
  assert.equal(a.tag, 'v2.0.0-beta.850', 'the link and the dismiss button keep the tag');
  const b = await seen([], { 'otgw-upd-cache': a.s.ls.getItem('otgw-upd-cache') });
  assert.equal(b.text, 'New version available: RC3 (2.0.0-beta.850)');
  assert.equal(gh(b.s.calls).length, 0, 'from the cache');
});

test('TASK-3824: without a valid name the notice shows the version as before', async () => {
  for (const name of [undefined, 'v2.0.0-beta.850', 'v2.0.0-beta.850 (second release candidate for 2.0.0)', 'v2.0.0-beta.850 (SAT, power figures)',
    'v2.0.0-beta.850 (RC123, x)', 'v2.0.0-beta.850 (RC<b>3</b>, x)', 'v2.0.0-beta.849 (RC3, x)']) {
    assert.equal((await seen(NAMED(name))).text, 'New version available: v2.0.0-beta.850', '' + name);
  }
  const rel = [{ tag_name: 'v2.0.0-beta.850', draft: false, prerelease: true, label: 'RC3<img src=x>' }];
  assert.equal((await seen([], { 'otgw-upd-cache': JSON.stringify({ ts: Date.now(), rel }) })).text, 'New version available: v2.0.0-beta.850', 'a changed cache');
});
