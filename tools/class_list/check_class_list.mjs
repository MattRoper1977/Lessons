#!/usr/bin/env node
// Every lesson page that reads the shared class list (browser key ps_coldcall_roster)
// must cope with every shape that list has been saved in, and must never save an entry
// with no name, or anything but names, back into it. The page's own functions are lifted
// out of the page and run against made-up lists.
//   node tools/class_list/check_class_list.mjs              check the tree
//   node tools/class_list/check_class_list.mjs --self-test  plant each fault first
import vm from 'node:vm';
import { readFileSync } from 'node:fs';
import { execFileSync } from 'node:child_process';

const SHARED = 'ps_coldcall_roster', OWN = 'mbm_cc_v1';
const NAMES = ['Avery Testcase', 'Blake Sample'];
const j = JSON.stringify;
const SHAPES = {
  'plain list of names': [j(NAMES), NAMES],
  'names with a level': [j(NAMES.map(n => ({ name: n, tier: '2' }))), NAMES],
  'names with a grade': [j(NAMES.map(n => ({ name: n, grade: '2' }))), NAMES],
  'one name per line': [NAMES.join('\n'), NAMES],
  'a list with gaps': [j([NAMES[0], '', null, { b: 'STD' }, NAMES[1]]), NAMES],
  'nothing saved': [null, []],
  'an empty list': ['[]', []],
  'not a list': ['{"a":1}', []],
  'cut-off code': ['["Avery', []],
};
// Pages that seed their own example class when nothing usable is saved.
const seeds = src => /DEFAULT_ROSTER/.test(src);

function lift(src, name) {
  const at = src.search(new RegExp('function\\s+' + name + '\\s*\\('));
  if (at < 0) return '';
  const i = src.indexOf("{", at);
  // A reader may hold brackets inside a regular expression, so try each closing
  // brace in turn and take the first cut that parses.
  for (let n = i; n < src.length && n < at + 6000; n++) {
    if (src[n] !== '}') continue;
    const cut = src.slice(at, n + 1);
    try { new vm.Script(cut); return cut; } catch { /* not the end yet */ }
  }
  return '';
}

function store(init) {
  const m = new Map(Object.entries(init).filter(([, v]) => v !== null));
  return { m, getItem: k => (m.has(k) ? m.get(k) : null), setItem: (k, v) => m.set(k, String(v)), removeItem: k => m.delete(k) };
}
const nameOf = p => (p && typeof p === 'object' ? (p.n ?? p.name) : p);

function run(src, init) {
  const ls = store(init), ctx = vm.createContext({ localStorage: ls });
  const reader = lift(src, 'getRoster') ? 'getRoster' : 'loadRoster';
  const fns = ['_bandOf', '_ccNames', reader, 'saveRoster'].map(f => lift(src, f)).join('\n');
  const list = /ccRoster/.test(lift(src, reader)) ? 'loadRoster(); ccRoster' : reader + '()';
  const out = vm.runInContext(
    `const _CC_KEY=${j(OWN)},ROSTER_KEY=${j(SHARED)},DEFAULT_ROSTER=[];let ccRoster=[];${fns}\n;JSON.stringify(${list.includes(';') ? `(()=>{${list.replace('; ', ';return ')}})()` : list})`, ctx);
  if (list.includes(';')) vm.runInContext('saveRoster()', ctx);
  return { names: JSON.parse(out).map(nameOf), ls };
}

export function faults(src) {
  const out = [];
  if (!src.includes(SHARED)) return out;
  if (/const roster\s*=\s*JSON\.parse\(localStorage\.getItem\(['"]ps_coldcall_roster/.test(src)) out.push('reads the shared list with no guard outside the reader');
  if (!lift(src, 'getRoster') && !lift(src, 'loadRoster')) return out;
  for (const [label, [raw, want]] of Object.entries(SHAPES)) {
    if (seeds(src) && label !== 'plain list of names') continue;
    try {
      const { names, ls } = run(src, { [SHARED]: raw });
      if (j(names) !== j(want)) out.push(`${label}: read ${j(names)}`);
      const own = ls.getItem(OWN);
      if (own !== null) out.push(`${label}: copied the shared list into ${OWN}, where clearing it does not reach`);
      const kept = ls.getItem(SHARED);
      if (kept !== raw && !(JSON.parse(kept || '[]').every(n => typeof n === 'string' && n))) out.push(`${label}: saved something other than names in the shared list`);
    } catch (e) { out.push(`${label}: ${String(e.message || e).slice(0, 80)}`); }
  }
  if (lift(src, 'getRoster') && src.includes(OWN)) {
    const own = [{ n: 'Casey Example', g: '3', b: 'STR' }];
    const kept = run(src, { [OWN]: j(own), [SHARED]: j(NAMES) });
    if (j(kept.names) !== '["Casey Example"]' || kept.ls.getItem(OWN) !== j(own)) out.push("the board's own list was not kept");
    const mend = run(src, { [OWN]: '[{"b":"STD"},{"b":"STD"}]', [SHARED]: j(NAMES) });
    if (j(mend.names) !== j(NAMES) || mend.ls.getItem(OWN) !== null) out.push('a list of entries with no names is not mended');
    const odd = '[{"label":"Casey Example"}]';
    if (run(src, { [OWN]: odd }).ls.getItem(OWN) !== odd) out.push('a list in a shape it does not know was removed');
  }
  return out;
}

if (process.argv.includes('--self-test')) {
  const old = {
    'tutor board that saves entries with no names': `const k='mbm_cc_v1';function _bandOf(g){return 'STD'}function getRoster(){try{let d=JSON.parse(localStorage.getItem('mbm_cc_v1')||'null');if(Array.isArray(d)&&d.length)return d;let o=JSON.parse(localStorage.getItem('ps_coldcall_roster')||'null');if(Array.isArray(o)&&o.length){d=o.map(p=>({n:p.name,g:p.tier,b:_bandOf(p.tier)}));localStorage.setItem('mbm_cc_v1',JSON.stringify(d));return d;}}catch(e){}return [];}`,
    'reader with no guard': `function loadRoster(){return JSON.parse(localStorage.getItem('ps_coldcall_roster')||'[]')}`,
    'scoreboard with no guard': `const roster=JSON.parse(localStorage.getItem('ps_coldcall_roster')||'[]');`,
    'grades saved in the shared list': `function saveRoster(){localStorage.setItem('ps_coldcall_roster',JSON.stringify(ccRoster))}function loadRoster(){try{ccRoster=(JSON.parse(localStorage.getItem('ps_coldcall_roster')||'[]')).map(p=>({name:p.name||p,grade:'2'}))}catch(e){ccRoster=[]}}`,
  };
  let bad = 0;
  for (const [label, src] of Object.entries(old)) {
    const f = faults(src);
    console.log((f.length ? 'red as it should be' : 'NOT CAUGHT') + ' · ' + label + (f.length ? ' · ' + f[0] : ''));
    if (!f.length) bad++;
  }
  process.exit(bad ? 1 : 0);
}

const files = execFileSync('git', ['grep', '-lz', '-F', SHARED, '--', '*.html'], { encoding: 'utf8' }).split('\0').filter(Boolean);
let red = 0, ran = 0;
for (const f of files) {
  const src = readFileSync(f, 'utf8');
  if (lift(src, 'getRoster') || lift(src, 'loadRoster')) ran++;
  const bad = faults(src);
  if (bad.length) { red++; console.log('RED ' + f); bad.forEach(b => console.log('    ' + b)); }
}
console.log(`${files.length} pages use the shared class list, ${ran} of them with their own reader; ${red} with a fault`);
if (!files.length || !ran) { console.log('RED nothing was checked'); process.exit(1); }
process.exit(red ? 1 : 0);
