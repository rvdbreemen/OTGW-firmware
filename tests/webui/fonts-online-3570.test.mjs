// TASK-3570 (ADR-361): the web UI fonts load from the OTGW site, not from LittleFS. With the site reachable the
// browser uses Inter and JetBrains Mono; without internet the font requests fail and the page renders at once in the
// system fonts of --font-sans and --font-mono. The harness answers the font requests (page-harness.mjs answerFont),
// so this test needs no internet. Point OTGW_DATA_DIR at an older copy of data/ to see the first test red.
//
// Run: node --test tests/webui/fonts-online-3570.test.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { startPage, CHROME, FONT_ORIGIN } from './lib/page-harness.mjs';

const skip = !CHROME && 'no Chrome';
const FONTS = ['inter-400.woff2', 'inter-700.woff2', 'jetbrains-mono-400.woff2'].map((n) => FONT_ORIGIN + '/fonts/' + n);
const LOADED = `(async function(){ await document.fonts.ready;
  return [document.fonts.check('400 16px Inter'), document.fonts.check('700 16px Inter'), document.fonts.check('400 16px "JetBrains Mono"')]; })()`;
const STATUS = `Array.from(document.fonts).map(function (f) { return f.family.replace(/["']/g, '') + ' ' + f.weight + ' ' + f.status; }).sort()`;

test('with the OTGW site reachable the three fonts load from it', { skip }, async () => {
  const h = await startPage({ fonts: 'local' });
  try {
    assert.ok(await h.until(`!!document.querySelector('.connsum')`), 'v2.js started');
    // Render text in both families so the browser requests all three faces.
    await h.evalJs(`(function(){ var d = document.createElement('div');
      d.innerHTML = '<b style="font-family:var(--font-sans)">x</b><span style="font-family:var(--font-sans)">x</span><code style="font-family:var(--font-mono)">x</code>';
      document.body.appendChild(d); })()`);
    assert.ok(await h.until(`(function(){ return Array.from(document.fonts).length === 3 && Array.from(document.fonts).every(function (f) { return f.status === 'loaded'; }); })()`, 10000),
      'faces loaded: ' + JSON.stringify(await h.evalJs(STATUS)));
    assert.deepEqual(await h.evalJs(LOADED), [true, true, true]);
    assert.deepEqual([...new Set(h.fontRequests)].sort(), FONTS.slice().sort(), 'fonts come from the OTGW site');
    assert.deepEqual(h.exceptions, []);
  } finally { await h.close(); }
});

test('without internet the page renders in the system fonts, without delay or exceptions', { skip }, async () => {
  const h = await startPage({ fonts: 'offline' });
  try {
    const t0 = Date.now();
    assert.ok(await h.until(`!!document.querySelector('.connsum') && document.querySelector('.switcher').offsetWidth > 0`), 'UI visible');
    assert.ok(Date.now() - t0 < 10000, 'no wait on the fonts');
    await h.evalJs(`(function(){ var d = document.createElement('div');
      d.innerHTML = '<span style="font-family:var(--font-sans)">x</span><code style="font-family:var(--font-mono)">x</code>';
      document.body.appendChild(d); })()`);
    assert.ok(await h.until(`Array.from(document.fonts).some(function (f) { return f.status === 'error'; })`, 10000),
      'the font requests failed: ' + JSON.stringify(await h.evalJs(STATUS)));
    // The text is still shown: the stacks fall back to Arial/Helvetica and Courier New/Consolas.
    const fam = await h.evalJs(`getComputedStyle(document.body).fontFamily`);
    assert.match(fam, /Inter.*Arial/);
    assert.ok(await h.evalJs(`document.querySelector('.switcher').innerText.length > 0`));
    assert.ok(h.fontRequests.length > 0, 'the page asked for the fonts');
    assert.deepEqual(h.exceptions, []);
  } finally { await h.close(); }
});
