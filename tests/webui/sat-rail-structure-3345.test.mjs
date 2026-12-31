// TASK-3345 (R1, R2, R3, R9 landmarks): the SAT Settings tab is a rail of six topics, like the Settings page. One topic is on show at a time.
// Real v2.html/v2.js/v2.css in headless Chrome against a fake device (synthetic data, tests/webui/lib/sat-rail-fixture.mjs).
//
// Run: node --test tests/webui/sat-rail-structure-3345.test.mjs
// Old-vs-fix: OTGW_DATA_DIR=<an older copy of data/> shows it red (there is no rail on origin/dev).
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { startPage } from './lib/page-harness.mjs';
import { TOPICS, makeSettings, device, packAsset, SATVIEW_SETTINGS, openSat, seen, clickTopic } from './lib/sat-rail-fixture.mjs';

async function page(settings, extra = {}) {
  const ref = { settings };
  const h = await startPage({ api: device(ref), asset: packAsset, width: 1280, height: 900, beforeScript: SATVIEW_SETTINGS, ...extra });
  return { h, ref };
}
const SATSIM = ['satsimulation', 'satsimheatrate', 'satsimcoolrate'];

test('R1 structure: one static SAT rail with its own landmark label, six items, one active; the Settings rail is untouched', async () => {
  const { h } = await page(makeSettings());
  try {
    await openSat(h);
    const r = JSON.parse(await h.evalJs(`(function(){
      var rail = document.getElementById('satSetRail'), setRail = document.getElementById('setRail');
      var items = [].slice.call(rail.querySelectorAll('.rail-item'));
      var ids = {}, dup = []; [].forEach.call(document.querySelectorAll('[id]'), function (e) { if (ids[e.id]) dup.push(e.id); ids[e.id] = 1; });
      var navs = [].map.call(document.querySelectorAll('nav[aria-label]'), function (n) { return n.getAttribute('aria-label'); });
      return JSON.stringify({ tag: rail.tagName, count: document.querySelectorAll('#satSetRail').length, setRails: document.querySelectorAll('#setRail').length,
        setRailIsSettings: setRail.tagName === 'NAV' && setRail.classList.contains('hscroll'), label: rail.getAttribute('aria-label'), navs: navs, dup: dup,
        items: items.map(function (b) { return { tag: b.tagName, type: b.type, topic: b.dataset.topic, cat: b.dataset.cat || null, ic: !!b.querySelector('.ri-ic'), lbl: !!b.querySelector('.ri-lbl'), cnt: !!b.querySelector('.cnt') }; }),
        active: items.filter(function (b) { return b.classList.contains('active'); }).map(function (b) { return b.dataset.topic + ':' + b.getAttribute('aria-current'); }),
        inLayout: !!rail.closest('.sat-l4 .set-layout'), staticHtml: rail.hasAttribute('data-i18n-aria-label') }); })()`));
    assert.equal(r.tag, 'NAV'); assert.equal(r.count, 1, 'exactly one #satSetRail');
    assert.equal(r.setRails, 1, 'exactly one #setRail'); assert.ok(r.setRailIsSettings, '#setRail is still the Settings rail');
    assert.ok(r.label && r.label.length > 3, 'the rail has its own aria-label');
    assert.equal(r.navs.filter((x) => x === r.label).length, 1, 'no other nav carries the same label: ' + JSON.stringify(r.navs));
    assert.deepEqual(r.dup, [], 'no duplicate id on the page');
    assert.deepEqual(r.items.map((i) => i.topic), TOPICS.map((t) => t.id), 'six items in order');
    for (const i of r.items) { assert.equal(i.tag, 'BUTTON'); assert.equal(i.type, 'button'); assert.ok(i.ic && i.lbl && i.cnt, 'icon, label and count in ' + i.topic); assert.equal(i.cat, null, 'data-topic, not data-cat (the Settings selectors never match)'); }
    assert.deepEqual(r.active, ['system:true'], 'exactly one active item, System first, with aria-current');
    assert.ok(r.inLayout && r.staticHtml, 'the nav is static markup inside the layout, labelled through an i18n key');
    assert.deepEqual(h.exceptions, [], 'no page exception');
  } finally { await h.close(); }
});

test('R2 content: every topic shows exactly the cards and rows of the proposal, counts add up to the 77 rows (the 72 of the page without the Location row plus the minimum start setpoint, TASK-3269, the minimum boiler power, TASK-3730, and the behaviour after a heating stop, TASK-3738)', async () => {
  const { h } = await page(makeSettings());
  try {
    await openSat(h);
    let total = 0;
    for (const t of TOPICS) {
      await clickTopic(h, t.id);
      const s = await seen(h);
      const item = s.rail.find((r) => r.topic === t.id);
      assert.equal(item.lbl, t.short, t.id + ' rail label'); assert.equal(item.cur, 'true'); assert.equal(s.rail.filter((r) => r.active).length, 1, 'one active item');
      assert.equal(s.head.slice(s.head.indexOf(' ') + 1), t.title, t.id + ' header');
      assert.deepEqual(s.cards.map((c) => c[0]), t.cards.map((c) => c[0]), t.id + ' cards in order');
      for (let i = 0; i < t.cards.length; i++) {
        const want = t.cards[i][1].filter((k) => k !== 'satsimulation');   // the switch row has no plain control
        assert.deepEqual(s.cards[i][1].filter((k) => k !== 'satsimulation').sort(), want.slice().sort(), t.id + ' rows of ' + t.cards[i][0]);
      }
      assert.equal(+item.cnt, t.count, t.id + ' count');
      assert.equal(s.rows, t.count, t.id + ' rows on screen');
      total += s.rows;
    }
    assert.equal(total, 77, 'the six topics hold the 72 rows of the old page without the Location row (the Settings Location card since TASK-3346), plus the minimum start setpoint (TASK-3269) the minimum boiler power (TASK-3730) and the behaviour after a heating stop (TASK-3738), plus the confirmation timeout (ADR-439)');
    assert.deepEqual(h.exceptions, [], 'no page exception');
  } finally { await h.close(); }
});

test('R2 a topic with no rows has no rail item; an unknown SAT key lands in Extras and is reachable', async () => {
  let r1 = await page(makeSettings({ drop: SATSIM }));
  try {
    await openSat(r1.h);
    const s = await seen(r1.h);
    assert.deepEqual(s.rail.map((r) => r.topic), ['system', 'rooms', 'thermostat', 'weather', 'heating'], 'no Extras item without a simulation key');
  } finally { await r1.h.close(); }
  const r2 = await page(makeSettings({ add: { satzzz: { value: '7', type: 'i' } } }));
  try {
    await openSat(r2.h);
    await clickTopic(r2.h, 'extras');
    const s = await seen(r2.h);
    assert.equal(+s.rail.find((r) => r.topic === 'extras').cnt, 4, 'Extras holds the simulation rows and the new key');
    assert.deepEqual(s.cards.map((c) => c[0]), ['Simulation', 'Other']);
    assert.ok(s.cards[1][1].includes('satzzz'), 'satzzz is shown in Other');
    assert.deepEqual(r2.h.exceptions, [], 'no page exception');
  } finally { await r2.h.close(); }
});

test('R3 first load opens System; a topic without rows is never the active one', async () => {
  // no System key at all: the first topic that has rows opens
  const sys = TOPICS[0].cards.flatMap((c) => c[1]);
  const a = await page(makeSettings({ drop: sys }));
  try {
    await openSat(a.h);
    const s = await seen(a.h);
    assert.deepEqual(s.rail.map((r) => r.topic), ['rooms', 'thermostat', 'weather', 'heating', 'extras'], 'System has no rows, so no item');
    assert.deepEqual(s.rail.filter((r) => r.active).map((r) => r.topic), ['rooms'], 'the first non-empty topic is active');
    assert.ok(s.rows > 0, 'a column of rows, never an empty one');
  } finally { await a.h.close(); }
  // the active topic loses its rows after a render: the first non-empty topic takes over (not persisted either: reload opens System)
  const ref = { settings: makeSettings() };
  const h = await startPage({ api: device(ref), asset: packAsset, width: 1280, height: 900, beforeScript: SATVIEW_SETTINGS });
  try {
    await openSat(h);
    await clickTopic(h, 'thermostat');
    assert.deepEqual((await seen(h)).rail.filter((r) => r.active).map((r) => r.topic), ['thermostat']);
    for (const k of TOPICS[2].cards.flatMap((c) => c[1])) delete ref.settings[k];
    const gets = ref.gets;
    await h.evalJs(`document.querySelector('.seg[data-page="settings"]').click()`);
    for (let i = 0; i < 100 && ref.gets === gets; i++) await h.sleep(100);
    assert.ok(ref.gets > gets, 'the settings were fetched again');
    await h.evalJs(`document.querySelector('.seg[data-page="sat"]').click()`);
    await h.sleep(300);
    const s = await seen(h);
    assert.ok(!s.rail.some((r) => r.topic === 'thermostat'), 'the emptied topic left the rail');
    assert.deepEqual(s.rail.filter((r) => r.active).map((r) => r.topic), ['system'], 'the first non-empty topic is active');
    assert.ok(s.rows > 0);
    assert.deepEqual(h.exceptions, [], 'no page exception');
  } finally { await h.close(); }
});

test('R1 landmark label: the rail nav is announced in the chosen language, not in English (data-i18n-aria-label is applied)', async () => {
  const WANT = { nl: 'Onderdelen van de SAT-instellingen', de: 'Abschnitte der SAT-Einstellungen', el: 'Ενότητες ρυθμίσεων SAT' };
  for (const [lang, label] of Object.entries(WANT)) {
    const { h } = await page(makeSettings(), { beforeScript: SATVIEW_SETTINGS + " try { localStorage.setItem('otgw.lang', '" + lang + "'); } catch (e) {}" });
    try {
      await openSat(h);
      assert.ok(await h.until(`document.documentElement.lang === '${lang}'`, 15000), lang + ' is the page language');
      assert.ok(await h.until(`document.getElementById('satSetRail').getAttribute('aria-label') === ${JSON.stringify(label)}`, 8000),
        lang + ' label: ' + await h.evalJs(`document.getElementById('satSetRail').getAttribute('aria-label')`));
      const navs = await h.evalJs(`JSON.stringify([].map.call(document.querySelectorAll('nav[aria-label]'), function (n) { return n.getAttribute('aria-label'); }))`);
      const l = JSON.parse(navs); assert.equal(l.filter((x) => x === label).length, 1, 'unique in ' + lang + ': ' + navs);
      assert.deepEqual(h.exceptions, [], 'no page exception');
    } finally { await h.close(); }
  }
});
