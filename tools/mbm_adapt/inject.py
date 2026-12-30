#!/usr/bin/env python3
"""Inline mbm-adapt.js into a lesson page so the page stays one offline file.

    python3 tools/mbm_adapt/inject.py PAGE.html [--out OUT.html] [--config '{"next":"#next"}']
    python3 tools/mbm_adapt/inject.py PAGE.html --check     # exit 1 if the inlined copy is stale

Idempotent: the block between <!-- mbm-adapt:start --> and <!-- mbm-adapt:end -->
is replaced; otherwise it goes just before </body>. Nothing else in the page changes.
The page still needs the data-mbm-* markup; with none, the helper does nothing.
"""
import argparse, hashlib, json, pathlib, re, sys

HERE = pathlib.Path(__file__).resolve().parent
START, END = '<!-- mbm-adapt:start -->', '<!-- mbm-adapt:end -->'


def block(js: str, config: str | None) -> str:
    digest = hashlib.sha256(js.encode()).hexdigest()[:12]
    parts = [START]
    if config is not None:
        json.loads(config)  # refuse bad JSON before writing anything
        parts.append('<script type="application/json" id="mbm-adapt-config">' + config.replace('</', '<\\/') + '</script>')
    parts.append(f'<script data-mbm-adapt="{digest}">\n' + js.replace('</script', '<\\/script') + '\n</script>')
    parts.append(END)
    return '\n'.join(parts)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument('page')
    ap.add_argument('--out')
    ap.add_argument('--config')
    ap.add_argument('--check', action='store_true')
    a = ap.parse_args()
    js = (HERE / 'mbm-adapt.js').read_text(encoding='utf-8')
    page = pathlib.Path(a.page)
    html = page.read_text(encoding='utf-8')
    digest = hashlib.sha256(js.encode()).hexdigest()[:12]
    if a.check:
        m = re.search(r'<script data-mbm-adapt="([0-9a-f]{12})">', html)
        ok = bool(m and m.group(1) == digest)
        print(('OK ' if ok else 'STALE ') + str(page))
        return 0 if ok else 1
    new = block(js, a.config)
    pat = re.compile(re.escape(START) + r'.*?' + re.escape(END), re.S)
    if pat.search(html):
        out = pat.sub(lambda _m: new, html, count=1)
    elif '</body>' in html:
        i = html.rfind('</body>')
        out = html[:i] + new + '\n' + html[i:]
    else:
        print('no </body> in ' + str(page), file=sys.stderr)
        return 2
    dest = pathlib.Path(a.out) if a.out else page
    dest.write_text(out, encoding='utf-8')
    print(f'inlined mbm-adapt {digest} -> {dest}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
