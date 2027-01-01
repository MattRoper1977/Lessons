// Finished-early tasks on the print desk. Each pupil's card can carry four short optional tasks, one under the
// arrival, the starter and We do 2, and one after their own task, written for the marker on that pupil's card.
// The rule this suite pins: the tasks never cost a card a page. If they fit, they print on the card; if not, the card
// prints as it always has and the tasks print on a cut-off strip after the packs. With "Save paper" a 12 point card
// may step down once, to 11.5 point, and never further. One tick box turns it all off.
// Fictional numbered pupils only. The browser has no network. Printed pages are counted from real PDFs.
// Usage: node tools/mytools/finished-early-cards.test.js [My_tools.html]
const path = require('node:path');
const zlib = require('node:zlib');
const { chromium } = require('playwright');
const TARGET = process.argv[2] ? path.resolve(process.argv[2]) : path.resolve(__dirname, '../../kits/class_tools/My_tools.html');
const origin = 'https://tools.test', desk = origin + '/My_tools.html';
const DAY = '2027-01-12';                    // P2, P3, P5, P6 print packs; P1 and P4 are rebuilt lessons with their own cards
const CAREERS = 'CAREERS_BUILD_S1_W02', RE = 'BUILD_RE_S1_W02';
const SCORED = 'SCI_LAUNCH_S1_W05_L1', SCORED_DAY = '2027-02-12';   // P4 is a scored assessment; P1 to P3 print packs
let fails = 0;
const check = (name, ok, got) => { if (!ok) fails++; console.log((ok ? 'PASS ' : 'FAIL ') + name + ' -> ' + String(JSON.stringify(got)).slice(0, 320)); };

// Thirteen made-up pupils. r is the card marker: 0 circle, 1 square, 2 cross.
const plan = [
  [1, 'BUILD', 0, []], [2, 'BUILD', 1, []], [3, 'BUILD', 2, []],
  [4, 'BUILD', 1, ['short']], [5, 'BUILD', 2, ['noStretch']], [6, 'BUILD', 0, ['large']],
  [7, 'BUILD', 1, ['bridge']], [8, 'BUILD', 1, ['stretch']], [9, 'BUILD', 2, ['space']],
  [10, 'LAUNCH', 0, []], [11, 'LAUNCH', 1, []], [12, 'LAUNCH', 2, []], [13, 'GROW', 1, []]
];
const rows = plan.map(([n, group, r, flags]) => ({
  n, group, initials: 'ZZ' + 'ABCDEFGHIJKLM'[n - 1], r, flags, paper: n === 2 ? 'Blue' : 'White', focus: 0, subjects: {},
  fresh: false, guarded: false, questions: {}, ask: 'Example'
}));
const flagsOf = n => plan[n - 1][3], markerOf = n => plan[n - 1][2];
const noTasks = n => flagsOf(n).includes('short') || flagsOf(n).includes('noStretch');
const deepens = n => (markerOf(n) === 2 || flagsOf(n).includes('stretch')) && !flagsOf(n).includes('noStretch');

// A task table packed the way the page packs its own.
const packed = (code, task) => zlib.gzipSync(Buffer.from(JSON.stringify({
  code, parts: [0, 1, 2, 3].map(part => [0, 1, 2].map(marker => task(part, marker)))
}))).toString('base64');
const tiny = (part, marker) => ['Go ' + part + marker, 'Try it.', '', 'Any try.'];
const giant = (part, marker) => ['Long ' + part + marker, Array(700).fill('word').join(' ') + '.', 'I think ______ .', 'A long answer.'];

(async () => {
  const browser = await chromium.launch(process.env.CHROMIUM_PATH ? { executablePath: process.env.CHROMIUM_PATH } : {});
  const ctx = await browser.newContext({ viewport: { width: 1366, height: 900 }, timezoneId: 'Europe/London', offline: true, serviceWorkers: 'block' });
  ctx.setDefaultTimeout(30000);
  const errors = [];
  ctx.on('page', p => { p.on('dialog', d => d.accept()); p.on('pageerror', e => errors.push(e.message.slice(0, 160))); });
  await ctx.route('**/*', r => r.request().url() === desk ? r.fulfill({ path: TARGET }) : r.abort());
  await ctx.addInitScript(() => {
    if (self === top && location.protocol === 'https:') {
      localStorage.setItem('mbm_page_tour_done_v1', '1');
      if (!localStorage.getItem('mbm_term_config_v1')) localStorage.setItem('mbm_term_config_v1', JSON.stringify({ termCode: 'S1', w1Monday: '2027-01-04', weeksCount: 6 }));
    }
  });
  await ctx.clock.setFixedTime(new Date('2027-01-04T08:00:00Z'));
  const page = await ctx.newPage();
  await page.goto(desk);

  // Load the made-up class once.
  await page.evaluate(() => mbmPupilPrint.browse());
  let form = page.frameLocator('#mbmSpringPackDialog iframe');
  await form.locator('#file').setInputFiles({ name: 'example.json', mimeType: 'application/json', buffer: Buffer.from(JSON.stringify({ schema: 'mbm_spring_settings_v1', rows })) });
  await form.locator('#changes input').first().waitFor({ state: 'attached' });
  await form.locator('#changes').evaluate(el => el.querySelectorAll('input:not(:disabled)').forEach(i => { if (!i.checked) i.click(); }));
  await form.locator('#save').evaluate(el => el.click());
  await form.locator('#undo').waitFor({ state: 'visible' });
  await form.locator('#close').evaluate(el => el.click());
  await page.locator('#mbmSpringPackDialog').waitFor({ state: 'detached' });

  // The stored tables: every one opens, belongs to a Spring 1 lesson that prints packs, and reads as pupil text should.
  const table = await page.evaluate(async () => {
    const out = { codes: mbmPupilPrint.early.codes(), bad: [], levelWords: [], long: [] };
    for (const k of out.codes) {
      try {
        const parts = await mbmPupilPrint.early.read(k);
        if (!/_S1_/.test(k) || !parts || !MBM_S1_BANK[k]) { out.bad.push(k); continue; }
        parts.forEach((set, i) => set.forEach((t, r) => {
          if (/\b(Supported|Guided|Independent|Aspire)\b/.test(t.slice(0, 3).join(' '))) out.levelWords.push(k + ' ' + i + r);
          if (t[0].length > 24 || t[1].split(/\s+/).length > 46 || !t[3]) out.long.push(k + ' ' + i + r);
        }));
      } catch (e) { out.bad.push(k + ' ' + e.message); }
    }
    return out;
  });
  check('every stored task table opens and belongs to a Spring 1 lesson that prints packs (weeks 2 to 6)', table.codes.length >= 127 && table.bad.length === 0, { tables: table.codes.length, bad: table.bad });
  check('no task names a level, every hook is short, every task is 46 words or fewer and has a look-for', table.levelWords.length === 0 && table.long.length === 0, [table.levelWords, table.long]);
  const real = await page.evaluate(k => mbmPupilPrint.early.read(k), CAREERS);

  // Open the desk on the day. "swap" replaces a lesson's stored table first (null removes it), as a later data batch would.
  const openDay = async (swap = {}, day = DAY) => {
    await page.reload();
    await page.evaluate(o => { for (const [k, v] of Object.entries(o)) mbmPupilPrint.early.swap(k, v); }, swap);
    await page.evaluate(d => mbmPupilPrint.day(d), day);
    form = page.frameLocator('#mbmSpringPackDialog iframe');
    await form.locator('#rows section.card').first().waitFor({ state: 'attached' });
    await form.locator('html').evaluate(() => { window.print = () => {}; });
  };
  const set = (id, on) => form.locator('#' + id).evaluate((el, want) => { if (el.checked !== want) el.click(); }, on);
  // Prepare the packs (or the staff sheet) as the buttons do and read back what would print.
  const prepare = async ({ early, compact, staff = false }) => {
    await set('early', early); await set('compact', compact);
    await form.locator(staff ? '#staff' : '#preview').evaluate(el => el.click());
    return form.locator('html').evaluate(root => {
      const doc = root.ownerDocument, area = doc.getElementById('printArea');
      const strip = root.cloneNode(true); strip.querySelectorAll('script,#earlyStrips').forEach(n => n.remove());
      const whole = root.cloneNode(true); whole.querySelectorAll('script').forEach(n => n.remove());
      return {
        area: area.innerHTML, note: doc.getElementById('earlyCount').textContent, message: doc.getElementById('message').textContent,
        html: '<!doctype html>' + whole.outerHTML, htmlNoStrips: '<!doctype html>' + strip.outerHTML,
        lastIsStrips: !!area.lastElementChild && area.lastElementChild.id === 'earlyStrips',
        fonts: doc.fonts.size + ' ' + doc.fonts.status,
        cards: [...area.querySelectorAll('article')].map(a => {
          const head = a.querySelector('header .rowline').textContent;
          return {
            code: (head.match(/[A-Z]+(?:_[A-Z0-9]+){2,}/) || ['?'])[0], n: +(head.match(/Pupil (\d+)/) || [0, 0])[1], inner: a.innerHTML, cls: a.className,
            where: a.dataset.early || '', fitted: a.classList.contains('fitted'), size: a.style.getPropertyValue('--cardSize'), leaves: a.querySelectorAll('.bookPage').length,
            hidden: a.classList.contains('noEarly'),
            lines: [...a.querySelectorAll('.early')].map(p => ({ block: p.closest('.block').querySelector('h3').textContent.replace(/^\d+/, ''), hook: p.querySelector('b').textContent, text: p.textContent, last: !p.nextElementSibling || p.nextElementSibling.classList.contains('note') }))
          };
        }),
        strips: [...doc.querySelectorAll('#earlyStrips .earlyStrip')].map(s => ({
          text: s.textContent, head: s.querySelector('.rowline').textContent, marker: !!s.querySelector('.rowline svg'), cls: s.className,
          period: +(s.textContent.match(/Period (\d)/) || [0, 0])[1], n: +(s.textContent.match(/Pupil (\d+)/) || [0, 0])[1],
          code: (s.textContent.match(/[A-Z]+(?:_[A-Z0-9]+){2,}/) || ['?'])[0], tasks: [...s.querySelectorAll('p')].map(p => p.textContent)
        })),
        staff: [...doc.querySelectorAll('#printArea .guide')].map(g => ({
          head: g.querySelector('.strip').textContent, early: (g.querySelector('.earlyStaff') || {}).textContent || '',
          markers: g.querySelectorAll('.earlyStaff svg').length,
          rows: [...g.querySelectorAll('.guideRow .gid')].map(x => x.textContent)
        }))
      };
    });
  };
  // Real printed pages, counted from a PDF made from exactly what the desk prepared.
  const printed = async html => {
    const q = await ctx.newPage();
    await q.setContent(html);
    const pdf = await q.pdf({ preferCSSPageSize: true, printBackground: true });
    await q.close();
    return (pdf.toString('latin1').match(/\/Type\s*\/Page\b/g) || []).length;
  };
  const key = c => c.code + '|' + c.n;
  const byKey = run => Object.fromEntries(run.cards.map(c => [key(c), c]));

  // ---- 1. The real tasks, both paper settings -------------------------------------------------------------
  await openDay();
  const box = await form.locator('#early').evaluate(el => ({ checked: el.checked, label: el.closest('label').textContent.trim(), after: el.closest('label').previousElementSibling.textContent.trim() }));
  check('the desk has one tick box "Finished early tasks", on by default, beside "Save paper"', box.checked === true && box.label === 'Finished early tasks' && box.after === 'Save paper where possible', box);
  const withTasks = new Set(table.codes);
  for (const compact of [false, true]) {
    const mode = compact ? 'Save paper on' : 'Save paper off';
    const off = await prepare({ early: false, compact }), on = await prepare({ early: true, compact });
    const offBy = byKey(off);
    check(mode + ': box off prints no finished-early line, strip or note', !/Finished early|earlyStrip|class="[^"]*\bearly\b/.test(off.area) && off.strips.length === 0 && off.note === '' && off.cards.every(c => !c.where), { cards: off.cards.length, note: off.note });
    check(mode + ': the rebuilt lessons print no pack and no strip', on.cards.length === off.cards.length && on.cards.every(c => !/_A2_/.test(c.code)) && on.strips.every(s => !/_A2_/.test(s.code)), [...new Set(on.cards.map(c => c.code))]);
    const eligible = on.cards.filter(c => withTasks.has(c.code) && !noTasks(c.n));
    const onCard = eligible.filter(c => c.lines.length), onStrip = eligible.filter(c => c.where === 'strip');
    check(mode + ': every pupil with tasks has them on the card or on a strip, never both, never neither',
      eligible.length >= 10 && eligible.every(c => (c.lines.length > 0) !== (c.where === 'strip')) && on.strips.length === onStrip.length && !on.cards.some(c => c.hidden),
      { pupils: eligible.length, card: onCard.length, strip: onStrip.length });
    const others = on.cards.filter(c => !eligible.includes(c));
    check(mode + ': a shorter card and a no-stretch card carry none and are unchanged', others.length >= 2 && others.every(c => c.lines.length === 0 && c.where === '' && c.inner === offBy[key(c)].inner) && !on.strips.some(s => noTasks(s.n)), others.map(key));
    check(mode + ': a card whose tasks went to a strip is the card that prints today', onStrip.every(c => c.inner === offBy[key(c)].inner), onStrip.map(key));
    // Where the lines sit, and that each is the stored task for that pupil's marker.
    const placed = onCard.map(c => {
      const want = flagsOf(c.n).includes('bridge') ? 3 : 4;
      const blocks = c.lines.map(l => l.block);
      const own = c.lines[c.lines.length - 1];
      const ownOk = deepens(c.n) ? /^Deepen the same work/.test(own.block) : /^My task 3 /.test(own.block);
      const three = ['Arrival · Start on your own', 'Starter · Keep your first idea', 'We do 2 · Try the next case'].filter(t => blocks.includes(t)).length;
      return c.lines.length === want && three === want - 1 && ownOk && c.lines.every(l => l.last && /^Finished early\? /.test(l.hook)) ? '' : key(c) + ' ' + blocks.join(' / ');
    }).filter(Boolean);
    check(mode + ': on the card the lines close the arrival, the starter, We do 2 and the own task (after the extra question when the card has one)', onCard.length > 0 && placed.length === 0, placed);
    const careers = onCard.filter(c => c.code === CAREERS && !flagsOf(c.n).includes('bridge'));
    const wrong = careers.filter(c => c.lines.some((l, i) => l.hook !== 'Finished early? ' + real[i][markerOf(c.n)][0] || !l.text.includes(real[i][markerOf(c.n)][1])));
    check(mode + ': each line is the stored task for the marker on that pupil\'s card', careers.length > 0 && wrong.length === 0 && real[0][0][0] === 'Circle the deadline' && real[3][2][0] === 'Plan B', { checked: careers.length, wrong: wrong.map(key) });
    const bridge = eligible.filter(c => flagsOf(c.n).includes('bridge'));
    check(mode + ': a catch-up arrival gets no arrival task, on the card or on the strip',
      bridge.length >= 2 && bridge.every(c => /Arrival · Ready for today/.test(c.inner) && !c.lines.some(l => /^Arrival/.test(l.block))) && on.strips.filter(s => flagsOf(s.n).includes('bridge')).every(s => s.tasks.length === 3 && !/After the arrival/.test(s.text)),
      bridge.map(c => key(c) + ' ' + (c.lines.length || 'strip')));
    // Type size: only "Save paper" cards are sized, a card may step from 12 to 11.5 only to carry its tasks, large type never moves.
    const sizes = on.cards.filter(c => c.size !== offBy[key(c)].size).map(c => key(c) + ' ' + offBy[key(c)].size + ' to ' + c.size + ' lines ' + c.lines.length);
    const allowed = sizes.every(s => / 12pt to 11\.5pt lines [34]$/.test(s));
    check(mode + ': no card changes type size' + (compact ? ' except 12 to 11.5 point to carry its tasks' : ''), compact ? allowed : sizes.length === 0, sizes);
    const big = on.cards.filter(c => c.n === 6);
    check(mode + ': a large type card is never fitted or stepped down', big.length >= 2 && big.every(c => /\blarge\b/.test(c.cls) && !c.fitted && c.size === ''), big.map(c => key(c) + ' ' + (c.where || 'card')));
    if (compact) check(mode + ': no card gains a leaf', on.cards.every(c => c.leaves === offBy[key(c)].leaves), on.cards.filter(c => c.leaves !== offBy[key(c)].leaves).map(key));
    const pOff = await printed(off.html), pOn = await printed(on.htmlNoStrips), pAll = await printed(on.html);
    check(mode + ': the packs print on exactly as many pages as with the box off', pOff > 20 && pOn === pOff, { off: pOff, on: pOn });
    check(mode + ': strips print after the packs on their own pages', on.strips.length ? on.lastIsStrips && pAll > pOn : pAll === pOn, { strips: on.strips.length, pages: pAll - pOn });
    const order = on.strips.map(s => s.period * 100 + s.n);
    check(mode + ': strips are in period then pupil order, each with its marker, lesson, pupil number and no level name',
      order.every((v, i) => !i || v >= order[i - 1]) && on.strips.every(s => s.marker && s.period > 0 && s.n > 0 && withTasks.has(s.code) && /^Finished early\? Try this/.test(s.head) && !/\b(Supported|Guided|Independent)\b/.test(s.text)), order);
    check(mode + ': the desk document has no font to wait for, so cards are measured in the type they print in', on.fonts === '0 loaded', on.fonts);
    check(mode + ': the desk says where the tasks went', on.strips.length ? on.note === on.strips.length + ' finished-early strip' + (on.strips.length > 1 ? 's' : '') + ' after the packs' : on.note === 'Finished-early tasks are on the cards', on.note);
    // Staff sheet for the same run.
    const staff = await prepare({ early: true, compact, staff: true });
    const stripKeys = new Set(onStrip.map(key));
    const sheets = staff.staff.map(g => {
      const code = (g.head.match(/[A-Z]+(?:_[A-Z0-9]+){2,}/) || ['?'])[0];
      const named = g.rows.filter(r => / · Finished early strip$/.test(r)).map(r => code + '|' + +(r.match(/Pupil (\d+)/) || [0, 0])[1]);
      const expect = onStrip.filter(c => c.code === code).map(key);
      return { code, early: g.early, named, expect, markers: g.markers };
    });
    const sheetBad = sheets.filter(s => withTasks.has(s.code)
      ? !(s.named.slice().sort().join() === s.expect.slice().sort().join() && /What to look for/.test(s.early) && (s.expect.length ? s.early.includes('(' + s.expect.length + ' of ') && s.early.includes('Hand the strip over after the arrival (or after the starter for a catch-up arrival), folded to the part just finished.') : !/On a strip/.test(s.early)))
      : s.early !== '' || s.named.length > 0);
    check(mode + ': the staff sheet names exactly the pupils with a strip, gives the count and the hand-over line, and says nothing for rebuilt lessons',
      sheets.length === 6 && sheets.filter(s => s.early).length === 4 && sheetBad.length === 0 && [...stripKeys].every(k => sheets.some(s => s.named.includes(k))), sheetBad.map(s => [s.code, s.named, s.expect]));
    const careersSheet = sheets.find(s => s.code === CAREERS);
    check(mode + ': the staff sheet gives the look-for for each marker in the room', !!careersSheet && careersSheet.markers === 12 && careersSheet.early.includes(real[0][0][3]) && careersSheet.early.includes(real[3][2][3]), careersSheet && careersSheet.markers);
    const staffOff = await prepare({ early: false, compact, staff: true });
    check(mode + ': box off leaves the staff sheet without any of it', !/Finished early/.test(staffOff.area) && staffOff.staff.length === 6, staffOff.staff.length);
  }
  await set('early', true); await form.locator('#preview').evaluate(el => el.click());
  const before = await form.locator('#printArea article').count();
  await form.locator('#early').evaluate(el => el.click());
  check('changing the box clears the preview so nothing stale prints', before > 0 && await form.locator('#printArea').evaluate(el => el.children.length) === 0, before);

  // ---- 2. One-word tasks: they fit, so they print on the card ---------------------------------------------
  await openDay({ [CAREERS]: packed(CAREERS, tiny), [RE]: packed(RE, tiny) });
  for (const compact of [false, true]) {
    const mode = compact ? 'Save paper on' : 'Save paper off';
    const off = await prepare({ early: false, compact }), on = await prepare({ early: true, compact }), offBy = byKey(off);
    const two = on.cards.filter(c => (c.code === CAREERS || c.code === RE) && !noTasks(c.n));
    const fits = two.filter(c => c.lines.length);
    check(mode + ': short tasks print on the card', two.length === 14 && fits.length >= 8 && fits.every(c => c.lines[0].text.includes('Try it.')), { pupils: two.length, card: fits.length });
    check(mode + ': and the packs still print on the same pages', await printed(on.htmlNoStrips) === await printed(off.html) && on.cards.every(c => c.leaves === offBy[key(c)].leaves), on.strips.length);
  }

  // ---- 3. Tasks far too long for any card: every one goes to a strip and each card is today's card ---------
  await openDay({ [CAREERS]: packed(CAREERS, giant) });
  for (const compact of [false, true]) {
    const mode = compact ? 'Save paper on' : 'Save paper off';
    const off = await prepare({ early: false, compact }), on = await prepare({ early: true, compact }), offBy = byKey(off);
    const cards = on.cards.filter(c => c.code === CAREERS), want = cards.filter(c => !noTasks(c.n));
    const strips = on.strips.filter(s => s.code === CAREERS);
    check(mode + ': tasks that cannot fit all go to strips and every card is unchanged', cards.length === 9 && want.length === 7 && want.every(c => c.where === 'strip' && c.lines.length === 0) && cards.every(c => c.inner === offBy[key(c)].inner) && strips.map(s => s.n).join() === '1,2,3,6,7,8,9', strips.map(s => s.n));
    const s3 = strips.find(s => s.n === 3), s2 = strips.find(s => s.n === 2), s6 = strips.find(s => s.n === 6), s7 = strips.find(s => s.n === 7), s8 = strips.find(s => s.n === 8);
    check(mode + ': a strip labels each task by its part', !!s2 && s2.tasks.length === 4 && ['After the arrival · Long 01', 'After the starter · Long 11', 'After We do 2 · Long 21', 'After your own task · Long 31'].every((t, i) => s2.tasks[i].startsWith(t)), s2 && s2.tasks.map(t => t.slice(0, 30)));
    check(mode + ': where the card has an extra question the strip sends the pupil to it first', !!s3 && !!s8 && /After your own task · Long 32 · Do the extra question on your card first\. /.test(s3.tasks[3]) && /Do the extra question on your card first\. /.test(s8.tasks[3]) && !/extra question/.test(s2.tasks[3]), s3 && s3.tasks[3].slice(0, 80));
    check(mode + ': a strip keeps the pupil\'s large type and paper tint, and a catch-up arrival has three tasks', !!s6 && / large/.test(s6.cls) && / tBlue/.test(s2.cls) && !/ large/.test(s2.cls) && !!s7 && s7.tasks.length === 3, [s6 && s6.cls, s2 && s2.cls, s7 && s7.tasks.length]);
    check(mode + ': the packs still print on the same pages', await printed(on.htmlNoStrips) === await printed(off.html), on.strips.length);
  }

  // ---- 4. No table stored, and a table that cannot be read ------------------------------------------------
  await openDay(Object.fromEntries(table.codes.map(code => [code, null])));
  for (const compact of [false, true]) {
    const off = await prepare({ early: false, compact }), on = await prepare({ early: true, compact });
    const staffOff = await prepare({ early: false, compact, staff: true }), staffOn = await prepare({ early: true, compact, staff: true });
    check((compact ? 'Save paper on' : 'Save paper off') + ': with no tasks stored the box changes nothing, packs or staff sheet', on.area === off.area && on.area.length > 50000 && staffOn.area === staffOff.area && on.note === '' && on.message === '', { bytes: on.area.length });
  }
  await openDay({ [CAREERS]: 'AAAA' });
  const broken = await prepare({ early: true, compact: true }), brokenOff = await prepare({ early: false, compact: true }), brokenBy = byKey(brokenOff);
  const hit = broken.cards.filter(c => c.code === CAREERS);
  check('a table that cannot be read stops nothing: that lesson prints as today, the others keep their tasks, and the desk names the lesson',
    hit.length === 9 && hit.every(c => c.lines.length === 0 && c.where === '' && c.inner === brokenBy[key(c)].inner) && !broken.strips.some(s => s.code === CAREERS) &&
    broken.cards.some(c => c.code === RE && (c.lines.length || c.where === 'strip')) && broken.message.includes(CAREERS) && /could not be read/.test(broken.message) && brokenOff.message === '', broken.message);

  // ---- 5. A scored assessment lesson carries no tasks ------------------------------------------------------
  // No table is stored for it. If a later batch stored one by mistake, its cards would still print as they always have.
  check('no task table is stored for the scored assessment lesson', !table.codes.includes(SCORED), table.codes.includes(SCORED));
  await openDay({ [SCORED]: packed(SCORED, tiny) }, SCORED_DAY);
  for (const compact of [false, true]) {
    const mode = compact ? 'Save paper on' : 'Save paper off';
    const off = await prepare({ early: false, compact }), on = await prepare({ early: true, compact }), offBy = byKey(off);
    const scored = on.cards.filter(c => c.code === SCORED), others = on.cards.filter(c => c.code !== SCORED);
    check(mode + ': a scored assessment card prints exactly as it does with the box off, even with a table stored, and gets no strip',
      scored.length === 3 && scored.every(c => c.lines.length === 0 && c.where === '' && c.inner === offBy[key(c)].inner) && !on.strips.some(s => s.code === SCORED) &&
      others.length > 0 && others.some(c => c.lines.length === 4 || c.where === 'strip'), { scored: scored.length, others: others.length, strips: on.strips.length });
    const staff = await prepare({ early: true, compact, staff: true });
    const sheet = staff.staff.find(g => g.head.includes(SCORED));
    check(mode + ': the staff sheet for the scored lesson says nothing about finished-early tasks', !!sheet && sheet.early === '' && !sheet.rows.some(r => /Finished early strip/.test(r)), sheet && sheet.early.slice(0, 80));
  }

  check('no page errors', errors.length === 0, errors);
  await browser.close();
  console.log(fails ? fails + ' FAILED' : 'ALL PASS');
  process.exit(fails ? 1 : 0);
})().catch(e => { console.error('FAIL', String(e && e.stack || e).slice(0, 1200)); process.exit(1); });
