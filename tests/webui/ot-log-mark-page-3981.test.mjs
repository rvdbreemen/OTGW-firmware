// TASK-3981 with TASK-3976 (ADR-438): the firmware writes '*' in the place of '>' on a line where the gateway put in its own value.
// The page as a user sees it: Monitor > Log shows the line, Monitor > Statistics shows its value, and Home still fills.
//
// The REAL v2.html/v2.js in headless Chrome against a fake device. The '*' lines come from the real processOT() (see
// ot-log-override-mark-3976.test.mjs). OTGW_DATA_DIR=<data of 2.0.2> shows Statistics red.
// Not covered: a real gateway.
//
// Run: node --test tests/webui/ot-log-mark-page-3981.test.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import path from 'node:path';
import { startPage, CHROME } from './lib/page-harness.mjs';

const skip = !CHROME && 'no Chrome';
const WS = `(function () { window.__ws = []; window.WebSocket = function () { var s = this; s.readyState = 1; s.send = function () {}; s.close = function () {}; window.__ws.push(s);
  setTimeout(function () { if (s.onopen) s.onopen({}); }, 0); }; window.WebSocket.OPEN = 1;
  window.__lines = function (l) { l.forEach(function (x) { window.__ws.forEach(function (s) { if (s.onmessage) s.onmessage({ data: x }); }); }); }; })();`;
const LINES = [
  '12:00:00.000000 Thermostat         T801B0000  27 Read-Data         Toutside',
  '12:00:00.000000 Boiler             B401B0580  27 Read-Ack        - Toutside = 5.50 °C <ignored> ',
  '12:00:00.000000 Answer Thermostat  AC01B0AB3  27 Read-Ack        * Toutside = 10.70 °C',
  '12:00:01.000000 Request Boiler     R00740000 116 Read-Data         BurnerStarts',
  '12:00:01.000000 Boiler             B40744336 116 Read-Ack        > BurnerStarts = 17206 ',
  '12:00:02.000000 Thermostat         T90181480  24 Write-Data      > Tr = 20.50 °C',
  '12:00:03.000000 Boiler             B40192D00  25 Read-Ack        > Tboiler = 45.00 °C',
];

for (const width of [1280, 375]) {
  test(`the log, Statistics and Home with a '*' line, ${width} px`, { skip }, async () => {
    const h = await startPage({ width, height: 800, beforeScript: "try{localStorage.setItem('otgw.lang','en');localStorage.setItem('otgw-sim-prompted','1')}catch(e){}" + WS,
      api: (m, p) => p.endsWith('/v2/health') ? { health: { otgwconnected: true, mqttconnected: true, boiler_age_s: 3, wifirssi: -60, otcommandinterface: 'PIC' } } : undefined });
    try {
      assert.ok(await h.until(`!!window.__ws && window.__ws.length > 0`, 20000), 'the page opened its stream');
      await h.sleep(1000);
      await h.evalJs(`window.__lines(${JSON.stringify(LINES)})`);
      await h.sleep(400);
      const home = await h.evalJs(`[document.getElementById('aRoom') ? document.getElementById('aRoom').textContent : '', document.getElementById('aFlow').textContent].join('|')`);
      assert.match(home, /45\.0/, 'Home shows the flow temperature: ' + home);
      const tab = async (t) => { await h.evalJs(`document.querySelector('.seg[data-page="monitor"]').click();document.querySelector('.subtab[data-tab="${t}"]').click()`); await h.sleep(500); };
      await tab('mlog');
      const log = await h.evalJs(`[].map.call(document.querySelectorAll('#mlog .console'), function (e) { return e.getClientRects().length ? e.textContent : ''; }).join('')`);
      assert.ok(log.includes('* Toutside = 10.70 °C'), "the '*' line is in the log: " + log.slice(0, 300));
      await tab('mstats');
      const rows = await h.evalJs(`[].map.call(document.querySelectorAll('#statsTable tbody tr'), function (r) { return r.cells[0].textContent + '|' + r.cells[1].textContent + '|' + r.cells[5].textContent; })`);
      assert.ok(rows.includes('116|BurnerStarts|17206'), 'control, a normal line: ' + rows);
      assert.ok(rows.includes('27|Toutside|10.70 °C'), "the value of the '*' line: " + rows);
      if (process.env.OTGW_SHOT_DIR) await h.shot(path.join(process.env.OTGW_SHOT_DIR, `stats-3981-${width}.png`));
      assert.deepEqual(h.exceptions, []);
    } finally { await h.close(); }
  });
}
