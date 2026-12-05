// Reports read correctly once names are stitched back, a pupil's own words stay on the device unless
// ticked, the TA QR carries a name-free check card a phone can show, and the Cockpit zip holds
// shortcut files that are not scripts. Fictional pupils.
const { chromium } = require('playwright');
const path = require('path');
const TARGET = process.argv[2] || path.resolve(__dirname, '../../kits/class_tools/My_tools.html');
let fails=0; const check=(n,g,w)=>{const ok=JSON.stringify(g)===JSON.stringify(w); if(!ok)fails++; console.log((ok?'PASS ':'FAIL ')+n+' -> '+JSON.stringify(g).slice(0,500)+(ok?'':' want '+JSON.stringify(w)));};
(async () => {
  const b = await chromium.launch(); const errs=[];
  const p = await b.newPage({viewport:{width:1366,height:768}}); p.on('pageerror', e=>errs.push(e.message));
  await p.clock.install({ time: new Date('2026-12-07T09:10:00') });
  const url = 'file://' + path.resolve(TARGET);
  await p.goto(url);
  await p.evaluate(() => {
    localStorage.clear(); localStorage.setItem('mbm_page_tour_done_v1','1');
    localStorage.setItem('mbm_catchup_tracker_v1', JSON.stringify({pupils:{BUILD:['Zed Quill','Pupil 2','Pupil 3'],GROW:['Pupil 4','Pupil 5','Pupil 6'],LAUNCH:['Pupil 7','Pupil 8']}}));
    localStorage.setItem('mbm_book_voice_v1', JSON.stringify({version:1,items:[{n:1,iso:'2026-12-04',subj:'Science',how:'typed',review:true,text:'I worked it out when I drew it first'}]}));
  });
  await p.reload(); await p.waitForTimeout(800);

  // 1. Offline draft and stitching
  const r1 = await p.evaluate(() => {
    const R = window.__mbmReportStudio;
    const draft = R.buildInstantOfflineDraft({ pupils: [1] });
    const they = R.restitchLocalReport(draft, 'first');
    R.saveLocalPronoun(1, 'she');
    const she = R.restitchLocalReport(draft, 'first');
    R.saveLocalPronoun(1, 'they');
    const ai = '[Pupil 1] [has/have] settled well on the BASE pathway. [They] [is/are] keen and [they] [has/have] improved. Effort [is/are] good. When [they] try, [Pupil 1] [does/do] well.';
    return { draft, they, she, ai: R.restitchLocalReport(ai, 'first') };
  });
  check('offline draft: name takes a plain verb, no tag after it', /\[Pupil 1\] has /.test(r1.draft) && !/\[Pupil 1\] \[/.test(r1.draft), true);
  check('stitched (they): no brackets left', /[\[\]]/.test(r1.they), false);
  check('stitched (they): "Zed has", never "Zed have"', [/Zed has /.test(r1.they), /Zed have/.test(r1.they)], [true, false]);
  check('stitched (she): no brackets left', /[\[\]]/.test(r1.she), false);
  check('outside draft stitched: verbs follow their own subject', r1.ai, 'Zed has settled well on the BUILD pathway. They are keen and they have improved. Effort is good. When they try, Zed does well.');
  check('offline draft keeps the pupil\'s own words', /I worked it out when I drew it first/.test(r1.draft), true);

  // 2. Prompt: own words only when ticked
  const r2 = await p.evaluate(async () => {
    const R = window.__mbmReportStudio;
    R.open(); await new Promise(r=>setTimeout(r,100));
    const box = document.getElementById('aaaRepPromptBox'), tick = document.getElementById('aaaRepIncludeVoice');
    const off = { ticked: tick.checked, has: /drew it first/.test(box.value) };
    tick.click(); await new Promise(r=>setTimeout(r,50));
    const on = { ticked: tick.checked, has: /drew it first/.test(box.value), names: /Zed|Quill/.test(box.value) };
    tick.click(); await new Promise(r=>setTimeout(r,50));
    const back = /drew it first/.test(box.value);
    const label = tick.closest('label').innerText, vis = getComputedStyle(tick).visibility;
    document.getElementById('aaaReportPromptDialog').close();
    return { off, on, back, label, vis };
  });
  check('prompt leaves own words out by default', r2.off, { ticked: false, has: false });
  check('ticking the box adds them, still no names', r2.on, { ticked: true, has: true, names: false });
  check('unticking removes them again', r2.back, false);
  check('tick box is visible and says where the words stay', [r2.vis, /stay on this device/.test(r2.label)], ['visible', true]);

  // 3. Story sheet: named copy uses the school word, anonymised the public one
  const r3 = await p.evaluate(() => ({ named: window.__mbmStorySheet.build(1, { anon: false }).pathLabel, anon: window.__mbmStorySheet.build(1, { anon: true }).pathLabel }));
  check('story sheet pathway words', r3, { named: 'BUILD', anon: 'BASE' });

  // 4. TA QR carries the check card
  const r4 = await p.evaluate(async () => {
    document.getElementById('roomBriefDetails').open = true;
    document.querySelector('[data-brief-pane="handover"]').click();
    await new Promise(r=>setTimeout(r,50));
    __mbmTa.fill();
    const who = document.getElementById('taMomentWho'); who.value = who.options[1].value;
    document.getElementById('taMomentWho2').value = '';
    document.getElementById('taMomentLabel').value = 'Weighing check';
    document.getElementById('taMomentLook').value = 'Watch whether Zed Quill puts the bowl on before zeroing the scales, at the weighing station, and whether the reading is said out loud to a partner each time.';
    document.getElementById('taMomentSuccess').value = 'Bowl on, then zero, before any food goes in';
    document.getElementById('taMomentShowBtn').click();
    await new Promise(r=>setTimeout(r,50));
    document.getElementById('taShowQrBtn').click();
    await new Promise(r=>setTimeout(r,50));
    const boxEl = document.getElementById('taQrBox');
    const link = [...boxEl.querySelectorAll('p')].map(x=>x.innerText).find(t=>/^https:/.test(t)) || '';
    return { link, len: new TextEncoder().encode(link).length, svg: !!boxEl.querySelector('svg path'), note: document.getElementById('taQrNote').innerText, preview: document.getElementById('taQrPreview').innerText };
  });
  check('QR drawn and the address fits the built-in QR', [r4.svg, r4.len <= 228, /#ta=/.test(r4.link)], [true, true, true]);
  check('no pupil name or number in the QR address', /Zed|Quill|Pupil(_|%20)?\d/i.test(r4.link), false);
  check('teacher is told what the phone will show', [/Tell them who to watch/.test(r4.note), /The phone will show: Weighing check/.test(r4.preview)], [true, true]);

  // A phone with no data opens the scanned address
  const ctx2 = await b.newContext({ viewport: { width: 412, height: 800 } });
  const ph = await ctx2.newPage(); ph.on('pageerror', e=>errs.push('phone: '+e.message));
  const hash = r4.link.slice(r4.link.indexOf('#'));
  await ph.goto(url + hash); await ph.waitForTimeout(900);
  const r5 = await ph.evaluate(() => { const v = document.getElementById('taView'); return { shown: !v.hidden, seen: getComputedStyle(v).visibility, text: v.innerText, taps: v.querySelectorAll('[data-ta-view-tap]').length, side: document.documentElement.scrollWidth > innerWidth + 1, stored: Object.keys(localStorage).filter(k => /ta_moment|observ/.test(k)).length }; });
  check('phone shows the TA view', [r5.shown, r5.seen], [true, 'visible']);
  check('phone shows the check: label, watch for, success', [/Weighing check/.test(r5.text), /Watch whether the pupil puts the bowl/.test(r5.text), /Bowl on, then zero/.test(r5.text)], [true, true, true]);
  check('phone has no name, no record buttons, stores nothing, no side scroll', [/Zed|Quill/.test(r5.text), r5.taps, r5.stored, r5.side], [false, 0, 0, false]);
  check('phone says how to report back', /Tell the teacher what you saw/.test(r5.text), true);
  await ph.goto(url + '#ta'); await ph.waitForTimeout(700);
  const r6 = await ph.evaluate(() => document.getElementById('taView').innerText);
  check('plain #ta on an empty phone explains the QR', /scan the QR on the teacher's screen/.test(r6), true);
  await ph.goto(url + '#ta=%E0%A4%A~~%zz'); await ph.waitForTimeout(700);
  const r7 = await ph.evaluate(() => ({ shown: !document.getElementById('taView').hidden, html: document.getElementById('taViewBody').innerHTML.includes('<script') }));
  check('a broken scanned address does no harm', r7, { shown: true, html: false });

  // 5. Cockpit zip: shortcut files and an honest note
  const r8 = await p.evaluate(async () => {
    const files = window.__mbmCockpit.buildFiles({});
    const by = {}; for (const f of files) by[f.name] = await f.text();
    window.__mbmCockpit.open(); await new Promise(r=>setTimeout(r,50));
    const note = document.getElementById('aaaCockpitBlockedNote').innerText;
    document.getElementById('aaaCockpitDialog').close();
    return { names: files.map(f=>f.name), url1: by['Open My tools.url'], url2: by['Open TA view.url'], readme: /If the \.bat files will not run/.test(by['README_IT_SAFE.txt']), note };
  });
  check('zip holds the two shortcut files', [r8.names.includes('Open My tools.url'), r8.names.includes('Open TA view.url'), r8.names.includes('01_Launch_My_Tools_AppMode.bat')], [true, true, true]);
  check('shortcut files are plain Internet Shortcuts', [r8.url1, r8.url2], ['[InternetShortcut]\r\nURL=https://madebymatt.uk/Lessons/kits/class_tools/My_tools.html\r\n', '[InternetShortcut]\r\nURL=https://madebymatt.uk/Lessons/kits/class_tools/My_tools.html#ta\r\n']);
  check('README and the dialog say what to do if .bat is blocked', [r8.readme, /block/.test(r8.note)], [true, true]);

  check('no page errors', errs, []);
  await b.close();
  console.log(fails ? ('FAILED ' + fails) : 'ALL PASS');
  process.exit(fails ? 1 : 0);
})();
