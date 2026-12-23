// TASK-3645: a page start that fails must not keep the test process alive. On 2026-12-23 a Chrome that opened no
// DevTools endpoint left the fake device's server and Chrome running, so `node --test` never ended and held the
// machine-wide test queue.
// Each case runs startPage() in a child process and expects the error, and then a normal exit of that process.
// OTGW_HARNESS=<file> points the child at another copy of the harness (an older one shows the hang).
//
// Run: node --test tests/webui/harness-start-fail.test.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { spawn } from 'node:child_process';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { CHROME, stopChromeTree } from './lib/page-harness.mjs';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const HARNESS = pathToFileURL(process.env.OTGW_HARNESS || path.join(HERE, 'lib', 'page-harness.mjs')).href;

// Runs `before` and then startPage() in its own node process with its own temp folder (so its own Chrome slots).
// Resolves to { out, code, ended }; ended is false when the process was still alive after waitMs.
async function startInChild({ before = '', env = {}, prepare = () => {}, waitMs }) {
  const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'otgw-startfail-'));
  prepare(tmp);
  const code = `${before}; const { startPage } = await import(${JSON.stringify(HARNESS)});
    try { await startPage({}); console.log('STARTED'); } catch (e) { console.log('ERROR ' + e.message); }`;
  const child = spawn(process.execPath, ['--input-type=module', '-e', code],
    { env: { ...process.env, TMP: tmp, TEMP: tmp, TMPDIR: tmp, ...env }, stdio: ['ignore', 'pipe', 'pipe'], windowsHide: true });
  let out = ''; child.stdout.on('data', (d) => { out += d; }); child.stderr.on('data', (d) => { out += d; });
  let timer;
  const ended = await Promise.race([
    new Promise((r) => child.once('close', () => r(true))),
    new Promise((r) => { timer = setTimeout(() => r(false), waitMs); }),
  ]);
  clearTimeout(timer);
  if (!ended) stopChromeTree(child);   // the whole tree: a hanging child still has its Chrome
  const left = fs.readdirSync(tmp).filter((f) => f.startsWith('otgw-cdp-') && f !== 'otgw-cdp-slots');
  fs.rmSync(tmp, { recursive: true, force: true, maxRetries: 10, retryDelay: 200 });
  return { out, code: child.exitCode, ended, left };
}

test('no Chrome slot: startPage reports it and the process ends', async () => {
  const r = await startInChild({
    env: { OTGW_WEBUI_SLOT_WAIT_MS: '300', OTGW_WEBUI_MAX_CHROME: '1' }, waitMs: 15000,
    prepare: (tmp) => { fs.mkdirSync(path.join(tmp, 'otgw-cdp-slots')); fs.writeFileSync(path.join(tmp, 'otgw-cdp-slots', `${process.pid}-1.slot`), ''); },
  });
  assert.match(r.out, /ERROR no Chrome slot within 300 ms/);
  assert.ok(r.ended, 'the process is still alive after the failed start: ' + r.out);
  assert.equal(r.code, 0);
  assert.deepEqual(r.left, [], 'the Chrome profile folder is removed');
});

test('no DevTools endpoint: startPage reports it, stops Chrome and the process ends', { skip: !CHROME && 'no Chrome' }, async () => {
  // A real Chrome starts; every call to its DevTools endpoint fails, as when the endpoint never comes up (about 20 s).
  const r = await startInChild({ before: `globalThis.fetch = () => Promise.reject(new Error('refused'))`, waitMs: 60000 });
  assert.match(r.out, /ERROR Chrome DevTools endpoint never came up/);
  assert.ok(r.ended, 'the process is still alive after the failed start: ' + r.out);
  assert.equal(r.code, 0);
});
