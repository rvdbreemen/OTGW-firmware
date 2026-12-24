// TASK-1728, ADR-376 point 9: master mode chosen while a thermostat is connected is stored, and gateway mode keeps running.
// The settings page still offered "Switch to master" then, and that button did nothing. Now the row says why master mode waits
// and what to do. The button is there only when a switch works: no thermostat, or OTDenableslave off.
//
// Drives the REAL v2.html/v2.js in headless Chrome against a fake device that follows otdModeToRun() of OTDirect.ino.
// OTGW_DATA_DIR=<older data dir> shows it red. OTGW_SHOT_DIR=<dir> saves screenshots.
//
// Run: node --test --test-force-exit tests/webui/otd-master-waits-1728.test.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { startPage, CHROME, sleep } from './lib/page-harness.mjs';

const skip = !CHROME && 'no Chrome';
const REFRESH_MS = 35000;   // a refresh comes every 15 s, but the first one 15 s plus a random 0 to 15 s after the start (TAB_PHASE_MS in v2.js)
const shots = process.env.OTGW_SHOT_DIR;

function fakeDevice(init) {
  const dev = Object.assign({ stored: 3, mode: 'gateway', therm: true, slave: true, posts: [], reads: 0 }, init);
  dev.api = (method, p, search, body) => {
    if (p.endsWith('/v2/settings')) {
      if (method === 'POST') {
        const j = typeof body === 'string' ? JSON.parse(body) : body;
        dev.posts.push(j.name + '=' + j.value);
        if (j.name === 'otdenableslave') dev.slave = '' + j.value === 'true';
        if (j.name === 'otdmode') {
          dev.stored = +j.value;
          dev.mode = dev.stored === 3 ? (dev.slave && dev.therm ? 'gateway' : 'master') : dev.stored === 2 ? 'monitor' : 'gateway';
        }
        return { status: 'ok' };
      }
      return { otdmode: { value: dev.stored, type: 'i', min: 0, max: 4 }, otdautodetect: { value: true, type: 'b' }, otdenableslave: { value: dev.slave, type: 'b' } };
    }
    if (p.endsWith('/v2/device/info')) return { device: { hostname: 'otgw', otdirectavailable: true, otcommandinterface: 'OT-Direct', hardwaremode: 'OT-Direct', otdmode: dev.mode } };
    if (p.endsWith('/v2/health')) return { health: { otcommandinterface: 'OT-Direct', otgwconnected: true, thermostatconnected: dev.therm, wifirssi: -60 } };
    if (p.endsWith('/v2/otdirect/overrides')) return { overrides: [] };
    if (p.endsWith('/v2/otdirect/status')) { dev.reads++; return { otdirect_status: { mode: dev.mode, thermostat_connected: dev.therm } }; }
    return undefined;
  };
  return dev;
}

const ROW = `document.querySelector('.srow[data-key="otdmode"]')`;
const SLAVE = `document.querySelector('.srow[data-key="otdenableslave"] input')`;
const WAITS = 'Running now: Gateway, because a thermostat is connected. Master mode does not start while it is connected. '
  + 'To run Master mode with a thermostat wired, first switch off "Enable slave (thermostat) passthrough"; the thermostat then gets no answer.';
const LATER = 'Running now: Gateway. Master mode starts again after a restart without a thermostat, or when you switch now. Switch to master';
const row = (h) => h.evalJs(`(function(){ var r = ${ROW}, n = Array.from(r.querySelectorAll('.shint')).filter(function (e) { return /Running now/.test(e.textContent); });
  return { note: n.map(function (e) { return e.textContent.trim(); }).join('|'), btn: !!r.querySelector('.shint button'), sel: r.querySelector('select').value,
    dirty: r.classList.contains('dirty'), count: document.getElementById('dirtyCount').textContent }; })()`);
const choose = (h, v) => h.evalJs(`(function(){ var s = ${ROW}.querySelector('select'); s.value = '${v}'; s.dispatchEvent(new Event('change')); })()`);
const noteHas = (h, text) => h.until(`${ROW}.textContent.indexOf(${JSON.stringify(text)}) >= 0`, REFRESH_MS);
const save = async (h, dev, n) => {
  await h.evalJs(`document.getElementById('btnSave').click()`);
  for (let i = 0; i < 50 && dev.posts.length < n; i++) await sleep(100);
};

async function open(dev) {
  const h = await startPage({ api: dev.api });
  assert.ok(await h.until(`!!document.querySelector('.seg[data-page="settings"]') && !!document.querySelector('.connsum')`, 40000), 'the page started');
  for (let i = 0; i < 200 && !dev.reads; i++) await sleep(100);
  await h.evalJs(`document.querySelector('.seg[data-page="settings"]').click()`);
  assert.ok(await h.until(`(function(){ var r = document.querySelector('.rail-item[data-cat="otd"]'); if (!r) return false; r.click(); return !!${ROW}; })()`, 30000), 'the mode row is there');
  let still = false;   // the page redraws the settings a few times while it starts
  for (let i = 0; i < 6 && !still; i++) {
    await h.evalJs(`window.__row = ${ROW}`); await sleep(3000);
    still = await h.evalJs(`window.__row === ${ROW}`);
  }
  assert.ok(still, 'the start of the page is over');
  return h;
}

test('master mode stored, thermostat connected: the reason and no button; the button is there when the thermostat is gone', { skip }, async () => {
  const dev = fakeDevice();
  const h = await open(dev);
  try {
    if (shots) await h.shot(shots + '/1728-1-waits.png');
    assert.deepEqual(await row(h), { note: WAITS, btn: false, sel: '3', dirty: false, count: '0' });
    await choose(h, 3);
    assert.deepEqual(await row(h), { note: WAITS, btn: false, sel: '3', dirty: false, count: '0' }, 'choosing Master again is no unsaved change');

    dev.therm = false;
    assert.ok(await noteHas(h, 'or when you switch now'), 'the note changes within one refresh');
    if (shots) await h.shot(shots + '/1728-2-thermostat-gone.png');
    assert.deepEqual(await row(h), { note: LATER, btn: true, sel: '3', dirty: false, count: '0' });
    await h.evalJs(`${ROW}.querySelector('.shint button').click()`);
    assert.equal((await row(h)).count, '1', 'the button marks the mode for saving');

    dev.therm = true;   // it is back before the save: the mark has no use any more
    assert.ok(await noteHas(h, 'does not start while it is connected'), 'the reason is back');
    assert.deepEqual(await row(h), { note: WAITS, btn: false, sel: '3', dirty: false, count: '0' });

    dev.therm = false;
    assert.ok(await noteHas(h, 'or when you switch now'));
    await h.evalJs(`${ROW}.querySelector('.shint button').click()`);
    await save(h, dev, 1);
    assert.deepEqual(dev.posts, ['otdmode=3']);
    assert.equal(dev.mode, 'master');
    assert.ok(await h.until(`!/Running now/.test(${ROW}.textContent)`, REFRESH_MS), 'master mode runs: no note');
    assert.deepEqual(h.exceptions, []);
  } finally { await h.close(); }
});

test('the way out: with the thermostat passthrough switched off the button is there, and one save does both in the right order', { skip }, async () => {
  const dev = fakeDevice();
  const h = await open(dev);
  try {
    await h.evalJs(`${SLAVE}.click()`);
    let r = await row(h);
    assert.deepEqual([r.note, r.btn, r.count], ['Running now: Gateway. Switch to master', true, '1']);
    await h.evalJs(`${ROW}.querySelector('.shint button').click()`);
    assert.equal((await row(h)).count, '2');
    await h.evalJs(`${SLAVE}.click()`);   // on again: the reason is back and the mark is gone
    assert.deepEqual(await row(h), { note: WAITS, btn: false, sel: '3', dirty: false, count: '0' });
    await h.evalJs(`${SLAVE}.click()`);
    await h.evalJs(`${ROW}.querySelector('.shint button').click()`);
    await save(h, dev, 2);
    assert.deepEqual(dev.posts, ['otdenableslave=false', 'otdmode=3']);
    assert.equal(dev.mode, 'master');
    assert.deepEqual(h.exceptions, []);
  } finally { await h.close(); }
});

test('gateway mode stored: choosing Master shows the reason at once; the mode is sent last, also when it was edited first', { skip }, async () => {
  const dev = fakeDevice({ stored: 1 });
  const h = await open(dev);
  try {
    assert.equal((await row(h)).note, '');
    await choose(h, 3);
    assert.deepEqual(await row(h), { note: WAITS, btn: false, sel: '3', dirty: true, count: '1' });
    await choose(h, 1);
    assert.deepEqual(await row(h), { note: '', btn: false, sel: '1', dirty: false, count: '0' });
    await choose(h, 3);
    await save(h, dev, 1);
    await sleep(500);
    assert.deepEqual(dev.posts, ['otdmode=3']);
    assert.deepEqual(await row(h), { note: WAITS, btn: false, sel: '3', dirty: false, count: '0' }, 'stored, and gateway mode still runs');

    await choose(h, 1);
    await save(h, dev, 2);
    await sleep(500);
    dev.posts.length = 0;
    await choose(h, 3);                    // the mode first, the passthrough after it
    await h.evalJs(`${SLAVE}.click()`);
    await save(h, dev, 2);
    assert.deepEqual(dev.posts, ['otdenableslave=false', 'otdmode=3']);
    assert.equal(dev.mode, 'master', 'master mode starts with this one save');
    assert.deepEqual(h.exceptions, []);
  } finally { await h.close(); }
});
