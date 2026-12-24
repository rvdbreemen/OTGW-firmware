// TASK-3783: the two boiler power rows in SAT Settings. A value that the boiler reports (MsgID 15) is shown and cannot be
// edited, per row; without a report the row is open. Real page with a fake device, one Chrome.
//   node --test --test-force-exit tests/webui/sat-boiler-rows-reported-3783.test.mjs   (SHOT_DIR=<dir> also writes screenshots)
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { startPage, CHROME } from './lib/page-harness.mjs';

const MIN = 'satboilerminpower', MAX = 'satboilercapacity', DHW = 'satdhwcapacity';
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const row = (k) => `document.querySelector('#satSetL4 .srow[data-key="${k}"]')`;
const skip = CHROME ? false : 'no Chrome found';
const B = (value) => ({ value, type: 'b' });

// window.__slow = ms: the page gets the answer of its next settings write that much later (the device has it at once)
const BEFORE = `(function(){ var f = window.fetch; window.fetch = function (u, o) { var p = f.apply(this, arguments), ms = window.__slow;
  if (!ms || !o || o.method !== 'POST' || !/v2\\/settings$/.test(u)) return p;
  window.__slow = 0; return p.then(function (r) { return new Promise(function (k) { setTimeout(function () { k(r); }, ms); }); }); }; })()`;

test('SAT Settings: a reported boiler value is read-only, the other row stays open', { skip, timeout: 190000 }, async (tc) => {
  const rep = { max: 0, min: 0 }, posts = [];
  let stored = 28;   // the firmware saves a reported value in the setting
  const h = await startPage({ beforeScript: BEFORE, api: (m, p, s, body) => {
    if (p.endsWith('/v2/settings')) {
      if (m === 'POST') {   // like the firmware: no value is a 400
        const j = JSON.parse(body); posts.push([j.name, j.value]);
        return j.value === undefined ? { __status: 400 } : { ok: true };
      }
      return { satenabled: B(true), ui_onboarded: B(true), sat_onboarded: B(true),
        [MIN]: { value: 5, type: 'f', min: 0, max: 100 }, [MAX]: { value: 28, type: 'f', min: 1, max: 100 }, [DHW]: { value: 0, type: 'f', min: 0, max: 100 } };
    }
    if (p.endsWith('/v2/sat/status')) return { enabled: true, boiler_capacity: stored, boiler_min_power: 5,
      power_max_kw: rep.max || stored, power_max_source: rep.max ? 'boiler' : 'setting', power_min_kw: rep.min || 5, power_min_source: rep.min ? 'boiler' : 'setting',
      power_max_boiler_kw: rep.max, power_min_boiler_kw: rep.min };
    return undefined;
  } });
  const st = async () => JSON.parse(await h.evalJs(`JSON.stringify([${row(MAX)}, ${row(MIN)}].map(function (r) { var i = r.querySelector('input'); return [i.value, i.readOnly]; }))`));
  const until = (k, v, ro) => h.until(`(function(){ var i = ${row(k)}.querySelector('input'); return i.value === '${v}' && i.readOnly === ${ro}; })()`, 45000);
  try {
    assert.ok(await h.until(`!!document.querySelector('.connsum')`, 40000), 'the page started');
    await sleep(3000);
    await h.evalJs(`document.querySelector('.seg[data-page="sat"]').click()`); await sleep(800);
    await h.evalJs(`[...document.querySelectorAll('.subtab,button')].find(b=>/^SAT Settings/i.test(b.textContent.trim())&&!b.closest('nav')).click()`);
    for (let i = 0; i < 12 && !(await h.evalJs(`!!${row(MIN)}`)); i++) await h.evalJs(`(function(){var b=document.querySelectorAll('#satSetRail .rail-item');if(b[${i}])b[${i}].click()})()`);
    assert.ok(await h.evalJs(`!!${row(MIN)} && !!${row(MAX)}`), 'both rows are there');

    await tc.test('no report: both rows are open and show the setting', async () => {
      assert.deepEqual(await st(), [['28', false], ['5', false]]);
    });
    await tc.test('the boiler starts to report its maximum: that row shows it read-only and drops an unsaved edit', async () => {
      await h.evalJs(`(function(){ var i = ${row(MAX)}.querySelector('input'); i.value = '30'; i.dispatchEvent(new Event('input', { bubbles: true })); })()`);
      assert.equal(await h.evalJs(`document.getElementById('satDirtyCount').textContent`), '1');
      rep.max = 35;
      assert.ok(await until(MAX, '35.0', true), JSON.stringify(await st()));
      assert.deepEqual((await st())[1], ['5', false], 'the minimum stays open');
      assert.equal(await h.evalJs(`document.getElementById('satDirtyCount').textContent`), '0', 'nothing left to save');
      assert.match(await h.evalJs(`${row(MAX)}.innerText`), /reported by the boiler/);
      if (process.env.SHOT_DIR) { await h.evalJs(`${row(MAX)}.scrollIntoView({ block: 'center' })`); await sleep(300); await h.shot(process.env.SHOT_DIR + '/3783-rows-desktop.png'); }
    });
    await tc.test('no report any more (a restarted gateway): the row opens again with the value the firmware saved meanwhile', async () => {
      rep.max = 0; stored = 35;
      assert.ok(await until(MAX, '35', false), JSON.stringify(await st()));
    });
    assert.deepEqual(posts.filter((w) => /^satboiler/.test(w[0])), [], 'the page wrote no boiler value');
    await tc.test('the first report arrives while the page saves: that field is left out, the fields after it are still saved', async () => {
      posts.length = 0;
      for (const [k, v] of [[MIN, '6'], [MAX, '30'], [DHW, '20']]) await h.evalJs(`(function(){ var i = ${row(k)}.querySelector('input'); i.value = '${v}'; i.dispatchEvent(new Event('input', { bubbles: true })); })()`);
      await h.evalJs(`window.__slow = 9000; document.getElementById('satBtnSave').click()`);
      await sleep(300); rep.max = 35;   // the next status poll (every 5 s) comes before the answer to the first write, and the answer before SAVE_TIMEOUT_MS (12 s, TASK-3795)
      assert.ok(await until(MAX, '35.0', true), JSON.stringify(await st()));
      assert.deepEqual(posts.map((w) => w[0]), [MIN], 'the save is still busy with the first field');
      await h.until(`!document.getElementById('satSaveBar').classList.contains('show')`, 25000);
      assert.deepEqual(posts.map((w) => [w[0], '' + w[1]]), [[MIN, '6'], [DHW, '20']]);
      assert.equal(await h.evalJs(`document.getElementById('satDirtyCount').textContent`), '0', 'nothing is left unsaved');
    });
    assert.deepEqual(h.exceptions, []);
  } finally { await h.close(); }
});
