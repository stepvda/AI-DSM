// AIDSM-SWB1 hidden-test runner, Node (SB-A, SB-X; harness/sba.py). Written by Claude Code, not by a model under test.
// hidden.test.mjs exports `tests`: [{name, fn}] (fn may be async). Prints AIDSM-RESULT {passed, failed}; prints the
// run's marker only if every test passed and the count is the expected one. The marker file is read and removed
// before the code under test is imported; an early process.exit leaves the marker unprinted (a fail).
import { readFileSync, unlinkSync, writeSync } from 'node:fs';
import { register } from 'node:module';

const marker = readFileSync('.aidsm_marker', 'utf8').trim();
unlinkSync('.aidsm_marker');
register('./aidsm_loader.mjs', import.meta.url);
const expected = process.argv[2] ? Number(process.argv[2]) : null;
const passed = [];
const failed = {};
let tests = [];
try {
  const mod = await import('./hidden.test.mjs');
  tests = mod.tests ?? [];
} catch (e) {
  failed['<import>'] = String(e && e.stack ? e.stack : e).slice(0, 300);
}
for (const t of tests) {
  try {
    await t.fn();
    passed.push(t.name);
  } catch (e) {
    failed[t.name] = String(e && e.message ? e.message : e).slice(0, 300);
  }
}
const nfail = Object.keys(failed).length;
writeSync(1, '\nAIDSM-RESULT ' + JSON.stringify({ passed, failed }) + '\n');
if (!nfail && (expected === null || passed.length === expected)) writeSync(1, '\n' + marker + '\n');
process.exit(nfail ? 1 : 0);
