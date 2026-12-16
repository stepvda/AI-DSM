// AIDSM-SWB1 module resolution for SB-A and SB-X jobs (Node). Resolves what a bundler would: imports without an
// extension (./x -> ./x.ts, ./x/index.ts, ...), path aliases from aidsm_aliases.json ({"@/": "src/"}), and bare
// package names to a stub in stubs/<name>.mjs|.ts|.js (a "/" in the name becomes "__"). Anything else (node:
// builtins) goes to Node's own resolver. No package is ever fetched: the container has no network.
import { existsSync, readFileSync, statSync } from 'node:fs';
import path from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

const ROOT = '/scratch';
let aliases = {};
try { aliases = JSON.parse(readFileSync(path.join(ROOT, 'aidsm_aliases.json'), 'utf8')); } catch { aliases = {}; }
const EXT = ['', '.ts', '.tsx', '.mts', '.mjs', '.js', '.cjs', '.json', '/index.ts', '/index.mts', '/index.js'];
const BUILTIN = new Set(['fs', 'path', 'url', 'util', 'crypto', 'events', 'assert', 'os', 'buffer', 'stream',
  'querystring', 'string_decoder', 'timers', 'zlib', 'readline', 'process', 'perf_hooks', 'async_hooks']);

function file(p) {
  for (const e of EXT) {
    const q = p + e;
    try { if (existsSync(q) && statSync(q).isFile()) return q; } catch { /* next */ }
  }
  // TypeScript's own convention (NodeNext): `./x.js` in the source names `./x.ts` (or .tsx, .mts for .mjs)
  const m = p.match(/^(.*)\.(m?)js$/);
  if (m) {
    for (const e of m[2] ? ['.mts'] : ['.ts', '.tsx']) {
      const q = m[1] + e;
      try { if (existsSync(q) && statSync(q).isFile()) return q; } catch { /* next */ }
    }
  }
  return null;
}

export async function resolve(spec, ctx, next) {
  if (spec.startsWith('node:') || BUILTIN.has(spec.split('/')[0])) return next(spec, ctx);
  let base = null;
  for (const [k, v] of Object.entries(aliases)) {
    if (spec === k.replace(/\/$/, '') || spec.startsWith(k)) { base = path.join(ROOT, v, spec.slice(k.length)); break; }
  }
  if (!base && (spec.startsWith('./') || spec.startsWith('../'))) base = fileURLToPath(new URL(spec, ctx.parentURL));
  if (!base && spec.startsWith('/')) base = spec;
  if (!base && spec.startsWith('file:')) base = fileURLToPath(spec);
  if (base) {
    const f = file(base);
    if (f) {
      const r = { url: pathToFileURL(f).href, shortCircuit: true };
      if (f.endsWith('.json')) r.importAttributes = { type: 'json' };
      return r;
    }
    return next(spec, ctx);
  }
  const name = spec.replace(/\//g, '__');
  for (const e of ['.mjs', '.ts', '.js']) {
    const p = path.join(ROOT, 'stubs', name + e);
    if (existsSync(p)) return { url: pathToFileURL(p).href, shortCircuit: true };
  }
  return next(spec, ctx);
}
