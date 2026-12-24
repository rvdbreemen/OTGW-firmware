// TASK-3795 (note): a boiler power row that is not on the screen when the boiler stops reporting its power. The firmware saved the
// reported value in the setting meanwhile (TASK-3784); when the row is drawn again it shows that value, not the one the page read first.
//   P1  the row was on the screen while the boiler reported, another topic is open when the report ends
//   P2  the row was never on the screen while the boiler reported
//   P3  an edit that is not saved yet stays, also after a change of topic
// Real page with a fake device, synthetic data.
//
// Run: node --test tests/webui/sat-boiler-row-offscreen-3795.test.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { startPage, CHROME, sleep } from './lib/page-harness.mjs';

const MAX = 'satboilercapacity', MIN = 'satboilerminpower';
const skip = CHROME ? false : 'no Chrome found';
const B = (value) => ({ value, type: 'b' });
const row = (k) => `document.querySelector('#satSetL4 .srow[data-key="${k}"]')`;

async function using(fn) {
  const dev = { rep: 0, stored: 28, status: 0, posts: [] };
  const h = await startPage({ api: (m, p, s, body) => {
    if (p.endsWith('/v2/settings')) {
      if (m === 'POST') { dev.posts.push(JSON.parse(body).name); return { ok: true }; }
      return { satenabled: B(true), ui_onboarded: B(true), sat_onboarded: B(true), satweatherenable: B(false),
        [MIN]: { value: 5, type: 'f', min: 0, max: 100 }, [MAX]: { value: dev.stored, type: 'f', min: 1, max: 100 } };
    }
    if (p.endsWith('/v2/sat/status')) {
      dev.status++;
      return { enabled: true, boiler_capacity: dev.stored, boiler_min_power: 5, power_max_kw: dev.rep || dev.stored, power_max_source: dev.rep ? 'boiler' : 'setting',
        power_min_kw: 5, power_min_source: 'setting', power_max_boiler_kw: dev.rep, power_min_boiler_kw: 0 };
    }
    return undefined;
  } });
  try {
    assert.ok(await h.until(`!!document.querySelector('.connsum')`, 40000), 'the page started');
    await sleep(3000);
    await h.evalJs(`document.querySelector('.seg[data-page="sat"]').click()`); await sleep(800);
    await h.evalJs(`[...document.querySelectorAll('.subtab,button')].find(b=>/^SAT Settings/i.test(b.textContent.trim())&&!b.closest('nav')).click()`);
    const n = await h.evalJs(`document.querySelectorAll('#satSetRail .rail-item').length`);
    let at = -1;
    for (let i = 0; i < n && at < 0; i++) { await topic(h, i); if (await h.evalJs(`!!${row(MAX)}`)) at = i; }
    assert.ok(at >= 0 && n > 1, 'the topic with the row');
    const away = async () => { await topic(h, at ? 0 : 1); assert.equal(await h.evalJs(`!!${row(MAX)}`), false, 'the row is not on the page'); };
    await fn(h, dev, { away, back: () => topic(h, at) });
    assert.deepEqual(h.exceptions, []);
  } finally { await h.close(); }
}
const topic = (h, i) => h.evalJs(`document.querySelectorAll('#satSetRail .rail-item')[${i}].click()`);
const show = (h) => h.evalJs(`(function(){ var i = ${row(MAX)}.querySelector('input'); return { value: i.value, readOnly: i.readOnly }; })()`);
// two more status answers that hold the new state: the second one is only asked after the first was handled
async function polled(dev) { const n = dev.status; for (let i = 0; i < 600 && dev.status < n + 2; i++) await sleep(100); assert.ok(dev.status >= n + 2, 'the page polls the SAT status'); await sleep(500); }

test('P1 the report ends while another topic is open', { skip, timeout: 180000 }, () => using(async (h, dev, go) => {
  dev.rep = 35; await polled(dev);
  assert.deepEqual(await show(h), { value: '35.0', readOnly: true });
  await go.away();
  dev.rep = 0; dev.stored = 35; await polled(dev);
  await go.back();
  assert.deepEqual(await show(h), { value: '35', readOnly: false });
  assert.deepEqual(dev.posts.filter((k) => /^satboiler/.test(k)), [], 'the page wrote nothing');
}));

test('P2 the row was not on the page during the whole report', { skip, timeout: 180000 }, () => using(async (h, dev, go) => {
  await go.away();
  dev.rep = 35; await polled(dev);
  dev.rep = 0; dev.stored = 35; await polled(dev);
  await go.back();
  assert.deepEqual(await show(h), { value: '35', readOnly: false });
}));

test('P3 an edit that is not saved yet stays', { skip, timeout: 180000 }, () => using(async (h, dev, go) => {
  await h.evalJs(`(function(){ var i = ${row(MAX)}.querySelector('input'); i.value = '30'; i.dispatchEvent(new Event('input', { bubbles: true })); })()`);
  await go.away(); await polled(dev); await go.back();
  assert.deepEqual(await show(h), { value: '30', readOnly: false });
}));
