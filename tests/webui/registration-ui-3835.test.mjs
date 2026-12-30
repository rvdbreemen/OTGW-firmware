// TASK-3835 (ADR-401), units 2 to 4: the registration step of the first-run wizard, the one-time card behind a header chip, and the
// card in Settings > System. Which report is sent and when: registration-3835.test.mjs.
// Real v2.html/v2.js in headless Chrome, a fake gateway and a second local server on another origin. The real server cannot be reached
// (page-harness.mjs). The fake gateway answers a POST at once and stores the value later, as the firmware does. All values are invented.
//
// Run: node --test tests/webui/registration-ui-3835.test.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { startPage, sleep, CHROME } from './lib/page-harness.mjs';

const b = (v) => ({ value: v, type: 'b' });
const FW = '2.0.0-beta.900';
// Only the long waits after page load are shortened: the chip (35 s, again after 20 s) and the report (10 s). The read back runs in real time.
const FAST = `(() => { const st = window.setTimeout; window.setTimeout = (f, ms, ...a) => st(f, ms === 35000 ? 2000 : ms === 20000 ? 1000 : ms === 10000 ? 1500 : ms, ...a); })();`;

// The same, and the report waits until the test starts it with __report(), so a settings answer can be held up around it.
const HAND = FAST + `(() => { const st = window.setTimeout; window.setTimeout = (f, ms, ...a) => { if (f && f.name === 'maybeRegister' && !window.__report) { window.__report = f; return 0; } return st(f, ms, ...a); }; })();`;

function gateway(over = {}) {
  const g = Object.assign({ share: 'never', reported: '', keys: true, onboarded: true, sat: false, tel: false, id: 'abcdefg234', psram: true,
    status: 200, stores: true, delay: 300, lost: false, posts: [], storedAt: 0 }, over);
  g.api = (m, p, search, body) => {
    if (p.endsWith('/v2/health')) return { health: { otcommandinterface: 'OT-Direct', wifirssi: -60, remote_telemetry: { id: g.id, psram: g.psram, optin: 2, consent_ver: 0, ask: false } } };
    if (p.endsWith('/v2/device/info')) return { device: { hostname: 'otgw', fwversion: (g.fw || FW) + '+abc1234', hardware_type: 'otgw32', hardwaremode: 'OT-Direct', networkmode: 'WiFi',
      ethernetpresent: true, flash_size: 16777216, psram_size: g.psram ? 8388608 : 0, efuse_psram_cap: g.psram ? 1 : 0, chip_model: 'ESP32-S3R8' } };
    if (!p.endsWith('/v2/settings')) return undefined;
    if (m === 'POST') {
      const j = JSON.parse(body); g.posts.push(j);
      if (g.deaf && j.name === 'statistics') g.silent = true;   // from now on the gateway answers no settings request
      if (j.name === 'ui_onboarded') g.onboarded = j.value;
      if (j.name !== 'statistics' && j.name !== 'statisticsreported') return {};
      if (!j.source) return { __status: 400, error: 'source' };
      if (g.status !== 200) return { __status: g.status, error: 'refused' };
      if (g.stores) setTimeout(() => { if (j.name === 'statistics') { g.share = j.value ? 'on' : 'off'; g.storedAt = Date.now(); } else g.reported = j.value; }, g.delay);
      return g.lost ? { __raw: (q, r) => r.destroy() } : {};   // stored, but the answer never arrives
    }
    if (g.silent) return { __status: 503 };
    const s = { ui_onboarded: b(g.onboarded), satenabled: b(false), sat_onboarded: b(!g.sat), ui_locationoptout: b(false), mqttenable: b(false),
      satsource: { value: 1, type: 'i' }, locationlat: { value: 52.1567, type: 'f' }, locationlon: { value: 5.3812, type: 'f' },
      updatecheck: b(false), updatecheckasked: b(true), ledblink: b(true), hostname: { value: 'otgw', type: 's', maxlen: 32 } };
    if (g.tel) Object.assign(s, { remotetelemetry: b(false), remotetelemetryasked: b(false), remotetelemetrypsram: b(true) });
    if (g.keys) Object.assign(s, { statistics: b(g.share === 'on'), statisticsasked: b(g.share !== 'never'), statisticsreported: { value: g.reported, type: 'r', maxlen: 32 } });
    if (g.hold) {   // this answer is made now and arrives when the test releases it
      g.hold = false;
      return { __raw: (q, r) => { g.release = () => { r.writeHead(200, { 'content-type': 'application/json' }); r.end(JSON.stringify({ settings: s })); }; } };
    }
    return { settings: s };
  };
  return g;
}
const answers = (g) => g.posts.filter((p) => p.name === 'statistics');
const reports = (h) => h.collected.filter((r) => r.method === 'POST');
const names = (rec) => [...rec.body.matchAll(/name="([^"]+)"/g)].map((m) => m[1]).sort();
const click = (h, act) => h.evalJs(`document.querySelector('[data-act="${act}"]').click()`);
const key = async (h, k, code) => { for (const type of ['keyDown', 'keyUp']) await h.send('Input.dispatchKeyEvent', { type, key: k, code: k, windowsVirtualKeyCode: code }); };
async function open(g) { return startPage({ api: g.api, collector: () => g.server || 201, beforeScript: g.script || FAST }); }
async function waitFor(fn, ms = 15000) { const t0 = Date.now(); while (Date.now() - t0 < ms) { if (fn()) return true; await sleep(100); } return !!fn(); }
async function withPage(over, fn) { const g = gateway(over), h = await open(g); try { await fn(h, g); assert.deepEqual(h.exceptions, []); } finally { await h.close(); } }

const WIZ = (over) => Object.assign({ onboarded: false }, over);
const STEP = `(function () { var k = document.getElementById('onbBack'); if (!k) return null; var y = k.querySelector('[data-act="reg-yes"]'), n = k.querySelector('[data-act="reg-no"]'), f = k.querySelector('[data-act="finish-reg"]');
  return { reg: !!document.getElementById('onbRegTitle'), choice: !!y && !!n, chosen: y && y.getAttribute('aria-pressed') ? 'yes' : n && n.getAttribute('aria-pressed') ? 'no' : '', next: f && f.textContent, sw: !!k.querySelector('[role="switch"]'), text: k.textContent,
    done: !!k.querySelector('[data-act="go"]'), row: (document.getElementById('onbRegVal') || {}).textContent }; })()`;
async function toMqtt(h) {
  assert.ok(await h.until(`!!document.getElementById('onbBack')`, 20000), 'first-run wizard open');
  await click(h, 'begin'); await click(h, 'to-mqtt');
  assert.ok(await h.until(`!!document.querySelector('[data-act="loc-keep"]')`, 8000), 'location step');
  await click(h, 'loc-keep');
}
async function toStep(h) { await toMqtt(h); await click(h, 'finish'); const s = await h.evalJs(STEP); assert.equal(s.reg, true, 'the registration step is shown'); return s; }

const CHIP = `!!document.getElementById('regAsk')`, OPEN = `(function () { var p = document.getElementById('regAskPop'); return !!p && !p.hidden; })()`;
test('registration in the first-run wizard', { skip: !CHROME && 'no Chrome' }, async (t) => {
  await t.test('W1 two buttons, nothing chosen; Agree stores yes with its source, and only then one report goes out, without a click on Done', async () => {
    await withPage(WIZ({ delay: 2500 }), async (h, g) => {
      const s = await toStep(h);
      assert.equal(s.choice, true); assert.equal(s.chosen, ''); assert.equal(s.sw, false, 'no switch'); assert.equal(s.next, null, 'no way on without an answer');
      assert.match(s.text, /Nothing is sent unless you agree\./); assert.equal(await h.evalJs(`document.activeElement.id`), 'onbRegTitle', 'the focus is on the title, so Enter chooses nothing');
      assert.match(s.text, /Step 4 of 4/i); assert.deepEqual(g.posts, [], 'nothing is stored before the answer');
      await click(h, 'reg-yes');
      assert.ok(await h.until(`!!document.querySelector('#onbBack [data-act="go"]')`, 2000), 'Done is shown at once, before the gateway has stored it');
      assert.equal((await h.evalJs(STEP)).row, 'On');
      assert.deepEqual(answers(g), [{ name: 'statistics', value: true, source: 'wizard' }]);
      assert.equal(g.posts.at(-1).name, 'ui_onboarded', 'the onboarding flag is still the last');
      assert.ok(await waitFor(() => reports(h).length > 0), 'a report');
      assert.ok(reports(h)[0].at >= g.storedAt && g.storedAt > 0, 'not before the gateway has stored the choice');
      assert.ok(await waitFor(() => g.reported === FW), 'stored as reported');
      await sleep(2500); assert.equal(reports(h).length, 1, 'one report');
    });
  });
  await t.test('W2 No: false is stored and nothing is sent', async () => {
    await withPage(WIZ(), async (h, g) => {
      await toStep(h); await click(h, 'reg-no'); assert.ok(await waitFor(() => g.share === 'off')); await sleep(5000);
      assert.equal((await h.evalJs(STEP)).row, 'Off'); assert.deepEqual(answers(g), [{ name: 'statistics', value: false, source: 'wizard' }]); assert.deepEqual(h.collected, []);
    });
  });
  await t.test('W10 left without an answer (page closed on the step): nothing is stored or sent, and the wizard asks again', async () => {
    await withPage(WIZ(), async (h, g) => {
      await toStep(h); await sleep(4000); assert.deepEqual(g.posts, []); await h.send('Page.reload'); await sleep(1000);
      assert.equal((await toStep(h)).chosen, ''); await sleep(3000); assert.deepEqual(g.posts, []); assert.deepEqual(h.collected, []);
    });
  });
  await t.test('W12 Agree, and then the page is closed on the SAT question: nothing was stored or sent', async () => {
    await withPage(WIZ({ sat: true }), async (h, g) => {
      await toStep(h); await click(h, 'reg-yes'); assert.equal(await h.evalJs(`!!document.querySelector('[data-act="sat-no"]')`), true, 'SAT still follows');
      await sleep(4000); assert.deepEqual(g.posts, []); await h.send('Page.reload'); await sleep(4000); assert.deepEqual(g.posts, []); assert.deepEqual(h.collected, []);
    });
  });
  await t.test('W11 Yes to remote telemetry: no choice in the step and none stored; when telemetry does not stay on, the header card asks later', async () => {
    await withPage(WIZ({ tel: true }), async (h, g) => {
      await toMqtt(h); await click(h, 'finish'); await click(h, 'tel-yes'); await click(h, 'finish-tel');
      const s = await h.evalJs(STEP); assert.equal(s.reg, true); assert.equal(s.choice, false); assert.equal(s.next, 'Finish'); assert.match(s.text, /Always on while remote telemetry is on/);
      await click(h, 'finish-reg'); assert.ok(await h.until(`!!document.querySelector('#onbBack [data-act="go"]')`, 20000)); assert.deepEqual(answers(g), [], 'no answer is no stored no');
      await click(h, 'go'); await h.send('Page.reload'); assert.ok(await h.until(OPEN, 45000), 'the question comes'); assert.deepEqual(answers(g), []);
    });
  });
  await t.test('W3 between remote telemetry and SAT; Back keeps the choice and stores nothing; No to SAT stores it', async () => {
    await withPage(WIZ({ sat: true, tel: true }), async (h, g) => {
      await toMqtt(h); await click(h, 'finish');
      assert.equal(await h.evalJs(`!!document.querySelector('[data-act="tel-no"]')`), true, 'remote telemetry first');
      await click(h, 'tel-no'); await click(h, 'finish-tel');
      let s = await h.evalJs(STEP); assert.equal(s.reg, true); assert.equal(s.choice, true); assert.match(s.text, /Step 5 of 6/i);
      await click(h, 'reg-no'); assert.equal(await h.evalJs(`!!document.querySelector('[data-act="sat-no"]')`), true, 'then SAT');
      await click(h, 'back-sat'); s = await h.evalJs(STEP); assert.equal(s.reg, true); assert.equal(s.chosen, 'no', 'the choice is kept and shown');
      await click(h, 'back-reg'); assert.equal(await h.evalJs(`!!document.querySelector('[data-act="tel-no"]')`), true, 'Back goes to remote telemetry');
      assert.deepEqual(g.posts, [], 'nothing stored yet');
      await click(h, 'finish-tel'); await click(h, 'reg-yes'); await key(h, 'Escape', 27);
      assert.ok(await h.until(`!!document.querySelector('#onbBack [data-act="go"]')`, 8000), 'Escape on SAT means No');
      assert.deepEqual(answers(g), [{ name: 'statistics', value: true, source: 'wizard' }]);
      assert.ok(await waitFor(() => reports(h).length === 1), 'a report');
    });
  });
  await t.test('W4 refused (409), or accepted and never stored: the wizard is not held up, Done says so, nothing is sent', async () => {
    for (const over of [{ status: 409 }, { stores: false }]) {
      await withPage(WIZ(over), async (h) => {
        await toStep(h); await click(h, 'reg-yes');
        assert.ok(await h.until(`!!document.querySelector('#onbBack [data-act="go"]')`, 3000), 'Done');
        assert.ok(await h.until(`document.getElementById('onbRegVal').textContent === 'Save failed'`, 15000), JSON.stringify(over));
        await sleep(2500); assert.deepEqual(h.collected, []);
      });
    }
  });
  await t.test('W7 the server refuses, has no path or does not answer: the wizard is not held up and shows no error', async () => {
    for (const server of [404, 403, 'silent']) {
      await withPage(WIZ({ server }), async (h, g) => {
        await toStep(h); await click(h, 'reg-yes');
        assert.ok(await h.until(`!!document.querySelector('#onbBack [data-act="go"]')`, 3000), 'Done at once, at ' + server);
        assert.ok(await waitFor(() => reports(h).length === 1), 'a report was tried at ' + server);
        await sleep(server === 'silent' ? 7000 : 1500);
        assert.equal((await h.evalJs(STEP)).row, 'On'); assert.equal(await h.evalJs(`document.getElementById('toast').classList.contains('show')`), false, 'no message');
        await click(h, 'go'); assert.ok(await h.until(`!document.getElementById('onbBack')`, 5000), 'the wizard closes');
        assert.equal(reports(h).length, 1, 'one attempt'); assert.equal(g.reported, '', 'not stored as reported');
      });
    }
  });
  await t.test('W8 the answer about remote telemetry of a moment ago is in the report, while health still has the old one', async () => {
    for (const [act, want] of [['tel-yes', 'yes'], ['tel-no', 'no']]) {
      await withPage(WIZ({ tel: true }), async (h) => {
        await toMqtt(h); await click(h, 'finish'); await click(h, act); await click(h, 'finish-tel'); await click(h, act === 'tel-yes' ? 'finish-reg' : 'reg-yes');
        assert.ok(await waitFor(() => reports(h).length === 1), 'a report');
        assert.match(reports(h)[0].body, new RegExp('name="consent"\\r\\n\\r\\n' + want + '\\r\\n'), act);
      });
    }
  });
  await t.test('W6 a run again that turns registration off, and that is not stored: the row says that it is still on', async () => {
    for (const [over, re] of [[{ status: 409 }, /^Still on\. Turn it off in Settings > System\.$/], [{ stores: false }, /^Still on\./], [{ deaf: true }, /^No answer from the gateway\. Registration may still be on\./]]) {
      await withPage(WIZ(Object.assign({ share: 'on', reported: FW }, over)), async (h) => {
        assert.equal((await toStep(h)).chosen, 'yes'); await click(h, 'reg-no');
        assert.ok(await h.until(`${re}.test((document.getElementById('onbRegVal') || {}).textContent)`, 40000), JSON.stringify(over));
      });
    }
  });
  await t.test('W9 off in the wizard is not stored: the header card asks again, and No sends off again', async () => {
    await withPage(WIZ({ status: 409 }), async (h, g) => {
      await toStep(h); await click(h, 'reg-no');
      assert.ok(await h.until(`!!document.querySelector('#onbBack [data-act="go"]')`, 8000)); await click(h, 'go');
      assert.ok(await h.until(OPEN, 45000), 'the card: the gateway has no answer yet');
      g.status = 200; await click(h, 'reg-no'); assert.ok(await waitFor(() => g.share === 'off'), 'off is stored');
      assert.deepEqual(answers(g).map((p) => p.value), [false, false]); await sleep(4000); assert.deepEqual(h.collected, [], 'nothing is sent');
    });
  });
  await t.test('W5 a run again shows the stored choice; an older firmware has no step', async () => {
    await withPage(WIZ({ share: 'off' }), async (h) => { assert.equal((await toStep(h)).chosen, 'no'); });
    await withPage(WIZ({ keys: false }), async (h, g) => {
      await toMqtt(h); await click(h, 'finish');
      assert.ok(await h.until(`!!document.querySelector('#onbBack [data-act="go"]')`, 8000), 'straight to Done');
      assert.equal(await h.evalJs(`!!document.getElementById('onbRegVal')`), false); assert.deepEqual(answers(g), []); assert.deepEqual(h.collected, []);
    });
  });
});

test('registration for a gateway in use: the header chip and its card', { skip: !CHROME && 'no Chrome' }, async (t) => {
  await t.test('C1 the card opens by itself; Escape, the chip and a click outside store and send nothing; Agree stores and registers', async () => {
    await withPage({}, async (h, g) => {
      const chip = () => h.evalJs(`document.querySelector('#regAsk > button').click()`);
      assert.ok(await h.until(OPEN, 20000), 'it opens by itself');
      assert.equal(await h.evalJs(`document.activeElement.id`), 'regAskTitle', 'the focus is on the title, so Enter chooses nothing');
      const text = await h.evalJs(`document.getElementById('regAskPop').textContent`);
      assert.match(text, /If you agree, your browser sends this/); assert.match(text, /Nothing is sent unless you agree\./);
      await key(h, 'Escape', 27); assert.equal(await h.evalJs(OPEN), false); assert.equal(await h.evalJs(`document.activeElement === document.querySelector('#regAsk > button')`), true, 'focus back on the chip');
      await chip(); await h.evalJs(`document.querySelector('main, body').click()`); assert.equal(await h.evalJs(OPEN), false, 'opened with the chip: a click outside closes it');
      await sleep(3000); assert.deepEqual(answers(g), []); assert.deepEqual(reports(h), []); assert.equal(await h.evalJs(CHIP), true, 'the chip stays');
      await chip(); await click(h, 'reg-yes'); assert.equal(await h.evalJs(CHIP), false);
      assert.ok(await waitFor(() => g.reported === FW), 'reported'); assert.equal(reports(h).length, 1);
      assert.deepEqual(answers(g), [{ name: 'statistics', value: true, source: 'card' }]);
      await h.send('Page.reload'); await sleep(6000); assert.equal(await h.evalJs(CHIP), false, 'never again'); assert.equal(reports(h).length, 1);
    });
  });
  await t.test('C3 no chip when answered or on an older firmware; it waits while the wizard is open', async () => {
    for (const over of [{ share: 'on', reported: FW }, { share: 'off' }, { keys: false }]) await withPage(over, async (h) => { await sleep(7000); assert.equal(await h.evalJs(CHIP), false, JSON.stringify(over)); });
    await withPage(WIZ(), async (h) => { await h.until(`!!document.getElementById('onbBack')`, 20000); await sleep(4000); assert.equal(await h.evalJs(CHIP), false); });
  });
  await t.test('C5 the two buttons, light and dark: green and grey, a contrast of at least 4.5, the same height, at least 44 px', async () => {
    await withPage({ reported: FW }, async (h) => {
      assert.ok(await h.until(OPEN, 20000));
      const lum = (c) => c.map((v) => v / 255).map((v) => v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4).reduce((a, v, i) => a + v * [0.2126, 0.7152, 0.0722][i], 0);
      for (const theme of ['light', 'dark']) {
        await h.evalJs(`document.documentElement.setAttribute('data-theme', '${theme}')`); await sleep(500);
        const r = JSON.parse(await h.evalJs(`JSON.stringify(['yes', 'no'].map(function (a) { var b = document.querySelector('[data-act="reg-' + a + '"]'), c = getComputedStyle(b), n = function (x) { return x.match(/\\d+/g).slice(0, 3).map(Number); };
          return { bg: n(c.backgroundColor), fg: n(c.color), h: b.getBoundingClientRect().height, off: b.disabled }; }))`));
        for (const b of r) {
          const [hi, lo] = [lum(b.fg), lum(b.bg)].sort((x, y) => y - x), why = theme + ' ' + JSON.stringify(b);
          assert.ok((hi + 0.05) / (lo + 0.05) >= 4.5, 'contrast: ' + why); assert.ok(b.h >= 44, why); assert.equal(b.off, false, why);
        }
        assert.equal(r[0].h, r[1].h); assert.ok(r[0].bg[1] > r[0].bg[0] + 40 && r[0].bg[1] > r[0].bg[2] + 40, theme + ': green'); assert.ok(Math.max(...r[1].bg) - Math.min(...r[1].bg) < 30, theme + ': grey');
      }
    });
  });
  await t.test('C6 no is not stored: a message, the question is back, and No sends off again', async () => {
    for (const [over, re] of [[{ status: 409 }, /^Could not save \(HTTP 409\)/], [{ stores: false }, /^Save failed/]]) {
      await withPage(Object.assign({ reported: FW }, over), async (h, g) => {
        const no = { name: 'statistics', value: false, source: 'card' };
        assert.ok(await h.until(OPEN, 20000)); await click(h, 'reg-no');
        assert.ok(await h.until(`${re}.test(document.getElementById('toast').textContent)`, 16000), 'message'); assert.ok(await h.until(CHIP, 3000), 'the question is back');
        await h.evalJs(`document.querySelector('#regAsk > button').click()`);
        await click(h, 'reg-no'); assert.ok(await waitFor(() => answers(g).length === 2)); assert.deepEqual(answers(g), [no, no]);
        await sleep(2500); assert.deepEqual(h.collected, []);
      });
    }
  });
  await t.test('C4 not stored: a message, the chip is back, nothing is sent', async () => {
    await withPage({ status: 409, reported: FW }, async (h) => {
      assert.ok(await h.until(OPEN, 20000)); await click(h, 'reg-yes');
      assert.ok(await h.until(`/Could not save \\(HTTP 409\\)/.test(document.getElementById('toast').textContent)`, 8000), 'message'); assert.equal(await h.evalJs(CHIP), true); assert.deepEqual(h.collected, []);
    });
  });
});

const CARD = `(function () { var c = document.getElementById('setcard-reg'); if (!c) return null; var s = document.getElementById('regSwitch');
  return { on: s.checked, off: s.disabled, role: s.getAttribute('role'), status: document.getElementById('regStatus').textContent, id: (document.getElementById('regId') || {}).textContent,
    none: (document.getElementById('regIdNone') || {}).textContent, remove: document.getElementById('regRemove').textContent, err: (c.querySelector('[role="alert"]') || {}).textContent }; })()`;
async function openSystem(h) {
  assert.ok(await h.until(`!!document.querySelector('.connsum')`, 40000));
  await h.evalJs(`document.querySelector('button.seg[data-page="settings"]').click()`);
  assert.ok(await h.until(`document.querySelectorAll('#setRail .rail-item').length > 0`, 40000));
  await h.evalJs(`document.querySelector('#setRail .rail-item[data-cat="system"]').click()`);
}
const status = (h, re, ms = 20000) => h.until(`${re}.test((document.getElementById('regStatus') || {}).textContent)`, ms);
test('registration in Settings > System', { skip: !CHROME && 'no Chrome' }, async (t) => {
  await t.test('S1 the status: sent, not sent yet, off; the ID, also without PSRAM; and a missing ID', async () => {
    await withPage({ share: 'on', reported: FW }, async (h) => {
      await openSystem(h); assert.ok(await status(h, '/^Registered with 2\\.0\\.0-beta\\.900$/')); assert.ok(await h.until(`!!document.getElementById('regId')`, 20000));
      const c = await h.evalJs(CARD); assert.equal(c.on, true); assert.equal(c.role, 'switch'); assert.equal(c.id, 'abcdefg234'); assert.match(c.remove, /private message on Discord\. A registration is deleted 24 months after its last report\.$/);
    });
    await withPage({ share: 'off', psram: false }, async (h) => {
      await openSystem(h); assert.ok(await status(h, '/^Off\\. No new reports are sent\\.$/')); assert.ok(await h.until(`!!document.getElementById('regId')`, 20000), 'the ID without PSRAM'); assert.equal(await h.evalJs(`!!document.getElementById('setcard-rtel')`), false);
    });
    await withPage({ share: 'on', id: '' }, async (h) => {
      await openSystem(h); assert.ok(await status(h, '/^Not sent yet\\./')); assert.ok(await h.until(`!!document.getElementById('regIdNone')`, 20000));
      assert.equal((await h.evalJs(CARD)).none, 'Not available: the gateway could not save it.'); assert.deepEqual(h.collected, []);
    });
    await withPage({ keys: false }, async (h) => { await openSystem(h); await sleep(4000); assert.equal(await h.evalJs(CARD), null, 'older firmware: no card'); });
  });
  await t.test('S2 on sends a report and shows it; off stores it and sends nothing', async () => {
    await withPage({ share: 'off' }, async (h, g) => {
      await openSystem(h); assert.ok(await h.until(`!!document.getElementById('regSwitch')`, 20000));
      await h.evalJs(`document.getElementById('regSwitch').focus(); document.getElementById('regSwitch').click()`);
      assert.equal((await h.evalJs(CARD)).off, true, 'no second choice while this one is stored');
      assert.ok(await status(h, '/^Registered with/')); assert.equal(reports(h).length, 1); assert.equal(await h.evalJs(`document.activeElement.id`), 'regSwitch', 'the switch has its focus back');
      await h.evalJs(`document.getElementById('regSwitch').click()`); assert.ok(await status(h, '/^Off\\./'));
      await sleep(2500); assert.equal(reports(h).length, 1);
      assert.deepEqual(answers(g), [{ name: 'statistics', value: true, source: 'settings' }, { name: 'statistics', value: false, source: 'settings' }]);
    });
  });
  await t.test('S3 not stored: the switch returns to what the gateway has, with the reason; nothing is sent', async () => {
    for (const [over, re] of [[{ status: 409 }, /^Could not save \(HTTP 409\)/], [{ stores: false }, /^Save failed$/]]) {
      await withPage(Object.assign({ share: 'off' }, over), async (h) => {
        await openSystem(h); assert.ok(await h.until(`!!document.getElementById('regSwitch')`, 20000)); await h.evalJs(`document.getElementById('regSwitch').click()`);
        assert.ok(await h.until(`!!document.querySelector('#setcard-reg [role="alert"]')`, 16000)); const c = await h.evalJs(CARD);
        assert.match(c.err, re); assert.equal(c.on, false); assert.equal(c.off, false); assert.deepEqual(h.collected, []);
      });
    }
  });
  await t.test('S5 the answer to the POST is lost but the gateway stored the choice: no error, and the report goes out', async () => {
    await withPage({ share: 'off', lost: true }, async (h) => {
      await openSystem(h); assert.ok(await h.until(`!!document.getElementById('regSwitch')`, 20000)); await h.evalJs(`document.getElementById('regSwitch').click()`);
      assert.ok(await waitFor(() => reports(h).length === 1), 'a report'); const c = await h.evalJs(CARD); assert.equal(c.on, true); assert.equal(c.err, undefined);
      // TASK-3870: the answer to storing the release is lost too; the card reads it back and does not wait 5 minutes to say so
      assert.ok(await status(h, '/^Registered with 2\\.0\\.0-beta\\.900$/', 20000));
    });
  });
  await t.test('S6 off is not stored: the card says that registration is still on, or that it does not know', async () => {
    for (const [over, re] of [[{ status: 409 }, /^Could not turn this off\. Registration is still on\. Try again\.$/], [{ stores: false }, /^Could not turn this off\. Registration is still on\./],
      [{ deaf: true }, /^No answer from the gateway\. Registration may still be on\. Reload this page to check\.$/]]) {
      await withPage(Object.assign({ share: 'on', reported: FW }, over), async (h) => {
        await openSystem(h); assert.ok(await h.until(`!!document.getElementById('regSwitch')`, 20000)); await h.evalJs(`document.getElementById('regSwitch').click()`);
        assert.ok(await h.until(`!!document.querySelector('#setcard-reg [role="alert"]')`, 40000), JSON.stringify(over));
        const c = await h.evalJs(CARD); assert.match(c.err, re); assert.equal(c.on, true, 'the switch shows what the gateway had'); assert.equal(c.off, false);
      });
    }
  });
  // The page reads the settings just before a report. That answer can still say on when the user has just chosen off.
  await t.test('S7 off while the last read before a report is under way: nothing is sent; on again sends', async () => {
    const DUE = { share: 'on', reported: '2.0.0-beta.800', script: HAND };
    const start = async (h, g) => {
      await openSystem(h); assert.ok(await h.until(`!!document.getElementById('regSwitch') && !!document.getElementById('regId')`, 20000)); await sleep(1500);
      g.hold = true; await h.evalJs(`window.__report(); 1`); assert.ok(await waitFor(() => !!g.release), 'the read before the report');
    };
    await withPage(DUE, async (h, g) => { await start(h, g); g.release(); assert.ok(await waitFor(() => reports(h).length === 1), 'control: without a click the report goes out'); });
    for (const over of [{}, { status: 409 }]) {
      await withPage(Object.assign({}, DUE, over), async (h, g) => {
        await start(h, g); await h.evalJs(`document.getElementById('regSwitch').click()`); assert.ok(await waitFor(() => answers(g).length === 1), 'off is given');
        g.release(); await sleep(4000); assert.deepEqual(h.collected, [], 'nothing is sent ' + JSON.stringify(over));
        if (over.status) return;
        assert.ok(await status(h, '/^Off\\./')); await h.evalJs(`document.getElementById('regSwitch').click()`);
        assert.ok(await waitFor(() => reports(h).length === 1), 'on again: one report');
      });
    }
  });
  await t.test('S8 the same when the wizard is run again and ends with off', async () => {
    await withPage({ share: 'on', reported: '2.0.0-beta.800', script: HAND }, async (h, g) => {
      await openSystem(h); assert.ok(await h.until(`!!document.getElementById('regId')`, 20000)); await sleep(1500);
      g.hold = true; await h.evalJs(`window.__report(); 1`); assert.ok(await waitFor(() => !!g.release), 'the read before the report');
      await click(h, 'onboarding'); await toStep(h); await click(h, 'reg-no');
      assert.ok(await waitFor(() => answers(g).length === 1), 'off is given'); g.release(); await sleep(4000); assert.deepEqual(h.collected, []);
    });
  });
  // TASK-3870: a report that failed is tried again with growing waits (8 s here, each). Off stops that; on starts one attempt and one new wait.
  await t.test('S9 off and on during the wait after a failure: one attempt at once, then one per wait, never two series', async () => {
    const RETRY = FAST + `(() => { const st = window.setTimeout; window.setTimeout = (f, ms, ...a) => st(f, f && f.name === 'maybeRegister' && ms >= 60000 ? 8000 : ms, ...a); })();`;
    await withPage({ share: 'on', reported: '2.0.0-beta.800', server: 404, script: RETRY }, async (h, g) => {
      await openSystem(h); assert.ok(await h.until(`!!document.getElementById('regSwitch')`, 20000));
      assert.ok(await waitFor(() => reports(h).length >= 2), 'tried again');
      assert.ok(await status(h, '/^Not sent yet\\. Your browser keeps trying while this page is open\\.$/'));
      await h.evalJs(`document.getElementById('regSwitch').click()`); assert.ok(await status(h, '/^Off\\./'));
      const off = reports(h).length; await sleep(10000); assert.equal(reports(h).length, off, 'off: no more attempts');
      await h.evalJs(`document.getElementById('regSwitch').click()`); assert.ok(await waitFor(() => reports(h).length === off + 1), 'on: one attempt at once');
      await h.evalJs(`document.getElementById('regSwitch').click()`); assert.ok(await status(h, '/^Off\\./')); const m = reports(h).length;
      await h.evalJs(`document.getElementById('regSwitch').click()`); assert.ok(await waitFor(() => reports(h).length === m + 1, 4000), 'on again: at once, not after the wait');
      await sleep(28000);
      const at = reports(h).slice(off).map((r) => r.at), gaps = at.slice(2).map((x, i) => x - at[i + 1]);
      assert.ok(gaps.length >= 2, 'the attempts go on: ' + at.length); assert.ok(gaps.every((x) => x >= 7900), 'one series: ' + gaps);
      g.server = 201; assert.ok(await status(h, '/^Registered with/')); const n = reports(h).length; await sleep(10000); assert.equal(reports(h).length, n, 'done: no more');
    });
  });
  await t.test('S10 off is refused while a report is due: nothing more is sent, and the card does not promise another attempt', async () => {
    const RETRY = FAST + `(() => { const st = window.setTimeout; window.setTimeout = (f, ms, ...a) => st(f, f && f.name === 'maybeRegister' && ms >= 60000 ? 6000 : ms, ...a); })();`;
    await withPage({ share: 'on', reported: '2.0.0-beta.800', server: 404, script: RETRY }, async (h, g) => {
      await openSystem(h); assert.ok(await status(h, '/^Not sent yet\\. Your browser/')); assert.ok(await waitFor(() => reports(h).length >= 1));
      g.status = 409; await h.evalJs(`document.getElementById('regSwitch').click()`);
      assert.ok(await status(h, '/^Not sent yet\\.$/'), 'only that it is not sent'); const n = reports(h).length; await sleep(9000); assert.equal(reports(h).length, n);
    });
  });
  await t.test('S12 off and on while a report is on its way: the next one starts only after the first has ended', async () => {
    // The server never answers, so the page gives a report up after 6 s.
    await withPage({ share: 'on', reported: '2.0.0-beta.800', server: 'silent' }, async (h, g) => {
      await openSystem(h); assert.ok(await h.until(`!!document.getElementById('regSwitch')`, 20000)); assert.ok(await waitFor(() => reports(h).length === 1));
      await h.evalJs(`document.getElementById('regSwitch').click()`); assert.ok(await waitFor(() => g.share === 'off')); assert.ok(await status(h, '/^Off\\./'));
      await h.evalJs(`document.getElementById('regSwitch').click()`); assert.ok(await waitFor(() => g.share === 'on'));
      assert.ok(Date.now() - reports(h)[0].at < 5000, 'control: on again while the first report is still on its way');
      await sleep(9000); const at = reports(h).map((r) => r.at); assert.ok(at.slice(1).every((x, i) => x - at[i] >= 5900), 'never two at once: ' + at.map((x) => x - at[0]));
    });
  });
  await t.test('S11 new firmware on the gateway while the page is open: the card follows the version that was reported', async () => {
    const RETRY = FAST + `(() => { const st = window.setTimeout; window.setTimeout = (f, ms, ...a) => st(f, f && f.name === 'maybeRegister' && ms >= 60000 ? 9000 : ms, ...a); })();`;
    await withPage({ share: 'on', reported: '2.0.0-beta.800', server: 404, script: RETRY }, async (h, g) => {
      await openSystem(h); assert.ok(await waitFor(() => reports(h).length >= 1)); assert.ok(await status(h, '/^Not sent yet\\./'));
      g.fw = '2.0.0-beta.901'; g.server = 201; assert.ok(await status(h, '/^Registered with 2\\.0\\.0-beta\\.901$/', 40000));
    });
  });
  // Which line on the screen stands for which field. A new field in the report, or a line that goes away, fails here.
  await t.test('S4 the list on the screen names every field that is really sent', async () => {
    const LINES = { 'Firmware version and board type': ['fw', 'board'], 'ESP32-S3 type and memory size': ['chip', 'flash_mb', 'psram_mb'], 'Wi-Fi or cable, and whether the board has a network port': ['net', 'wired'],
      'Your location, if set, rounded to about 11 km': ['lat', 'lon'], 'Whether remote telemetry is allowed': ['consent'], 'The gateway ID, also used by remote telemetry': ['uid'] };
    await withPage({ share: 'on', reported: '2.0.0-beta.800' }, async (h) => {
      await openSystem(h); assert.ok(await status(h, '/^Registered with 2\\.0\\.0-beta\\.900$/'));
      await h.evalJs(`document.getElementById('regMore').click()`);
      const d = await h.evalJs(`({ list: [].map.call(document.querySelectorAll('.rtel-modal li'), function (l) { return l.textContent; }), text: document.querySelector('.rtel-modal').textContent })`);
      assert.deepEqual(d.list, Object.keys(LINES)); assert.match(d.text, /^Gateway registration.*once, and again after each firmware update:/); assert.match(d.text, /The server also sees your internet address, your operating system,/);
      assert.deepEqual(names(reports(h)[0]), d.list.flatMap((l) => LINES[l]).sort());
    });
  });
});
