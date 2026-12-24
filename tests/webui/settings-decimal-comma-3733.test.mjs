// TASK-3733: a decimal comma typed in a number setting is posted as a point, and text that is not a number stops the
// whole save with a message that names the field. Before, "0,69" was posted as typed and the firmware stored 0.
// Real v2.html/v2.js in headless Chrome against a fake device (synthetic data); the values are typed with key events.
//
// Run: node --test tests/webui/settings-decimal-comma-3733.test.mjs
// Old-vs-fix: OTGW_DATA_DIR=<an older copy of data/> shows it red.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { startPage, CHROME } from './lib/page-harness.mjs';

const SETTINGS = {
  hostname: { value: 'otgw', type: 's', maxlen: 32 }, satenabled: { value: 'true', type: 'b' }, satsource: { value: 1, type: 'i' },
  satminconsumption: { value: '0.30', type: 'f', min: 0, max: 8 }, satmaxconsumption: { value: '2.50', type: 'f', min: 0, max: 8 },
  satwindowminsec: { value: 60, type: 'i', min: 10, max: 600 },
};
const STATUS = { enabled: true, active: true, boiler_status: 'idle', target_temp: 20, room_temp: 19.5 };
const skip = !CHROME && 'no Chrome';

async function open(refuse) {
  const h = await startPage({ api: (m, p) => {
    if (p.endsWith('/v2/settings')) return m === 'GET' ? { settings: SETTINGS } : refuse ? { __status: 400, error: { status: 400, message: 'value must be a number' } } : { ok: true };
    if (p.endsWith('/v2/sat/status')) return STATUS;
    return undefined; } });
  await h.evalJs(`document.querySelector('.seg[data-page="sat"]').click()`);
  assert.ok(await h.until(`!!document.querySelector('#satSetL4 .srow[data-key="satminconsumption"] input')`), 'settings rendered');
  await h.evalJs(`document.querySelector('.satview-btn[data-sv="settings"]').click()`);
  h.type = async (key, text) => {
    const sel = `#satSetL4 .srow[data-key="${key}"] input`;
    // a row exists only while its topic is on show: walk the topics of the rail until it is there
    const topic = await h.evalJs(`(function(){ var on = function () { var i = document.querySelector('${sel}'); return !!(i && i.offsetParent); };
      if (on()) return true;
      var ids = [].map.call(document.querySelectorAll('#satSetRail .rail-item[data-topic]'), function (b) { return b.dataset.topic; });
      return ids.some(function (id) { document.querySelector('#satSetRail .rail-item[data-topic="' + id + '"]').click(); return on(); }); })()`);
    assert.ok(topic, key + ' is on show');
    await h.evalJs(`(function(){ var i = document.querySelector('${sel}'); i.focus(); i.select(); })()`);
    await h.send('Input.dispatchKeyEvent', { type: 'keyDown', key: 'Delete', code: 'Delete', windowsVirtualKeyCode: 46 });
    await h.send('Input.dispatchKeyEvent', { type: 'keyUp', key: 'Delete', code: 'Delete', windowsVirtualKeyCode: 46 });
    for (const c of text) {
      await h.send('Input.dispatchKeyEvent', { type: 'keyDown', key: c, text: c, unmodifiedText: c });
      await h.send('Input.dispatchKeyEvent', { type: 'keyUp', key: c });
    }
    return h.evalJs(`(function(){ var i = document.querySelector('${sel}'); return JSON.stringify({ value: i.value, bad: i.validity.badInput }); })()`);
  };
  h.save = async () => {
    await h.evalJs(`document.getElementById('toast').textContent = ''; document.getElementById('satBtnSave').click()`);
    await h.until(`document.getElementById('toast').textContent !== ''`, 8000);
    return JSON.parse(await h.evalJs(`JSON.stringify({ text: document.getElementById('toast').textContent, err: document.getElementById('toast').classList.contains('err') })`));
  };
  h.posts = () => h.log.filter((l) => l.startsWith('POST /api/v2/settings ')).map((l) => JSON.parse(l.slice(l.indexOf('{'))));
  h.shown = (key) => h.evalJs(`document.querySelector('#satSetL4 .srow[data-key="${key}"] input').value`);
  return h;
}

test('a comma is posted as a point, a point stays, and the page shows the stored text', { skip }, async () => {
  const h = await open();
  try {
    await h.type('satminconsumption', '0,69'); await h.type('satmaxconsumption', '1.75');
    const toast = await h.save();
    assert.equal(toast.err, false, toast.text);
    assert.deepEqual(h.posts(), [{ name: 'satminconsumption', value: '0.69' }, { name: 'satmaxconsumption', value: '1.75' }]);
    assert.equal(await h.shown('satminconsumption'), '0.69');
    assert.deepEqual(h.exceptions, []);
  } finally { await h.close(); }
});

test('text that is not a number: nothing is posted, the message names the field, the edit stays', { skip }, async () => {
  const h = await open();
  try {
    await h.type('satmaxconsumption', '1.75');
    for (const bad of ['0,6x', '1.234,5', '']) {
      await h.type('satminconsumption', bad);
      const toast = await h.save();
      assert.equal(toast.err, true, JSON.stringify(bad) + ' -> ' + toast.text);
      assert.match(toast.text, /minimum|min/i, toast.text);
      if (bad) assert.ok(toast.text.includes('"' + bad + '"'), toast.text);
      assert.ok(!/\{\{|settings\./.test(toast.text), 'the text is filled in: ' + toast.text);
      assert.deepEqual(h.posts(), [], JSON.stringify(bad) + ' posted something');
      assert.equal(await h.shown('satminconsumption'), bad);
    }
    assert.deepEqual(h.exceptions, []);
  } finally { await h.close(); }
});

test('a whole-number field refuses "1,5" typed with the keyboard and takes a whole number', { skip }, async () => {
  const h = await open();
  try {
    // a number field would drop the comma here and hold 455
    assert.equal(JSON.parse(await h.type('satwindowminsec', '45,5')).value, '45,5');
    const toast = await h.save();
    assert.equal(toast.err, true, toast.text);
    assert.deepEqual(h.posts(), []);
    // a text field takes every character: none of these may reach the device
    for (const bad of ['abc', '1e3', '4 5', '']) {
      assert.equal(JSON.parse(await h.type('satwindowminsec', bad)).value, bad);
      const t = await h.save();
      assert.equal(t.err, true, JSON.stringify(bad) + ' -> ' + t.text);
      assert.deepEqual(h.posts(), [], JSON.stringify(bad));
    }
    await h.type('satwindowminsec', '45');
    assert.equal((await h.save()).err, false);
    assert.deepEqual(h.posts(), [{ name: 'satwindowminsec', value: '45' }]);
  } finally { await h.close(); }
});

test('a 400 of the firmware shows an error, also for a page without the check', { skip }, async () => {
  const h = await open(true);
  try {
    await h.type('satminconsumption', '0.5');
    const toast = await h.save();
    assert.equal(toast.err, true, toast.text);
  } finally { await h.close(); }
});
