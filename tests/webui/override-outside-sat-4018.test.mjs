// TASK-4018: while SAT is on, Home shows the outside temperature that SAT uses. An OT= override (MsgID 27) has its label on the tile only
// when it is that value; the badge and the panel always have it. The cases of the rule itself: override-outside-sat-rule-4018.test.mjs.
//
// The REAL v2.html/v2.js in headless Chrome against a fake device. OTGW_DATA_DIR points at an old data/ for the red run.
// OTGW_SHOT_DIR=<dir> also writes screenshots.
//
// Run: node --test tests/webui/override-outside-sat-4018.test.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import path from 'node:path';
import { startPage, CHROME } from './lib/page-harness.mjs';

const skip = !CHROME && 'no Chrome';
const SHOTS = process.env.OTGW_SHOT_DIR;
const row = (age_s) => ({ id: 27, label: 'Toutside', friendly: 'Outside Temperature', kind: 'answer', value: 19.7, age_s });
// per view: the value, the label next to it, the badge
const HOME = `(function () {
  var out = {};
  ['a', 'b', 'c'].forEach(function (d) {
    window.OTGWv2.showDesign(d); window.OTGWv2.renderActive();
    var n = document.querySelector('.design.active [data-ovr="outside"]'), b = document.querySelector('.design.active .ovr-badge');
    var s = (d === 'c' ? n.parentNode.querySelector('.val') : document.getElementById(d + 'Out')).textContent, m = /-?\\d+(\\.\\d+)?(?=°)/.exec(s);
    out[d] = [m ? +m[0] : s.indexOf('—') >= 0 ? null : 'unreadable: ' + s, n.hidden ? '' : n.firstChild.textContent, b.classList.contains('hidden') ? '' : b.textContent.trim()];
  });
  window.OTGWv2.showDesign('a'); window.OTGWv2.renderActive();
  out.chip = [].map.call(document.querySelectorAll('#aStrip .mchip'), function (c) { return c.textContent; }).filter(function (x) { return /^Outside/.test(x); }).join();   // the strip of a phone
  return out;
})()`;
const same = (v, label, badge = '1 override') => ({ a: [v, label, badge], b: [v, label, badge], c: [v, label, badge], chip: 'Outside ' + (v === null ? '—' : v.toFixed(1) + '°') + label });
const SENSOR = { outside_temp: 3.2, outside_src: 'sensor', outside_temp_age_s: 40 };

for (const [name, sat, want, age = 5] of [
  ['another value', SENSOR, same(3.2, '')],
  ['the override itself', { outside_temp: 19.699219, outside_src: 'sensor', outside_temp_age_s: 5 }, same(19.7, 'Override')],
  ['no valid value', { outside_temp: 3.4, outside_src: 'none', outside_temp_age_s: -1, outside_temp_missing: true }, same(null, '')],
  ['another value than an override of 6 minutes ago', SENSOR, same(3.2, '', 'Last seen override'), 360],
  ['nothing because it is off', { ...SENSOR, enabled: false, active: false }, same(19.7, 'Override')],
]) {
  test('Home with an OT= override while SAT uses ' + name, { skip }, async () => {
    const seen = {};
    const h = await startPage({ width: 1280, height: 900, api: (m, p) => {
      if (p.endsWith('/v2/health')) return { health: { otgwconnected: true, mqttconnected: true, boiler_age_s: 3, wifirssi: -60, otcommandinterface: 'PIC' } };
      if (p.endsWith('/v2/otgw/overrides')) { seen.ovr = true; return { overrides: [row(age)] }; }
      if (p.endsWith('/v2/sat/status')) { seen.sat = true; return { sat: { enabled: true, active: true, target_temp: 20, room_temp: 19.4, room_temp_source: 'thermostat', ...sat } }; }
      return undefined;
    } });
    try {
      assert.ok(await h.until('!!window.OTGWv2', 20000), 'the page started');
      // Before the first answer of SAT the page shows no value either, so both answers must be there first.
      for (let i = 0; i < 150 && !(seen.ovr && seen.sat); i++) await h.sleep(100);
      assert.ok(seen.ovr && seen.sat, 'the page asked for both: ' + JSON.stringify(seen));
      await h.sleep(1000);
      const got = await h.evalJs(HOME);
      if (SHOTS) for (const width of [1280, 375]) {
        await h.resize(width, 900);
        for (const d of ['a', 'b', 'c']) {
          await h.evalJs(`window.OTGWv2.showDesign('${d}'); window.OTGWv2.renderActive()`); await h.sleep(300);
          await h.shot(path.join(SHOTS, name.replace(/\W+/g, '-') + `-${d}-${width}.png`));
        }
      }
      assert.deepEqual(got, want);
      await h.evalJs(`document.getElementById('aOvrBadge').click()`);
      assert.match(await h.evalJs(`(function () { var p = document.getElementById('ovrPanel'); return p.classList.contains('show') ? p.textContent : 'closed'; })()`), /MsgID 27 · .*19\.7°/, 'the panel has the override');
      assert.deepEqual(h.exceptions, []);
    } finally { await h.close(); }
  });
}

test('SAT is switched off and on again: the tile follows without a reload', { skip }, async () => {
  let sat = { ...SENSOR, enabled: true, active: true }, asked = 0;
  const h = await startPage({ width: 1280, height: 900, api: (m, p) => {
    if (p.endsWith('/v2/health')) return { health: { otgwconnected: true, mqttconnected: true, boiler_age_s: 3, wifirssi: -60, otcommandinterface: 'PIC' } };
    if (p.endsWith('/v2/otgw/overrides')) return { overrides: [row(5)] };
    if (p.endsWith('/v2/sat/status')) { asked++; return { sat }; }
    return undefined;
  } });
  const out = (v) => `document.getElementById('aOut').textContent === '${v}' && document.querySelector('.schem-ovr [data-ovr="outside"]').hidden === ${v === '3.2°'}`;
  try {
    assert.ok(await h.until(out('3.2°'), 30000), 'SAT on: its own value');
    sat = { ...SENSOR, enabled: false, active: false };
    assert.ok(await h.until(out('19.7°'), 60000), 'SAT off: the override with its label; answers: ' + asked);
    sat = { ...SENSOR, enabled: true, active: true };
    assert.ok(await h.until(out('3.2°'), 60000), 'SAT on again; answers: ' + asked);
    assert.deepEqual(h.exceptions, []);
  } finally { await h.close(); }
});
