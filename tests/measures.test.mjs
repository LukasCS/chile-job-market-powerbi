// Checks that the browser copy (site/measures.js) gives every value that jobmarket/reference.py wrote to
// powerbi/expected_values.csv. Run: node --test tests/
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { loadModel, measures } from '../site/measures.js';

const root = new URL('..', import.meta.url);
const data = JSON.parse(readFileSync(new URL('site/data.json', root), 'utf8'));
const model = loadModel(data);

const CONTEXTS = {
  'No role': {},
  'Role: Chile Only': { role: 'Chile Only' },
  'Role: Remote Roles Only': { role: 'Remote Roles Only' },
  'Role: Country Manager, user analyst.chile@example.com': { role: 'Country Manager', user: 'analyst.chile@example.com' },
  'Role: Country Manager, user analyst.andes@example.com': { role: 'Country Manager', user: 'analyst.andes@example.com' },
  'Role: Country Manager, user analyst.north@example.com': { role: 'Country Manager', user: 'analyst.north@example.com' },
  'Role: Country Manager, user nobody@example.com': { role: 'Country Manager', user: 'nobody@example.com' },
  'No role, slicer Seniority = senior': { slicers: { seniority: 'senior' } },
  'No role, slicer Work mode = Hybrid': { slicers: { mode: 'Hybrid' } },
  'Role: Chile Only, slicer Seniority = junior': { role: 'Chile Only', slicers: { seniority: 'junior' } },
};

function parseCsv(text) {
  const rows = [];
  for (const line of text.trim().split('\n')) {
    const cells = [];
    let cur = '';
    let quoted = false;
    for (let i = 0; i < line.length; i++) {
      const ch = line[i];
      if (quoted) {
        if (ch === '"' && line[i + 1] === '"') { cur += '"'; i++; }
        else if (ch === '"') quoted = false;
        else cur += ch;
      } else if (ch === '"') quoted = true;
      else if (ch === ',') { cells.push(cur); cur = ''; }
      else cur += ch;
    }
    cells.push(cur);
    rows.push(cells);
  }
  return rows.slice(1);
}

function lookup(out, measure, row) {
  if (!row) return out[measure];
  const [field, ...rest] = row.split(' = ');
  const key = rest.join(' = ');
  const group = { Skill: out.skills, Seniority: out.seniority, Month: out.months }[field];
  return group[key] ? group[key][measure] : null;
}

function same(expected, actual) {
  if (expected === '(blank)') return actual === null || actual === undefined;
  if (actual === null || actual === undefined) return false;
  const n = Number(expected);
  if (Number.isFinite(n) && typeof actual === 'number') return Math.abs(n - actual) < 5e-7;
  return String(actual) === expected;
}

const expected = parseCsv(readFileSync(new URL('powerbi/expected_values.csv', root), 'utf8'));

test('expected_values.csv has rows for every context', () => {
  const labels = new Set(expected.map((r) => r[0]));
  assert.deepEqual([...labels].sort(), Object.keys(CONTEXTS).sort());
  assert.ok(expected.length > 500);
});

test('browser measures equal the Python reference for every expected value', () => {
  const cache = {};
  const wrong = [];
  for (const [label, measure, row, value] of expected) {
    cache[label] ||= measures(model, CONTEXTS[label]);
    const actual = lookup(cache[label], measure, row);
    if (!same(value, actual)) wrong.push(`${label} | ${measure} | ${row} | expected ${value} got ${actual}`);
  }
  assert.deepEqual(wrong, []);
  console.log(`# ${expected.length} of ${expected.length} expected values equal`);
});
