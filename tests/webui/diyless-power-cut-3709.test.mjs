// TASK-3709 (GitHub #738): a board that may not come back from a software restart (DIYLESS, board mode 4) is never
// restarted, updated or offered to from the web pages. device/info restart_needs_power_cut decides; it is read again
// at the click on Reboot, Update and Reset Wireless. Drives the REAL v2.html/v2.js and FSexplorer.html in headless
// Chrome against a fake device (synthetic data). window.alert and window.confirm are recorded, not shown.
//
// Why each case is red on the old page (read from the old code, OTGW_DATA_DIR=<older data dir> runs it):
//  - flag true: Update navigated to /update, Reboot asked "Reboot the OTGW device now?" and called /ReBoot, Reset
//    Wireless promised a reboot and called ResetWireless without powercut=1; badge, hints, Install chip and banner
//    showed the restart texts and linked to /update; the board dialog said "after a reboot".
//  - flag flips after load, device/info fails at the click, no answer: the old buttons never read device/info.
//  - flag false / field absent on another board: the old page called at once without reading device/info; the
//    assertion that device/info was read after the click fails.
//  - field absent with boardmode 4: the old page restarted the board.
//  - board dialog with value 4: the old text had no power cut.
//  - saving the board choice: the old page did not read device/info again, so the labels stayed.
//  - 409 text: the old page showed only "Reboot failed: 409" in a toast.
//  - FSexplorer: plain forms, no question and no device/info read.
//
// Run: node --test tests/webui/diyless-power-cut-3709.test.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { startPage, CHROME, sleep } from './lib/page-harness.mjs';

const skip = !CHROME && 'no Chrome';
const S = (value) => ({ value, type: 's', maxlen: 30 });
const B = (value) => ({ value, type: 'b' });
const I = (value) => ({ value, type: 'i', min: 0, max: 23 });
const REFUSAL = 'Synthetic refusal: remove the power, then switch it on again.';

const BEFORE = `(function(){
  try { localStorage.setItem('otgw.lang', 'en'); localStorage.setItem('otgw-sim-prompted', '1'); } catch (e) { }
  window.__alerts = []; window.__confirms = [];
  window.alert = function (m) { window.__alerts.push(String(m)); };
  window.confirm = function (m) { window.__confirms.push(String(m)); return true; };
})()`;
// The update-check chip without the internet (as update-chip-install-phone.test.mjs).
const CHIP = BEFORE + `;(function(){var st=window.setTimeout;window.setTimeout=function(f,ms){return st.call(window,f,ms===30000?300:ms)};
  var rf=window.fetch.bind(window);
  window.fetch=function(u,o){ if(String(u).indexOf('https://api.github.com/')===0){
    return Promise.resolve(new Response(JSON.stringify([{tag_name:'v2.0.0',prerelease:false,draft:false}]),{status:200,headers:{'content-type':'application/json'}})); }
    return rf(u,o); };})()`;

// state is read on every request, so a test can change the device after the page has loaded.
function device(state) {
  const calls = [];   // the non-API requests: /ReBoot, /ResetWireless, /update
  const info = [];    // one entry per device/info request
  const api = (method, p, search, body) => {
    if (p.endsWith('/v2/device/info')) {
      info.push(Date.now());
      if (state.fail) return { __status: 500 };
      if (state.failInfo > 0) { state.failInfo--; return { __status: 500 }; }
      const d = { hostname: 'otgw', fwversion: '2.0.0-beta.1+0000000', otcommandinterface: 'OT-Direct', module_kind: state.kind || 'flash-psram' };
      if (state.flag !== undefined) d.restart_needs_power_cut = state.flag;
      return { device: d };
    }
    if (p.endsWith('/v2/settings')) {
      if (method !== 'POST' && state.failSettings) return { __status: 500 };
      // the firmware's flag turns true once DIYLESS is stored
      if (method === 'POST' && /"boardmode"/.test(body) && /"4"/.test(body)) { state.savedAt = info.length; state.flag = true; state.failInfo = state.failAfterSave || 0; }
      return method === 'POST' ? { status: 'ok' } : {
        hostname: S('otgw'), boardmode: { value: state.boardmode ?? 0, type: 'i', min: 0, max: 4 }, wifistaticip: S(''),
        nightlyrestart: B(false), nightlyrestarthour: I(4), updatecheck: B(!!state.chip), updatecheckasked: B(true),
        updatecheckbeta: B(false), ui_onboarded: B(true),
      };
    }
    if (p.endsWith('/v2/health')) return { health: { otcommandinterface: 'OT-Direct', otgwconnected: true, wifirssi: -60 } };
    if (p.endsWith('/v2/filesystem/hash-check')) return { filesystem_check: { match: !state.mismatch, fw_hash: '0000000', fs_hash: 'aaaaaaa' } };
    if (p.endsWith('/listfiles')) return [{ usedBytes: 1, totalBytes: 2, freeBytes: 1 }];
    return undefined;
  };
  const asset = (p, q, s) => {
    if (p !== '/ReBoot' && p !== '/ResetWireless' && p !== '/update') return false;
    calls.push(q.url);
    s.writeHead(state.refuse ? 409 : 200, { 'content-type': 'text/plain' });
    s.end(state.refuse ? REFUSAL : 'ok');
    return true;
  };
  return { api, asset, calls, info };
}

async function open(state, { before = BEFORE, page } = {}) {
  const dev = device(state);
  const h = await startPage({ api: dev.api, asset: dev.asset, beforeScript: before, ...(page ? { page } : {}) });
  if (!page) {
    assert.ok(await h.until(`!!document.querySelector('.connsum')`, 40000), 'v2.js started');
    await sleep(2000);   // device/info (1.2 s after load) and the settings
  }
  return { h, dev };
}
const click = async (h, act) => {
  await h.evalJs(`document.querySelector('#adv-system [data-act="${act}"]').click()`);
  await sleep(1200);
};
const dialogs = (h) => h.evalJs(`JSON.stringify({ a: window.__alerts, c: window.__confirms })`).then((s) => JSON.parse(s));
const desc = (h) => h.evalJs(`document.querySelector('#adv-system .fs-actions p').textContent`);

test('flag true: Reboot and Update only show the instruction, the labels say so', { skip, timeout: 90000 }, async () => {
  const { h, dev } = await open({ flag: true });
  try {
    await h.until(`/flash_otgw/.test(document.querySelector('#adv-system .fs-actions p').textContent)`, 40000);   // follows the device/info answer
    const line = await desc(h);
    assert.match(line, /over USB with flash_otgw, not over Wi-Fi/);
    assert.match(line, /remove the power for 10 seconds/);
    assert.match(line, /clear Wi-Fi, then remove the power/);
    await click(h, 'reboot');
    await click(h, 'update');
    const d = await dialogs(h);
    assert.equal(d.a.length, 2, JSON.stringify(d));
    assert.match(d.a[0], /cannot restart from the web page.*Do not use the reset button\. Unplug a USB cable too\./);
    assert.match(d.a[1], /cannot be updated over Wi-Fi[\s\S]*choose the DIYLESS board again/);
    assert.deepEqual(d.c, []);
    assert.deepEqual(dev.calls, [], 'nothing was called');
    assert.deepEqual(h.exceptions, []);
  } finally { await h.close(); }
});

test('flag true: Reset Wireless asks the power-cut question and sends powercut=1', { skip, timeout: 90000 }, async () => {
  const { h, dev } = await open({ flag: true });
  try {
    await click(h, 'resetwifi');
    const d = await dialogs(h);
    assert.match(d.c[0], /CLEARS the stored Wi-Fi network[\s\S]*cannot restart from the web page/);
    assert.deepEqual(dev.calls, ['/ResetWireless?powercut=1']);
    assert.match(await h.evalJs(`document.getElementById('toast').textContent`), /Wi-Fi cleared: remove the power/);
  } finally { await h.close(); }
});

test('flag true: settings badge, hints and the board dialog speak of a power cut', { skip, timeout: 90000 }, async () => {
  const { h } = await open({ flag: true, boardmode: 4 });
  try {
    await h.evalJs(`document.querySelector('button.seg[data-page="settings"]').click()`);
    assert.ok(await h.until(`!!document.querySelector('#setRail .rail-item[data-cat="network"]')`, 40000), 'rail');
    await h.evalJs(`document.querySelector('#setRail .rail-item[data-cat="network"]').click()`);
    await sleep(300);
    assert.equal(await h.evalJs(`document.querySelector('#setCols .badge-reboot').textContent`), 'POWER OFF');
    assert.match(await h.evalJs(`document.querySelector('#setCols .cat-desc').textContent`), /remove the power for 10 seconds/);
    await h.evalJs(`document.querySelector('#setRail .rail-item[data-cat="behavior"]').click()`);
    await sleep(300);
    assert.match(await h.evalJs(`document.querySelector('.srow[data-key="nightlyrestart"]').textContent`), /No effect on this board\./);
    await h.evalJs(`document.querySelector('#setRail .rail-item[data-cat="system"]').click()`);
    await sleep(300);
    assert.match(await h.evalJs(`document.querySelector('.srow[data-key="boardmode"]').textContent`), /then remove the power for 10 seconds/);
    // leaving DIYLESS needs the power cut too
    await h.evalJs(`(function(){ var s = document.querySelector('.srow[data-key="boardmode"] select'); s.value = '0'; s.dispatchEvent(new Event('change')); })()`);
    assert.match((await dialogs(h)).c[0], /takes effect after a power cut/);
    assert.deepEqual(h.exceptions, []);
  } finally { await h.close(); }
});

test('flag still false, DIYLESS being chosen: the board dialog uses the chosen value', { skip, timeout: 90000 }, async () => {
  const { h } = await open({ flag: false });
  try {
    await h.evalJs(`document.querySelector('button.seg[data-page="settings"]').click()`);
    assert.ok(await h.until(`!!document.querySelector('.srow[data-key="boardmode"] select')`, 40000), 'board row');
    const choose = (v) => h.evalJs(`(function(){ var s = document.querySelector('.srow[data-key="boardmode"] select'); s.value = '${v}'; s.dispatchEvent(new Event('change')); })()`);
    await choose(1);
    await choose(4);
    const d = await dialogs(h);
    assert.match(d.c[0], /takes effect after a reboot/);
    assert.match(d.c[1], /takes effect after a power cut/);
  } finally { await h.close(); }
});

test('saving the board choice reads device/info again', { skip, timeout: 90000 }, async () => {
  const state = { flag: false };
  const { h, dev } = await open(state);
  try {
    await h.evalJs(`document.querySelector('button.seg[data-page="settings"]').click()`);
    assert.ok(await h.until(`!!document.querySelector('.srow[data-key="boardmode"] select')`, 40000), 'board row');
    await h.evalJs(`(function(){ var s = document.querySelector('.srow[data-key="boardmode"] select'); s.value = '4'; s.dispatchEvent(new Event('change')); })()`);
    await h.evalJs(`document.getElementById('btnSave').click()`);
    await sleep(2000);
    assert.ok(state.savedAt !== undefined, 'the board choice was posted');
    assert.ok(dev.info.length > state.savedAt, 'device/info read after the save');
    assert.match(await desc(h), /remove the power for 10 seconds/);
  } finally { await h.close(); }
});

test('flag true: the Install chip and the mismatch banner give the USB route, without a link', { skip, timeout: 90000 }, async () => {
  const { h } = await open({ flag: true, chip: true, mismatch: true }, { before: CHIP });
  try {
    assert.ok(await h.until(`!!document.getElementById('hdrUpdInstall')`, 20000), 'chip');
    assert.ok(await h.until(`!document.getElementById('fsMismatch').hidden`, 20000), 'banner');
    const r = JSON.parse(await h.evalJs(`JSON.stringify({ chip: document.getElementById('hdrUpdInstall').textContent,
      chipHref: document.getElementById('hdrUpdInstall').getAttribute('href'),
      banner: document.getElementById('fsMismatch').textContent, link: !!document.querySelector('#fsMismatch a') })`));
    assert.equal(r.chip, 'Update over USB with flash_otgw');
    assert.equal(r.chipHref, null);
    assert.match(r.banner, /Repair them over USB with flash_otgw\..*clears the settings and the board choice\./);
    assert.equal(r.link, false);
  } finally { await h.close(); }
});

for (const [name, state] of [['flag false', { flag: false }], ['field absent, boardmode 0', {}],
  ['field absent, boardmode 4 on a module without DIYLESS', { boardmode: 4, kind: 'flash' }]]) {
  test(`${name}: today's behaviour, after a fresh device/info read`, { skip, timeout: 90000 }, async () => {
    const { h, dev } = await open(state);
    try {
      assert.match(await desc(h), /restart the device/);
      let n = dev.info.length;
      await click(h, 'reboot');
      assert.ok(dev.info.length > n, 'device/info read at the click');
      n = dev.info.length;
      await click(h, 'resetwifi');
      assert.ok(dev.info.length > n, 'device/info read at the click');
      const d = await dialogs(h);
      assert.match(d.c[0], /Reboot the OTGW device now\?/);
      assert.match(d.c[1], /reboots the device into AP-mode setup/);
      assert.deepEqual(dev.calls, ['/ReBoot', '/ResetWireless']);
      await click(h, 'update');
      assert.equal(dev.calls[2], '/update');
    } finally { await h.close(); }
  });
}

test('field absent, boardmode 4 (older firmware): no button calls anything', { skip, timeout: 90000 }, async () => {
  const { h, dev } = await open({ boardmode: 4 });
  try {
    await click(h, 'reboot');
    await click(h, 'update');
    await click(h, 'resetwifi');
    const d = await dialogs(h);
    assert.equal(d.a.length, 3, JSON.stringify(d));
    assert.match(d.a[2], /cannot restart from the web page/, 'older firmware would restart after a Wi-Fi reset');
    assert.deepEqual(d.c, []);
    assert.deepEqual(dev.calls, []);
  } finally { await h.close(); }
});

test('the flag turns true after the page loaded: the click reads it, not the cache', { skip, timeout: 90000 }, async () => {
  const state = { flag: false };
  const { h, dev } = await open(state);
  try {
    state.flag = true;
    await click(h, 'reboot');
    assert.match((await dialogs(h)).a[0], /cannot restart from the web page/);
    assert.deepEqual(dev.calls, []);
    assert.match(await desc(h), /remove the power for 10 seconds/);
  } finally { await h.close(); }
});

test('device/info fails at the click: says so and calls nothing, an older answer does not count', { skip, timeout: 90000 }, async () => {
  const state = { flag: false };
  const { h, dev } = await open(state);
  try {
    state.fail = true;
    for (const act of ['reboot', 'update', 'resetwifi']) await click(h, act);
    const d = await dialogs(h);
    assert.deepEqual(d.a, Array(3).fill('The gateway has not answered yet. Try again in a moment.'));
    assert.deepEqual(d.c, []);
    assert.deepEqual(dev.calls, []);
  } finally { await h.close(); }
});

test('a 409 from /ReBoot shows the plain text of the firmware', { skip, timeout: 90000 }, async () => {
  const { h, dev } = await open({ flag: false, refuse: true });
  try {
    await click(h, 'reboot');
    assert.deepEqual(dev.calls, ['/ReBoot']);
    assert.deepEqual((await dialogs(h)).a, [REFUSAL]);
  } finally { await h.close(); }
});

test('field absent, boardmode 4 stored after the page loaded (older firmware): the click reads the settings again', { skip, timeout: 90000 }, async () => {
  const state = {};
  const { h, dev } = await open(state);
  try {
    state.boardmode = 4;
    await click(h, 'reboot');
    await click(h, 'resetwifi');
    const d = await dialogs(h);
    assert.equal(d.a.length, 2, JSON.stringify(d));
    for (const a of d.a) assert.match(a, /cannot restart from the web page/);
    assert.deepEqual(d.c, []);
    assert.deepEqual(dev.calls, []);
  } finally { await h.close(); }
});

test('field absent and the settings read fails at the click: says so and calls nothing', { skip, timeout: 90000 }, async () => {
  const state = {};
  const { h, dev } = await open(state);
  try {
    state.failSettings = true;
    for (const act of ['reboot', 'update', 'resetwifi']) await click(h, act);
    const d = await dialogs(h);
    assert.deepEqual(d.a, Array(3).fill('The gateway has not answered yet. Try again in a moment.'));
    assert.deepEqual(d.c, []);
    assert.deepEqual(dev.calls, []);
  } finally { await h.close(); }
});

// One page per link: the first click re-renders both as plain text.
for (const [name, link] of [['Install chip', '#hdrUpdInstall'], ['mismatch banner link', '#fsMismatch a']]) {
  test(`the flag turns true after the page loaded: the ${name} reads it and does not open /update`, { skip, timeout: 90000 }, async () => {
    const state = { flag: false, chip: true, mismatch: true };
    const { h, dev } = await open(state, { before: CHIP });
    try {
      assert.ok(await h.until(`!!document.querySelector('${link}')`, 20000), name);
      state.flag = true;
      await h.evalJs(`document.querySelector('${link}').click()`);
      await sleep(1200);
      assert.match((await dialogs(h)).a[0], /cannot be updated over Wi-Fi/);
      assert.deepEqual(dev.calls, []);
    } finally { await h.close(); }
  });
}

test('a 409 from ResetWireless shows the plain text and does not report Wi-Fi as cleared', { skip, timeout: 90000 }, async () => {
  const { h, dev } = await open({ flag: true, refuse: true });
  try {
    await click(h, 'resetwifi');
    assert.deepEqual(dev.calls, ['/ResetWireless?powercut=1']);
    assert.deepEqual((await dialogs(h)).a, [REFUSAL]);
    assert.doesNotMatch(await h.evalJs(`document.getElementById('toast').textContent`), /Wi-Fi cleared/);
  } finally { await h.close(); }
});

test('device/info fails right after the board choice is saved: it is asked again', { skip, timeout: 90000 }, async () => {
  const state = { flag: false, failAfterSave: 1 };
  const { h } = await open(state);
  try {
    await h.evalJs(`document.querySelector('button.seg[data-page="settings"]').click()`);
    assert.ok(await h.until(`!!document.querySelector('.srow[data-key="boardmode"] select')`, 40000), 'board row');
    await h.evalJs(`(function(){ var s = document.querySelector('.srow[data-key="boardmode"] select'); s.value = '4'; s.dispatchEvent(new Event('change')); })()`);
    await h.evalJs(`document.getElementById('btnSave').click()`);
    assert.ok(await h.until(`/remove the power for 10 seconds/.test(document.querySelector('#adv-system .fs-actions p').textContent)`, 15000), 'labels follow');
  } finally { await h.close(); }
});

const fsClick = async (h, value) => {
  await h.evalJs(`document.querySelector('.fs-action-card input[value="${value}"]').click()`);
  await sleep(1500);
};
const fsOpen = async (state) => {
  const r = await open(state, { page: '/FSexplorer.html' });
  await sleep(800);
  return r;
};

test('FSexplorer, flag true: Update and ReBoot show the instruction, Reset Wireless asks and sends powercut=1', { skip, timeout: 90000 }, async () => {
  const { h, dev } = await fsOpen({ flag: true });
  try {
    await fsClick(h, 'Update Firmware');
    await fsClick(h, 'ReBoot');
    let d = await dialogs(h);
    assert.match(d.a[0], /cannot be updated over Wi-Fi/);
    assert.match(d.a[1], /cannot restart from the web page/);
    assert.deepEqual(dev.calls, []);
    await h.evalJs(`sessionStorage.setItem('q', ''); window.confirm = function (m) { sessionStorage.setItem('q', m); return true; };`);
    await fsClick(h, 'Reset Wireless');
    assert.match(await h.evalJs(`sessionStorage.getItem('q')`), /CLEARS the stored Wi-Fi network/);
    assert.equal(dev.calls.length, 1);
    assert.match(dev.calls[0], /^\/ResetWireless\?.*powercut=1/);
  } finally { await h.close(); }
});

test('FSexplorer, field absent with boardmode 4 and a failing device/info: nothing is called', { skip, timeout: 90000 }, async () => {
  const state = { boardmode: 4 };
  const { h, dev } = await fsOpen(state);
  try {
    for (const v of ['Update Firmware', 'ReBoot', 'Reset Wireless']) await fsClick(h, v);
    state.fail = true;
    await fsClick(h, 'ReBoot');
    const d = await dialogs(h);
    assert.equal(d.a.length, 4, JSON.stringify(d));
    assert.match(d.a[3], /has not answered yet/);
    assert.deepEqual(d.c, []);
    assert.deepEqual(dev.calls, []);
  } finally { await h.close(); }
});

test('FSexplorer, flag false: Reset Wireless asks the normal question (TASK-3840) and submits without powercut', { skip, timeout: 90000 }, async () => {
  const { h, dev } = await fsOpen({ flag: false });
  try {
    await h.evalJs(`sessionStorage.setItem('q', '[]'); window.__yes = false; window.confirm = function (m) { sessionStorage.setItem('q', JSON.stringify(JSON.parse(sessionStorage.getItem('q')).concat(m))); return window.__yes; };`);
    const asked = async () => JSON.parse(await h.evalJs(`sessionStorage.getItem('q')`));
    await fsClick(h, 'Reset Wireless');
    assert.equal((await asked()).length, 1, 'one question'); assert.deepEqual(dev.calls, [], 'Cancel sends nothing');
    await h.evalJs(`window.__yes = true`);
    await fsClick(h, 'Reset Wireless');
    assert.equal((await asked()).length, 2, 'one question per click'); assert.match((await asked())[1], /reboots the device into AP-mode setup/);
    assert.ok(dev.info.length > 0, 'device/info read at the click');
    assert.equal(dev.calls.length, 1);
    assert.match(dev.calls[0], /^\/ResetWireless/);
    assert.doesNotMatch(dev.calls[0], /powercut/);
  } finally { await h.close(); }
});
