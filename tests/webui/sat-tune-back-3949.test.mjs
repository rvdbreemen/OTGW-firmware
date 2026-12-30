// TASK-3949: the heating curve card says what the self-tune did with the slope, and a button puts the old slope back.
//   P1  the story of the tester's case (1.00 -> 0.10) shows while the last hour says "held (curve fits)"
//   P2  Cancel writes nothing; OK writes only satcoefficient with the value on the button, and the button goes away
//   P3  a refused save: the red message, the card stays and the button works again
//   P4  the keyboard focus stays on the button over status updates that change the card, also with self-tune off
//   P5  an unsaved edit of the slope in Settings is left alone
// The rule that finds the start value has its own table in sat-tune-progress.test.mjs.
// Real v2.html/v2.js in headless Chrome against a fake device, synthetic data.
//
// Run: node --test tests/webui/sat-tune-back-3949.test.mjs
// Old-vs-fix: OTGW_DATA_DIR=<an older copy of data/>. OTGW_SHOT_DIR=<dir> saves screenshots at 375 px (en and el, light and dark).
import { test } from 'node:test';
import assert from 'node:assert/strict';
import path from 'node:path';
import { startPage, CHROME } from './lib/page-harness.mjs';
import { packAsset } from './lib/sat-rail-fixture.mjs';

const skip = !CHROME && 'no Chrome', SHOTS = process.env.OTGW_SHOT_DIR;
const B = (value) => ({ value, type: 'b' });
const T0 = Date.UTC(2026, 11, 14, 12) / 1000;
const HISTORY = [[1, 0.8], [0.8, 0.6], [0.6, 0.4], [0.4, 0.2], [0.2, 0.1]].map(([o, n], i) => ({ at: T0 + i * 3 * 86400, old: o, new: n, step: n - o, dir: 'lower' }));
const BEFORE = (lang, theme) => `try { localStorage.setItem('otgw.lang', '${lang}'); localStorage.setItem('otgw-theme', '${theme}'); localStorage.setItem('otgw-v2-satview', 'control'); } catch (e) {}
  window.__asked = []; window.__answer = true; window.confirm = function (m) { window.__asked.push(m); return window.__answer; }; window.__toasts = [];
  document.addEventListener('DOMContentLoaded', function () { var t = document.getElementById('toast'); if (!t) return;
    new MutationObserver(function () { if (t.classList.contains('show')) window.__toasts.push((t.classList.contains('err') ? 'ERR:' : '') + t.textContent); }).observe(t, { attributes: true, childList: true }); });`;

async function using({ lang = 'en', theme = 'dark', width = 1280, selfTune = true, page = 'sat' }, fn) {
  const dev = { coefficient: 0.1, hours: 12, refuse: false, posts: [], polls: 0 };
  const h = await startPage({ width, height: 900, asset: packAsset, beforeScript: BEFORE(lang, theme), api: (m, p, q, body) => {
    if (p.endsWith('/v2/settings')) {
      if (m === 'POST') {
        dev.posts.push(JSON.parse(body));
        if (dev.refuse) return { __status: 503 };
        dev.coefficient = parseFloat(dev.posts[dev.posts.length - 1].value); dev.hours = 0;
        return { status: 'ok' };
      }
      return { hostname: { value: 'otgw-test', type: 's', maxlen: 32 }, satcoefficient: { value: dev.coefficient, type: 'f', min: 0, max: 5 }, satcurveselftune: B(selfTune),
        satenabled: B(true), ui_onboarded: B(true), sat_onboarded: B(true), ui_locationoptout: B(true), updatecheckasked: B(true) };
    }
    if (p.endsWith('/v2/sat/status')) {
      dev.polls++;
      return { enabled: true, active: true, simulation: false, target_temp: 20, room_temp: 20.1, coefficient: dev.coefficient, curve_self_tune: selfTune, sun_elevation_source: 'external',
        curve_tune: { running: selfTune, window_hours: dev.hours, window_hours_needed: 12, last_decision: 'hold', last_reason: 'inside_band', excluded_hours: {},
          steps: { count: 5, run: -5, history: HISTORY } } };
    }
    return undefined;
  } });
  try {
    assert.ok(await h.until(`!!document.querySelector('.connsum')`, 40000), 'the page started');
    await h.evalJs(`document.querySelector('button.seg[data-page="${page}"]').click()`);
    await fn(h, dev);
    assert.deepEqual(h.exceptions, []);
  } finally { await h.close(); }
}
const CARD = `document.getElementById('satTuneProgress').innerText`;
const HAS = `!!document.getElementById('satTuneBack')`, NONE = `!document.getElementById('satTuneBack')`;
const FOCUS = `document.activeElement && document.activeElement.id`;
const click = (h, answer) => h.evalJs(`window.__answer = ${answer}; document.getElementById('satTuneBack').click()`);
// waits until the page has asked the status n more times
const polls = async (h, dev, n) => { const to = dev.polls + n, t0 = Date.now(); while (dev.polls < to && Date.now() - t0 < 40000) await h.sleep(100); await h.sleep(400); };

test('P1 P2: the story, Cancel, and OK', { skip, timeout: 180000 }, () => using({}, async (h, dev) => {
  assert.ok(await h.until(HAS, 20000), 'the button; the card: ' + await h.evalJs(CARD));
  const card = await h.evalJs(CARD);
  for (const s of ['Heating curve slope: 1.00 → 0.10 (coefficient at its limit)', '2026-12-14 - 2026-12-26',
    'Last step down: the control asked for cooler water than the heating curve gave.', 'Set slope back to 1.00', 'Last hour: held (curve fits)']) assert.ok(card.includes(s), s + ' in: ' + card);
  assert.ok(await h.evalJs(`document.getElementById('satTuneBack').getBoundingClientRect().height >= 44`), 'at least 44 px high');
  await click(h, false);
  await h.sleep(500);
  assert.deepEqual(dev.posts, [], 'Cancel writes nothing');
  assert.match(await h.evalJs('window.__asked[0]'), /^Set the heating curve slope back from 0\.10 to 1\.00\?\n\nSelf-tune stays on/);
  await h.evalJs(`document.getElementById('satTuneBack').focus()`);
  await click(h, true);
  assert.ok(await h.until(NONE, 10000), 'the button goes away');
  assert.equal(await h.evalJs(FOCUS), 'satTuneProgress', 'the focus goes to the card, not to the top of the page');
  assert.equal(await h.evalJs(`document.activeElement.getAttribute('role') + '|' + document.activeElement.getAttribute('aria-label')`), 'group|Self-tune', 'a screen reader names the card');
  await polls(h, dev, 1);
  assert.deepEqual(dev.posts, [{ name: 'satcoefficient', value: '1.00' }]);
  assert.deepEqual(await h.evalJs('window.__toasts.filter(function (x) { return /^ERR/.test(x); })'), []);
  assert.ok((await h.evalJs('window.__toasts.length')) > 0, 'the saved message');
  assert.match(await h.evalJs(CARD), /Heating curve slope: 1\.00\n/);
  assert.equal(await h.evalJs(HAS), false);
}));

test('P3: a refused save keeps the card and the button works again', { skip, timeout: 180000 }, () => using({}, async (h, dev) => {
  assert.ok(await h.until(HAS, 20000), 'the button');
  dev.refuse = true;
  await h.evalJs(`document.getElementById('satTuneBack').focus()`);
  await click(h, true);
  assert.ok(await h.until(`window.__toasts.some(function (x) { return /^ERR:/.test(x); })`, 10000), 'the red message');
  assert.equal(await h.evalJs(FOCUS), 'satTuneBack');
  assert.equal(await h.evalJs(`document.getElementById('satTuneBack').getAttribute('aria-disabled')`), 'false');
  dev.refuse = false;
  await click(h, true);
  assert.ok(await h.until(NONE, 10000), 'the second try works');
  assert.equal(dev.posts.length, 2);
}));

for (const selfTune of [true, false]) {
  test('P4: the focus stays on the button, self-tune ' + (selfTune ? 'on' : 'off'), { skip, timeout: 180000 }, () => using({ selfTune }, async (h, dev) => {
    assert.ok(await h.until(HAS, 20000), 'the button');
    await h.evalJs(`document.getElementById('satTuneBack').focus()`);
    for (const n of [11, 10]) { dev.hours = n; await polls(h, dev, 1); }
    assert.ok(await h.until(selfTune ? `/10\\/12/.test(${CARD})` : `/Self-tune is off/.test(${CARD})`, 10000), 'the card followed');
    assert.equal(await h.evalJs(FOCUS), 'satTuneBack');
    await click(h, false);
    assert.equal((await h.evalJs('window.__asked[0]')).includes('Self-tune stays on'), selfTune);
  }));
}

test('P5: an unsaved edit of the slope in Settings is left alone', { skip, timeout: 180000 }, () => using({ page: 'settings' }, async (h, dev) => {
  const FIELD = `document.querySelector('.srow[data-key="satcoefficient"] input')`;
  assert.ok(await h.until(`!!document.querySelector('#setRail .rail-item[data-cat="sat"]')`, 20000), 'the settings rail');
  await h.evalJs(`document.querySelector('#setRail .rail-item[data-cat="sat"]').click()`);
  assert.ok(await h.until(`!!${FIELD}`, 20000), 'the slope field');
  await h.evalJs(`(function () { var i = ${FIELD}; i.value = '1.7'; i.dispatchEvent(new Event('input', { bubbles: true })); i.dispatchEvent(new Event('change', { bubbles: true })); })()`);
  await h.evalJs(`document.querySelector('button.seg[data-page="sat"]').click()`);
  assert.ok(await h.until(HAS, 20000), 'the button');
  await click(h, true);
  assert.ok(await h.until(NONE, 10000), 'saved');
  assert.equal(await h.evalJs(`${FIELD}.value`), '1.7');
  assert.deepEqual(dev.posts, [{ name: 'satcoefficient', value: '1.00' }]);
}));

if (SHOTS) for (const lang of ['en', 'el']) for (const theme of ['light', 'dark']) {
  test('screenshot ' + lang + ' ' + theme, { skip, timeout: 180000 }, () => using({ lang, theme, width: 375 }, async (h) => {
    await h.until(`document.getElementById('satTuneProgress').innerText.length > 10`, 20000);
    await h.evalJs(`document.getElementById('satTuneProgress').scrollIntoView({ block: 'center' })`);
    await h.sleep(800);
    await h.shot(path.join(SHOTS, `tune-${lang}-${theme}.png`));
  }));
}
