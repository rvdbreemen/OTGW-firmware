// The otmonitor answer goes out in pieces. When the gateway runs out of memory halfway it breaks the connection and never sends the
// closing piece. This file shows what a real browser makes of that: the answer counts as failed, the page keeps the values and the
// rows it had, and it asks again at its next turn.
//
//   B1  broken off between two values, the way whole entries per piece break off
//   B2  broken off just before the closing braces
//   B3  all the JSON has arrived and only the closing piece is missing: valid text, still not a complete answer
//   C1  control: the same short list, but closed properly. The page then takes it and drops the missing row, so B1 to B3 can go red
//
// Real v2.html/v2.js in headless Chrome against a fake device. That the FIRMWARE breaks off without a closing piece is not shown here;
// the host test of the sending code does that. Run: node --test tests/webui/otmonitor-broken-off-3788.test.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { startPage, CHROME } from './lib/page-harness.mjs';

const skip = !CHROME && 'no Chrome';
const E = (value, epoch) => ({ value, unit: '°C', epoch });
const OLD = { boilertemperature: E(71.3, 101), roomtemperature: E(20.9, 101) };
const PART = { boilertemperature: E(41.7, 202) };                                  // what has arrived when the answer stops
const FULL = { boilertemperature: E(41.7, 202), roomtemperature: E(18.4, 202) };
const NEW = { boilertemperature: E(55.9, 303), roomtemperature: E(21.6, 303) };
const text = (o) => JSON.stringify({ otmonitor: o });

// Sends the text as one piece of a chunked answer, then either closes it properly or resets the connection.
const pieces = (body, closed) => ({ __raw: (q, s) => {
  s.writeHead(200, { 'content-type': 'application/json' });
  s.write(body, () => setTimeout(() => { if (closed) s.end(); else q.socket.resetAndDestroy(); }, 50));
} });

async function onValuesPage(fn) {
  let answer = { otmonitor: OLD };
  const h = await startPage({ api: (m, p) => {
    if (p.endsWith('/v2/otgw/otmonitor')) return answer;
    if (p.endsWith('/v2/sat/status')) return { enabled: false };
    if (p.endsWith('/v2/device/info')) return { device: { hostname: 'otgw', otdirectavailable: false, otcommandinterface: 'PIC' } };
    if (p.endsWith('/v2/health')) return { health: { otcommandinterface: 'PIC', otgwconnected: true, wifirssi: -60, rest_max_inflight: 2 } };
    return undefined;
  } });
  const asked = () => h.log.filter((l) => l.includes('/v2/otgw/otmonitor')).length;
  const table = () => h.evalJs(`document.querySelector('#valTable tbody').textContent`);
  const shows = (v, ms) => h.until(`document.querySelector('#valTable tbody').textContent.indexOf('${v}') >= 0`, ms);
  try {
    assert.ok(await h.until(`!!document.querySelector('.connsum')`, 60000), 'v2.js started');
    // Monitor > Values asks for otmonitor every 2 s
    await h.evalJs(`document.querySelector('.seg[data-page="monitor"]').click()`);
    await h.evalJs(`document.querySelector('#page-monitor .subtab[data-tab="mvalues"]').click()`);
    assert.ok(await shows('71.3', 20000), 'the first complete answer is on the page');
    await fn({ h, asked, table, shows, set: (a) => { answer = a; } });
    assert.deepEqual(h.exceptions, [], 'no script error');
  } finally { await h.close(); }
}

const CUTS = [
  ['B1 broken off between two values', text(PART).slice(0, -2)],
  ['B2 broken off before the closing braces', text(FULL).slice(0, -2)],
  ['B3 only the closing piece is missing', text(FULL)],
];
for (const [name, body] of CUTS) {
  test(`${name}: the old values stay and the page asks again`, { skip, timeout: 120000 }, async () => {
    await onValuesPage(async ({ h, asked, table, shows, set }) => {
      const n0 = asked();
      set(pieces(body, false));
      // three requests that broke off: the third one is only sent after the first two were dealt with
      const t0 = Date.now();
      while (asked() < n0 + 3 && Date.now() - t0 < 30000) await h.sleep(100);
      const n = asked() - n0;
      assert.ok(n >= 3, 'the page keeps asking after a broken answer (' + n + ' requests)');
      const seen = await table();
      assert.match(seen, /71\.3/, 'the last complete value stays');
      assert.match(seen, /20\.9/, 'the row that did not arrive stays');
      assert.doesNotMatch(seen, /41\.7|18\.4/, 'nothing of the broken answer is shown');
      set({ otmonitor: NEW });
      assert.ok(await shows('55.9', 20000), 'the next complete answer is shown');
    });
  });
}

test('C1 control: the same short list with a proper end is taken as complete', { skip, timeout: 120000 }, async () => {
  await onValuesPage(async ({ table, shows, set }) => {
    set(pieces(text(PART), true));
    assert.ok(await shows('41.7', 20000), 'the page takes the short answer');
    assert.doesNotMatch(await table(), /20\.9/, 'and drops the row that is not in it');
  });
});
