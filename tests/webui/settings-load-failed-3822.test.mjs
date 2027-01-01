// TASK-3822: the settings page says it when the settings could not be loaded. TASK-3823: SAT Settings says it too (cases M).
//   L1  nothing loaded yet and the last try failed: the message is there, in the language of the page; Settings again asks again and the message goes
//   L2  the settings were there: a failed reload shows the message, and the shown values and an unsaved edit stay
//   L3  an error answer that is not asked again (500) counts as not loaded
//   L4  after a failed first load, Settings again asks again          (without looking at the message)
//   L5  a failed reload leaves the values and the unsaved edit alone  (without looking at the message)
// L4 and L5 guard what the older page already does right; L1 to L3 are the change.
// Real v2.html/v2.js in headless Chrome against a fake device, synthetic data.
//
// Run: node --test tests/webui/settings-load-failed-3822.test.mjs
// Old-vs-fix: OTGW_DATA_DIR=<an older copy of data/> shows it red. OTGW_SHOT=<prefix> saves screenshots.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { startPage, CHROME, sleep } from './lib/page-harness.mjs';
import { packAsset } from './lib/sat-rail-fixture.mjs';

const skip = !CHROME && 'no Chrome';
const SETTINGS = { satenabled: { value: true, type: 'b' }, satpushsetpoint: { value: false, type: 'b' }, hostname: { value: 'otgw-test', type: 's', maxlen: 30 }, ui_onboarded: { value: true, type: 'b' }, sat_onboarded: { value: true, type: 'b' },
  updatecheckasked: { value: true, type: 'b' }, ui_locationoptout: { value: true, type: 'b' } };
const LANGS = ['nl', 'de', 'el'];   // the packs on the gateway; it comes from the website (ADR-362) and is checked in the file
const pack = (l) => JSON.parse(fs.readFileSync(new URL(`../../i18n/${l}.json`, import.meta.url), 'utf8'));
const EN = 'The settings could not be loaded.';

async function using({ fail, lang = 'en' }, fn) {
  const dev = { fail, gets: 0 };
  const h = await startPage({ asset: packAsset, beforeScript: `try { localStorage.setItem('otgw.lang', '${lang}'); } catch (e) {}`, api: (m, p) => {
    if (p.endsWith('/v2/settings') && m === 'GET') { dev.gets++; return dev.fail || SETTINGS; }
    if (p.endsWith('/v2/sat/status')) return { enabled: true, active: true, target_temp: 20, room_temp: 19.5, simulation: false, sim_available: true };
    return undefined;
  } });
  try {
    assert.ok(await h.until(`!!document.querySelector('.connsum')`, 40000), 'the page started');
    await fn(h, dev);
    assert.deepEqual(h.exceptions, []);
  } finally { await h.close(); }
}
// the text the user can see, '' when nothing is shown
const message = (h) => h.evalJs(`(function(){ var e = [].filter.call(document.querySelectorAll('.set-loaderr'), function (x) { return x.offsetParent; })[0]; return e ? e.querySelector('span').textContent : ''; })()`);
const open = (h) => h.evalJs(`document.querySelector('button.seg[data-page="settings"]').click()`);
const shown = (h, ms = 20000) => h.until(`[].some.call(document.querySelectorAll('.set-loaderr'), function (x) { return x.offsetParent; })`, ms);
const HOST = `document.querySelector('.srow[data-key="hostname"] input')`;
const openHost = async (h) => {
  assert.ok(await h.until(`document.querySelectorAll('#setRail .rail-item').length > 0`, 20000), 'the settings are on the page');
  assert.ok(await h.until(`(function(){ if (${HOST}) return true; var r = [].slice.call(document.querySelectorAll('#setRail .rail-item')); window.__i = (window.__i || 0) + 1; r[window.__i % r.length].click(); return !!${HOST}; })()`, 10000), 'the host name row');
};

test('L1 first load failed: the message is there, and Settings again asks again', { skip, timeout: 120000 }, () => using({ fail: { __status: 503 } }, async (h, dev) => {
  await open(h);
  assert.ok(await shown(h), 'a message after the last try');
  assert.equal(await message(h), EN);
  if (process.env.OTGW_SHOT) await h.shot(process.env.OTGW_SHOT + '-empty.png');
  const n = dev.gets; dev.fail = null;
  await open(h);
  assert.ok(await h.until(`document.querySelectorAll('#setRail .rail-item').length > 0`, 20000), 'the settings are loaded now');
  assert.ok(dev.gets > n, 'asked again');
  assert.equal(await message(h), '', 'the message is gone');
}));

test('L2 a failed reload: the message is there, the values and the unsaved edit stay', { skip, timeout: 120000 }, () => using({ fail: null }, async (h, dev) => {
  await open(h); await openHost(h);
  assert.equal(await message(h), '', 'no message while all is well');
  await h.evalJs(`(function(){ var i = ${HOST}; i.value = 'my-edit'; i.dispatchEvent(new Event('input', { bubbles: true })); })()`);
  dev.fail = { __reset: true };
  await h.evalJs(`document.querySelector('button.seg[data-page="home"]').click()`);
  await open(h);
  assert.ok(await shown(h), 'a message after the last try');
  await openHost(h);
  assert.equal(await h.evalJs(`${HOST}.value`), 'my-edit');
  assert.equal(await h.evalJs(`document.getElementById('dirtyCount').textContent`), '1');
  if (process.env.OTGW_SHOT) await h.shot(process.env.OTGW_SHOT + '-edit.png');
}));

test('L3 the answer is not a settings answer (500): the message is there', { skip, timeout: 120000 }, () => using({ fail: { __status: 500 } }, async (h) => {
  await open(h);
  assert.ok(await shown(h), 'a message');
}));

// every try of one load has failed: 5 requests, and no 6th within 8 s (the longest wait between two tries is 3.2 s)
async function triesOver(dev, from) {
  for (let i = 0; i < 300 && dev.gets < from + 5; i++) await sleep(100);
  assert.equal(dev.gets, from + 5, '5 tries'); await sleep(8000); assert.equal(dev.gets, from + 5, 'and no more');
}

test('L4 Settings again asks again after a failed load', { skip, timeout: 120000 }, () => using({ fail: { __status: 503 } }, async (h, dev) => {
  await triesOver(dev, 0);
  dev.fail = null;
  await open(h);
  await openHost(h);
  assert.equal(dev.gets, 6, 'one new request');
  assert.equal(await h.evalJs(`${HOST}.value`), 'otgw-test');
}));

test('L5 a failed reload leaves the values and the unsaved edit alone', { skip, timeout: 120000 }, () => using({ fail: null }, async (h, dev) => {
  await open(h); await openHost(h);
  await h.evalJs(`(function(){ var i = ${HOST}; i.value = 'my-edit'; i.dispatchEvent(new Event('input', { bubbles: true })); })()`);
  // the page asks at its start and when Settings opens: both must be in, or the second one counts as an extra try
  for (let i = 0; i < 300 && dev.gets < 2; i++) await sleep(100);
  assert.equal(dev.gets, 2, 'the start and the opening of Settings');
  dev.fail = { __status: 503 }; const n = dev.gets;
  await h.evalJs(`document.querySelector('button.seg[data-page="home"]').click()`);
  await open(h);
  await triesOver(dev, n);
  await openHost(h);
  assert.equal(await h.evalJs(`${HOST}.value`), 'my-edit');
  assert.equal(await h.evalJs(`document.getElementById('dirtyCount').textContent`), '1');
}));

for (const l of LANGS) test('L1 in ' + l, { skip, timeout: 120000 }, () => using({ fail: { __status: 503 }, lang: l }, async (h) => {
  await open(h);
  assert.ok(await shown(h), 'a message');
  const want = pack(l).h_set.load_failed;
  assert.ok(want && want !== EN, 'translated');
  assert.ok(await h.until(`document.querySelector('#page-settings .set-loaderr span').textContent === ${JSON.stringify(want)}`, 10000), await message(h));
}));

const openSat = async (h) => { await h.evalJs(`document.querySelector('.seg[data-page="sat"]').click()`); await h.evalJs(`document.querySelector('.satview-btn[data-sv="settings"]').click()`); };
const SATROW = `document.querySelector('#satSetL4 .srow[data-key="satpushsetpoint"] input')`;
const retry = (h) => h.evalJs(`(function(){ var b = [].filter.call(document.querySelectorAll('.set-loaderr button'), function (x) { return x.offsetParent; })[0]; b.focus(); b.click(); return b.textContent; })()`);

test('M1 SAT Settings, first load failed: the message, and Try again asks again without leaving the SAT page', { skip, timeout: 120000 }, () => using({ fail: { __status: 503 } }, async (h, dev) => {
  await openSat(h);
  assert.ok(await shown(h), 'a message after the last try');
  assert.equal(await message(h), EN);
  if (process.env.OTGW_SHOT) await h.shot(process.env.OTGW_SHOT + '-sat.png');
  const n = dev.gets; dev.fail = null;
  assert.equal(await retry(h), 'Try again');
  assert.ok(await h.until(`!!${SATROW}`, 20000), 'the SAT settings are loaded now');
  assert.equal(dev.gets, n + 1, 'one new request');
  assert.equal(await message(h), '', 'the message is gone');
  assert.equal(await h.evalJs(`!!document.activeElement.closest('#satSetRail')`), true, 'the focus is on the rail, not lost');
}));

test('M2 SAT Settings, a failed reload: the message, and the values and the unsaved edit stay', { skip, timeout: 120000 }, () => using({ fail: null }, async (h, dev) => {
  await openSat(h);
  assert.ok(await h.until(`!!${SATROW}`, 20000), 'the SAT settings');
  await h.evalJs(`${SATROW}.click()`);
  const now = await h.evalJs(`${SATROW}.checked`), rows = await h.evalJs(`document.querySelectorAll('#satSetL4 .srow').length`);
  assert.equal(await h.evalJs(`document.getElementById('satDirtyCount').textContent`), '1');
  dev.fail = { __status: 503 };
  await open(h); await openSat(h);   // opening Settings asks for the settings again
  assert.ok(await shown(h), 'a message on the SAT page');
  assert.equal(await h.evalJs(`document.querySelectorAll('#satSetL4 .srow').length`), rows);
  assert.equal(await h.evalJs(`${SATROW}.checked`), now);
  assert.equal(await h.evalJs(`document.getElementById('satDirtyCount').textContent`), '1');
}));

test('M3 Try again while the page is already asking sends nothing extra', { skip, timeout: 120000 }, () => using({ fail: { __status: 503 } }, async (h, dev) => {
  await openSat(h); assert.ok(await shown(h)); const n = dev.gets;
  await retry(h); await retry(h); await retry(h);
  await triesOver(dev, n);
  assert.equal(await message(h), EN);
}));

test('L1 in it: the pack has its own text', () => {
  const want = pack('it').h_set.load_failed;
  assert.ok(want && want !== EN, 'translated');
});
