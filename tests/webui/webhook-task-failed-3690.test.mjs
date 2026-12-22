// TASK-3690: one background sender does the webhook and the SAT weather fetch. A board without PSRAM starts it only when
// needed, and device/info webhook_task_failed says the last start failed for lack of memory. The page shows a notice while
// that is true and weather or webhook is on. It adds no request and no polling: it reads the device/info answers the page
// fetches anyway (start, a WebSocket reconnect, Monitor > Connection, the Advanced tabs, ...).
//
// Red before the change (OTGW_DATA_DIR at a copy of the old data/): the old page has no #workerFail, so every case that
// calls notice() fails on "the page has the notice", the hidden cases too (without that check they would pass on nothing).
// The last case is the exception: it guards the request count, so it is green on old and new alike. It asserts the
// old page's numbers; OTGW_BASE_REF=<commit before the change> also runs the old page and compares.
//
// Run: node --test tests/webui/webhook-task-failed-3690.test.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { spawnSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import { startPage, CHROME, sleep } from './lib/page-harness.mjs';

const skip = !CHROME && 'no Chrome';
const ROOT = path.join(path.dirname(fileURLToPath(import.meta.url)), '..', '..');
const CACHE_MS = 8500;   // withDeviceInfo reuses an answer for 8 s

// st is read at every request, so a test changes the device by changing st. field: true | false | undefined (absent).
function fakeDevice(st) {
  let n = 0;
  const api = (method, p) => {
    if (p.endsWith('/v2/device/info')) {
      n++;
      if (st.refuse) return { __status: 503 };
      const device = { hostname: 'otgw-bench', fwversion: '2.0.0-beta.1', ipaddress: '192.0.2.10', otcommandinterface: 'OT-Direct' };
      if (st.field !== undefined) device.webhook_task_failed = st.field;
      return { device };
    }
    if (p.endsWith('/v2/settings')) {
      return { settings: { webhookenable: { value: st.webhook, type: 'b' }, satweatherenable: { value: st.weather, type: 'b' },
        ntptimezone: { value: 'Europe/Amsterdam', type: 's' }, ui_onboarded: { value: true, type: 'b' } } };
    }
    return undefined;
  };
  return { api, count: () => n };
}

// The 12 s simulation offer asks device/info too; switched off so the counts are the start and the clicks only.
const BEFORE = `try { localStorage.setItem('otgw-sim-prompted', '1'); } catch (e) { }`;

async function open(st, opts = {}) {
  const dev = fakeDevice(st);
  const h = await startPage({ api: dev.api, beforeScript: BEFORE, ...opts });
  return { h, dev };
}
// The header chip is filled by the first successful device/info: from then on the page has seen the field.
async function ready(h) {
  assert.ok(await h.until(`document.getElementById('hdrHost').textContent.indexOf('otgw-bench') >= 0`, 40000), 'device/info read');
  await sleep(700);   // settings have landed too
}
const VISIBLE = `(function () { var b = document.getElementById('workerFail'); return !!b && getComputedStyle(b).display !== 'none' && b.getClientRects().length > 0; })()`;
async function notice(h) {
  assert.equal(await h.evalJs(`!!document.getElementById('workerFail')`), true, 'the page has the notice');
  return h.evalJs(VISIBLE);
}
// One more device/info through the page's own path: Advanced > Debug Information, after the 8 s cache.
async function refetch(h, dev) {
  await sleep(CACHE_MS);
  const before = dev.count();
  await h.evalJs(`document.querySelector('[data-page="advanced"]').click()`);
  await h.evalJs(`document.querySelector('#advTabs .subtab[data-adv="debug"]').click()`);
  for (let i = 0; i < 100 && dev.count() === before; i++) await sleep(100);
  assert.ok(dev.count() > before, 'the page asked device/info');
  await sleep(3000);   // the answer is in, also after the retries of a refused call
}

for (const [name, st, expected] of [
  ['field true, webhook on: shown', { field: true, webhook: true, weather: false }, true],
  ['field true, weather on: shown', { field: true, webhook: false, weather: true }, true],
  ['field false, both off: hidden', { field: false, webhook: false, weather: false }, false],
  ['field false: hidden', { field: false, webhook: true, weather: true }, false],
  ['field absent (older firmware): hidden', { webhook: true, weather: true }, false],
]) {
  test(name, { skip }, async () => {
    const { h } = await open({ ...st });
    try {
      await ready(h);
      assert.equal(await notice(h), expected);
      if (expected) assert.match(await h.evalJs(`document.getElementById('workerFail').textContent`), /Weather and webhook could not start/);
      assert.deepEqual(h.exceptions, []);
    } finally { await h.close(); }
  });
}

test('true, then false in a later device/info: the notice goes away', { skip }, async () => {
  const st = { field: true, webhook: true, weather: false };
  const { h, dev } = await open(st);
  try {
    await ready(h);
    assert.equal(await notice(h), true);
    st.field = false;
    await refetch(h, dev);
    assert.equal(await notice(h), false);
  } finally { await h.close(); }
});

test('a refused device/info keeps the notice', { skip }, async () => {
  const st = { field: true, webhook: true, weather: false };
  const { h, dev } = await open(st);
  try {
    await ready(h);
    assert.equal(await notice(h), true);
    st.field = false;   // must not be learned from a refused call
    st.refuse = true;
    await refetch(h, dev);
    assert.equal(await notice(h), true);
  } finally { await h.close(); }
});

test('both switched off and the settings reloaded: hidden without a new device/info', { skip }, async () => {
  const st = { field: true, webhook: true, weather: false };
  const { h, dev } = await open(st);
  try {
    await ready(h);
    assert.equal(await notice(h), true);
    const before = dev.count();
    st.webhook = false;
    await sleep(CACHE_MS);   // past the cache: a device/info asked for from here on would be counted
    await h.evalJs(`document.querySelector('button.seg[data-page="settings"]').click()`);
    assert.ok(await h.until(`!(${VISIBLE})`, 10000), 'hidden once the settings say both are off');
    await sleep(1000);
    assert.equal(dev.count(), before);
  } finally { await h.close(); }
});

// Switched on elsewhere (another browser, MQTT): the settings in this page are older than the device/info answer.
test('a newer device/info true shows the notice over older both-off settings, also after a redraw', { skip }, async () => {
  const st = { field: false, webhook: false, weather: false };
  const { h, dev } = await open(st);
  try {
    await ready(h);
    await h.evalJs(`document.querySelector('button.seg[data-page="settings"]').click()`);
    assert.ok(await h.until(`!!document.querySelector('#setCols .srow')`, 10000), 'settings loaded');
    st.field = true;
    await refetch(h, dev);
    assert.equal(await notice(h), true);
    await h.evalJs(`document.getElementById('setSearch').dispatchEvent(new Event('input', { bubbles: true }))`);
    assert.equal(await notice(h), true, 'a redraw from the old settings keeps it');
    // Saving an unrelated setting does not reload the other values, so it must not hide the notice either.
    await h.evalJs(`document.querySelector('#setRail [data-cat="ntp"]').click()`);
    await h.evalJs(`var i = document.querySelector('#setCols .srow[data-key="ntptimezone"] input'); i.value = 'Europe/Brussels';
      i.dispatchEvent(new Event('input', { bubbles: true })); i.dispatchEvent(new Event('change', { bubbles: true })); 1`);
    await h.evalJs(`document.getElementById('btnSave').click()`);
    for (let i = 0; i < 100 && !h.log.some((l) => l.startsWith('POST /api/v2/settings')); i++) await sleep(100);
    assert.ok(h.log.some((l) => l.startsWith('POST /api/v2/settings')), 'the setting was saved');
    await sleep(700);
    assert.equal(await notice(h), true, 'an unrelated save keeps it');
  } finally { await h.close(); }
});

// The device serves the packs next to the page; here the pack comes from the repo's i18n/.
const nlPack = (p, q, s) => {
  if (p !== '/i18n/nl.json') return false;
  s.writeHead(200, { 'content-type': 'application/json' });
  s.end(fs.readFileSync(path.join(ROOT, 'i18n', 'nl.json')));
  return true;
};

test('a language switch translates the visible notice', { skip }, async () => {
  const { h } = await open({ field: true, webhook: true, weather: false }, { asset: nlPack });
  try {
    await ready(h);
    assert.equal(await notice(h), true);
    await h.evalJs(`document.querySelector('#langMenu li a[data-lang="nl"]').click()`);
    assert.ok(await h.until(`document.getElementById('workerFail').textContent.indexOf('Weer en webhook konden niet starten') >= 0`, 10000), 'Dutch text');
    assert.equal(await notice(h), true);
  } finally { await h.close(); }
});

// The old page, served from git.
function oldAssets(ref) {
  const files = {};
  for (const [name, type] of [['v2.html', 'text/html'], ['v2.js', 'text/javascript']]) {
    const r = spawnSync('git', ['-C', ROOT, 'show', `${ref}:src/OTGW-firmware/data/${name}`], { maxBuffer: 32 * 1024 * 1024 });
    if (r.status !== 0) return null;
    files['/' + name] = { type, body: r.stdout };
  }
  return (p, q, s) => {
    if (!files[p]) return false;
    s.writeHead(200, { 'content-type': files[p].type });
    s.end(files[p].body);
    return true;
  };
}

test('no extra device/info request compared with the old page', { skip }, async () => {
  const run = async (asset) => {
    const { h, dev } = await open({ field: true, webhook: true, weather: true }, { asset });
    try {
      await ready(h);
      await sleep(15000);   // nothing polls device/info
      const idle = dev.count();
      await refetch(h, dev);
      return [idle, dev.count()];
    } finally { await h.close(); }
  };
  const now = await run(undefined);
  assert.deepEqual(now, [1, 2], 'one device/info at start, none while idle, one for the Advanced visit');
  if (!process.env.OTGW_BASE_REF) return;
  const asset = oldAssets(process.env.OTGW_BASE_REF);
  assert.ok(asset, 'OTGW_BASE_REF readable with git show');
  assert.deepEqual(await run(asset), now);
});
