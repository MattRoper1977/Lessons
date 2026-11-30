/* mbm-read v1 — opt-in reading aids for lesson pages: paper tints and a reading ruler.
 *
 * Client-side only, one file, no dependencies, works on file://, no network.
 * Memory only, like mbm-adapt: no localStorage, sessionStorage, IndexedDB or cookies.
 * Closing the tab resets it. Nothing about any pupil is held.
 *
 * What it adds:
 *   - a small "Aa" button (bottom-left; it sits above the mbm-adapt pill when that is present)
 *   - Paper tint: Off · Cream · Sage · Sky · Rose. A fixed, click-through layer that multiplies
 *     the page colours, so it works on any lesson design without rewriting its CSS.
 *   - Reading ruler: dims the page above and below a clear band that follows the pointer.
 *     Alt+R toggles it. With it on, Alt+ArrowUp / Alt+ArrowDown move the band one line, and
 *     Alt+[ / Alt+] make the band narrower or wider. Plain arrow keys are left to the lesson.
 *   - High Contrast outranks the tint: under .hc or [data-contrast=high] the tint stands down.
 *   - Print: the tint, ruler and button never print. A print-only footer (added by inject.py,
 *     not by this script) can carry a QR code back to the live page.
 *
 * It never changes lesson content, never moves focus on load, and does nothing until clicked.
 */
(function () {
  'use strict';
  if (window.__mbmRead) return;
  window.__mbmRead = true;

  var TINTS = [
    ['off', 'Off', ''],
    ['cream', 'Cream', '#fff1cc'],
    ['sage', 'Sage', '#dfeed6'],
    ['sky', 'Sky', '#d8e8f6'],
    ['rose', 'Rose', '#f8dde3']
  ];
  var state = { tint: 'off', ruler: false, y: Math.round(window.innerHeight / 2), band: 56 };

  var css =
    '#mbmr-btn{position:fixed;left:12px;bottom:12px;z-index:2147483001;font:600 15px/1 system-ui,sans-serif;' +
    'background:#1f1c17;color:#f4ead2;border:1px solid #6b604c;border-radius:999px;padding:10px 14px;cursor:pointer;min-height:44px;min-width:44px}' +
    '#mbmr-btn:focus-visible,#mbmr-panel button:focus-visible{outline:3px solid #ffd166;outline-offset:2px}' +
    '#mbmr-panel{position:fixed;left:12px;z-index:2147483001;background:#1f1c17;color:#f4ead2;border:1px solid #6b604c;' +
    'border-radius:12px;padding:12px;min-width:260px;font:15px/1.35 system-ui,sans-serif;box-shadow:0 8px 24px rgba(0,0,0,.45)}' +
    '#mbmr-panel[hidden]{display:none}' +
    '#mbmr-panel h2{font-size:13px;letter-spacing:.04em;text-transform:uppercase;margin:0 0 6px;color:#d9cba8}' +
    '#mbmr-panel .mbmr-row{display:flex;flex-wrap:wrap;gap:6px;margin:0 0 12px}' +
    '#mbmr-panel button{font:inherit;color:#1a1a1a;background:#f4ead2;border:2px solid transparent;border-radius:8px;padding:8px 10px;min-height:40px;cursor:pointer}' +
    '#mbmr-panel button[aria-pressed=true]{border-color:#ffd166;box-shadow:0 0 0 2px #1f1c17 inset}' +
    '#mbmr-panel .mbmr-sw{display:inline-block;width:14px;height:14px;border-radius:3px;border:1px solid #555;vertical-align:-2px;margin-right:6px}' +
    '#mbmr-panel p{margin:0;font-size:13px;color:#d9cba8}' +
    '#mbmr-tint{position:fixed;inset:0;pointer-events:none;z-index:2147482990;mix-blend-mode:multiply}' +
    '#mbmr-tint[hidden],#mbmr-top[hidden],#mbmr-bot[hidden]{display:none}' +
    '#mbmr-top,#mbmr-bot{position:fixed;left:0;right:0;pointer-events:none;z-index:2147482995;background:rgba(0,0,0,.5)}' +
    '#mbmr-top{top:0}#mbmr-bot{bottom:0}' +
    '.hc #mbmr-tint,[data-contrast=high] #mbmr-tint,html[data-theme=highlumen] #mbmr-tint{display:none!important}' +
    '@media print{#mbmr-btn,#mbmr-panel,#mbmr-tint,#mbmr-top,#mbmr-bot{display:none!important}}';

  function el(tag, attrs, text) {
    var n = document.createElement(tag);
    for (var k in attrs) if (Object.prototype.hasOwnProperty.call(attrs, k)) n.setAttribute(k, attrs[k]);
    if (text) n.textContent = text;
    return n;
  }

  function boot() {
    var style = el('style', { 'data-mbm-read': '' });
    style.textContent = css;
    document.head.appendChild(style);

    var tint = el('div', { id: 'mbmr-tint', hidden: '', 'aria-hidden': 'true' });
    var top = el('div', { id: 'mbmr-top', hidden: '', 'aria-hidden': 'true' });
    var bot = el('div', { id: 'mbmr-bot', hidden: '', 'aria-hidden': 'true' });
    var btn = el('button', { id: 'mbmr-btn', type: 'button', 'aria-expanded': 'false', 'aria-controls': 'mbmr-panel', title: 'Reading aids (tint and ruler)' }, 'Aa');
    var panel = el('div', { id: 'mbmr-panel', hidden: '', role: 'dialog', 'aria-label': 'Reading aids' });

    panel.appendChild(el('h2', {}, 'Paper tint'));
    var tintRow = el('div', { 'class': 'mbmr-row' });
    TINTS.forEach(function (t) {
      var b = el('button', { type: 'button', 'data-tint': t[0], 'aria-pressed': t[0] === state.tint ? 'true' : 'false' });
      if (t[2]) { var sw = el('span', { 'class': 'mbmr-sw', 'aria-hidden': 'true' }); sw.style.background = t[2]; b.appendChild(sw); }
      b.appendChild(document.createTextNode(t[1]));
      tintRow.appendChild(b);
    });
    panel.appendChild(tintRow);
    panel.appendChild(el('h2', {}, 'Reading ruler'));
    var rulerRow = el('div', { 'class': 'mbmr-row' });
    var rulerBtn = el('button', { type: 'button', 'data-ruler': '', 'aria-pressed': 'false' }, 'Ruler: off');
    var narrow = el('button', { type: 'button', 'data-band': '-1', title: 'Narrower band (Alt+[)' }, 'Narrower');
    var wide = el('button', { type: 'button', 'data-band': '1', title: 'Wider band (Alt+])' }, 'Wider');
    rulerRow.appendChild(rulerBtn); rulerRow.appendChild(narrow); rulerRow.appendChild(wide);
    panel.appendChild(rulerRow);
    panel.appendChild(el('p', {}, 'Alt+R ruler on/off. Alt+↑ ↓ move it a line. Nothing is saved.'));

    document.body.appendChild(tint);
    document.body.appendChild(top);
    document.body.appendChild(bot);
    document.body.appendChild(panel);
    document.body.appendChild(btn);

    function place() {
      // Sit above the mbm-adapt pill when it is on the page and floating.
      var pill = document.getElementById('mbm-pill');
      var lift = 12;
      if (pill && getComputedStyle(pill).position === 'fixed') lift = 12 + pill.getBoundingClientRect().height + 8;
      btn.style.bottom = lift + 'px';
      panel.style.bottom = (lift + 52) + 'px';
    }

    function paintTint() {
      var hex = '';
      TINTS.forEach(function (t) { if (t[0] === state.tint) hex = t[2]; });
      tint.style.background = hex;
      if (hex) tint.removeAttribute('hidden'); else tint.setAttribute('hidden', '');
      var bs = tintRow.querySelectorAll('button');
      for (var i = 0; i < bs.length; i++) bs[i].setAttribute('aria-pressed', bs[i].getAttribute('data-tint') === state.tint ? 'true' : 'false');
    }

    function paintRuler() {
      if (!state.ruler) {
        top.setAttribute('hidden', ''); bot.setAttribute('hidden', '');
      } else {
        var h = window.innerHeight;
        var y = Math.max(0, Math.min(h, state.y));
        var half = state.band / 2;
        top.style.height = Math.max(0, y - half) + 'px';
        bot.style.height = Math.max(0, h - (y + half)) + 'px';
        top.removeAttribute('hidden'); bot.removeAttribute('hidden');
      }
      rulerBtn.setAttribute('aria-pressed', state.ruler ? 'true' : 'false');
      rulerBtn.textContent = state.ruler ? 'Ruler: on' : 'Ruler: off';
    }

    function lineStep() {
      var fs = parseFloat(getComputedStyle(document.body).fontSize) || 16;
      return Math.round(fs * 1.5);
    }

    function setBand(dir) {
      state.band = Math.max(28, Math.min(200, state.band + dir * 12));
      paintRuler();
    }

    function toggleRuler() { state.ruler = !state.ruler; paintRuler(); }

    btn.addEventListener('click', function () {
      var open = panel.hasAttribute('hidden');
      if (open) { place(); panel.removeAttribute('hidden'); } else panel.setAttribute('hidden', '');
      btn.setAttribute('aria-expanded', open ? 'true' : 'false');
    });
    panel.addEventListener('click', function (e) {
      var b = e.target.closest ? e.target.closest('button') : null;
      if (!b) return;
      if (b.hasAttribute('data-tint')) { state.tint = b.getAttribute('data-tint'); paintTint(); }
      else if (b.hasAttribute('data-ruler')) toggleRuler();
      else if (b.hasAttribute('data-band')) setBand(+b.getAttribute('data-band'));
    });
    document.addEventListener('pointermove', function (e) {
      if (!state.ruler) { state.y = e.clientY; return; }
      state.y = e.clientY;
      paintRuler();
    }, { passive: true });
    document.addEventListener('keydown', function (e) {
      if (e.key === 'Escape' && !panel.hasAttribute('hidden')) {
        panel.setAttribute('hidden', ''); btn.setAttribute('aria-expanded', 'false'); btn.focus();
        return;
      }
      if (!e.altKey || e.ctrlKey || e.metaKey) return;
      var k = e.key;
      if (k === 'r' || k === 'R' || e.code === 'KeyR') { e.preventDefault(); toggleRuler(); return; }
      if (!state.ruler) return;
      if (k === 'ArrowDown') { e.preventDefault(); state.y += lineStep(); paintRuler(); }
      else if (k === 'ArrowUp') { e.preventDefault(); state.y -= lineStep(); paintRuler(); }
      else if (k === '[') { e.preventDefault(); setBand(-1); }
      else if (k === ']') { e.preventDefault(); setBand(1); }
    });
    window.addEventListener('resize', function () { place(); paintRuler(); });
    window.addEventListener('load', place);
    setTimeout(place, 1200); // mbm-adapt may mount its pill after this script runs
    place();
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', boot);
  else boot();
})();
