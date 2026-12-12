// TASK-3330: every page the v2 UI links to must open in the theme the user chose in the v2 UI, from the first frame.
//   Robert's white flash (2026-12-12 answer): the page that opened white from the dark UI was the update page (fixed by
//   TASK-3334) or the file explorer. The v2 UI writes the choice under the localStorage key 'otgw-theme' only; v2.html and
//   webui/update.html read 'otgw-theme' first, then the older key 'theme'. data/FSexplorer.html read only 'theme', so someone who
//   chose dark in v2 on a computer with a light system preference got a white file explorer (and the reverse).
//
// Runs the REAL pre-paint inline script cut out of v2.html, webui/update.html and data/FSexplorer.html under node with a fake
// localStorage, matchMedia and document, and checks which theme each one picks. OTGW_V2_HTML, OTGW_UPDATE_HTML and
// OTGW_FSEXPLORER_HTML point at older copies for the red run (the update page before 304d8ecb7 reads only 'theme').
//
// Not covered here (needs Chrome): the first painted frame, the CSS that the theme switches on (update-page-dark-retry-3334
// covers the update page, the file explorer CSS is fsexplorer.css) and a real phone.
//
// Run: node --test tests/webui/theme-pre-paint-3330.test.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import vm from 'node:vm';
import { fileURLToPath } from 'node:url';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const DATA = path.join(HERE, '..', '..', 'src', 'OTGW-firmware');

const PAGES = [
  { name: 'v2.html', file: process.env.OTGW_V2_HTML || path.join(DATA, 'data', 'v2.html'), dark: d => d.attr === 'dark' },
  { name: 'update.html', file: process.env.OTGW_UPDATE_HTML || path.join(DATA, 'webui', 'update.html'), dark: d => d.cls === 'dark' },
  { name: 'FSexplorer.html', file: process.env.OTGW_FSEXPLORER_HTML || path.join(DATA, 'data', 'FSexplorer.html'), dark: d => d.attr === 'dark' },
];

// The pre-paint script is the first plain <script> block of the page that reads localStorage and sets the theme on <html>.
// HTML comments are dropped first: the header comment of update.html names a <script> tag in its text.
function prePaintScript(file) {
  const html = fs.readFileSync(file, 'utf8').replace(/<!--[\s\S]*?-->/g, '');
  for (const m of html.matchAll(/<script>([\s\S]*?)<\/script>/g)) {
    if (m[1].includes('localStorage.getItem(') && m[1].includes('documentElement')) return m[1];
  }
  throw new Error('no pre-paint theme script found in ' + file);
}

// store: the localStorage content; osDark: the system preference; throws: localStorage access is denied (private mode)
function run(script, { store = {}, osDark = false, throws = false } = {}) {
  const state = { attr: null, cls: '' };
  const ctx = {
    console: { error() {} },
    localStorage: { getItem(k) { if (throws) throw new Error('denied'); return Object.prototype.hasOwnProperty.call(store, k) ? store[k] : null; } },
    window: { matchMedia: q => ({ matches: osDark && /prefers-color-scheme:\s*dark/.test(q) }) },
    document: {
      documentElement: {
        setAttribute(k, v) { if (k === 'data-theme') state.attr = v; },
        set className(v) { state.cls = v; }, get className() { return state.cls; },
      },
      body: { classList: { add() {} } },
    },
  };
  vm.runInNewContext(script, ctx);
  return state;
}

const CASES = [
  { name: 'dark chosen in v2 on a light system opens dark', opts: { store: { 'otgw-theme': 'dark' }, osDark: false }, want: true },
  { name: 'light chosen in v2 on a dark system opens light', opts: { store: { 'otgw-theme': 'light' }, osDark: true }, want: false },
  { name: 'nothing stored, dark system: dark', opts: { store: {}, osDark: true }, want: true },
  { name: 'nothing stored, light system: light', opts: { store: {}, osDark: false }, want: false },
  { name: 'older key theme=dark on a light system: dark', opts: { store: { theme: 'dark' }, osDark: false }, want: true },
  { name: 'both keys set and different: otgw-theme wins (light)', opts: { store: { 'otgw-theme': 'light', theme: 'dark' }, osDark: true }, want: false },
  { name: 'both keys set and different: otgw-theme wins (dark)', opts: { store: { 'otgw-theme': 'dark', theme: 'light' }, osDark: false }, want: true },
];

for (const page of PAGES) {
  const script = prePaintScript(page.file);
  for (const c of CASES) {
    test(page.name + ': ' + c.name, () => {
      assert.equal(page.dark(run(script, c.opts)), c.want);
    });
  }
  test(page.name + ': denied localStorage does not throw and leaves the light default', () => {
    const s = run(script, { throws: true, osDark: true });
    assert.equal(page.dark(s), false);
  });
}

test('the three pages read the same two keys in the same order (otgw-theme, then theme)', () => {
  for (const page of PAGES) {
    const script = prePaintScript(page.file);
    const a = script.indexOf("getItem('otgw-theme')"), b = script.indexOf("getItem('theme')");
    assert.ok(a >= 0 && b > a, page.name + ' reads otgw-theme first and theme second');
  }
});
