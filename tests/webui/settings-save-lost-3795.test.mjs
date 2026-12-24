// TASK-3795: a changed setting is never lost while the page saves, and a save without an answer says so.
// Real page (SAT Settings tab) with a fake device: one Chrome, the cases run one after the other.
//   node --test --test-force-exit tests/webui/settings-save-lost-3795.test.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { startPage, CHROME } from './lib/page-harness.mjs';

const MIN = 'satboilerminpower', MAX = 'satboilercapacity';
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const row = (k) => `document.querySelector('#satSetL4 .srow[data-key="${k}"]')`;
const skip = CHROME ? false : 'no Chrome found';

function fakeDevice() {
  const dev = { v: { [MIN]: 0, [MAX]: 24 }, posts: [] };
  dev.api = (m, p, s, body) => {
    if (p.endsWith('/v2/settings')) {
      if (m === 'POST') {
        const j = JSON.parse(body); dev.posts.push([j.name, '' + j.value]);
        dev.v[j.name] = +j.value; return { ok: true };
      }
      return { satenabled: { value: true, type: 'b' }, ui_onboarded: { value: true, type: 'b' }, sat_onboarded: { value: true, type: 'b' },
        [MIN]: { value: dev.v[MIN], type: 'f', min: 0, max: 100 }, [MAX]: { value: dev.v[MAX], type: 'f', min: 1, max: 100 } };
    }
    if (p.endsWith('/v2/sat/status')) return { sat: { enabled: true, boiler_min_power: dev.v[MIN] } };
    return undefined;
  };
  return dev;
}

// __mode: 'slow' = the page gets the answer 3 s after the device stored the value; 'never' = the request gets no answer
const BEFORE = `window.__toasts=[];window.__mode='';(function(){var f=window.fetch;window.fetch=function(u,o){
  if(o&&o.method==='POST'&&/v2\\/settings$/.test(u)){
    if(window.__mode==='never')return new Promise(function(){});
    var bad=window.__refuse&&JSON.parse(o.body).name===window.__refuse;
    if(bad)return Promise.resolve(new Response('{}',{status:400}));
    if(window.__mode==='slow'){var p=f.apply(this,arguments);return p.then(function(r){return new Promise(function(k){setTimeout(function(){k(r)},3000)})});}
  } return f.apply(this,arguments);};})();
  setInterval(function(){var t=document.getElementById('toast');if(t&&t.classList.contains('show')&&window.__toasts.slice(-1)[0]!==t.textContent)window.__toasts.push(t.textContent)},50);`;

test('a setting changed during a save is kept, and a save without an answer says "Save failed"', { skip }, async (tc) => {
  const dev = fakeDevice();
  const h = await startPage({ beforeScript: BEFORE, api: dev.api });
  const type = (k, v) => h.evalJs(`(function(){var i=${row(k)}.querySelector('input');i.focus();i.value='${v}';i.dispatchEvent(new Event('input',{bubbles:true}))})()`);
  const click = (id) => h.evalJs(`document.getElementById('${id}').click()`);
  const mode = (m) => h.evalJs(`window.__mode='${m}';window.__refuse='';window.__toasts=[]`);
  const st = () => h.evalJs(`({min:${row(MIN)}.querySelector('input').value,max:${row(MAX)}.querySelector('input').value,unsaved:document.getElementById('satDirtyCount').textContent,` +
    `bar:document.getElementById('satSaveBar').classList.contains('show'),marks:[...document.querySelectorAll('#satSetL4 .srow.dirty')].map(function(r){return r.dataset.key}),toasts:window.__toasts})`);
  const reset = async (min, max) => {   // a clean page state between two cases
    await mode(''); await click('satBtnDiscard'); await sleep(200);
    await type(MIN, min); await type(MAX, max); await click('satBtnSave'); await sleep(1500);
    assert.deepEqual([dev.v[MIN], dev.v[MAX], (await st()).unsaved], [+min, +max, '0'], 'the case starts clean');
    assert.ok(await h.until(`!document.getElementById('toast').classList.contains('show')`, 8000), 'the "Settings saved" of this preparation is gone');
    dev.posts.length = 0;
  };
  try {
    assert.ok(await h.until(`!!document.querySelector('.connsum')`, 40000), 'the page started');
    await sleep(3000);
    await h.evalJs(`document.querySelector('.seg[data-page="sat"]').click()`); await sleep(800);
    await h.evalJs(`[...document.querySelectorAll('.subtab,button')].find(b=>/^SAT Settings/i.test(b.textContent.trim())&&!b.closest('nav')).click()`);
    for (let i = 0; i < 12 && !(await h.evalJs(`!!${row(MIN)}`)); i++) await h.evalJs(`(function(){var b=document.querySelectorAll('#satSetRail .rail-item');if(b[${i}])b[${i}].click()})()`);
    assert.ok(await h.evalJs(`!!${row(MIN)} && !!${row(MAX)} && !!document.getElementById('satBtnDiscard')`), 'both rows are there');

    await tc.test('another value typed during the save stays unsaved, keeps the focus, and the next save writes it', async () => {
      await reset('1', '24'); await mode('slow');
      await type(MIN, '8.5'); await click('satBtnSave'); await sleep(1000); await type(MIN, '4'); await sleep(3500);
      const s = await st();
      assert.deepEqual([s.min, s.unsaved, s.bar, s.marks, dev.v[MIN]], ['4', '1', true, [MIN], 8.5]);
      assert.equal(await h.evalJs(`document.activeElement === ${row(MIN)}.querySelector('input')`), true, 'typing can go on');
      await mode(''); await click('satBtnSave'); await sleep(1500);
      assert.deepEqual([dev.v[MIN], (await st()).unsaved], [4, '0']);
    });

    await tc.test('the old value typed back during the save counts as a change', async () => {
      await reset('1', '24'); await mode('slow');
      await type(MIN, '8.5'); await click('satBtnSave'); await sleep(1000); await type(MIN, '1'); await sleep(3500);
      const s = await st();
      assert.deepEqual([s.min, s.unsaved, dev.v[MIN]], ['1', '1', 8.5]);
    });

    await tc.test('Save pressed again during the save writes the newer value after it', async () => {
      await reset('1', '24'); await mode('slow');
      await type(MIN, '8.5'); await click('satBtnSave'); await sleep(1000); await type(MIN, '4'); await click('satBtnSave'); await sleep(500);
      assert.deepEqual(dev.posts, [[MIN, '8.5']], 'one write at a time');
      await sleep(7000);
      assert.deepEqual([dev.posts, dev.v[MIN], (await st()).unsaved], [[[MIN, '8.5'], [MIN, '4']], 4, '0']);
    });

    await tc.test('no answer: "Save failed" within 15 s and the change stays unsaved', async () => {
      await reset('1', '24'); await mode('never');
      await type(MIN, '6'); await click('satBtnSave');
      let ms = 0; for (; ms < 15000 && !(await st()).toasts.includes('Save failed'); ms += 250) await sleep(250);
      const s = await st();
      assert.deepEqual([s.toasts, s.min, s.unsaved, s.bar], [['Save failed'], '6', '1', true]);
      await mode(''); await click('satBtnSave'); await sleep(1500);
      assert.deepEqual([dev.v[MIN], (await st()).unsaved], [6, '0'], 'a new save works');
    });

    await tc.test('of two settings only the refused one stays unsaved', async () => {
      await reset('1', '24'); await h.evalJs(`window.__toasts=[];window.__refuse='${MIN}'`);
      await type(MAX, '30'); await type(MIN, '7'); await click('satBtnSave'); await sleep(1500);
      const s = await st();
      assert.deepEqual([s.toasts, s.unsaved, s.marks, dev.v[MAX], dev.v[MIN]], [['Save failed'], '1', [MIN], 30, 1]);
    });
    assert.deepEqual(h.exceptions, []);
  } finally { await h.close(); }
});
