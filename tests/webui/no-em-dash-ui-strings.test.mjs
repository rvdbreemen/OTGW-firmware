// TASK-3127: no em dash (U+2014) in UI prose. Scans the string literals of data/v2.js
// (comments skipped), the non-comment markup of data/v2.html and every i18n/*.json value.
// Kept on purpose: a string that is only the dash (the empty-value placeholder in tables
// and tiles) and the "Outside —" placeholder foot line in v2.html.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.join(HERE, '..', '..');
const DATA = process.env.OTGW_DATA_DIR || path.join(ROOT, 'src', 'OTGW-firmware', 'data');
const EM = '—';

function stringLiterals(src) {
  const out = [];
  let line = 1, seen = 0;
  const lineAt = (pos) => { for (; seen < pos; seen++) if (src[seen] === '\n') line++; return line; };
  for (let i = 0; i < src.length; i++) {
    const c = src[i];
    if (c === '/' && src[i + 1] === '/') { i = src.indexOf('\n', i); if (i < 0) break; }
    else if (c === '/' && src[i + 1] === '*') { i = src.indexOf('*/', i) + 1; }
    else if (c === "'" || c === '"' || c === '`') {
      const start = i;
      for (i++; i < src.length && src[i] !== c; i++) {
        if (src[i] === '\\') i++;
        else if (src[i] === '\n' && c !== '`') break;
      }
      out.push({ text: src.slice(start + 1, i), line: src.slice(0, start).split('\n').length });
    }
  }
  return out;
}

test('v2.js string literals carry no em dash except the lone placeholder', () => {
  const bad = stringLiterals(fs.readFileSync(path.join(DATA, 'v2.js'), 'utf8'))
    .filter(s => s.text.includes(EM) && s.text.trim() !== EM);
  assert.deepEqual(bad.map(s => 'v2.js:' + s.line + ' ' + s.text.slice(0, 70)), []);
});

test('v2.html markup carries no em dash outside comments (kept: Outside foot placeholder)', () => {
  const html = fs.readFileSync(path.join(DATA, 'v2.html'), 'utf8').replace(/<!--[\s\S]*?-->/g, m => m.replace(/[^\n]/g, ' '));
  const bad = html.split('\n').map((l, i) => ({ l, n: i + 1 }))
    .filter(x => /\s—\s/.test(x.l) && !/Outside — ·/.test(x.l));
  assert.deepEqual(bad.map(x => 'v2.html:' + x.n + ' ' + x.l.trim().slice(0, 70)), []);
});

test('i18n packs carry no em dash in any value', () => {
  const dir = path.join(ROOT, 'i18n');
  const bad = [];
  for (const f of fs.readdirSync(dir).filter(n => n.endsWith('.json') && n !== 'packs.json')) {
    const walk = (o, p) => {
      if (typeof o === 'string') { if (o.includes(EM) && o.trim() !== EM) bad.push(f + ' ' + p); }
      else if (o && typeof o === 'object') for (const k of Object.keys(o)) walk(o[k], p + '.' + k);
    };
    walk(JSON.parse(fs.readFileSync(path.join(dir, f), 'utf8')), '');
  }
  assert.deepEqual(bad, []);
});
