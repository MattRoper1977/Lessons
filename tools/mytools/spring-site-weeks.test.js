// Every Spring 1 lesson (weeks 1 to 6) opens its live website page once all six weeks are on the site (MBM_S1_SITE_WEEKS = 6).
// The 174 codes below are the pages published under /spring-1/ (29 a week). Pass --live to also ask the site for each page.
const { chromium } = require('playwright');
const path = require('path');
const args = process.argv.slice(2), LIVE = args.includes('--live'), file = args.find(a => !a.startsWith('--'));
const TARGET = file ? path.resolve(file) : path.resolve(__dirname, '../../kits/class_tools/My_tools.html');
const ALL = ['ART_BUILD_S1_W01_P1','ART_BUILD_S1_W01_P2','ART_BUILD_S1_W02_P1','ART_BUILD_S1_W02_P2','ART_BUILD_S1_W03_P1','ART_BUILD_S1_W03_P2','ART_BUILD_S1_W04_P1','ART_BUILD_S1_W04_P2','ART_BUILD_S1_W05_P1','ART_BUILD_S1_W05_P2','ART_BUILD_S1_W06_P1','ART_BUILD_S1_W06_P2','ART_GROW_S1_W01_P1','ART_GROW_S1_W01_P2','ART_GROW_S1_W02_P1','ART_GROW_S1_W02_P2','ART_GROW_S1_W03_P1','ART_GROW_S1_W03_P2','ART_GROW_S1_W04_P1','ART_GROW_S1_W04_P2','ART_GROW_S1_W05_P1','ART_GROW_S1_W05_P2','ART_GROW_S1_W06_P1','ART_GROW_S1_W06_P2','BUILD_RE_S1_W01','BUILD_RE_S1_W02','BUILD_RE_S1_W03','BUILD_RE_S1_W04','BUILD_RE_S1_W05','BUILD_RE_S1_W06','CAREERS_BUILD_S1_W01','CAREERS_BUILD_S1_W02','CAREERS_BUILD_S1_W03','CAREERS_BUILD_S1_W04','CAREERS_BUILD_S1_W05','CAREERS_BUILD_S1_W06','CAREERS_LAUNCH_S1_W01','CAREERS_LAUNCH_S1_W02','CAREERS_LAUNCH_S1_W03','CAREERS_LAUNCH_S1_W04','CAREERS_LAUNCH_S1_W05','CAREERS_LAUNCH_S1_W06','CHALLENGE_ALL_S1_W01','CHALLENGE_ALL_S1_W02','CHALLENGE_ALL_S1_W03','CHALLENGE_ALL_S1_W04','CHALLENGE_ALL_S1_W05','CHALLENGE_ALL_S1_W06','COMMUNITY_GROW_S1_W01_L1','COMMUNITY_GROW_S1_W01_L2','COMMUNITY_GROW_S1_W02_L1','COMMUNITY_GROW_S1_W02_L2','COMMUNITY_GROW_S1_W03_L1','COMMUNITY_GROW_S1_W03_L2','COMMUNITY_GROW_S1_W04_L1','COMMUNITY_GROW_S1_W04_L2','COMMUNITY_GROW_S1_W05_L1','COMMUNITY_GROW_S1_W05_L2','COMMUNITY_GROW_S1_W06_L1','COMMUNITY_GROW_S1_W06_L2','DT_LAUNCH_S1_W01','DT_LAUNCH_S1_W02','DT_LAUNCH_S1_W03','DT_LAUNCH_S1_W04','DT_LAUNCH_S1_W05','DT_LAUNCH_S1_W06','GROW_RE_S1_W01','GROW_RE_S1_W02','GROW_RE_S1_W03','GROW_RE_S1_W04','GROW_RE_S1_W05','GROW_RE_S1_W06','HOSP_LAUNCH_S1_W01_L1','HOSP_LAUNCH_S1_W01_L2','HOSP_LAUNCH_S1_W02_L1','HOSP_LAUNCH_S1_W02_L2','HOSP_LAUNCH_S1_W03_L1','HOSP_LAUNCH_S1_W03_L2','HOSP_LAUNCH_S1_W04_L1','HOSP_LAUNCH_S1_W04_L2','HOSP_LAUNCH_S1_W05_L1','HOSP_LAUNCH_S1_W05_L2','HOSP_LAUNCH_S1_W06_L1','HOSP_LAUNCH_S1_W06_L2','HUM_BUILD_S1_W01','HUM_BUILD_S1_W02','HUM_BUILD_S1_W03','HUM_BUILD_S1_W04','HUM_BUILD_S1_W05','HUM_BUILD_S1_W06','HUM_GROW_S1_W01','HUM_GROW_S1_W02','HUM_GROW_S1_W03','HUM_GROW_S1_W04','HUM_GROW_S1_W05','HUM_GROW_S1_W06','HUM_LAUNCH_S1_W01','HUM_LAUNCH_S1_W02','HUM_LAUNCH_S1_W03','HUM_LAUNCH_S1_W04','HUM_LAUNCH_S1_W05','HUM_LAUNCH_S1_W06','ICT_LAUNCH_S1_W01','ICT_LAUNCH_S1_W02','ICT_LAUNCH_S1_W03','ICT_LAUNCH_S1_W04','ICT_LAUNCH_S1_W05','ICT_LAUNCH_S1_W06','PSHE_GROW_S1_W01','PSHE_GROW_S1_W02','PSHE_GROW_S1_W03','PSHE_GROW_S1_W04','PSHE_GROW_S1_W05','PSHE_GROW_S1_W06','RSE_LAUNCH_S1_W01','RSE_LAUNCH_S1_W02','RSE_LAUNCH_S1_W03','RSE_LAUNCH_S1_W04','RSE_LAUNCH_S1_W05','RSE_LAUNCH_S1_W06','RSHE_BUILD_S1_W01','RSHE_BUILD_S1_W02','RSHE_BUILD_S1_W03','RSHE_BUILD_S1_W04','RSHE_BUILD_S1_W05','RSHE_BUILD_S1_W06','SCI_BUILD_S1_W01_P1','SCI_BUILD_S1_W01_P2','SCI_BUILD_S1_W02','SCI_BUILD_S1_W02_P2','SCI_BUILD_S1_W03_P1','SCI_BUILD_S1_W03_P2','SCI_BUILD_S1_W04_P1','SCI_BUILD_S1_W04_P2','SCI_BUILD_S1_W05_P1','SCI_BUILD_S1_W05_P2','SCI_BUILD_S1_W06_P1','SCI_BUILD_S1_W06_P2','SCI_GROW_S1_W01_P1','SCI_GROW_S1_W01_P2','SCI_GROW_S1_W02_P1','SCI_GROW_S1_W02_P2','SCI_GROW_S1_W03_P1','SCI_GROW_S1_W03_P2','SCI_GROW_S1_W04_P1','SCI_GROW_S1_W04_P2','SCI_GROW_S1_W05_P1','SCI_GROW_S1_W05_P2','SCI_GROW_S1_W06_P1','SCI_GROW_S1_W06_P2','SCI_LAUNCH_S1_W01_L1','SCI_LAUNCH_S1_W01_L2','SCI_LAUNCH_S1_W01_L3','SCI_LAUNCH_S1_W02_L1','SCI_LAUNCH_S1_W02_L2','SCI_LAUNCH_S1_W02_L3','SCI_LAUNCH_S1_W03_L1','SCI_LAUNCH_S1_W03_L2','SCI_LAUNCH_S1_W03_L3','SCI_LAUNCH_S1_W04_L1','SCI_LAUNCH_S1_W04_L2','SCI_LAUNCH_S1_W04_L3','SCI_LAUNCH_S1_W05_L1','SCI_LAUNCH_S1_W05_L2','SCI_LAUNCH_S1_W05_L3','SCI_LAUNCH_S1_W06_L1','SCI_LAUNCH_S1_W06_L2','SCI_LAUNCH_S1_W06_L3','VOC_BUILD_S1_W01','VOC_BUILD_S1_W02','VOC_BUILD_S1_W03','VOC_BUILD_S1_W04','VOC_BUILD_S1_W05','VOC_BUILD_S1_W06'];
let fails = 0; const check = (n, ok, got) => { if (!ok) fails++; console.log((ok ? 'PASS ' : 'FAIL ') + n + ' -> ' + String(JSON.stringify(got)).slice(0, 300)); };
(async () => {
  const b = await chromium.launch();
  const ctx = await b.newContext({ viewport: { width: 1366, height: 768 } });
  const p = await ctx.newPage(); const errs = []; p.on('pageerror', e => errs.push(e.message));
  await p.clock.install({ time: new Date('2027-01-11T09:35:00') });
  await p.goto('file://' + TARGET);
  await p.evaluate(() => { localStorage.clear(); localStorage.setItem('mbm_page_tour_done_v1', '1'); localStorage.setItem('mbm_term_config_v1', JSON.stringify({ w1Monday: '2027-01-04', skipW1Mon: false, termCode: 'S1', weeksCount: 6 })); });
  await p.reload(); await p.clock.runFor(3000);
  const r = await p.evaluate(ALL => {
    const s1 = Object.keys(MBM_S1_BANK).filter(c => /_S1_W0\d/.test(c));
    return { weeks: MBM_S1_SITE_WEEKS, missing: ALL.filter(c => !Object.hasOwn(MBM_S1_BANK, c)), extra: s1.filter(c => !ALL.includes(c)),
      links: ALL.map(c => [c, mbmSpringHref(c)]).filter(x => x[1] !== 'https://madebymatt.uk/spring-1/' + x[0] + '/'),
      week7: mbmSpringHref('SCI_GROW_S1_W07_P1'), carried: Object.keys(MBM_S1_BANK).filter(c => /_A2_/.test(c) && mbmSpringHref(c)) };
  }, ALL);
  check('all six weeks are live on the website', r.weeks === 6, r.weeks);
  check('every page on the site is a Spring 1 lesson in My tools, and the other way round', ALL.length === 174 && r.missing.length === 0 && r.extra.length === 0, [ALL.length, r.missing, r.extra]);
  check('every Spring 1 lesson opens its own website page', r.links.length === 0, r.links);
  check('a week past the term has no website link', r.week7 === '', r.week7);
  check('carried autumn lessons do not get a spring page link', r.carried.length === 0, r.carried);
  // Day cards follow the subject queue (a lesson moves on only once taught), so which week shows on a date depends on
  // what was taught; the card wiring itself is pinned by spring-links. Here we pin which codes link where.
  check('no page errors', errs.length === 0, errs);
  if (LIVE) {
    const bad = [];
    for (const c of ALL) { const res = await p.context().request.get('https://madebymatt.uk/spring-1/' + c + '/').catch(e => ({ status: () => String(e) })); if (res.status() !== 200) bad.push([c, res.status()]); }
    check('every spring page answers on the live site', bad.length === 0, bad);
  }
  await b.close();
  console.log(fails ? fails + ' FAILED' : 'ALL PASS'); process.exit(fails ? 1 : 0);
})();
