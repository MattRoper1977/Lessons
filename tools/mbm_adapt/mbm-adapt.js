/* mbm-adapt v1 — opt-in, teacher-driven adaptive helper for lesson pages.
 *
 * The one rule: it changes scaffolding, timing or which optional steps run.
 * It NEVER changes the target. Nothing inside [data-mbm-target] is written to.
 *
 * Runs client-side only, works on file://, no dependencies, no network.
 * Holds every signal in memory only: no localStorage, sessionStorage,
 * IndexedDB or cookies, and nothing about any pupil. Closing the tab wipes it.
 *
 * Markup contract (all optional; a page with none of it is left alone):
 *   [data-mbm-step]                 one lesson stage (shown one at a time, or stacked)
 *     data-mbm-keep                 spine step, never trimmed
 *     data-mbm-trim="tight|rescue"  trimmed from that time level down
 *   [data-mbm-target]               the target question/task. Read-only to this helper.
 *   [data-mbm-scaffold="full|hint"] worked example / hint. "full" shows at Full help only;
 *                                   "hint" shows at Full help and Hint.
 *   [data-mbm-scaffold="worked|stems|route"]  adult toggles, closed at the start and
 *                                   faded in or out live: + Worked row 1, + Word bank and stems, + Spoken or diagram route
 *   [data-mbm-sharp]                one stretch item, hidden until the teacher turns Sharp on
 *   details[data-mbm-spec]          Bench spec box. Open at Full help; at Hint it opens on its own
 *                                   after data-mbm-spec-after seconds (default 40) on that step.
 *     [data-mbm-spec-row]           a row inside it that glows when it opens
 *   [data-mbm-check="tag"]          a check. Children:
 *     [data-mbm-opt][data-correct]  the right option
 *     [data-mbm-opt][data-trap=x]   a wrong option tagged with its misconception
 *     [data-mbm-repair=x] (hidden)  the 15-20 s micro-repair for trap x
 *       data-mbm-highlight="sel"    elements (inside the step) to glow during the repair
 *     [data-mbm-clear] (hidden)     shown when the room picks the right option
 *     [data-mbm-remodel] (hidden)   the 90-second re-model drawer for this check: fresh visual
 *                                   counter-examples. Opened from the pill or Alt+H; carries a
 *                                   silent 90 s pacing bar and "Close and re-poll".
 *   [data-mbm-recall-slot]          in Arrival: filled from #recall=tag1,tag2
 *   [data-mbm-recall-default]       Arrival's usual warm-up, hidden while recall runs
 *   [data-mbm-recall-bank] > template[data-recall-tag="tag"]   retrieval items by tag
 *     template[data-recall-spaced]  one older throwback added whenever recall runs
 *   <script type="application/json" id="mbm-adapt-config">
 *     {"next":"#next","prev":"#prev","specAfter":40,"nextLesson":"../NEXT/NEXT.html","help":"full",
 *      "mount":".tools"}   mount: put the pill inside the page's own teacher toolbar instead of
 *                          floating bottom-left (use it when bottom-left holds the page's Back button)
 */
(function () {
  'use strict';
  if (typeof document === 'undefined' || window.MBMAdapt) return;

  var VERSION = '1.0.0';
  var TAG_RE = /^[a-z0-9][a-z0-9_-]{0,31}$/;
  var LEVELS = ['full', 'tight', 'rescue'];
  var LEVEL_LABEL = { full: 'Full (40m)', tight: 'Tight (20m)', rescue: 'Rescue (12m)' };
  var HELPS = ['full', 'hint', 'try'];
  var HELP_LABEL = { full: 'Full help', hint: 'Hint', try: 'Try first' };
  var TOGGLES = ['worked', 'stems', 'route'];
  var TOGGLE_LABEL = { worked: '+ Worked row 1', stems: '+ Word bank and stems', route: '+ Spoken or diagram route' };
  var TOGGLE_BADGE = { worked: 'Worked', stems: 'Stems', route: 'Route' };
  var REMODEL_SECS = 90;

  var cfg = { next: '#next, [data-action="next"], .js-next', prev: '#prev, [data-action="prev"], .js-prev',
              specAfter: 40, nextLesson: '', help: 'full', mount: '' };
  try {
    var cfgEl = document.getElementById('mbm-adapt-config');
    if (cfgEl) {
      var c = JSON.parse(cfgEl.textContent || '{}');
      for (var k in c) if (Object.prototype.hasOwnProperty.call(cfg, k)) cfg[k] = c[k];
    }
  } catch (e) { console.warn('[mbm-adapt] config ignored:', e.message); }

  // ---- in-memory state only ----
  var state = {
    level: 'full',
    help: HELPS.indexOf(cfg.help) >= 0 ? cfg.help : 'full',
    sharp: false,
    on: { worked: false, stems: false, route: false },
    autoSpec: true,
    missed: [],          // check tags the room tripped on (no pupil data, ever)
    current: -1,
    recall: []
  };

  function $all(sel, root) { return Array.prototype.slice.call((root || document).querySelectorAll(sel)); }
  function steps() { return $all('[data-mbm-step]'); }
  function isTrimmed(el, level) {
    if (el.hasAttribute('data-mbm-keep')) return false;
    var t = (el.getAttribute('data-mbm-trim') || '').trim();
    if (t === 'tight') return level === 'tight' || level === 'rescue';
    if (t === 'rescue') return level === 'rescue';
    return false;
  }
  function shown(el) {
    if (el.hidden) return false;
    var r = el.getClientRects();
    if (!r.length) return false;
    var cs = getComputedStyle(el);
    return cs.visibility !== 'hidden' && cs.display !== 'none';
  }
  function firstSel(sel) { try { return sel ? document.querySelector(sel) : null; } catch (e) { return null; } }

  // ---------- styles ----------
  var css = '' +
    '.mbm-off{display:none!important}' +
    '.mbm-glow{outline:3px solid var(--mbm-glow,#f2c14e)!important;outline-offset:3px;border-radius:6px}' +
    '@media (prefers-reduced-motion:no-preference){:root:not([data-motion=reduced]) body:not(.calm) .mbm-glow{animation:mbmGlow 1.6s ease-in-out 2}}' +
    '@keyframes mbmGlow{50%{outline-color:transparent}}' +
    '.mbm-stepmark{display:inline-block;font:600 13px/1.2 system-ui,sans-serif;padding:2px 8px;border-radius:999px;background:#33302a;color:#f4ead2;margin:4px}' +
    '#mbm-pill{position:fixed;left:12px;bottom:12px;z-index:2147483000;font:15px/1.3 system-ui,sans-serif;color:#f4ead2}' +
    '#mbm-pill.mbm-mounted{position:relative;left:auto;bottom:auto;display:inline-block;font:inherit;color:inherit;z-index:50}' +
    '#mbm-pill.mbm-mounted #mbm-panel{bottom:auto;top:calc(100% + 6px);left:auto;right:0}' +
    '#mbm-pill:not(.mbm-mounted)>button{background:#2a2620;color:#f4ead2;border:1px solid #6b604c;border-radius:999px;padding:8px 14px;font:inherit;cursor:pointer;min-height:44px}' +
    '#mbm-panel{position:absolute;left:0;bottom:52px;background:#1f1c17;border:1px solid #6b604c;border-radius:12px;padding:12px;min-width:280px;box-shadow:0 8px 24px rgba(0,0,0,.45)}' +
    '#mbm-panel h4{margin:8px 0 4px;font-size:13px;letter-spacing:.06em;text-transform:uppercase;color:#cbbf9f}' +
    '#mbm-panel .row{display:flex;flex-wrap:wrap;gap:6px}' +
    '#mbm-panel button{background:#2f2a22;color:#f4ead2;border:1px solid #6b604c;border-radius:8px;padding:8px 10px;font:inherit;min-height:44px;cursor:pointer}' +
    '#mbm-panel button[aria-pressed=true]{background:#f2c14e;color:#1a1712;border-color:#f2c14e;font-weight:700}' +
    '#mbm-panel input{width:100%;box-sizing:border-box;margin-top:6px;font:13px monospace;padding:6px;background:#111;color:#f4ead2;border:1px solid #6b604c}' +
    '#mbm-pill button:focus-visible,#mbm-panel button:focus-visible{outline:3px solid #8fd6c0;outline-offset:2px}' +
    '[data-contrast=high] #mbm-pill>button,.hc #mbm-pill>button,[data-contrast=high] #mbm-panel,.hc #mbm-panel{background:#000;color:#fff;border-color:#fff}' +
    '.mbm-pace{height:6px;border-radius:3px;background:rgba(127,127,127,.3);margin:10px 0;overflow:hidden}' +
    '.mbm-pace>i{display:block;height:100%;width:0;background:var(--mbm-glow,#f2c14e)}' +
    '.mbm-repoll{font:inherit;min-height:44px;padding:8px 14px;border-radius:8px;cursor:pointer}' +
    '@media print{#mbm-pill{display:none!important}}';
  var st = document.createElement('style');
  st.id = 'mbm-adapt-style';
  st.textContent = css;

  // ---------- time-left: trim optional steps, keep the spine ----------
  var skipping = 0;
  function currentIndex() {
    var s = steps(), vis = [];
    for (var i = 0; i < s.length; i++) if (shown(s[i])) vis.push(i);
    if (vis.length === 1) return vis[0];
    if (!vis.length) return -1;
    return -2; // stacked layout: several visible at once
  }
  function stacked() { return currentIndex() === -2; }
  function applyLevel() {
    var s = steps();
    var isStack = stacked() || !firstSel(cfg.next);
    s.forEach(function (el) {
      var t = isTrimmed(el, state.level);
      el.toggleAttribute('data-mbm-trimmed', t);
      // In a stacked (scrolling) layout we can hide trimmed steps outright.
      // In a one-at-a-time layout the page owns visibility; we skip past them instead.
      if (isStack) el.classList.toggle('mbm-off', t);
    });
    if (!isStack) { markIntent(); maybeSkip(); }
    renderProgress();
  }
  function keptSteps() { return steps().filter(function (el) { return !isTrimmed(el, state.level); }); }
  function maybeSkip() {
    var idx = currentIndex();
    if (idx < 0) return;
    var s = steps();
    var dir = (state.current >= 0 && idx < state.current) ? -1 : 1;
    if (!isTrimmed(s[idx], state.level)) { state.current = idx; return; }
    if (!keptSteps().length) return;                      // nothing kept: leave the page alone
    if (skipping > s.length) { skipping = 0; return; }   // never loop forever
    var btn = firstSel(dir > 0 ? cfg.next : cfg.prev);
    // at either end of the deck, turn round rather than sit on a trimmed step
    var anyAhead = false;
    for (var j = idx + dir; j >= 0 && j < s.length; j += dir) if (!isTrimmed(s[j], state.level)) { anyAhead = true; break; }
    if (!anyAhead) { dir = -dir; btn = firstSel(dir > 0 ? cfg.next : cfg.prev); }
    if (!btn) return;
    state.current = idx;
    skipping++;
    btn.click();
    skipping = Math.max(0, skipping - 1);
  }
  // Skip a trimmed step only when the adult stepped with Next/Back (or a nav key).
  // A direct jump (a stage pill, a link) to a trimmed step is the adult's choice and is honoured.
  var navIntent = 0;
  function markIntent() { navIntent = Date.now(); }
  function stepped() { return Date.now() - navIntent < 1500; }
  function onStepChange() {
    var idx = currentIndex();
    if (idx === state.current) return;
    if (idx >= 0 && isTrimmed(steps()[idx], state.level) && stepped()) { maybeSkip(); return; }
    if (idx >= 0) state.current = idx;
    renderProgress();
    armSpec();
  }

  // ---------- help level: scaffold only ----------
  function applyHelp() {
    $all('[data-mbm-scaffold]').forEach(function (el) {
      if (el.closest('[data-mbm-target]') && !el.hasAttribute('data-mbm-target')) {
        console.warn('[mbm-adapt] scaffold inside a target is left alone', el);
        return;
      }
      var kind = el.getAttribute('data-mbm-scaffold');
      var on = TOGGLES.indexOf(kind) >= 0 ? state.on[kind]
        : (state.help === 'full' || (kind === 'hint' && state.help === 'hint'));
      el.classList.toggle('mbm-off', !on);
    });
    $all('[data-mbm-sharp]').forEach(function (el) { el.classList.toggle('mbm-off', !state.sharp); });
    $all('details[data-mbm-spec]').forEach(function (d) { if (state.help === 'full') d.open = true; else if (state.help === 'try') d.open = false; });
    armSpec();
  }
  var specTimer = null;
  function armSpec() {
    if (specTimer) { clearTimeout(specTimer); specTimer = null; }
    if (state.help !== 'hint' || !state.autoSpec) return;
    var idx = currentIndex();
    var scope = idx >= 0 ? steps()[idx] : document;
    var specs = $all('details[data-mbm-spec]', scope).filter(function (d) { return !d.open; });
    if (!specs.length) return;
    var secs = parseFloat(specs[0].getAttribute('data-mbm-spec-after'));
    if (!(secs >= 0)) secs = +cfg.specAfter || 40;
    specTimer = setTimeout(function () { specs.forEach(openSpec); }, secs * 1000);
  }
  function openSpec(d) {
    d.open = true;
    $all('[data-mbm-spec-row]', d).forEach(function (r) { r.classList.add('mbm-glow'); });
  }

  // ---------- misconception-tagged checks ----------
  function wireChecks() {
    $all('[data-mbm-check]').forEach(function (chk) {
      $all('[data-mbm-repair],[data-mbm-clear],[data-mbm-remodel]', chk).forEach(function (r) { r.hidden = true; });
      chk.addEventListener('click', function (ev) {
        var opt = ev.target.closest('[data-mbm-opt]');
        if (opt && chk.contains(opt)) return pick(chk, opt);
        var again = ev.target.closest('[data-mbm-again]');
        if (again && chk.contains(again)) return reset(chk);
      });
    });
  }
  function clearGlow(scope) { $all('.mbm-glow', scope).forEach(function (g) { g.classList.remove('mbm-glow'); }); }
  function reset(chk) {
    $all('[data-mbm-repair],[data-mbm-clear]', chk).forEach(function (r) { r.hidden = true; });
    $all('[data-mbm-opt]', chk).forEach(function (o) { o.removeAttribute('aria-pressed'); });
    clearGlow(chk.closest('[data-mbm-step]') || chk);
  }
  function pick(chk, opt) {
    reset(chk);
    opt.setAttribute('aria-pressed', 'true');   // neutral mark: no tick, cross, red or green
    var tag = chk.getAttribute('data-mbm-check');
    if (opt.hasAttribute('data-correct')) {
      var c = chk.querySelector('[data-mbm-clear]'); if (c) c.hidden = false;
      return;
    }
    var trap = opt.getAttribute('data-trap') || '';
    var rep = null;
    $all('[data-mbm-repair]', chk).forEach(function (r) { if (!rep && r.getAttribute('data-mbm-repair') === trap) rep = r; });
    if (!rep) rep = chk.querySelector('[data-mbm-repair="any"]');
    if (rep) {
      rep.hidden = false;
      var sel = rep.getAttribute('data-mbm-highlight');
      if (sel) { var scope = chk.closest('[data-mbm-step]') || document; try { $all(sel, scope).forEach(function (g) { g.classList.add('mbm-glow'); }); } catch (e) {} }
    }
    if (TAG_RE.test(tag) && state.missed.indexOf(tag) < 0) state.missed.push(tag);
    renderRecall();
  }

  // ---------- 90-second re-model drawer ----------
  var paceTimer = null, openDrawer = null;
  function currentCheck() {
    var idx = currentIndex();
    var scope = idx >= 0 ? steps()[idx] : document;
    var withDrawer = $all('[data-mbm-check]', scope).filter(function (c) { return c.querySelector('[data-mbm-remodel]'); });
    return withDrawer[0] || null;
  }
  function openRemodel() {
    var chk = currentCheck();
    if (!chk) return false;
    var d = chk.querySelector('[data-mbm-remodel]');
    if (!d.querySelector('.mbm-pace')) {
      var bar = document.createElement('div'); bar.className = 'mbm-pace'; bar.setAttribute('aria-hidden', 'true');
      bar.appendChild(document.createElement('i'));
      var close = document.createElement('button'); close.type = 'button'; close.className = 'mbm-repoll';
      close.textContent = 'Close and re-poll'; close.setAttribute('data-mbm-repoll', '');
      close.addEventListener('click', function () { closeRemodel(true); });
      d.appendChild(bar); d.appendChild(close);
    }
    d.hidden = false; openDrawer = d;
    var fill = d.querySelector('.mbm-pace>i'), t0 = Date.now();
    if (paceTimer) clearInterval(paceTimer);
    fill.style.width = '0%';
    paceTimer = setInterval(function () {
      var f = Math.min(1, (Date.now() - t0) / (REMODEL_SECS * 1000));
      fill.style.width = (f * 100).toFixed(1) + '%';
      if (f >= 1) { clearInterval(paceTimer); paceTimer = null; }
    }, 1000);
    return true;
  }
  function closeRemodel(repoll) {
    if (!openDrawer) return;
    var chk = openDrawer.closest('[data-mbm-check]');
    openDrawer.hidden = true; openDrawer = null;
    if (paceTimer) { clearInterval(paceTimer); paceTimer = null; }
    if (repoll && chk) { reset(chk); var first = chk.querySelector('[data-mbm-opt]'); if (first) first.focus(); }
  }

  // ---------- next-lesson Arrival recall ----------
  function readRecall() {
    var raw = '';
    var h = /[#&]recall=([^&]*)/.exec(location.hash || '');
    var q = /[?&]recall=([^&#]*)/.exec(location.search || '');
    raw = decodeURIComponent((h && h[1]) || (q && q[1]) || '');
    if (!raw) return [];
    var bank = {};
    $all('[data-mbm-recall-bank] template[data-recall-tag]').forEach(function (t) { bank[t.getAttribute('data-recall-tag')] = t; });
    var out = [];
    raw.split(',').forEach(function (t) {
      t = t.trim().toLowerCase();
      // only tags this page knows: anything else (a typed name, a stray word) is dropped
      if (TAG_RE.test(t) && bank[t] && out.indexOf(t) < 0 && out.length < 2) out.push(t);
    });
    return out;
  }
  function applyRecall() {
    var tags = readRecall();
    state.recall = tags;
    var slot = document.querySelector('[data-mbm-recall-slot]');
    if (!slot || !tags.length) return;
    tags.forEach(function (t) {
      var tpl = document.querySelector('[data-mbm-recall-bank] template[data-recall-tag="' + t + '"]');
      if (tpl) slot.appendChild(document.importNode(tpl.content, true));
    });
    var sp = document.querySelector('[data-mbm-recall-bank] template[data-recall-spaced]');
    if (sp) slot.appendChild(document.importNode(sp.content, true));
    $all('[data-mbm-recall-default]').forEach(function (d) { d.classList.add('mbm-off'); });
    slot.hidden = false;
  }
  function recallLink() {
    var base = cfg.nextLesson || (document.querySelector('meta[name="mbm-next-lesson"]') || {}).content || '';
    var u;
    try { u = new URL(base || location.href, location.href); } catch (e) { return ''; }
    u.search = u.search.replace(/([?&])recall=[^&]*&?/, '$1').replace(/[?&]$/, '');
    u.hash = state.missed.length ? 'recall=' + state.missed.slice(0, 2).join(',') : '';
    return u.href;
  }

  // ---------- teacher pill ----------
  var pill, panel, progEl, linkBox;
  function btn(label, pressed, onclick, extra) {
    var b = document.createElement('button');
    b.type = 'button'; b.textContent = label;
    if (pressed !== null) b.setAttribute('aria-pressed', pressed ? 'true' : 'false');
    if (extra) for (var k in extra) b.setAttribute(k, extra[k]);
    b.addEventListener('click', function (e) {
      onclick(e);
      // close after a choice so the panel never sits over the board
      if (b.getAttribute('data-mbm-ui') !== 'copylink' && b.getAttribute('data-mbm-ui') !== 'toggle') closePanel();
    });
    return b;
  }
  function row(title, kids) {
    var h = document.createElement('h4'); h.textContent = title;
    var r = document.createElement('div'); r.className = 'row';
    kids.forEach(function (k) { r.appendChild(k); });
    panel.appendChild(h); panel.appendChild(r);
  }
  function buildPill() {
    pill = document.createElement('div'); pill.id = 'mbm-pill';
    var main = btn('', null, function () { panel.hidden = !panel.hidden; main.setAttribute('aria-expanded', String(!panel.hidden)); },
      { 'aria-expanded': 'false', 'aria-controls': 'mbm-panel', 'data-mbm-ui': 'toggle' });
    panel = document.createElement('div'); panel.id = 'mbm-panel'; panel.hidden = true;
    panel.setAttribute('role', 'group'); panel.setAttribute('aria-label', 'Teacher controls');
    pill.appendChild(panel); pill.appendChild(main);
    pill._main = main;
    renderPanel();
    var host = firstSel(cfg.mount);
    if (host) { pill.classList.add('mbm-mounted'); host.appendChild(pill); }
    else document.body.appendChild(pill);
  }
  function renderPanel() {
    panel.textContent = '';
    if (steps().length) row('Time left', LEVELS.map(function (l) {
      return btn(LEVEL_LABEL[l], state.level === l, function () { setLevel(l); }, { 'data-mbm-ui': 'level-' + l });
    }));
    var tg = TOGGLES.filter(function (t) { return $all('[data-mbm-scaffold="' + t + '"]').length; });
    if (tg.length) row('Fade in / out', tg.map(function (t) {
      return btn(TOGGLE_LABEL[t], state.on[t], function () { state.on[t] = !state.on[t]; applyHelp(); renderPanel(); }, { 'data-mbm-ui': 'toggle-' + t });
    }));
    if ($all('[data-mbm-scaffold="full"],[data-mbm-scaffold="hint"],details[data-mbm-spec]').length) row('Help', HELPS.map(function (h) {
      return btn(HELP_LABEL[h], state.help === h, function () { setHelp(h); }, { 'data-mbm-ui': 'help-' + h });
    }));
    if (tg.length) panel.lastChild.appendChild(btn('Fade all → I', null, fadeAll, { 'data-mbm-ui': 'fade-all' }));
    var extras = [];
    if ($all('[data-mbm-remodel]').length) extras.push(btn('90s re-model', null, function () { openRemodel(); }, { 'data-mbm-ui': 'remodel' }));
    if ($all('[data-mbm-sharp]').length) extras.push(btn('Sharp', state.sharp, function () { state.sharp = !state.sharp; applyHelp(); renderPanel(); }, { 'data-mbm-ui': 'sharp' }));
    if ($all('details[data-mbm-spec]').length) extras.push(btn('Spec opens itself', state.autoSpec, function () { state.autoSpec = !state.autoSpec; armSpec(); renderPanel(); }, { 'data-mbm-ui': 'autospec' }));
    if (extras.length) row('Extras', extras);
    if ($all('[data-mbm-check]').length) {
      linkBox = document.createElement('input'); linkBox.readOnly = true; linkBox.hidden = true;
      linkBox.setAttribute('aria-label', 'Next-lesson link'); linkBox.setAttribute('data-mbm-ui', 'linkbox');
      row('Next lesson', [btn('Copy Arrival link', null, copyLink, { 'data-mbm-ui': 'copylink' })]);
      panel.appendChild(linkBox);
      renderRecall();
    }
    renderProgress();
  }
  function fadeAll() { TOGGLES.forEach(function (t) { state.on[t] = false; }); applyHelp(); renderPanel(); }
  function closePanel() { if (panel && !panel.hidden) { panel.hidden = true; pill._main.setAttribute('aria-expanded', 'false'); } }
  function renderRecall() {
    if (!linkBox) return;
    var n = state.missed.length;
    linkBox.title = n ? 'Recalls: ' + state.missed.slice(0, 2).join(', ') : 'No check tripped yet: plain link';
  }
  function copyLink() {
    var href = recallLink();
    linkBox.value = href; linkBox.hidden = false; linkBox.focus(); linkBox.select();
    try { if (navigator.clipboard && window.isSecureContext) navigator.clipboard.writeText(href).catch(function () {}); else document.execCommand('copy'); } catch (e) {}
  }
  function renderProgress() {
    if (!pill) return;
    var kept = keptSteps(), idx = currentIndex(), s = steps();
    var pos = idx >= 0 ? kept.indexOf(s[idx]) + 1 : 0;
    var txt = '⏱ ' + (state.level === 'full' ? '40m' : state.level === 'tight' ? '20m' : '12m');
    if (s.length && pos > 0) txt += ' · Step ' + pos + ' of ' + kept.length;
    if ($all('[data-mbm-scaffold="full"],[data-mbm-scaffold="hint"],details[data-mbm-spec]').length) txt += ' · ' + HELP_LABEL[state.help];
    var live = TOGGLES.filter(function (t) { return state.on[t]; }).map(function (t) { return TOGGLE_BADGE[t]; });
    if (live.length) txt += ' · on: ' + live.join(', ');
    pill._main.textContent = txt;
  }
  function setLevel(l) { state.level = l; applyLevel(); renderPanel(); }
  function setHelp(h) { state.help = h; applyHelp(); renderPanel(); }

  // ---------- boot ----------
  function boot() {
    var any = $all('[data-mbm-step],[data-mbm-scaffold],[data-mbm-check],[data-mbm-recall-slot],details[data-mbm-spec]').length;
    if (!any) return;                       // opt-in: no contract markup, no change
    document.head.appendChild(st);
    $all('[data-mbm-step]').forEach(function (el) {
      if (el.hasAttribute('data-mbm-keep') && el.hasAttribute('data-mbm-trim')) console.warn('[mbm-adapt] keep wins over trim', el);
    });
    wireChecks();
    applyRecall();
    applyHelp();
    buildPill();
    state.current = currentIndex();
    applyLevel();
    // Coalesce: animated widgets can change style every frame; check steps at most once per frame,
    // but synchronously enough that a trimmed step is skipped before it paints.
    var queued = false;
    document.addEventListener('click', function (e) {
      var t = e.target && e.target.closest ? e.target : null;
      if (!t) return;
      try { if (t.closest(cfg.next) || t.closest(cfg.prev)) markIntent(); } catch (err) {}
    }, true);
    document.addEventListener('keydown', function (e) {
      if (/^(ArrowRight|ArrowLeft|PageUp|PageDown| )$/.test(e.key) && !e.altKey) markIntent();
    }, true);
    var mo = new MutationObserver(function (recs) {
      for (var i = 0; i < recs.length; i++) {
        var t = recs[i].target;
        if (t.nodeType !== 1 || !t.closest) continue;
        if (t.closest('#mbm-pill')) continue;
        if (!t.hasAttribute('data-mbm-step') && !t.querySelector('[data-mbm-step]') && t.closest('[data-mbm-step]')) continue; // inside a step: a widget, not navigation
        if (queued) return;
        queued = true;
        Promise.resolve().then(function () { queued = false; onStepChange(); });
        return;
      }
    });
    mo.observe(document.body, { attributes: true, attributeFilter: ['class', 'hidden', 'style', 'aria-hidden'], subtree: true });
    document.addEventListener('keydown', function (e) {
      if (e.key === 'Escape' && openDrawer) { closeRemodel(true); return; }
      if (e.key === 'Escape' && panel && !panel.hidden) { closePanel(); pill._main.focus(); return; }
      if (!e.altKey || e.ctrlKey || e.metaKey) return;
      if (e.key === '1' || e.key === '2' || e.key === '3') { setLevel(LEVELS[+e.key - 1]); e.preventDefault(); }
      else if (e.key === 'h' || e.key === 'H') { if (openDrawer) closeRemodel(true); else openRemodel(); e.preventDefault(); }
      else if (e.key === 't' || e.key === 'T') { pill._main.click(); e.preventDefault(); }
      else if (e.key === 'f' || e.key === 'F') { fadeAll(); e.preventDefault(); }
      else if (e.key === 's' || e.key === 'S') { $all('details[data-mbm-spec]').forEach(function (d) { d.open ? (d.open = false) : openSpec(d); }); e.preventDefault(); }
    });
  }

  window.MBMAdapt = {
    version: VERSION,
    // read-only view for tests and the teacher; holds no pupil data
    state: function () { return { level: state.level, help: state.help, sharp: state.sharp, on: { worked: state.on.worked, stems: state.on.stems, route: state.on.route }, autoSpec: state.autoSpec, missed: state.missed.slice(), recall: state.recall.slice() }; },
    setLevel: setLevel, setHelp: setHelp, recallLink: recallLink, fadeAll: fadeAll
  };
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', boot); else boot();
})();
