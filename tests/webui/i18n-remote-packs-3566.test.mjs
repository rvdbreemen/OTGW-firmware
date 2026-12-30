// TASK-3566 (ADR-362), TASK-3969 (ADR-436): the language packs are fetched by the
// browser from the firmware repo's GitHub Pages, releases/<tag>/i18n/<lang>.json.
// Runs the shipped functions (cut out of v2.js by brace matching) against a fake fetch:
// - a stored menu choice goes first, then navigator.languages (ADR-428), also for Dutch, German and Greek,
//   which were on the gateway before TASK-3969;
// - no translated text is lost in the check on packs from another origin;
// - a remote pack is tried at the running release's tag first, then at the channels.json
//   beta and stable tags, then English stays;
// - requests carry no credentials and no referrer;
// - I18N_REMOTE in v2.js matches i18n/packs.json, and the menu marks remote entries.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.join(HERE, '..', '..');
const DATA = path.join(ROOT, 'src', 'OTGW-firmware', 'data');
const V2JS = process.env.OTGW_V2_JS || path.join(DATA, 'v2.js');
const SRC = fs.readFileSync(V2JS, 'utf8');
const HTML = fs.readFileSync(path.join(DATA, 'v2.html'), 'utf8');
const LIST = JSON.parse(fs.readFileSync(path.join(ROOT, 'i18n', 'packs.json'), 'utf8'));
const PAGES = 'https://rvdbreemen.github.io/OTGW-firmware/';

function balanced(src, start, what) {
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
  throw new Error('unbalanced braces in ' + what);
}
function fn(name) {
  const start = SRC.indexOf('function ' + name + '(');
  if (start < 0) throw new Error(name + ' not found in ' + V2JS);
  return balanced(SRC, start, name);
}
function line(re, what) {
  const m = re.exec(SRC);
  if (!m) throw new Error(what + ' not found in ' + V2JS);
  return m[0];
}

// files: { url: object | number (HTTP status) }; every request is recorded.
function load(files, device, remote) {
  const calls = [];
  const fakeFetch = (url, opts) => {
    calls.push({ url: String(url), opts: opts || {} });
    const v = files[String(url)];
    if (v === undefined || typeof v === 'number') return Promise.resolve({ ok: false, status: v || 404, json: () => Promise.reject(new Error('no body')) });
    return Promise.resolve({ ok: true, status: 200, json: () => Promise.resolve(v) });
  };
  const body =
    line(/var I18N_LANGS = \[[^\]]*\];/, 'I18N_LANGS') + '\n' +
    (remote ? 'var I18N_REMOTE = ' + JSON.stringify(remote) + ';' : line(/var I18N_REMOTE = \[[^\]]*\];/, 'I18N_REMOTE')) + '\n' +
    line(/var I18N_PAGES = '[^']*';/, 'I18N_PAGES') + '\n' +
    'var I18N_EN = { nav: { home: "Home" }, loc: { why: "We need it for <b>SAT</b>." }, values: { pfx: \'prefix "{{p}}"\', arrow: "Settings > System" } };\n' +
    "var i18nLang = 'en', i18nPack = null, i18nWanted = 'en';\n" +
    'function withDeviceInfo(cb) { cb(DEVICE); }\n' +
    ['i18nLookup', 'i18nSafeRemotePack', 'i18nPickLang', 'i18nInitialLang', 'i18nRemoteTags', 'i18nFetchPack', 'loadRemotePack', 'loadI18nPack'].map(fn).join('\n') + '\n' +
    'return { initial: i18nInitialLang, tags: i18nRemoteTags, pages: I18N_PAGES, remote: I18N_REMOTE,' +
    ' lang: function () { return i18nLang; }, pack: function () { return i18nPack; },' +
    ' load: function (lang) { i18nWanted = lang; return new Promise(function (res) { loadI18nPack(lang, res, 1); }); } };';
  const h = new Function('fetch', 'setTimeout', 'DEVICE', body)(fakeFetch, (f) => f(), device === undefined ? { fwversion: '2.0.0-beta.660+abc1234' } : device);
  h.calls = calls;
  return h;
}

test('I18N_REMOTE in v2.js matches i18n/packs.json; Pages base is the firmware repo', () => {
  const h = load({});
  assert.deepEqual([...h.remote].sort(), [...LIST.remote].sort());
  assert.equal(h.pages, PAGES);
  const langs = JSON.parse(line(/var I18N_LANGS = \[[^\]]*\];/, 'I18N_LANGS').replace(/^var I18N_LANGS = /, '').replace(/;$/, '').replace(/'/g, '"'));
  assert.deepEqual([...langs].sort(), ['en', ...LIST.local, ...LIST.remote].sort());
});

test('without an own choice the page follows the browser language, also for a remote pack; an own choice goes first (ADR-428)', () => {
  const h = load({});
  assert.equal(h.initial(null, ['it-IT', 'en']), 'it');            // Italian browser, no choice yet -> Italian from GitHub Pages
  assert.equal(h.initial(null, ['it-IT', 'nl']), 'it');            // the order of the browser counts, not where the pack is
  assert.equal(h.initial(null, ['nl-NL', 'it']), 'nl');
  assert.equal(h.initial(null, ['fr-FR']), 'en');                  // no pack for it
  assert.equal(h.initial('nl', ['it-IT']), 'nl');                  // an own choice goes before the browser
  assert.equal(h.initial(null, ['nl-BE']), 'nl');                  // region tag
  assert.equal(h.initial('it', ['en-GB']), 'it');                  // chosen in the menu earlier
  assert.equal(h.initial('en', ['nl-NL']), 'en');                  // explicit English stays
  assert.equal(h.initial('en', ['it-IT']), 'en');
  assert.equal(h.initial('xx', ['de-DE']), 'de');                  // unknown stored value ignored
});

test('remote tags: running release first, then channels.json beta and stable, no duplicates', () => {
  const h = load({});
  assert.deepEqual(h.tags('2.0.0-beta.660+abc1234', null), ['v2.0.0-beta.660']);
  assert.deepEqual(h.tags('', null), []);
  assert.deepEqual(h.tags(null, { beta: { tag: 'v2.0.0-beta.642' }, stable: null }), ['v2.0.0-beta.642']);
  assert.deepEqual(h.tags(null, { beta: { tag: 'v2.0.0-beta.642' }, stable: { tag: 'v2.0.0' } }), ['v2.0.0-beta.642', 'v2.0.0']);
  assert.deepEqual(h.tags(null, 'junk'), []);
});

test('a remote pack loads from the running release folder, without credentials or referrer', async () => {
  const url = PAGES + 'releases/v2.0.0-beta.660/i18n/it.json';
  const h = load({ [url]: { nav: { home: 'Panoramica' } } });
  assert.equal(await h.load('it'), true);
  assert.equal(h.lang(), 'it');
  assert.equal(h.pack().nav.home, 'Panoramica');
  assert.equal(h.calls.length, 1);
  assert.equal(h.calls[0].url, url);
  assert.equal(h.calls[0].opts.credentials, 'omit');
  assert.equal(h.calls[0].opts.referrerPolicy, 'no-referrer');
});

test('an alpha build without a Pages folder falls back to the published beta pack', async () => {
  const beta = PAGES + 'releases/v2.0.0-beta.642/i18n/it.json';
  const h = load({ [PAGES + 'channels.json']: { schema: 1, stable: null, beta: { tag: 'v2.0.0-beta.642' } }, [beta]: { nav: { home: 'Panoramica' } } });
  assert.equal(await h.load('it'), true);
  assert.deepEqual(h.calls.map(c => c.url), [PAGES + 'releases/v2.0.0-beta.660/i18n/it.json', PAGES + 'channels.json', beta]);
  assert.ok(h.calls.every(c => c.opts.credentials === 'omit' && c.opts.referrerPolicy === 'no-referrer'));
});

test('offline or nothing published: English stays, no throw', async () => {
  const h = load({});
  assert.equal(await h.load('it'), false);
  assert.equal(h.lang(), 'en');
  assert.equal(h.pack(), null);
  const h2 = load({}, null);                                       // device info unknown
  assert.equal(await h2.load('it'), false);
  assert.equal(h2.lang(), 'en');
});

test('a remote answer that is not a pack object is refused', async () => {
  const h = load({ [PAGES + 'releases/v2.0.0-beta.660/i18n/it.json']: [1, 2] });
  assert.equal(await h.load('it'), false);
  assert.equal(h.lang(), 'en');
});

// ADR-436 keeps the way back: a pack that is listed as local is asked from the gateway only.
test('a local pack never goes to GitHub', async () => {
  const h = load({}, undefined, LIST.remote.filter((l) => l !== 'nl'));
  await h.load('nl');
  assert.ok(h.calls.every(c => !c.url.startsWith('https://')), JSON.stringify(h.calls.map(c => c.url)));
});

test('no pack is on the gateway: packs.json has no local pack (ADR-436)', () => assert.deepEqual(LIST.local, []));

// TASK-3969: who chose Dutch, German or Greek while the pack was still on the gateway has only 'otgw.lang' in the browser.
for (const lang of ['nl', 'de', 'el']) {
  const pack = JSON.parse(fs.readFileSync(path.join(ROOT, 'i18n', lang + '.json'), 'utf8'));
  test('an earlier choice for ' + lang + ' loads from GitHub Pages, and without internet the page stays English', async () => {
    const url = PAGES + 'releases/v2.0.0-beta.660/i18n/' + lang + '.json';
    const h = load({ [url]: pack });
    assert.equal(h.initial(lang, ['en-GB']), lang);
    assert.equal(await h.load(lang), true);
    assert.equal(h.lang(), lang);
    assert.equal(h.pack().nav.settings, pack.nav.settings);
    assert.deepEqual(h.calls.map((c) => c.url), [url], 'the gateway is not asked');
    const off = load({});
    assert.equal(await off.load(lang), false);
    assert.equal(off.lang(), 'en');
    assert.equal(off.initial(lang, ['en-GB']), lang, 'the choice is the same at the next visit');
  });
}

// i18nSafeRemotePack() drops a text with '<', '"', '>' or '&' that its English text does not have. English shows then, without a
// word, so a translation is lost unseen. Repair it in the pack. A text that is still the English one may be dropped: nothing changes.
test('the check on packs from another origin drops no translated text', () => {
  const start = SRC.indexOf('var I18N_EN = {'); assert.ok(start > 0);
  const safe = new Function(balanced(SRC, start, 'I18N_EN') + ';\n' + fn('i18nLookup') + '\n' + fn('i18nSafeRemotePack') + '\nreturn i18nSafeRemotePack;')();
  const help = fs.readFileSync(path.join(DATA, '..', 'settingsHelp.h'), 'utf8');
  const flat = (o, p = '', r = {}) => { for (const k of Object.keys(o)) { if (o[k] && typeof o[k] === 'object') flat(o[k], p + k + '.', r); else r[p + k] = o[k]; } return r; };
  const lost = [];
  for (const lang of LIST.remote) {
    const pack = JSON.parse(fs.readFileSync(path.join(ROOT, 'i18n', lang + '.json'), 'utf8')), all = flat(pack), kept = flat(safe(pack, ''));
    for (const k of Object.keys(all)) if (!(k in kept) && all[k] !== '' && !(k.startsWith('settings.help.') && help.includes(JSON.stringify(all[k])))) lost.push(lang + ' ' + k);
  }
  assert.deepEqual(lost, []);
});

test('the language menu marks every remote entry as online, and no local one', () => {
  for (const lang of [...LIST.local, ...LIST.remote]) {
    const m = new RegExp('<li><a href="#" lang="' + lang + '" data-lang="' + lang + '"([^>]*)>([\\s\\S]*?)</a></li>').exec(HTML);
    assert.ok(m, 'menu entry for ' + lang);
    const remote = LIST.remote.includes(lang);
    assert.equal(/data-remote="1"/.test(m[1]), remote, lang + ' data-remote');
    assert.equal(/data-i18n="lang\.online"/.test(m[2]), remote, lang + ' online label');
  }
});

// Security review 2026-12-18: some t() output reaches innerHTML, so a pack from another origin may carry no markup of
// its own. A remote string keeps only the tags its English string has (same tags, same order); otherwise that key is
// dropped and English shows. A key without English (settings.help.*) may carry no tag at all.
test('a remote pack keeps only the markup of the English string', async () => {
  const url = PAGES + 'releases/v2.0.0-beta.660/i18n/it.json';
  const h = load({ [url]: {
    nav: { home: '<img src=x onerror=alert(1)>Panoramica' },
    loc: { why: 'Serve per <b>SAT</b>.', extra: 'x' },
    settings: { help: { a: 'testo semplice', b: 'testo <i>bello</i>', c: 'prima <script' } } } });
  assert.equal(await h.load('it'), true);
  const p = h.pack();
  assert.equal(p.nav.home, undefined, 'injected tag dropped');
  assert.equal(p.loc.why, 'Serve per <b>SAT</b>.', 'same tags as English kept');
  assert.equal(p.loc.extra, 'x');
  assert.equal(p.settings.help.a, 'testo semplice');
  assert.equal(p.settings.help.b, undefined, 'a tag without English is dropped');
  assert.equal(p.settings.help.c, undefined, 'an unclosed < is dropped');
});

test('a remote string with a tag in another place or with attributes is dropped', async () => {
  const url = PAGES + 'releases/v2.0.0-beta.660/i18n/it.json';
  const h = load({ [url]: { loc: { why: 'Serve per <b onclick="x()">SAT</b>.' }, nav: { home: 'Casa' } } });
  assert.equal(await h.load('it'), true);
  assert.equal(h.pack().loc.why, undefined);
  assert.equal(h.pack().nav.home, 'Casa');
});

// Second security review 2026-12-18: t() output is also concatenated into attribute values, so a remote string must not
// be able to close an attribute. An apostrophe becomes the typographic one; '"', '>' and '&' are allowed outside the
// tags only as often as in the English string.
test('a remote string cannot break out of an attribute', async () => {
  const url = PAGES + 'releases/v2.0.0-beta.660/i18n/it.json';
  const h = load({ [url]: {
    nav: { home: 'x" onmouseover="alert(1)' },
    loc: { why: "l'impianto serve per <b>SAT</b>." },
    values: { pfx: 'prefisso "{{p}}"', arrow: 'Impostazioni > Sistema' },
    settings: { help: { a: 'a > b', b: 'a &amp; b' } } } });
  assert.equal(await h.load('it'), true);
  const p = h.pack();
  assert.equal(p.nav.home, undefined, 'a quote that English does not have is dropped');
  assert.equal(p.loc.why, 'l\u2019impianto serve per <b>SAT</b>.', 'apostrophe made typographic');
  assert.equal(p.values.pfx, 'prefisso "{{p}}"', 'the quotes English has are kept');
  assert.equal(p.values.arrow, 'Impostazioni > Sistema', 'the > English has is kept');
  assert.equal(p.settings.help.a, undefined);
  assert.equal(p.settings.help.b, undefined);
});

test('fewer quotes, > or & than English is kept', async () => {
  const url = PAGES + 'releases/v2.0.0-beta.660/i18n/it.json';
  const h = load({ [url]: { values: { pfx: 'prefisso {{p}}', arrow: 'Impostazioni, Sistema' } } });
  assert.equal(await h.load('it'), true);
  assert.equal(h.pack().values.pfx, 'prefisso {{p}}');
  assert.equal(h.pack().values.arrow, 'Impostazioni, Sistema');
});
