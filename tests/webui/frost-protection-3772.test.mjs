// TASK-3772: frost protection on the page. Home shows a banner only while it is on; the SAT page shows the same text, a quiet line when the
// gateway has no usable room temperature, and one row in the Technical view.
// The real page in a real browser against a simulated gateway. NOT covered: the firmware that fills the three fields.
// OTGW_DATA_DIR=<dir> runs it against another tree (old-vs-fix); OTGW_SHOT_DIR=<dir> saves screenshots at 375 and 1280 px (synthetic data).
// Run: node --test tests/webui/frost-protection-3772.test.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { startPage, CHROME } from './lib/page-harness.mjs';

const PACKS = path.join(path.dirname(fileURLToPath(import.meta.url)), '..', '..', 'i18n');

const skip = !CHROME && 'no Chrome';
const SAT_OFF = { enabled: false, active: false, target_temp: 20, room_temp: 19.4, room_temp_source: 'thermostat' };
const frost = (state, temp = null, src = 'none') => Object.assign({}, SAT_OFF, { frost_guard_state: state, frost_guard_room_temp: temp, frost_guard_room_temp_source: src });
const INFO = { device: { hostname: 'otgw', otdirectavailable: false, otcommandinterface: 'PIC', fwversion: '2.0.0-beta.720+synthetic' } };   // the version picks the folder of a remote pack (Italian)
const ON = frost('active', 5.8, 'ble');
const LOST = frost('active_no_room_temp');
const NONE = frost('no_room_temp');

const shown = (id) => `(function () { var e = document.getElementById('${id}'); return e && e.offsetParent !== null ? e.textContent : null; })()`;
const HOME = shown('homeFrost'), SAT = shown('satFrost');
const ROW = `(function () { var r = Array.from(document.querySelectorAll('#satSmartKv .kv-row')).find((x) => x.firstChild.textContent === 'Frost protection'); return r ? r.lastChild.textContent : null; })()`;

async function open(sat, opts = {}) {
  const ref = { sat };
  const h = await startPage(Object.assign({ api: (m, p) => (p.endsWith('/v2/sat/status') ? ref.sat : p.endsWith('/v2/device/info') ? INFO : undefined) }, opts));
  return { h, ref };
}
const toSat = (h) => h.evalJs(`document.querySelector('.seg[data-page="sat"]').click()`);
const answered = (h) => h.until(`document.querySelectorAll('#satSmartKv .kv-row').length > 0`, 12000);

test('Home shows the banner while it is on, in all three views, with the values of the guard', { skip }, async () => {
  const { h } = await open(ON);
  try {
    assert.ok(await h.until(`!!${HOME}`, 12000));
    for (const v of ['a', 'b', 'c']) {
      await h.evalJs(`document.querySelector('.vp-item[data-design="${v}"]').click()`);
      assert.equal(await h.evalJs(HOME), '❄ Frost protection is on. The room is 5.8 °C (BLE sensor). The gateway asks the boiler for heat until the room is 7 °C.', v);
    }
    assert.equal(await h.evalJs(`document.getElementById('homeFrostSay').textContent`), 'Frost protection is on.', 'only the first sentence is announced');
  } finally { await h.close(); }
});

test('with SAT on it shows too, and without a temperature or source it names none', { skip }, async () => {
  for (const part of [{ frost_guard_room_temp: null }, { frost_guard_room_temp_source: 'none' }, { frost_guard_room_temp: 'x' }]) {
    const { h } = await open(Object.assign({}, ON, { enabled: true, active: true }, part));
    try {
      assert.ok(await h.until(`!!${HOME}`, 12000));
      assert.equal(await h.evalJs(HOME), '❄ Frost protection is on. The gateway asks the boiler for heat until the room is 7 °C.');
    } finally { await h.close(); }
  }
});

test('a missing room temperature while it is on is a warning on both pages', { skip }, async () => {
  const { h } = await open(LOST);
  try {
    assert.ok(await h.until(`!!${HOME}`, 12000));
    assert.match(await h.evalJs(HOME), /^⚠ Frost protection is on, but the room temperature is missing\. It stops at most 6 hours after the last reading\./);
    await toSat(h);
    assert.ok(await h.until(`!!${SAT}`, 12000));
    assert.match(await h.evalJs(SAT), /^⚠ Frost protection is on, but the room temperature is missing\./);
    assert.equal(await h.evalJs(`document.getElementById('satFrost').className`), 'pic-banner warn');
    assert.equal(await h.evalJs(ROW), 'On, no room temperature');
  } finally { await h.close(); }
});

test('no usable room temperature is one quiet line on the SAT page, not a message and not on Home', { skip }, async () => {
  const { h } = await open(NONE);
  try {
    await toSat(h);
    assert.ok(await h.until(`!!${SAT}`, 12000));
    assert.match(await h.evalJs(SAT), /^The gateway gives no frost protection now: it has no room temperature that it can use\./);
    assert.equal(await h.evalJs(`document.getElementById('satFrost').className`), 'sat-hint');
    assert.equal(await h.evalJs(`document.getElementById('satFrostSay').textContent`), '');
    assert.equal(await h.evalJs(`document.getElementById('satMsgs').hidden && document.getElementById('satMsgBtn').hidden`), true);
    assert.equal(await h.evalJs(`document.getElementById('homeFrost').hidden`), true);
  } finally { await h.close(); }
});

test('the Technical view names each state; the other states show no text', { skip }, async () => {
  const { h, ref } = await open(ON);
  try {
    await toSat(h);
    assert.ok(await answered(h));
    for (const [sat, row] of [[ON, 'On, room 5.8 °C'], [frost('ready', 18.2, 'external'), 'Ready, room 18.2 °C'], [NONE, 'No room temperature'], [frost('off', 18.2, 'external'), 'Not active now']]) {
      ref.sat = sat;
      assert.ok(await h.until(`${ROW} === ${JSON.stringify(row)}`, 12000), row);
      if (sat.frost_guard_state === 'ready' || sat.frost_guard_state === 'off') assert.equal(await h.evalJs(SAT), null, row);
    }
  } finally { await h.close(); }
});

test('older firmware and an unknown state show nothing', { skip }, async () => {
  for (const sat of [SAT_OFF, frost('something_new', 5, 'ble')]) {
    const { h } = await open(sat);
    try {
      await toSat(h);
      assert.ok(await answered(h));
      assert.deepEqual([await h.evalJs(SAT), await h.evalJs(ROW), await h.evalJs(`document.getElementById('homeFrost').hidden`)], [null, null, true]);
    } finally { await h.close(); }
  }
});

test('a change of 0.1 °C is not announced again, and an old answer takes the banner away', { skip }, async () => {
  // The first repeated request for the SAT status comes 37.5 s plus a random 0 to 15 s after the page opens (TAB_PHASE_MS in v2.js).
  // With a high number it came after the wait of 45 s below, so the number is fixed here. OTGW_PHASE=0.999 shows that case.
  const { h, ref } = await open(ON, { beforeScript: `Math.random = function () { return ${Number(process.env.OTGW_PHASE) || 0}; };` });
  try {
    await toSat(h);
    assert.ok(await h.until(`!!${SAT}`, 12000));
    await h.evalJs(`window.__said = 0; new MutationObserver(function () { window.__said++; }).observe(document.getElementById('satFrostSay'), { childList: true, characterData: true, subtree: true })`);
    ref.sat = frost('active', 5.9, 'ble');
    assert.ok(await h.until(`(${SAT} || '').indexOf('5.9 °C') > 0`, 12000));
    assert.equal(await h.evalJs('window.__said'), 0);
    await h.evalJs(`document.querySelector('.seg[data-page="home"]').click()`);
    assert.ok(await h.until(`!!${HOME}`, 12000));
    ref.sat = null;                                                        // the gateway no longer answers this request with a status
    await h.evalJs(`(function () { var real = Date.now; Date.now = function () { return real() + 151000; }; })()`);
    assert.ok(await h.until(`document.getElementById('homeFrost').hidden`, 45000), 'gone at the next poll');
  } finally { await h.close(); }
});

// The three long texts in every language on a phone and on a desktop: complete, inside the page, no sideways scroll.
const asset = (p, q, s) => {
  const m = p.match(/^\/i18n\/([a-z]+)\.json$/);
  if (!m || !fs.existsSync(path.join(PACKS, m[1] + '.json'))) return false;
  s.writeHead(200, { 'content-type': 'application/json' }); s.end(fs.readFileSync(path.join(PACKS, m[1] + '.json'))); return true;
};
// Italian is a remote pack (GitHub Pages): that one URL is answered with the file of the tree.
const REMOTE_IT = `;(function(){var real=window.fetch,pack=${JSON.stringify(fs.readFileSync(path.join(PACKS, 'it.json'), 'utf8'))};window.fetch=function(u,i){var s=String(u&&u.url||u);if(/github\\.io\\/.*it\\.json/.test(s))return Promise.resolve(new Response(pack,{status:200}));if(/github\\.io/.test(s))return Promise.resolve(new Response('{}',{status:200}));return real(u,i);};})();`;
const FITS = (id) => `(function () { var r = document.getElementById('${id}').getBoundingClientRect(); return r.left >= 0 && r.right <= window.innerWidth + 1 && document.documentElement.scrollWidth <= window.innerWidth + 1; })()`;
const shotDir = process.env.OTGW_SHOT_DIR;

for (const lang of ['en', 'nl', 'de', 'el', 'it']) {
  for (const width of [375, 1280]) {
    test(`${lang} ${width}px: the texts are in the language and fit`, { skip, timeout: 120000 }, async () => {
      const tools = lang === 'en' ? null : JSON.parse(fs.readFileSync(path.join(PACKS, lang + '.json'), 'utf8')).tools;
      // a remote pack gets typographic apostrophes (i18nSafeRemotePack, TASK-3566)
      const starts = (key, en) => (tools ? (lang === 'it' ? tools[key].replace(/'/g, '\u2019') : tools[key]) : en);
      const { h, ref } = await open(ON, { asset, width, height: 900,
        beforeScript: `try{localStorage.setItem('otgw.lang','${lang}')}catch(e){}` + (lang === 'it' ? REMOTE_IT : '') });
      const has = async (expr, text) => assert.ok(await h.until(`(${expr} || '').indexOf(${JSON.stringify(text)}) >= 0`, 40000), text);
      try {
        await has(HOME, starts('frost_on', 'Frost protection is on.'));
        await has(HOME, '5.8 °C');
        assert.equal(await h.evalJs(FITS('homeFrost')), true, 'Home');
        if (shotDir) await h.shot(path.join(shotDir, `frost-home-${lang}-${width}.png`));
        await toSat(h);
        for (const [sat, key, en] of [[LOST, 'frost_lost_more', 'It stops at most 6 hours after the last reading.'], [NONE, 'frost_none', 'The gateway gives no frost protection now']]) {
          ref.sat = sat;
          await has(SAT, starts(key, en));
          assert.equal(await h.evalJs(FITS('satFrost')), true, key);
          if (shotDir) await h.shot(path.join(shotDir, `${key}-${lang}-${width}.png`));
        }
        assert.deepEqual(h.exceptions, []);
      } finally { await h.close(); }
    });
  }
}

// TASK-3910: the look of the message on the SAT page, as on Home: room above it, and only the first sentence is bold.
const LOOK = `(function () {
  var e = document.getElementById('satFrost'), p = e.previousElementSibling;
  while (p && (p.offsetParent === null || p.classList.contains('sr-only'))) p = p.previousElementSibling;
  return { gap: p ? Math.round(e.getBoundingClientRect().top - p.getBoundingClientRect().bottom) : null,
    bold: Array.from(e.querySelectorAll('b')).map((x) => [x.textContent, +getComputedStyle(x).fontWeight >= 700]), rest: +getComputedStyle(e).fontWeight };
})()`;
for (const [lang, theme, width] of [['en', 'light', 375], ['en', 'light', 1280], ['en', 'dark', 375], ['en', 'dark', 1280],
  ['nl', 'light', 375], ['de', 'light', 375], ['el', 'light', 375], ['it', 'light', 375]]) {
  test(`look on the SAT page, ${lang} ${theme} ${width}px: room above the message and only its first sentence is bold`, { skip, timeout: 120000 }, async () => {
    const tools = lang === 'en' ? { frost_on: 'Frost protection is on.', frost_lost: 'Frost protection is on, but the room temperature is missing.' }
      : JSON.parse(fs.readFileSync(path.join(PACKS, lang + '.json'), 'utf8')).tools;
    const { h, ref } = await open(ON, { asset, width, height: 900,
      beforeScript: `try{localStorage.setItem('otgw.lang','${lang}');localStorage.setItem('otgw-theme','${theme}')}catch(e){}` + (lang === 'it' ? REMOTE_IT : '') });
    try {
      await toSat(h);
      assert.equal(await h.evalJs(`document.documentElement.getAttribute('data-theme')`), theme);
      for (const [sat, key, icon] of [[ON, 'frost_on', '❄ '], [LOST, 'frost_lost', '⚠ ']]) {
        ref.sat = sat;
        const first = icon + (lang === 'it' ? tools[key].replace(/'/g, '\u2019') : tools[key]);
        assert.ok(await h.until(`(${SAT} || '').indexOf(${JSON.stringify(first)}) === 0`, 40000), first);
        if (shotDir) { await h.evalJs(`document.getElementById('satFrost').scrollIntoView({ block: 'center' })`); await h.shot(path.join(shotDir, `look-${key}-${lang}-${theme}-${width}.png`)); }
        const look = await h.evalJs(LOOK);
        assert.deepEqual(look.bold, [[first, true]]);
        assert.equal(look.rest, 400, `${key}: the rest is not bold`);
        assert.ok(look.gap >= 8 && look.gap <= 12, `${key}: ${look.gap} px above the message`);
      }
    } finally { await h.close(); }
  });
}
