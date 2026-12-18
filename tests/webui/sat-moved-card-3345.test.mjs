// TASK-3345 AC14: the pointer card under Settings > SAT told people to look "under Control" and "under Technical", a layout that
// TASK-3284 replaced. It now says the SAT settings are on the SAT page under SAT Settings, sorted in topics, and its button opens that tab
// (not just the SAT page) and puts the focus on the rail. Real v2.html/v2.js in headless Chrome against the SAT fixture (synthetic data).
//
// Run: node --test tests/webui/sat-moved-card-3345.test.mjs
// Old-vs-fix: OTGW_DATA_DIR=<an older copy of data/> shows it red.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { startPage } from './lib/page-harness.mjs';
import { makeSettings, device, packAsset } from './lib/sat-rail-fixture.mjs';

const PACKS = path.join(path.dirname(fileURLToPath(import.meta.url)), '..', '..', 'i18n');
const pack = (lang) => JSON.parse(fs.readFileSync(path.join(PACKS, lang + '.json'), 'utf8'));
const TAB = { en: 'SAT Settings', nl: pack('nl').h_mon.sv_settings, de: pack('de').h_mon.sv_settings, el: pack('el').h_mon.sv_settings, it: pack('it').h_mon.sv_settings };
// the words of the layout from before TASK-3284 (the Control and Technical views), per language
const EN_TEXT = 'The SAT settings are on the SAT page, under SAT Settings, sorted in topics.';
const OLD_WORDS = { en: /Control|Technical/, nl: /Regeling|Techniek/, de: /Regelung|Technik/, el: /Έλεγχος|Τεχνικ/, it: /Regolazione|Tecnic/ };

for (const lang of ['en', 'nl', 'de', 'el', 'it']) {
  test(`${lang}: the pointer card names the SAT Settings tab and its button opens that tab with the focus on the rail`, async () => {
    const ref = { settings: makeSettings() };
    // no SATVIEW_SETTINGS: the SAT page starts on its default view, so the click has to switch the view itself
    const h = await startPage({ api: device(ref), asset: packAsset, width: 1280, height: 900,
      beforeScript: "try { localStorage.removeItem('otgw-v2-satview'); localStorage.setItem('otgw.lang', '" + lang + "'); } catch (e) {}" });
    try {
      assert.ok(await h.until(`document.documentElement.lang === '${lang}' && !!document.querySelector('.seg[data-page="settings"]')`, 30000), 'page language ' + lang);
      await h.evalJs(`document.querySelector('.seg[data-page="settings"]').click()`);
      assert.ok(await h.until(`!!document.querySelector('#setRail .rail-item[data-cat="sat"]')`, 20000), 'the Settings rail has a SAT category');
      await h.evalJs(`document.querySelector('#setRail .rail-item[data-cat="sat"]').click()`);
      const card = JSON.parse(await h.evalJs(`(function(){ var d = document.querySelector('#setCols .set-group .cat-desc'), b = d && d.parentNode.querySelector('button');
        return JSON.stringify({ text: d ? d.textContent : null, btn: b ? b.textContent : null }); })()`));
      assert.ok(card.text, 'the pointer card is shown: ' + JSON.stringify(card));
      assert.ok(card.text.includes(TAB[lang]), lang + ' text names the tab "' + TAB[lang] + '": ' + card.text);
      assert.doesNotMatch(card.text, OLD_WORDS[lang], lang + ' text no longer describes the Control and Technical views: ' + card.text);
      if (lang !== 'en') assert.notEqual(card.text, EN_TEXT, lang + ' text is translated');
      assert.ok(card.btn && card.btn.length > 3, 'the card has its button: ' + card.btn);
      await h.evalJs(`document.querySelector('#setCols .set-group .cat-desc').parentNode.querySelector('button').click()`);
      const after = JSON.parse(await h.evalJs(`(function(){ var a = document.activeElement, rail = document.querySelector('#satSetRail .rail-item.active');
        return JSON.stringify({ page: (document.querySelector('.seg.active') || {}).dataset.page, view: (document.getElementById('satBody') || {}).className,
          railItems: document.querySelectorAll('#satSetRail .rail-item').length, focusOnActiveRailItem: !!rail && a === rail }); })()`));
      assert.equal(after.page, 'sat', 'the SAT page is shown');
      assert.equal(after.view, 'sv-settings', 'on its SAT Settings view');
      assert.equal(after.railItems, 6, 'the rail is there');
      assert.equal(after.focusOnActiveRailItem, true, 'the focus is on the active rail item, not lost on the hidden Settings page');
      assert.deepEqual(h.exceptions, [], 'no page exception');
    } finally { await h.close(); }
  });
}
