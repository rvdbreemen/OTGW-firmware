// TASK-1764: the header language dropdown (Dutch, English, German, Greek) of the v2 web UI.
// Drives the REAL v2.html/v2.js in headless Chrome against a fake device. The fake device serves
// the packs from the repo-root i18n/ folder (the harness gives them to the page as GitHub Pages would).
// Point OTGW_DATA_DIR at an older copy of data/ to see it red.
//
// Run: node --test tests/webui/lang-menu.test.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { startPage, CHROME, DATA } from './lib/page-harness.mjs';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.join(HERE, '..', '..');
const skip = !CHROME && 'no Chrome';


const ENGLISH_NAV = 'Home|SAT|Monitor|Settings|Advanced|Credits';

function flatten(obj, prefix, out) {
  for (const [k, v] of Object.entries(obj)) {
    const key = prefix ? prefix + '.' + k : k;
    if (v && typeof v === 'object') flatten(v, key, out); else out[key] = v;
  }
  return out;
}

// The English key set and the Greek nav labels come from the shipped files, so the test follows edits.
const EN_SRC = fs.readFileSync(path.join(DATA, 'v2.js'), 'utf8');
const EN_OBJ = JSON.parse(/var I18N_EN = (\{[\s\S]*?\r?\n  \});/.exec(EN_SRC)[1]);
const EN_KEYS = Object.keys(flatten(EN_OBJ, '', {}));
const EL_NAV = JSON.parse(fs.readFileSync(path.join(ROOT, 'i18n', 'el.json'), 'utf8')).nav;
const GREEK_NAV = [EL_NAV.home, EL_NAV.sat, EL_NAV.monitor, EL_NAV.settings, EL_NAV.advanced, EL_NAV.credits].join('|');

// The packs live outside data/: serve i18n/<lang>.json; the harness answers the GitHub Pages address with it.
const asset = (p, q, s) => {
  const m = /^\/i18n\/([a-z]+)\.json$/.exec(p);
  if (!m) return false;
  const f = path.join(ROOT, 'i18n', m[1] + '.json');
  if (!fs.existsSync(f)) { s.writeHead(404); s.end('nf'); return true; }
  s.writeHead(200, { 'content-type': 'application/json' });
  s.end(fs.readFileSync(f));
  return true;
};

test('el is a supported language and i18n/el.json has exactly the English key set', () => {
  const src = fs.readFileSync(path.join(DATA, 'v2.js'), 'utf8');
  const langs = /var I18N_LANGS = \[([^\]]*)\]/.exec(src)[1].replace(/['"\s]/g, '').split(',');
  assert.deepEqual(langs, ['en', 'nl', 'de', 'el', 'it', 'es', 'pt', 'da', 'sv', 'fi', 'cs', 'sk', 'sl', 'hr', 'hu', 'ro', 'bg', 'et', 'lv', 'lt', 'mt', 'ga']);
  const pack = flatten(JSON.parse(fs.readFileSync(path.join(ROOT, 'i18n', 'el.json'), 'utf8')), '', {});
  // TASK-2927: settings.help.<key> texts translate settingsHelp.h (English is in the firmware); settings-help-pack-keys-2927 checks them
  assert.deepEqual(Object.keys(pack).filter((k) => !k.startsWith('settings.help.') || EN_KEYS.includes(k)).sort(), EN_KEYS.slice().sort());
  assert.equal(pack['nav.settings'], 'Ρυθμίσεις');
});

const MENU = `(function(){ var d = document.querySelector('.headerrow details.lang-menu');
  if (!d) return null;
  var sum = d.querySelector('summary');
  return { open: d.hasAttribute('open'),
    code: sum.querySelector('.code').textContent, label: sum.getAttribute('aria-label'),
    flag: getComputedStyle(sum.querySelector('.flag')).backgroundImage,
    entries: [].map.call(d.querySelectorAll('ul li a'), function (a) { var f = a.querySelector('.flag');
      return { lang: a.getAttribute('lang'), name: a.querySelector('.nm').textContent,
        code: a.querySelector('.code').textContent, active: a.classList.contains('active'),
        current: a.getAttribute('aria-current'), w: f.offsetWidth, h: f.offsetHeight,
        bg: getComputedStyle(f).backgroundImage }; }) }; })()`;
const NAV = `[].map.call(document.querySelectorAll('.switcher .seg b[data-i18n^=\"nav.\"]'), function (b) { return b.textContent; }).join('|')`;

test('header has the language dropdown with 22 entries and flag files in data/flags', { skip }, async () => {
  const h = await startPage({ asset, beforeScript: `try { localStorage.removeItem('otgw.lang'); } catch (e) {}` });
  try {
    assert.ok(await h.until(`!!document.querySelector('.connsum')`), 'v2.js started');
    const m = await h.evalJs(MENU);
    assert.ok(m, 'details.lang-menu in the header');
    assert.deepEqual(m.entries.map(e => e.lang), ['en', 'nl', 'de', 'el', 'it', 'es', 'pt', 'da', 'sv', 'fi', 'cs', 'sk', 'sl', 'hr', 'hu', 'ro', 'bg', 'et', 'lv', 'lt', 'mt', 'ga']);
    assert.deepEqual(m.entries.map(e => e.name), ['English', 'Nederlands', 'Deutsch', 'Ελληνικά', 'Italiano', 'Español', 'Português', 'Dansk', 'Svenska', 'Suomi', 'Čeština', 'Slovenčina', 'Slovenščina', 'Hrvatski', 'Magyar', 'Română', 'Български', 'Eesti', 'Latviešu', 'Lietuvių', 'Malti', 'Gaeilge']);
    assert.deepEqual(m.entries.map(e => e.code), ['EN', 'NL', 'DE', 'EL', 'IT', 'ES', 'PT', 'DA', 'SV', 'FI', 'CS', 'SK', 'SL', 'HR', 'HU', 'RO', 'BG', 'ET', 'LV', 'LT', 'MT', 'GA']);
    for (const e of m.entries) {
      assert.equal(e.w, 21); assert.equal(e.h, 14);
      const file = /flags\/([a-z]+\.svg)/.exec(e.bg);
      assert.ok(file, 'flag image for ' + e.lang + ': ' + e.bg);
      assert.ok(fs.existsSync(path.join(DATA, 'flags', file[1])), file[1] + ' exists under data/flags');
    }
    assert.deepEqual(m.entries.map(e => e.active), [true, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false]);
    assert.equal(m.entries[0].current, 'true');
    assert.equal(m.code, 'EN');
    assert.equal(m.label, 'Language: English');
    assert.match(m.flag, /flags\/gb\.svg/);
    assert.equal(m.open, false);
    assert.deepEqual(h.exceptions, []);
  } finally { await h.close(); }
});

test('choosing Greek stores otgw.lang, switches the nav live without a reload, updates the summary', { skip }, async () => {
  const h = await startPage({ asset, beforeScript: `try { localStorage.removeItem('otgw.lang'); } catch (e) {}` });
  try {
    assert.ok(await h.until(`!!document.querySelector('.connsum') && !!document.querySelector('details.lang-menu')`));
    assert.equal(await h.evalJs(NAV), ENGLISH_NAV);
    await h.evalJs(`window.__noReload = 42; document.querySelector('details.lang-menu summary').click();`);
    assert.equal(await h.evalJs(`document.querySelector('details.lang-menu').open`), true, 'summary opens it');
    await h.evalJs(`document.querySelector('details.lang-menu a[lang="el"]').click()`);
    assert.ok(await h.until(`${NAV} === '${GREEK_NAV}'`), 'nav text is Greek');
    assert.equal(await h.evalJs(`window.__noReload`), 42, 'no reload');
    assert.equal(await h.evalJs(`localStorage.getItem('otgw.lang')`), 'el');
    assert.equal(await h.evalJs(`document.documentElement.lang`), 'el');
    const m = await h.evalJs(MENU);
    assert.equal(m.open, false, 'selecting closes the menu');
    assert.equal(m.code, 'EL');
    assert.equal(m.label, 'Γλώσσα: Ελληνικά', 'the label word itself is translated');
    assert.match(m.flag, /flags\/gr\.svg/);
    assert.deepEqual(m.entries.map(e => e.active), [false, false, false, true, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false, false]);
    assert.equal(m.entries[3].current, 'true');
    assert.equal(m.entries[0].current, null);
    // and back to English
    await h.evalJs(`document.querySelector('details.lang-menu a[lang="en"]').click()`);
    assert.ok(await h.until(`${NAV} === '${ENGLISH_NAV}'`), 'back to English');
    assert.equal(await h.evalJs(`localStorage.getItem('otgw.lang')`), 'en');
    assert.deepEqual(h.exceptions, []);
  } finally { await h.close(); }
});

// A pack that arrives late must not override a newer choice: pick Greek (served after 1.5 s), then English at once.
const slowEl = (p, q, s) => {
  if (p !== '/i18n/el.json') return asset(p, q, s);
  setTimeout(() => { s.writeHead(200, { 'content-type': 'application/json' }); s.end(fs.readFileSync(path.join(ROOT, 'i18n', 'el.json'))); }, 1500);
  return true;
};
test('a late Greek pack does not override a newer English choice', { skip }, async () => {
  const h = await startPage({ asset: slowEl, beforeScript: `try { localStorage.removeItem('otgw.lang'); } catch (e) {}` });
  try {
    assert.ok(await h.until(`!!document.querySelector('.connsum') && !!document.querySelector('details.lang-menu')`));
    await h.evalJs(`document.querySelector('details.lang-menu a[lang="el"]').click(); document.querySelector('details.lang-menu a[lang="en"]').click();`);
    await new Promise(r => setTimeout(r, 2500));   // the Greek reply has arrived by now
    assert.equal(await h.evalJs(NAV), ENGLISH_NAV, 'the late Greek pack replaced the English choice');
    assert.equal(await h.evalJs(`document.documentElement.lang`), 'en');
    assert.equal((await h.evalJs(MENU)).code, 'EN');
    assert.equal(await h.evalJs(`localStorage.getItem('otgw.lang')`), 'en');
    assert.deepEqual(h.exceptions, []);
  } finally { await h.close(); }
});

// A pack that cannot be loaded (every address answers 503) keeps the current language.
const failEl = (p, q, s) => {
  if (p !== '/i18n/el.json') return asset(p, q, s);
  s.writeHead(503); s.end('busy'); return true;
};
test('a Greek pack that fails to load keeps English on the page, and the choice is kept for the next visit (ADR-428)', { skip }, async () => {
  const h = await startPage({ asset: failEl, beforeScript: `try { localStorage.removeItem('otgw.lang'); } catch (e) {}` });
  try {
    assert.ok(await h.until(`!!document.querySelector('.connsum') && !!document.querySelector('details.lang-menu')`));
    await h.evalJs(`document.querySelector('details.lang-menu a[lang="el"]').click()`);
    await new Promise(r => setTimeout(r, 4500));
    assert.equal(await h.evalJs(NAV), ENGLISH_NAV);
    assert.equal((await h.evalJs(MENU)).code, 'EN');
    assert.equal(await h.evalJs(`localStorage.getItem('otgw.lang')`), 'el', 'the own choice is kept');
  } finally { await h.close(); }
});

test('a stored Greek choice is applied at start; Escape and an outside pointerdown close the menu', { skip }, async () => {
  const h = await startPage({ asset, beforeScript: `try { localStorage.setItem('otgw.lang', 'el'); } catch (e) {}` });
  try {
    assert.ok(await h.until(`${NAV} === '${GREEK_NAV}'`), 'stored el applied');
    assert.equal((await h.evalJs(MENU)).code, 'EL');
    await h.evalJs(`document.querySelector('details.lang-menu summary').click()`);
    assert.equal((await h.evalJs(MENU)).open, true);
    await h.evalJs(`document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true }))`);
    const m = await h.evalJs(MENU);
    assert.equal(m.open, false, 'Escape closes');
    assert.equal(await h.evalJs(`document.activeElement === document.querySelector('details.lang-menu summary')`), true, 'focus back on summary');
    await h.evalJs(`document.querySelector('details.lang-menu summary').click()`);
    assert.equal((await h.evalJs(MENU)).open, true);
    await h.evalJs(`document.body.dispatchEvent(new PointerEvent('pointerdown', { bubbles: true }))`);
    assert.equal((await h.evalJs(MENU)).open, false, 'a pointerdown outside closes');
    assert.deepEqual(h.exceptions, []);
  } finally { await h.close(); }
});

test('at phone width the summary hides the language code', { skip }, async () => {
  const h = await startPage({ asset, width: 375, height: 800 });
  try {
    assert.ok(await h.until(`!!document.querySelector('details.lang-menu')`));
    const r = await h.evalJs(`({ w: window.innerWidth, d: getComputedStyle(document.querySelector('details.lang-menu summary .code')).display })`);
    assert.ok(r.w <= 420, 'headless Chrome gave innerWidth ' + r.w + ', cannot check the <=420px rule');
    assert.equal(r.d, 'none');
  } finally { await h.close(); }
});

// ADR-428: without an own choice the page follows the browser, also for a pack that comes from GitHub Pages.
const ITALIAN = JSON.parse(fs.readFileSync(path.join(ROOT, 'i18n', 'it.json'), 'utf8'));
const browserIs = (langs, answer) => `(() => {
  Object.defineProperty(navigator, 'languages', { configurable: true, get: () => ${JSON.stringify(langs)} });
  window.__gh = []; const f0 = window.fetch.bind(window);
  window.fetch = (u, o) => { const url = String(u && u.url || u);
    if (url.indexOf('github.io') < 0) return f0(u, o);
    window.__gh.push(url); return ${answer}; };
})();`;
// The fake device gives no version, so the page asks channels.json which release has the pack.
const itPack = `Promise.resolve(new Response(/channels\\.json$/.test(url) ? '{"beta":{"tag":"v2.0.0-beta.1"}}' : ${JSON.stringify(JSON.stringify({ nav: ITALIAN.nav }))}, { status: 200 }))`;
test('an Italian browser without an own choice gets Italian by itself, and nothing is stored', { skip }, async () => {
  const h = await startPage({ asset, beforeScript: browserIs(['it-IT', 'en'], itPack) });   // a new profile: nothing is stored yet
  try {
    assert.ok(await h.until(`document.documentElement.lang === 'it'`, 15000), 'the page is Italian');
    assert.equal((await h.evalJs(MENU)).code, 'IT');
    assert.ok((await h.evalJs('window.__gh')).some((u) => u.endsWith('/i18n/it.json')), 'the pack came from GitHub Pages');
    assert.equal(await h.evalJs(`localStorage.getItem('otgw.lang')`), null, 'the automatic choice is not an own choice');
    await h.evalJs(`document.querySelector('details.lang-menu a[lang="en"]').click()`);
    assert.ok(await h.until(`document.documentElement.lang === 'en'`));
    await h.send('Page.reload'); await new Promise((r) => setTimeout(r, 4000));
    assert.equal(await h.evalJs(`document.documentElement.lang + ' ' + localStorage.getItem('otgw.lang')`), 'en en', 'the own choice goes before the browser');
    assert.deepEqual(await h.evalJs('window.__gh.filter(function (u) { return /i18n/.test(u); })'), [], 'and GitHub is not asked for a pack');
  } finally { await h.close(); }
});
// TASK-3969 (ADR-436): Dutch was on the gateway. An update keeps the choice; the pack now comes from GitHub Pages.
for (const packs of ['local', 'offline']) {
  test(`a Dutch choice of an older version: ${packs === 'local' ? 'Dutch from GitHub Pages' : 'English without internet'}, and the choice stays`, { skip }, async () => {
    const asked = [], h = await startPage({ packs, asset: (p, q, s) => { if (p.startsWith('/i18n/')) asked.push(p); return asset(p, q, s); }, beforeScript: `try { localStorage.setItem('otgw.lang', 'nl'); } catch (e) {}` });
    try {
      if (packs === 'local') assert.ok(await h.until(`document.documentElement.lang === 'nl'`, 15000), 'the page is Dutch');
      else {
        for (let i = 0; i < 75 && !h.pagesRequests.length; i++) await new Promise((r) => setTimeout(r, 200));
        await new Promise((r) => setTimeout(r, 1000));
        assert.equal(await h.evalJs(NAV), ENGLISH_NAV); assert.equal((await h.evalJs(MENU)).code, 'EN'); assert.deepEqual(asked, [], 'the gateway is not asked for a pack');
      }
      assert.ok(h.pagesRequests.length >= 1, 'GitHub Pages was asked');
      assert.equal(await h.evalJs(`localStorage.getItem('otgw.lang')`), 'nl');
      assert.deepEqual(h.exceptions, []);
    } finally { await h.close(); }
  });
}
test('an Italian browser without internet stays English and works', { skip }, async () => {
  const h = await startPage({ asset, beforeScript: `try { localStorage.removeItem('otgw.lang'); } catch (e) {}` + browserIs(['it-IT'], `Promise.reject(new TypeError('offline'))`) });
  try {
    assert.ok(await h.until(`window.__gh.length >= 1`, 15000), 'it was tried'); await new Promise((r) => setTimeout(r, 1000));
    assert.equal(await h.evalJs(NAV), ENGLISH_NAV);
    assert.equal((await h.evalJs(MENU)).code, 'EN');
    assert.equal(await h.evalJs(`localStorage.getItem('otgw.lang')`), null);
  } finally { await h.close(); }
});

test('language search box filters the 22 entries, scrolls, and Enter selects the first match', { skip }, async () => {
  const h = await startPage({ asset, beforeScript: `try { localStorage.removeItem('otgw.lang'); } catch (e) {}` });
  try {
    assert.ok(await h.until(`!!document.querySelector('.lang-search-input') && !!document.querySelector('details.lang-menu')`));
    await h.evalJs(`document.querySelector('details.lang-menu summary').click()`);
    assert.equal(await h.evalJs(`document.querySelector('details.lang-menu').open`), true, 'summary opens it');
    const sc = await h.evalJs(`(function(){var u=document.querySelector('details.lang-menu ul');return [u.scrollHeight,u.clientHeight];})()`);
    assert.ok(sc[0] > sc[1], 'the 22-entry list scrolls: ' + JSON.stringify(sc));
    await h.evalJs(`(function(){var i=document.querySelector('.lang-search-input'); i.value='neder'; i.dispatchEvent(new Event('input'));})()`);
    const vis = await h.evalJs(`[].slice.call(document.querySelectorAll('details.lang-menu ul li a[data-lang]')).filter(function(a){return !a.closest('li').hidden;}).map(function(a){return a.getAttribute('data-lang');})`);
    assert.deepEqual(vis, ['nl'], 'neder matches only Nederlands');
    await h.evalJs(`document.querySelector('.lang-search-input').dispatchEvent(new KeyboardEvent('keydown',{key:'Enter',bubbles:true}))`);
    assert.ok(await h.until(`localStorage.getItem('otgw.lang')==='nl'`), 'Enter picks the first match');
  } finally { await h.close(); }
});
