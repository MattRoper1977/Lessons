#!/usr/bin/env python3
"""Inline mbm-read.js (paper tints + reading ruler) into lesson pages, and optionally
add a print-only QR footer that links a paper copy back to the live page.

    python3 tools/mbm_read/inject.py PAGE.html [PAGE2.html ...]            # reading aids only
    python3 tools/mbm_read/inject.py PAGE.html --qr                         # + print QR footer
    python3 tools/mbm_read/inject.py PAGE.html --out COPY.html --qr         # write a copy instead
    python3 tools/mbm_read/inject.py PAGE.html --check                      # exit 1 if stale or missing
    python3 tools/mbm_read/inject.py --self-test

The page stays one offline file. Idempotent: the block between
<!-- mbm-read:start --> and <!-- mbm-read:end --> is replaced; otherwise it goes
just before </body>. Nothing else in the page changes.

The QR is drawn here, at build time, as an inline SVG (needs the `segno` package:
pip install segno). The page ships no QR code library and does no work at run time.
It is hidden on screen and shown only when printed.

The QR is refused (the page is skipped, exit 2) for any page that should not be
reached from paper: a page asking not to be indexed (meta robots noindex), a page
under a folder starting with "_", Games/, or a path naming staff, teacher, TA,
answers or review-record material. The URL is built from the page's path in this
repository, so it is exactly where Pages serves it.
"""
import argparse, hashlib, html as htmllib, pathlib, re, sys, tempfile, urllib.parse

HERE = pathlib.Path(__file__).resolve().parent
REPO = HERE.parent.parent
START, END = '<!-- mbm-read:start -->', '<!-- mbm-read:end -->'
DEFAULT_BASE = 'https://madebymatt.uk/Lessons/'  # this repo is served under /Lessons/
BLOCKED_PATH = re.compile(r'(^|/)(_[^/]*|games)(/|$)|staff|teacher|(^|[^a-z])ta([^a-z]|$)|answer|review[-_ ]?record', re.I)
NOINDEX = re.compile(r'<meta[^>]+name=["\']robots["\'][^>]*content=["\'][^"\']*noindex', re.I)

PRINT_CSS = (
    '#mbmr-print{display:none}'
    '@media print{#mbmr-print{display:flex!important;align-items:center;gap:4mm;margin:6mm 0 0;'
    'padding-top:3mm;border-top:0.3mm solid #999;break-inside:avoid;page-break-inside:avoid;'
    'font:9pt/1.3 system-ui,sans-serif;color:#000;background:#fff}'
    '#mbmr-print svg{width:20mm;height:20mm;flex:none}}'
)


def page_url(page: pathlib.Path, root: pathlib.Path, base: str) -> str:
    rel = page.resolve().relative_to(root.resolve()).as_posix()
    return base.rstrip('/') + '/' + urllib.parse.quote(rel, safe='/-_.~')


def qr_refusal(page: pathlib.Path, root: pathlib.Path, text: str) -> str | None:
    try:
        rel = page.resolve().relative_to(root.resolve()).as_posix()
    except ValueError:
        return 'page is outside the repository, so it has no live URL'
    if BLOCKED_PATH.search(rel):
        return 'path is a working, staff, answer, review-record or games path'
    if NOINDEX.search(text):
        return 'page asks not to be indexed (meta robots noindex)'
    return None


def qr_svg(url: str) -> str:
    import segno  # imported here so the reading aids need nothing extra
    q = segno.make(url, error='m', micro=False)
    buf = __import__('io').BytesIO()
    q.save(buf, kind='svg', border=2, xmldecl=False, svgns=True, nl=False,
           dark='#000', light='#fff', title='QR code: link to the live lesson')
    svg = buf.getvalue().decode()
    svg = re.sub(r'\s(width|height)="[^"]*"', '', svg, count=2)
    return svg.replace('<svg ', '<svg role="img" aria-label="QR code linking to the live lesson" ', 1)


def block(js: str, url: str | None) -> str:
    digest = hashlib.sha256(js.encode()).hexdigest()[:12]
    parts = [START, f'<script data-mbm-read="{digest}">\n' + js.replace('</script', '<\\/script') + '\n</script>']
    if url:
        shown = re.sub(r'^https?://', '', url)
        shown = urllib.parse.unquote(shown)
        parts.append('<style data-mbm-read-print>' + PRINT_CSS + '</style>')
        parts.append('<div id="mbmr-print" aria-hidden="true">' + qr_svg(url) +
                     '<div><strong>Missed the lesson? Scan to open it.</strong><br>' +
                     htmllib.escape(shown) + '</div></div>')
    parts.append(END)
    return '\n'.join(parts)


def inject(text: str, new: str) -> str | None:
    pat = re.compile(re.escape(START) + r'.*?' + re.escape(END), re.S)
    if pat.search(text):
        return pat.sub(lambda _m: new, text, count=1)
    i = text.rfind('</body>')
    if i < 0:
        return None
    return text[:i] + new + '\n' + text[i:]


def run(pages, out, qr, base, root, check) -> int:
    js = (HERE / 'mbm-read.js').read_text(encoding='utf-8')
    digest = hashlib.sha256(js.encode()).hexdigest()[:12]
    rc = 0
    for p in pages:
        page = pathlib.Path(p)
        text = page.read_text(encoding='utf-8')
        if check:
            m = re.search(r'<script data-mbm-read="([0-9a-f]{12})">', text)
            ok = bool(m and m.group(1) == digest)
            print(('OK ' if ok else 'STALE ') + str(page))
            rc = max(rc, 0 if ok else 1)
            continue
        url = None
        if qr:
            why = qr_refusal(page, root, text)
            if why:
                print(f'SKIP {page}: no QR, {why}', file=sys.stderr)
                rc = 2
                continue
            url = page_url(page, root, base)
        result = inject(text, block(js, url))
        if result is None:
            print(f'SKIP {page}: no </body>', file=sys.stderr)
            rc = 2
            continue
        dest = pathlib.Path(out) if out else page
        dest.write_text(result, encoding='utf-8')
        print(f'inlined mbm-read {digest}{" + print QR" if url else ""} -> {dest}')
    return rc


def self_test() -> int:
    fails = 0
    with tempfile.TemporaryDirectory() as d:
        root = pathlib.Path(d)
        good = root / 'Science' / 'Unit 1' / 'L1.html'
        good.parent.mkdir(parents=True)
        good.write_text('<html><head></head><body><p>x</p></body></html>', encoding='utf-8')
        hidden = root / 'kitchen.html'
        hidden.write_text('<html><head><meta name="robots" content="noindex,nofollow"></head><body></body></html>', encoding='utf-8')
        staff = root / 'Science' / '_staff' / 'S.html'
        staff.parent.mkdir(parents=True)
        staff.write_text('<html><body></body></html>', encoding='utf-8')

        def check(name, cond):
            nonlocal fails
            print(('PASS ' if cond else 'FAIL ') + name)
            fails += 0 if cond else 1

        check('url is percent-encoded', page_url(good, root, DEFAULT_BASE) == 'https://madebymatt.uk/Lessons/Science/Unit%201/L1.html')
        check('noindex page refused', qr_refusal(hidden, root, hidden.read_text()) is not None)
        check('staff path refused', qr_refusal(staff, root, staff.read_text()) is not None)
        check('normal page allowed', qr_refusal(good, root, good.read_text()) is None)
        run([str(good)], None, False, DEFAULT_BASE, root, False)
        once = good.read_text()
        run([str(good)], None, False, DEFAULT_BASE, root, False)
        check('idempotent', good.read_text() == once and once.count(START) == 1)
        check('check passes when fresh', run([str(good)], None, False, DEFAULT_BASE, root, True) == 0)
        check('content outside block untouched', once.startswith('<html><head></head><body><p>x</p></body>'[:30]))
        try:
            import segno  # noqa: F401
            run([str(good)], None, True, DEFAULT_BASE, root, False)
            t = good.read_text()
            check('qr footer added once', t.count('id="mbmr-print"') == 1 and '<svg' in t)
            check('caption shows readable url', 'madebymatt.uk/Lessons/Science/Unit 1/L1.html' in t)
        except ImportError:
            print('SKIP qr checks: segno not installed')
        check('noindex page skipped with --qr', run([str(hidden)], None, True, DEFAULT_BASE, root, False) == 2
              and START not in hidden.read_text())
    print('self-test:', 'all passed' if not fails else f'{fails} failed')
    return 1 if fails else 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument('pages', nargs='*')
    ap.add_argument('--out')
    ap.add_argument('--qr', action='store_true')
    ap.add_argument('--base', default=DEFAULT_BASE)
    ap.add_argument('--root', default=str(REPO))
    ap.add_argument('--check', action='store_true')
    ap.add_argument('--self-test', action='store_true')
    a = ap.parse_args()
    if a.self_test:
        return self_test()
    if not a.pages:
        ap.error('give at least one page')
    if a.out and len(a.pages) != 1:
        ap.error('--out takes exactly one page')
    return run(a.pages, a.out, a.qr, a.base, pathlib.Path(a.root), a.check)


if __name__ == '__main__':
    sys.exit(main())
