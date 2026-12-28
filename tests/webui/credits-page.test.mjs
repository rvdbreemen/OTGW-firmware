// A separate Credits page holds all attribution (Robert, 2026-12-04: "move this into a seperate menu items, called Credits ...").
// Static checks on the shipped files (no browser): nav item, page, the cards moved out of Settings, the data services card, the
// ADR-318 credit sentences that stay where the data is shown, the language packs, the router and the deep link.
//
// Run: node --test tests/webui/credits-page.test.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const DATA = path.join(HERE, '..', '..', 'src', 'OTGW-firmware', 'data');
const HTML = fs.readFileSync(process.env.OTGW_V2_HTML || path.join(DATA, 'v2.html'), 'utf8');
const JS = fs.readFileSync(process.env.OTGW_V2_JS || path.join(DATA, 'v2.js'), 'utf8');
const PACKS = ['nl', 'de', 'el', 'it'].map((l) => [l, JSON.parse(fs.readFileSync(path.join(HERE, '..', '..', 'i18n', l + '.json'), 'utf8'))]);

// the markup of one top-level page: from its opening div to the next top-level page comment
function pageHtml(id) {
  const a = HTML.indexOf('<div id="' + id + '"');
  assert.ok(a >= 0, id + ' not found in v2.html');
  const rest = HTML.slice(a + 10);
  const m = rest.search(/<!-- ═+ PAGE:|<\/body>|<div id="page-/);
  return m < 0 ? HTML.slice(a) : HTML.slice(a, a + 10 + m);
}
const ABOUT_IDS = ['setAbout', 'setCredits', 'setLibs', 'setContrib'];

test('the nav has a Credits item after Advanced and before the hidden Diagnose', () => {
  const nav = HTML.slice(HTML.indexOf('data-page="home"') - 40, HTML.indexOf('data-page="diagnose"') + 200);
  const order = [...nav.matchAll(/data-page="([a-z]+)"/g)].map((m) => m[1]);
  assert.deepEqual(order, ['home', 'sat', 'monitor', 'settings', 'advanced', 'credits', 'diagnose']);
  assert.match(nav, /data-page="credits"[^>]*><b data-i18n="nav\.credits">Credits<\/b>/);
});

test('page-credits holds Makers, Credits, Community and a data services card', () => {
  const p = pageHtml('page-credits');
  for (const id of ABOUT_IDS) assert.ok(p.includes('id="' + id + '"'), id + ' missing on the Credits page');
  assert.ok(p.includes('id="creditsData"'), 'data services card missing');
  for (const k of ['credits.weather', 'credits.search', 'credits.geonames']) assert.ok(p.includes(k), k + ' not used on the Credits page');
  assert.ok(p.includes('CONTRIBUTORS.md'), 'link to CONTRIBUTORS.md missing');
});

test('the Settings page has none of the three About cards any more', () => {
  const s = pageHtml('page-settings');
  for (const id of ABOUT_IDS) assert.ok(!s.includes('id="' + id + '"'), id + ' is still on the Settings page');
  assert.ok(!s.includes('h_set.about_'), 'about_* text still on the Settings page');
});

test('the router knows the credits page and scrolls the active tab into view', () => {
  assert.match(JS, /\['home', 'sat', 'monitor', 'settings', 'advanced', 'credits', 'diagnose'\]\.forEach/);
  assert.match(JS, /scrollIntoView\(\{ *inline: 'nearest'/);
});

test('the active tab is scrolled into view again after a late language pack (NL/DE tabs are wider)', () => {
  assert.match(JS, /renderCreditsPage, scrollActiveSeg, renderConnStrip/);
});

test('a #credits link opens the page', () => {
  assert.match(JS, /location\.hash/);
});

test('nav.credits and the data services heading exist in the built-in English and in every pack', () => {
  assert.match(JS, /"nav": \{[^}]*"credits": "Credits"/);
  assert.match(JS, /"data_title": "Data services"/);
  for (const [l, d] of PACKS) {
    assert.ok(d.nav && typeof d.nav.credits === 'string' && d.nav.credits.length > 0, l + ': nav.credits missing');
    assert.ok(d.credits && typeof d.credits.data_title === 'string', l + ': credits.data_title missing');
  }
});

test('ADR-318: the Open-Meteo and GeoNames credits stay on the SAT weather card and the location dialog', () => {
  assert.ok(JS.includes('satWeatherCredit'), 'satWeatherCredit gone');
  assert.ok(JS.includes('id="locCredit"'), 'locCredit gone');
  assert.ok(HTML.includes('satWeatherCredit') || JS.includes("'satWeatherCredit'") || JS.includes('"satWeatherCredit"'), 'SAT weather credit element not found');
});

test('the Monitor Debug Credits group is gone: its three provenance lines are on the Credits page', () => {
  assert.ok(!JS.includes("[t('sensors.dbg_grp_credits'), ["), 'the Debug Credits group is still built');
  const c = pageHtml('page-credits');
  assert.ok(c.includes('George Ntellas (Sergeant D)') && c.includes('h_set.about_george"'), 'SAT concept by George Ntellas');
  assert.ok(c.includes('Alex (Alexwijn)') && c.includes('h_set.about_alex'), 'the Python component by Alex');
  assert.ok(c.includes('h_set.about_george_code'), 'who wrote our SAT code (the old C++ version line)');
  assert.match(JS, /"about_george_code": "The SAT code in this firmware was written by Robert van den Breemen, Claude and George Ntellas\."/);
  for (const [l, d] of PACKS) assert.ok(d.h_set && d.h_set.about_george_code, l + ': h_set.about_george_code missing');
});

test('the data services card also names GeoJS (the location dialog calls it), with its own pack key', () => {
  const c = pageHtml('page-credits');
  assert.match(c, /data-credit="credits\.geojs" data-credit-url="https:\/\/www\.geojs\.io\/" data-credit-name="GeoJS"/);
  assert.match(JS, /"geojs": "Place lookup from your internet address by \{\{link\}\}"/);
  for (const [l, d] of PACKS) assert.ok(d.credits && /\{\{link\}\}/.test(d.credits.geojs || ''), l + ': credits.geojs with {{link}} missing');
});

// TASK-3461 (Robert, 2026-12-16): the old "Built on" card is split in the OTGW makers and the software we build upon.
function cardHtml(id) {
  const p = pageHtml('page-credits');
  const a = p.indexOf('id="' + id + '"');
  assert.ok(a >= 0, id + ' missing');
  const b = p.indexOf('<div class="adv-card"', a + 10);
  return b < 0 ? p.slice(a) : p.slice(a, b);
}
const namesIn = (h) => [...h.matchAll(/<b data-i18n-skip>([^<]+)<\/b>/g)].map((m) => m[1]);

test('TASK-3461: the OTGW makers card lists the makers in Robert\'s order', () => {
  const c = cardHtml('setCredits');
  assert.ok(c.includes('data-i18n="h_set.about_otgw">OTGW makers</h3>'));
  const n = namesIn(c);
  // Robert, 2026-12-16: Tim (the hardware designer) ranks high, directly under Schelte Bron; his order still to check on the screenshot
  assert.deepEqual(n, ['Schelte Bron', 'Tim Steele (tjfs)', 'George Ntellas (Sergeant D)', 'Alex (Alexwijn)', 'Nodo Shop', 'Ihor Melnyk']);
  assert.ok(c.includes('h_set.about_tim"'), 'Tim role line missing');
  assert.ok(c.includes('h_set.about_george_code'), 'who wrote our SAT code stays');
});

test('TASK-3461: the software card lists the library authors and the closing line', () => {
  const c = cardHtml('setLibs');
  assert.ok(c.includes('data-i18n="h_set.about_software">Software we build upon</h3>'));
  assert.deepEqual(namesIn(c), ['Bert Melis', 'Jens Fleischer', 'RobR']);
  assert.ok(c.includes('h_set.about_libs'), 'closing libraries line missing');
  for (const x of ['Schelte Bron', 'Ihor Melnyk', 'Nodo Shop']) assert.ok(!c.includes(x), x + ' belongs on the makers card');
  const all = namesIn(pageHtml('page-credits'));
  assert.equal(new Set(all).size, all.length, 'a name appears twice on the Credits page');
});

test('TASK-3461: the new titles exist in the built-in English and every pack, the dropped key is gone', () => {
  assert.match(JS, /"about_otgw": "OTGW makers"/);
  assert.match(JS, /"about_software": "Software we build upon"/);
  assert.match(JS, /"about_tim": "Designed the hardware of the Original OTGW board from Nodo Shop and the OTGW32 PCB\."/);
  assert.ok(!/"about_credits"/.test(JS), 'about_credits still in v2.js');
  for (const [l, d] of PACKS) {
    assert.ok(d.h_set.about_otgw && d.h_set.about_software && d.h_set.about_tim, l + ': new keys missing');
    assert.ok(!('about_credits' in d.h_set), l + ': about_credits still in the pack');
  }
});

test('the second card is not titled Credits like the tab; links use the accent; the tab row keeps scroll padding', () => {
  const CSS = fs.readFileSync(path.join(DATA, 'v2.css'), 'utf8');
  assert.match(CSS, /#page-credits a\{color:var\(--accent\);text-decoration:underline;padding-block:4px\}/);
  assert.match(CSS, /scroll-padding-inline:8px/);
});
