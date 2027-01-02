'use strict';
/* The print desk holds its own packed copy of every lesson's cards. Nobody sees those words on a web page, so a line
   that lost its gap ("tell or .") or kept retired wording can sit there unnoticed until a card is printed.
   This opens every packed copy and reads every line. No browser: it takes about a second.
   Run:  node tools/mytools/packed-card-words.test.js            (exit 0 = all pass)
         node tools/mytools/packed-card-words.test.js OLD.html   (reads another copy of the page) */
const fs = require('fs');
const path = require('path');
const zlib = require('zlib');
const file = process.argv[2] || path.join(__dirname, '..', '..', 'kits', 'class_tools', 'My_tools.html');
const page = fs.readFileSync(file, 'utf8');
let bad = 0, n = 0;
function ok(name, pass, detail) { n++; if (!pass) bad++; console.log((pass ? 'ok   ' : 'FAIL ') + n + '. ' + name + (pass ? '' : '\n       ' + detail)); }

const lessons = {};
const twice = [];
for (const m of page.matchAll(/"([A-Z][A-Z0-9_]+)"\s*:\s*\["(?:[^"\\]|\\.)*","(?:[^"\\]|\\.)*","(?:[^"\\]|\\.)*",\d+,"(H4sI[A-Za-z0-9+/=]+)"/g)) {
  if (lessons[m[1]]) twice.push(m[1]);
  lessons[m[1]] = JSON.parse(zlib.gunzipSync(Buffer.from(m[2], 'base64')).toString('utf8'));
}
const codes = Object.keys(lessons);
ok('every packed copy opens (' + codes.length + ') and carries its own code, once', codes.length > 300 && !twice.length && codes.every(c => lessons[c].code === c),
  codes.length + ' opened; twice: ' + twice + '; wrong code: ' + codes.filter(c => lessons[c].code !== c));

function lines(value, where, out) {
  if (typeof value === 'string') { if (!/^\s*<svg/i.test(value)) out.push([where, value]); }
  else if (Array.isArray(value)) value.forEach((v, i) => lines(v, where + '[' + i + ']', out));
  else if (value && typeof value === 'object') Object.keys(value).forEach(k => lines(value[k], where + '.' + k, out));
  return out;
}
const all = codes.flatMap(c => lines(lessons[c], c, []));
const show = list => list.slice(0, 6).map(([w, t]) => w + ': ' + t.slice(0, 120)).join('\n       ') + (list.length > 6 ? '\n       and ' + (list.length - 6) + ' more' : '');

/* A gap is written as three underscores. When one goes missing the words either side close up, and what is left cannot be English. */
const LOST = [
  /\b(?:a|an|the|and|or|tell|contact|uses|by|because|is|are) \.(?!\.)/,   // "tell or ."
  /: \.(?!\.)/,                                                             // "Adjustment proposed: ."
  /\b(?:is|are) an? and\b/,                                                 // "is a and is never"
  /\buses and\b/,
  /['\u2018]What for you\b/
];
const lost = all.filter(([, t]) => LOST.some(r => r.test(t)));
ok('no line has lost its gap (' + all.length + ' lines read)', all.length > 20000 && !lost.length, show(lost));

/* Wording retired by review: there is no "zero-blame law". What the law does and whose fault it is are two sentences. */
const retired = all.filter(([, t]) => /zero[- ]blame/i.test(t));
ok('no line speaks of a zero-blame law, rule or framing', !retired.length, show(retired));

/* The relationships lesson of 4 February: every gap on the supported card has its answer in the word bank. */
const r = lessons.RSE_LAUNCH_S2_W04;
const bank = ((r && r.words) || []).map(w => w[0]);
const need = ['victim', 'to blame', 'trusted adult', 'safeguarding lead'];
const box2 = r && r.carry[0][4].q[1], box3 = r && r.carry[0][4].q[2];
ok('the 4 February lesson: two sentences, and a word for every gap',
  !!r && /is a ___\. They are never ___\.$/.test(box2) && /tell ___ or ___\.$/.test(box3) && need.every(w => bank.includes(w)),
  [box2, box3, 'bank: ' + bank.join(', ')].join('\n       '));

console.log(bad ? '\n' + bad + ' of ' + n + ' failed' : '\nall ' + n + ' pass');
process.exit(bad ? 1 : 0);
