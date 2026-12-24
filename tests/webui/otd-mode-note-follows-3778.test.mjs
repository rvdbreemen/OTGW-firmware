// TASK-3778: the OT-Direct mode row of the settings page says "Running now: Master", with a button to switch to the stored mode.
// After the switch the open page kept that line until it was loaded again (seen on the bench with beta.774): setOtdMode() got the
// new mode at every refresh (15 s), but it redrew only the connection map and strip.
//
// Drives the REAL v2.html/v2.js in headless Chrome against a fake device and waits for the page's own refresh.
// OTGW_DATA_DIR=<older data dir> shows it red. OTGW_SHOT_DIR=<dir> saves a screenshot before and after the switch.
//
// Run: node --test --test-force-exit tests/webui/otd-mode-note-follows-3778.test.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { startPage, CHROME, sleep } from './lib/page-harness.mjs';

const skip = !CHROME && 'no Chrome';
const REFRESH_MS = 35000;   // a refresh comes every 15 s, but the first one 15 s plus a random 0 to 15 s after the start (TAB_PHASE_MS in v2.js)

function fakeDevice() {
  const dev = { mode: 'master', reads: 0 };
  dev.api = (method, p) => {
    if (p.endsWith('/v2/settings')) {
      return method === 'POST' ? { status: 'ok' } : {
        otdmode: { value: 1, type: 'i', min: 0, max: 4 }, otdautodetect: { value: true, type: 'b' }, otdenableslave: { value: true, type: 'b' },
      };
    }
    if (p.endsWith('/v2/device/info')) return { device: { hostname: 'otgw', otdirectavailable: true, otcommandinterface: 'OT-Direct', hardwaremode: 'OT-Direct', otdmode: dev.mode } };
    if (p.endsWith('/v2/health')) return { health: { otcommandinterface: 'OT-Direct', otgwconnected: true, wifirssi: -60 } };
    if (p.endsWith('/v2/otdirect/overrides')) return { overrides: [] };
    if (p.endsWith('/v2/otdirect/status')) { dev.reads++; return { otdirect_status: { mode: dev.mode } }; }
    return undefined;
  };
  return dev;
}

const ROW = `document.querySelector('.srow[data-key="otdmode"]')`;
const AUTO = `document.querySelector('.srow[data-key="otdautodetect"]')`;
const state = (h) => h.evalJs(`(function(){ var r = ${ROW}, b = r.querySelector('.shint button'), m = /Running now: (\\w+)/.exec(r.textContent);
  return { runs: m ? m[1] : '', btn: b ? b.textContent : '', sel: r.querySelector('select').value, dirty: r.classList.contains('dirty'),
    count: document.getElementById('dirtyCount').textContent, sameRow: r === window.__row, focus: document.activeElement === r.querySelector('select'),
    auto: ${AUTO}.querySelector('input').checked }; })()`);
const noteIs = (h, mode) => h.until(`((/Running now: (\\w+)/.exec(${ROW}.textContent) || [])[1] || '') === ${JSON.stringify(mode)}`, REFRESH_MS);

test('the Running now line of an open settings page follows the running mode, and unsaved choices stay', { skip }, async () => {
  const dev = fakeDevice();
  const h = await startPage({ api: dev.api });
  try {
    assert.ok(await h.until(`!!document.querySelector('.seg[data-page="settings"]') && !!document.querySelector('.connsum')`, 40000), 'the page started');
    for (let i = 0; i < 200 && !dev.reads; i++) await sleep(100);
    await h.evalJs(`document.querySelector('.seg[data-page="settings"]').click()`);
    assert.ok(await h.until(`(function(){ var r = document.querySelector('.rail-item[data-cat="otd"]'); if (!r) return false; r.click(); return !!${ROW}; })()`, 30000), 'the mode row is there');
    assert.ok(await noteIs(h, 'Master'), 'Master runs while Gateway is stored');
    assert.equal((await state(h)).btn, 'Switch to gateway');

    // The page redraws all settings a few times while it starts, and that redraw also takes the new mode. Wait until the row stays
    // the same for 6 s, so that only the 15 s refresh can change the line.
    let still = false;
    for (let i = 0; i < 6 && !still; i++) {
      await h.evalJs(`window.__row = ${ROW}`); await sleep(6000);
      still = await h.evalJs(`window.__row === ${ROW}`);
    }
    assert.ok(still, 'the start of the page is over');

    // an unsaved change elsewhere on the page, and the focus on the mode list
    await h.evalJs(`(function(){ ${AUTO}.querySelector('input').click(); ${ROW}.querySelector('select').focus(); })()`);
    assert.equal((await state(h)).count, '1');

    // the bus switches to gateway mode
    const shots = process.env.OTGW_SHOT_DIR;
    if (shots) await h.shot(shots + '/3778-1-master-runs.png');
    dev.mode = 'gateway';
    const gone = await noteIs(h, '');
    if (shots) await h.shot(shots + '/3778-2-gateway-runs.png');
    assert.ok(gone, 'the line goes away within one refresh, without a reload');
    assert.deepEqual(await state(h), { runs: '', btn: '', sel: '1', dirty: false, count: '1', sameRow: true, focus: true, auto: false });

    // and back to Master
    dev.mode = 'master';
    assert.ok(await noteIs(h, 'Master'), 'the line comes back within one refresh');
    assert.deepEqual(await state(h), { runs: 'Master', btn: 'Switch to gateway', sel: '1', dirty: false, count: '1', sameRow: true, focus: true, auto: false });

    // the same mode again: nothing is redrawn
    await h.evalJs(`window.__btn = ${ROW}.querySelector('.shint button')`);
    const reads = dev.reads;
    for (let i = 0; i < REFRESH_MS / 100 && dev.reads === reads; i++) await sleep(100);
    await sleep(300);
    assert.ok(dev.reads > reads, 'a refresh ran');
    assert.equal(await h.evalJs(`window.__btn === ${ROW}.querySelector('.shint button')`), true, 'the button is not made again while the mode is the same');

    // the Switch to mark has no use any more once the bus runs the stored mode by itself
    await h.evalJs(`window.__btn.click()`);
    assert.equal((await state(h)).count, '2');
    dev.mode = 'gateway';
    assert.ok(await noteIs(h, ''), 'the line goes away');
    assert.deepEqual(await state(h), { runs: '', btn: '', sel: '1', dirty: false, count: '1', sameRow: true, focus: true, auto: false });

    // another mode chosen but not saved: the choice stays when the running mode changes
    await h.evalJs(`(function(){ var s = ${ROW}.querySelector('select'); s.value = '2'; s.dispatchEvent(new Event('change')); })()`);
    dev.mode = 'master';
    assert.ok(await noteIs(h, 'Master'), 'the line shows the new running mode');
    const s = await state(h);
    assert.deepEqual([s.sel, s.dirty, s.count, s.sameRow], ['2', true, '2', true], 'the unsaved choice stays');
    assert.deepEqual(h.exceptions, []);
  } finally { await h.close(); }
});
