// TASK-3623: the header chips SIMULATION (#hdrSim) and telemetry (#hdrTel) carried their meaning only in title=, which a
// touch screen cannot show. Both are now buttons that pin that text in the shared popover #shelp. The override badge
// (#aOvrBadge) already opened #ovrPanel on tap; it now closes on Escape too.
//
// Drives the REAL v2.html/v2.js in headless Chrome at 375 px against a fake device with synthetic data, with real touch
// and key events. "Shown" means the computed display and a non-empty box, not the hidden property or a class.
// OTGW_DATA_DIR=<older data/> shows it red.
//
// Run: node --test tests/webui/header-chip-tap-3623.test.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { startPage, CHROME } from './lib/page-harness.mjs';

const skip = !CHROME && 'no Chrome';
const BEFORE = `try { localStorage.setItem('otgw-sim-prompted', '1'); localStorage.setItem('otgw.lang', 'en'); } catch (e) { }`;
const HEALTH = { status: 'UP', networkmode: 'Wifi', wifirssi: -60, otcommandinterface: 'PIC', otgwconnected: true,
  simulation_active: true, remote_telemetry: { optin: 1, svc: 1, capturing: true, id: 'abcdef2345' } };
const OVR = { overrides: [{ id: 1, label: 'Control setpoint', kind: 'answer', value: 45.0, age_s: 3 }] };

async function open(state = { health: HEALTH }, before = '') {
  const h = await startPage({ width: 375, height: 800, beforeScript: BEFORE + before, api: (m, p) => {
    if (p.endsWith('/v2/health')) return { health: state.health };
    if (p.endsWith('/v2/otgw/overrides')) return OVR;
    return undefined;
  } });
  await h.send('Emulation.setTouchEmulationEnabled', { enabled: true });
  assert.ok(await h.until(`${shown('hdrSim')} && ${shown('hdrTel')}`, 20000), 'both chips are on screen');
  return h;
}

// rendered visibility: computed style and a box
function shown(id) {
  return `(function(){ var e = document.getElementById('${id}'); if (!e) return false; var s = getComputedStyle(e);
    return s.display !== 'none' && s.visibility !== 'hidden' && e.getClientRects().length > 0; })()`;
}
async function tap(h, sel) {
  const pt = await h.evalJs(`(function(){ var e = document.querySelector('${sel}'); e.scrollIntoView({ block: 'nearest' });
    var r = e.getBoundingClientRect(); return { x: r.left + r.width / 2, y: r.top + r.height / 2 }; })()`);
  await h.send('Input.dispatchTouchEvent', { type: 'touchStart', touchPoints: [pt] });
  await h.send('Input.dispatchTouchEvent', { type: 'touchEnd', touchPoints: [] });
  await h.sleep(400);   // the click follows the touch
}
async function escape(h) {
  const key = { key: 'Escape', code: 'Escape', windowsVirtualKeyCode: 27 };
  await h.send('Input.dispatchKeyEvent', { type: 'keyDown', ...key });
  await h.send('Input.dispatchKeyEvent', { type: 'keyUp', ...key });
  await h.sleep(100);
}
const state = (h, id) => h.evalJs(`(function(){ var c = document.getElementById('${id}'), p = document.getElementById('shelp');
  var r = p && p.getBoundingClientRect();
  return { tag: c.tagName, expanded: c.getAttribute('aria-expanded'), title: c.getAttribute('title'), label: c.getAttribute('aria-label'),
    focused: document.activeElement === c, text: p ? p.textContent : '', open: !!p && getComputedStyle(p).display !== 'none',
    inView: !!r && r.width > 0 && r.left >= 0 && r.right <= document.documentElement.clientWidth }; })()`);
const title = (h, id) => h.evalJs(`document.getElementById('${id}').getAttribute('title')`);

// Red before: the chips were spans with no click handler, so a tap opened nothing (no #shelp on the Home page).
for (const id of ['hdrSim', 'hdrTel']) {
  test(`375 px: a tap on ${id} shows its title text; Escape closes it and returns the focus`, { skip }, async () => {
    const h = await open();
    try {
      const tip = await title(h, id);
      assert.ok(tip, 'the chip has a title');
      await tap(h, '#' + id);
      let s = await state(h, id);
      assert.ok(s.open && s.inView, 'popover rendered inside the 375 px viewport: ' + JSON.stringify(s));
      assert.equal(s.text, tip);
      assert.equal(s.tag, 'BUTTON');
      assert.equal(s.expanded, 'true');
      assert.equal(s.title, null, 'no native tooltip on top of the popover');
      assert.equal(s.label, null, 'the name still comes from the chip text');
      await h.evalJs(`document.activeElement.blur()`);   // so the focus check below proves the return
      await escape(h);
      s = await state(h, id);
      assert.ok(!s.open, 'Escape closes: ' + JSON.stringify(s));
      assert.ok(s.focused, 'focus is back on the chip');
      assert.equal(s.expanded, 'false');
      assert.equal(s.title, tip, 'title restored');
      assert.deepEqual(h.exceptions, []);
    } finally { await h.close(); }
  });
}

// Red before: nothing opened, so the first "open" assert fails.
test('375 px: a tap outside closes and returns the focus; a second tap closes; the other chip takes over', { skip }, async () => {
  const h = await open();
  try {
    const sim = await title(h, 'hdrSim'), tel = await title(h, 'hdrTel');
    await tap(h, '#hdrSim');
    assert.ok((await state(h, 'hdrSim')).open);
    await tap(h, '.headerrow .big');   // plain heading, not a control
    let s = await state(h, 'hdrSim');
    assert.ok(!s.open, 'outside tap closes');
    assert.ok(s.focused, 'focus is back on the chip');
    assert.equal(s.title, sim);

    await tap(h, '#hdrSim');
    await tap(h, '#hdrSim');
    s = await state(h, 'hdrSim');
    assert.ok(!s.open, 'second tap closes');
    assert.equal(s.title, sim);

    await tap(h, '#hdrSim');
    await h.evalJs(`document.getElementById('hdrTel').click()`);   // a click, not a tap: the open popover may lie over the next chip
    s = await state(h, 'hdrTel');
    assert.ok(s.open);
    assert.equal(s.text, tel);
    const first = await state(h, 'hdrSim');
    assert.equal(first.expanded, 'false');
    assert.equal(first.title, sim, 'the first chip has its title back');
    assert.deepEqual(h.exceptions, []);
  } finally { await h.close(); }
});

// Red before: nothing opened. The badge stops propagation of its click, so the popover must close on the way down.
test('375 px: a tap on the override badge closes a chip popover and opens the panel', { skip }, async () => {
  const h = await open();
  try {
    assert.ok(await h.until(shown('aOvrBadge'), 20000), 'the override badge is on screen');
    await tap(h, '#hdrSim');
    assert.ok(await h.evalJs(shown('shelp')), 'the chip popover is open');
    await tap(h, '#aOvrBadge');
    assert.equal(await h.evalJs('window.scrollY'), 0, 'no scroll, so the popover was not closed by the scroll handler');
    assert.ok(!(await h.evalJs(shown('shelp'))), 'the chip popover is closed');
    assert.ok(await h.evalJs(shown('ovrPanel')), 'and the panel is open');
    assert.deepEqual(h.exceptions, []);
  } finally { await h.close(); }
});

// Red before: nothing opened. The state goes away on the 15 s health poll; the popover must go with its chip.
// TASK-3977: the first repeated health poll comes 15 s plus a random 0 to 15 s after the page opens (TAB_PHASE_MS in v2.js), so
// a wait of 25 s was too short for the late ones. The phase is fixed at 0 here; OTGW_PHASE=0.99 shows the old failure.
test('375 px: the popover closes when its chip goes away', { skip }, async () => {
  const dev = { health: HEALTH };
  const h = await open(dev, `Math.random = function () { return ${Number(process.env.OTGW_PHASE) || 0}; };`);
  try {
    await tap(h, '#hdrTel');
    assert.ok((await state(h, 'hdrTel')).open);
    dev.health = { ...HEALTH, remote_telemetry: { optin: 0, svc: 4, capturing: false } };
    assert.ok(await h.until(`!${shown('hdrTel')}`, 25000), 'the chip is gone after the poll');
    assert.ok(!(await h.evalJs(shown('shelp'))), 'and so is its popover');
    assert.ok(await title(h, 'hdrTel'), 'title restored');
    assert.deepEqual(h.exceptions, []);
  } finally { await h.close(); }
});

// Red before: #ovrPanel had no Escape handler, so it stayed rendered.
test('375 px: Escape closes the override panel and returns the focus to the badge', { skip }, async () => {
  const h = await open();
  try {
    assert.ok(await h.until(shown('aOvrBadge'), 20000), 'the override badge is on screen');
    await tap(h, '#aOvrBadge');
    assert.ok(await h.evalJs(shown('ovrPanel')), 'a tap opens the panel');
    await h.evalJs(`document.activeElement.blur()`);
    await escape(h);
    assert.ok(!(await h.evalJs(shown('ovrPanel'))), 'Escape closes it');
    assert.equal(await h.evalJs(`document.activeElement.id`), 'aOvrBadge');
    assert.deepEqual(h.exceptions, []);
  } finally { await h.close(); }
});

// Guard for the look and the other titles. The look was already so for the former span; this keeps the button the same.
// Before the change the last part is trivially green (a tap did nothing).
test('375 px: the chips keep the chip look; other titles are left alone', { skip }, async () => {
  const h = await open();
  try {
    const look = await h.evalJs(`(function(){ var b = getComputedStyle(document.querySelector('.headerrow'));
      return ['hdrSim', 'hdrTel'].map(function (id) { var s = getComputedStyle(document.getElementById(id));
        return { border: s.borderTopWidth, pad: s.paddingTop + ' ' + s.paddingLeft, font: s.fontFamily === b.fontFamily, color: s.color }; }); })()`);
    for (const l of look) assert.deepEqual(l, { border: '0px', pad: '4px 10px', font: true, color: 'rgb(255, 255, 255)' });
    // every other title in the header is the same while a chip popover is open
    const others = `JSON.stringify(Array.prototype.filter.call(document.querySelectorAll('.headerrow [data-i18n-title]'),
      function (e) { return e.id !== 'hdrSim' && e.id !== 'hdrTel'; }).map(function (e) { return e.id + '=' + e.title; }))`;
    const before = await h.evalJs(others);
    await tap(h, '#hdrSim');
    assert.equal(await h.evalJs(others), before);
    assert.deepEqual(h.exceptions, []);
  } finally { await h.close(); }
});

// A tap on plain page content: <main id="main" tabindex="-1"> wraps every page, so the page body is not "another control".
async function tapPlain(h) {
  const pt = await h.evalJs(`(function(){ var m = document.getElementById('main').getBoundingClientRect();
    for (var y = Math.max(m.top, 0) + 4; y < 780; y += 6) for (var x = 6; x < 370; x += 12) {
      var e = document.elementFromPoint(x, y);
      if (e && e.closest('#main') && !e.closest('button,a,input,select,textarea,label,[tabindex]:not([tabindex="-1"]),[role="button"],#ovrPanel,#shelp')) return { x: x, y: y };
    } return null; })()`);
  assert.ok(pt, 'plain content inside #main is on screen');
  await h.send('Input.dispatchTouchEvent', { type: 'touchStart', touchPoints: [pt] });
  await h.send('Input.dispatchTouchEvent', { type: 'touchEnd', touchPoints: [] });
  await h.sleep(400);
}
test('375 px: a tap on plain page content closes and returns the focus, for a chip and for the override badge', { skip }, async () => {
  const h = await open();
  try {
    await tap(h, '#hdrSim');
    assert.ok((await state(h, 'hdrSim')).open);
    await tapPlain(h);
    const s = await state(h, 'hdrSim');
    assert.ok(!s.open, 'the tap closes the popover');
    const chip = s.focused;
    assert.ok(await h.until(shown('aOvrBadge'), 20000), 'the override badge is on screen');
    await tap(h, '#aOvrBadge');
    assert.ok(await h.evalJs(shown('ovrPanel')), 'the panel is open');
    await tapPlain(h);
    assert.ok(!(await h.evalJs(shown('ovrPanel'))), 'the tap closes the panel');
    assert.deepEqual({ chip, badge: await h.evalJs(`document.activeElement.id`) }, { chip: true, badge: 'aOvrBadge' }, 'focus after the tap');
    assert.deepEqual(h.exceptions, []);
  } finally { await h.close(); }
});

test('375 px: the chips are 44 px high touch targets', { skip }, async () => {
  const h = await open();
  try {
    const hs = await h.evalJs(`['hdrSim', 'hdrTel'].map(function (id) { return document.getElementById(id).getBoundingClientRect().height; })`);
    assert.ok(hs.every((x) => x >= 44), 'heights ' + hs);
    if (process.env.SHOT_DIR && h.shot) await h.shot(process.env.SHOT_DIR + '/3623-chips-375.png');
  } finally { await h.close(); }
});
