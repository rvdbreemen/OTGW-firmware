// TASK-3738 (ADR-374) on the real page: a gateway that sends satafterstop shows the row with its two choices and saves the chosen
// number; a gateway without the key (older firmware) shows no row, also not in another card, and the rest of the card stays.
//
// Run: node --test tests/webui/sat-after-stop-page-3738.test.mjs   (SHOT_DIR=<dir> also writes screenshots)
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { startPage, CHROME } from './lib/page-harness.mjs';
import { makeSettings, device, packAsset, SATVIEW_SETTINGS, bs, openSat, clickTopic } from './lib/sat-rail-fixture.mjs';

const skip = !CHROME && 'no Chrome';
const ROW = '#satSetL4 .srow[data-key="satafterstop"]';
async function heating(extra, lang = 'en', width = 1280) {
  const ref = { settings: makeSettings(extra) };
  const h = await startPage({ api: device(ref), asset: packAsset, width, beforeScript: bs(SATVIEW_SETTINGS, `try { localStorage.setItem('otgw.lang', '${lang}'); } catch (e) {}`) });
  await openSat(h); await clickTopic(h, 'heating');
  assert.ok(await h.until(`!!document.querySelector('#satSetL4 .srow[data-key="satcyclesperhour"]')`, 15000), 'the Heating topic is on show');
  return { h, ref };
}

test('the row offers both choices, shows the stored one and saves the other', { skip }, async () => {
  const { h, ref } = await heating({ add: { satafterstop: { value: 0, type: 'i', min: 0, max: 1 } } });
  try {
    const row = await h.evalJs(`(function(){ var r = document.querySelector('${ROW}'), s = r.querySelector('select');
      return { text: r.innerText, options: [].map.call(s.options, function (o) { return o.value + '=' + o.textContent; }), value: s.value, card: r.closest('.set-group').querySelector('h3').textContent }; })()`);
    assert.match(row.text, /After a heating stop \(experimental\)/);
    assert.deepEqual(row.options, ['0=Continue in PWM (default)', '1=Start in continuous']);
    assert.equal(row.value, '0'); assert.equal(row.card, 'Burner cycling (PWM)');
    if (process.env.SHOT_DIR) await h.shot(process.env.SHOT_DIR + '/3738-heating-1280-en.png');
    await h.evalJs(`var s = document.querySelector('${ROW} select'); s.value = '1'; s.dispatchEvent(new Event('change', { bubbles: true })); 1`);
    await h.evalJs(`document.getElementById('satBtnSave').click()`);
    for (let i = 0; i < 50 && !ref.posts.length; i++) await h.sleep(100);
    assert.deepEqual(ref.posts.map((b) => JSON.parse(b)).map((b) => [b.name, '' + b.value]), [['satafterstop', '1']]);
    assert.deepEqual(h.exceptions, []);
  } finally { await h.close(); }
});

test('a gateway without the key shows no row anywhere in the SAT settings', { skip }, async () => {
  const { h } = await heating({ drop: ['satafterstop'] });
  try {
    for (const t of ['system', 'rooms', 'thermostat', 'weather', 'heating', 'extras']) {
      await clickTopic(h, t); await h.sleep(100);
      assert.equal(await h.evalJs(`!!document.querySelector('[data-key="satafterstop"]') || /After a heating stop/.test(document.getElementById('satSetL4').innerText)`), false, t);
    }
    assert.deepEqual(h.exceptions, []);
  } finally { await h.close(); }
});

test('375 px in Dutch: the row fits', { skip }, async () => {
  const { h } = await heating({ add: { satafterstop: { value: 1, type: 'i', min: 0, max: 1 } } }, 'nl', 375);
  try {
    assert.ok(await h.until(`/Na een verwarmingsstop \\(experimenteel\\)/.test((document.querySelector('${ROW}') || {}).innerText || '')`, 15000), 'Dutch label');
    const fit = await h.evalJs(`(function(){ var r = document.querySelector('${ROW}'); r.scrollIntoView({ block: 'center' }); var s = r.querySelector('select').getBoundingClientRect(); return { right: s.right, page: document.documentElement.scrollWidth }; })()`);
    assert.ok(fit.right <= 375 && fit.page <= 375, JSON.stringify(fit));
    if (process.env.SHOT_DIR) await h.shot(process.env.SHOT_DIR + '/3738-heating-375-nl.png');
  } finally { await h.close(); }
});
