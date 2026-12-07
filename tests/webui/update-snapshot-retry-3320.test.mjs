// TASK-3320 guard: the /update page reads the unit once before it offers the one-action update.
//
// Field report (gruijter, beta.566 to 577): the one device/info read had no retry, so one 503 or one
// slow answer turned the whole intake off ("The unit did not answer. Reload this page") and the
// same message was shown for every cause. This test cuts the real logic script out of
// src/OTGW-firmware/webui/update.html (id "updLogic") and runs snapshot() against a scripted unit
// and a virtual clock; nothing is re-implemented.
//
// Not covered: the DOM wiring of preflight() in the second script (checked as source text only,
// see the last test), a real XHR with a real Retry-After header, a real unit.
//
// Run: node --test tests/webui/update-snapshot-retry-3320.test.mjs
// OTGW_UPDATE_HTML=<path> runs the same test against another copy of the page (the red run).
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.join(HERE, '..', '..');
const PAGE = process.env.OTGW_UPDATE_HTML || path.join(ROOT, 'src', 'OTGW-firmware', 'webui', 'update.html');
const SRC = fs.readFileSync(PAGE, 'utf8');
function scriptByMarker(src, open) {
  const a = src.indexOf(open);
  if (a < 0) throw new Error('marker not found: ' + open);
  const s = a + open.length;
  return src.slice(s, src.indexOf('</script>', s));
}
const U = new Function(scriptByMarker(SRC, "<script id='updLogic'>") + '\nreturn OTGWUpd;')();

const INFO = JSON.stringify({ device: { fwversion: '2.0.0-beta.566+abc1234', hostname: 'otgw', ipaddress: '192.168.1.5', networkmode: 'wifi',
  board: 'esp32-combo', hardware_type: 'OTGW32', safeboot_available: true, app_ota_available: false, partition_layout: 'safeboot3', partition_layout_expected: 'safeboot3' } });
const HASH = JSON.stringify({ filesystem_check: { match: true, fs_hash: 'abc1234' } });

// script: the answers to /api/v2/device/info, in order; the last one repeats.
function fakeUnit(script) {
  const log = { info: 0, sleeps: [] };
  const io = {
    now: () => 0,
    sleep: (ms) => { log.sleeps.push(ms); return Promise.resolve(); },
    req: (method, url) => {
      if (url.indexOf('/api/v2/filesystem/hash-check') === 0) return Promise.resolve({ status: 200, text: HASH });
      if (url.indexOf('/api/v2/device/info') === 0) {
        const a = script[Math.min(log.info, script.length - 1)];
        log.info++;
        return a.kind ? Promise.reject({ kind: a.kind, sentAll: false }) : Promise.resolve({ status: a.status, text: a.text === undefined ? '' : a.text, ra: a.ra });
      }
      return Promise.resolve({ status: 404, text: '' });
    },
  };
  return { io, log };
}

test('a 503 followed by a 200 still ends with the unit read (one-action update available)', async () => {
  const d = fakeUnit([{ status: 503, text: '{"error":"low memory"}' }, { status: 200, text: INFO }]);
  const s = await U.snapshot(d.io);
  assert.equal(s.ok, true, 'one 503 must not switch the one-action update off');
  assert.equal(s.ver, '2.0.0-beta.566+abc1234');
  assert.equal(d.log.info, 2);
});

test('Retry-After (header, seconds) sets the pause before the next try', async () => {
  const d = fakeUnit([{ status: 503, text: '', ra: '5' }, { status: 200, text: INFO }]);
  await U.snapshot(d.io);
  assert.deepEqual(d.log.sleeps, [5000]);
});

test('retry_after in the JSON body sets the pause when there is no header', async () => {
  const d = fakeUnit([{ status: 503, text: '{"error":"busy","retry_after":3}' }, { status: 200, text: INFO }]);
  await U.snapshot(d.io);
  assert.deepEqual(d.log.sleeps, [3000]);
});

test('three timeouts: three tries, not ok, the cause class is timeout', async () => {
  const d = fakeUnit([{ kind: 'timeout' }]);
  const s = await U.snapshot(d.io);
  assert.equal(s.ok, false);
  assert.equal(d.log.info, 3, 'up to 3 tries');
  assert.equal(s.cause, 'timeout');
});

test('the cause class tells busy, auth, not-json and other HTTP answers apart', async () => {
  const cases = [
    [{ status: 503, text: '' }, 'busy'],
    [{ status: 401, text: '' }, 'auth'],
    [{ status: 200, text: '<html>updater</html>' }, 'notjson'],
    [{ status: 200, text: '{"device":{}}' }, 'notjson'],
    [{ status: 500, text: '' }, 'http'],
    [{ kind: 'net' }, 'net'],
  ];
  for (const [answer, want] of cases) {
    const d = fakeUnit([answer]);
    const s = await U.snapshot(d.io);
    assert.equal(s.ok, false);
    assert.equal(s.cause, want, JSON.stringify(answer));
  }
});

test('a 401 is not retried (waiting does not fix a password)', async () => {
  const d = fakeUnit([{ status: 401, text: '' }]);
  await U.snapshot(d.io);
  assert.equal(d.log.info, 1);
});

test('a healthy unit is read once, without a pause', async () => {
  const d = fakeUnit([{ status: 200, text: INFO }]);
  const s = await U.snapshot(d.io);
  assert.equal(s.ok, true);
  assert.equal(d.log.info, 1);
  assert.deepEqual(d.log.sleeps, []);
});

test('preflight keeps the intake (GitHub box and file picker) when the unit cannot be read', () => {
  const a = SRC.indexOf('function preflight()');
  const body = SRC.slice(a, SRC.indexOf('var fsTxt', a));
  assert.ok(body.indexOf('if (!s.ok)') > 0, 'the not-ok branch exists');
  assert.ok(!/blockOne\(/.test(body), 'the not-ok branch must not call blockOne (it hides the intake)');
  assert.ok(/s\.cause/.test(body), 'the message names the cause class');
});
