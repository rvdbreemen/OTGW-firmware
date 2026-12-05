// TASK-3249 (ADR-318 decision 1): a screen that shows Open-Meteo weather values carries the credit link. Home shows
// OUTSIDE from the weather fetch only while model.wxValid is true; the credit is shown then and hidden when the value
// comes from the boiler sensor (MsgID 27). Each of the three Home designs has its own credit line.
// Real v2.html/v2.js in headless Chrome against a fake device. OTGW_DATA_DIR points at an old data/ for the red run.
//
// Run: node --test tests/webui/home-outside-credit-3249.test.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { startPage, CHROME } from './lib/page-harness.mjs';

const HEALTH = { health: { otgwconnected: true, mqttconnected: true, boiler_age_s: 3, wifirssi: -60 } };
const STATE = `(function () {
  return JSON.stringify([].map.call(document.querySelectorAll('[data-wx-credit]'), function (e) {
    var a = e.querySelector('a');
    return { design: e.closest('section').id, hidden: e.hidden || e.offsetParent === null && !e.closest('.design:not(.active)'),
      attrHidden: e.hidden, href: a && a.getAttribute('href'), target: a && a.target, rel: a && a.rel, link: a && a.textContent, text: e.textContent };
  }));
})()`;

async function load(weather) {
  const h = await startPage({ api: (m, p) => {
    if (p.endsWith('/v2/health')) return HEALTH;
    if (p.endsWith('/v2/sat/weather')) return weather;
    if (p.endsWith('/v2/otgw/otmonitor')) return { otmonitor: { outsidetemperature: { value: 3.5, unit: '°C', epoch: 100 } } };
    return undefined;
  } });
  return h;
}

test('Home credits Open-Meteo only while OUTSIDE comes from the weather fetch', { skip: !CHROME && 'no Chrome' }, async (t) => {
  let on, off;
  let h = await load({ enabled: true, valid: true, temperature: 8.3 });
  try {
    assert.ok(await h.until('window.OTGWv2 && window.OTGWv2.model.wxValid === true', 20000), 'weather valid after start-up');
    await h.sleep(500);
    on = JSON.parse(await h.evalJs(STATE));
  } finally { await h.close(); }
  h = await load({ enabled: true, valid: false });
  try {
    assert.ok(await h.until('window.OTGWv2 && window.OTGWv2.model.wxValid === false', 20000), 'page loaded');
    await h.sleep(3500);   // past the first weather poll
    off = JSON.parse(await h.evalJs(STATE));
  } finally { await h.close(); }

  await t.test('weather valid: one credit line per design (a, b, c), visible, with the link', () => {
    assert.deepEqual(on.map((e) => e.design).sort(), ['design-a', 'design-b', 'design-c']);
    for (const e of on) {
      assert.equal(e.attrHidden, false, e.design + ' shown');
      assert.equal(e.href, 'https://open-meteo.com/', e.design + ' href');
      assert.equal(e.target, '_blank'); assert.match(e.rel, /noopener/); assert.match(e.rel, /noreferrer/);
      assert.equal(e.link, 'Open-Meteo.com'); assert.match(e.text, /^Weather data by Open-Meteo\.com$/);
    }
  });
  await t.test('weather not valid (boiler sensor): the credit lines are hidden', () => {
    assert.equal(off.length, 3);
    for (const e of off) assert.equal(e.attrHidden, true, e.design + ' hidden');
  });
});
