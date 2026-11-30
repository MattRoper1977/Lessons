#!/usr/bin/env python3
"""Make an A5 fold-and-staple booklet from an A4 PDF, as an extra output.

    python3 tools/booklet/impose.py PACK.pdf                 # writes PACK_A5_Booklet.pdf beside it
    python3 tools/booklet/impose.py PACK.pdf --out OUT.pdf
    python3 tools/booklet/impose.py PACK.pdf --check         # report sizes only, write nothing
    python3 tools/booklet/impose.py --self-test

It never replaces or edits the A4 file. Print the result double-sided, flip on the
SHORT edge, fold the stack in half and staple the fold.

Large print comes first. A4 to A5 scales everything to 71%, so 14pt body text prints
at about 10pt. Before writing anything the tool measures the body text size (the size
carrying the most characters) and refuses unless it would still print at --min-pt or
more (default 12). It also refuses any file whose name says large print. Use
--allow-small only for an adult copy, never for a pupil who needs large print.

Needs pypdf (already in the toolchain). Reads only the A4 file; works offline.
"""
import argparse, collections, pathlib, re, sys, tempfile

from pypdf import PdfReader, PdfWriter, PageObject, Transformation

SCALE = 0.7071  # A4 -> A5
LARGE_PRINT_NAME = re.compile(r'large[\s_-]*print|\blp\b', re.I)


def body_pt(reader: PdfReader, pages: int = 4) -> float | None:
    sizes = collections.Counter()
    for page in reader.pages[:pages]:
        def visit(text, cm, tm, _fd, fs):
            t = text.strip()
            if t and fs:
                scale = (tm[0] ** 2 + tm[1] ** 2) ** 0.5 * ((cm[0] ** 2 + cm[1] ** 2) ** 0.5 or 1)
                sizes[round(fs * (scale or 1), 1)] += len(t)
        page.extract_text(visitor_text=visit)
    return sizes.most_common(1)[0][0] if sizes else None


def order(n: int) -> list[tuple[int, int]]:
    """Page pairs (left, right) for each printed side, 0-based; n is a multiple of 4."""
    sides = []
    for i in range(n // 4):
        sides.append((n - 1 - 2 * i, 2 * i))          # front of sheet i
        sides.append((2 * i + 1, n - 2 - 2 * i))      # back of sheet i
    return sides


def impose(src: pathlib.Path, dest: pathlib.Path) -> int:
    r = PdfReader(str(src))
    w0, h0 = float(r.pages[0].mediabox.width), float(r.pages[0].mediabox.height)
    pages = list(r.pages)
    n = len(pages)
    total = (n + 3) // 4 * 4
    out = PdfWriter()
    W, H = h0, w0  # landscape sheet the size of the A4 page
    for left, right in order(total):
        sheet = PageObject.create_blank_page(width=W, height=H)
        for slot, idx in enumerate((left, right)):
            if idx >= n:
                continue  # blank padding page
            p = pages[idx]
            pw, ph = float(p.mediabox.width), float(p.mediabox.height)
            s = min((W / 2) / pw, H / ph)
            x = slot * W / 2 + (W / 2 - pw * s) / 2
            y = (H - ph * s) / 2
            sheet.merge_transformed_page(p, Transformation().scale(s).translate(x, y))
        out.add_page(sheet)
    with open(dest, 'wb') as fh:
        out.write(fh)
    return total


def run(src: pathlib.Path, out: pathlib.Path | None, min_pt: float, allow_small: bool, check: bool) -> int:
    if LARGE_PRINT_NAME.search(src.stem) and not allow_small:
        print(f'REFUSED {src.name}: large-print file. Keep it A4.')
        return 2
    r = PdfReader(str(src))
    body = body_pt(r)
    a5 = round(body * SCALE, 1) if body else None
    line = f'{src.name}: {len(r.pages)} pages, body text {body}pt on A4 -> {a5}pt in the A5 booklet (floor {min_pt}pt)'
    if body is None:
        print('REFUSED ' + line + ': no text found to measure')
        return 2
    if a5 < min_pt and not allow_small:
        print('REFUSED ' + line)
        return 2
    if check:
        print('OK ' + line)
        return 0
    dest = out or src.with_name(src.stem + '_A5_Booklet.pdf')
    if dest.resolve() == src.resolve():
        print('REFUSED: output would overwrite the A4 file')
        return 2
    total = impose(src, dest)
    print(f'WROTE {dest.name}: {total // 4} A4 sheet(s), {total - len(r.pages)} blank page(s) added. ' + line +
          (' [--allow-small: adult copy only]' if a5 < min_pt else ''))
    return 0


def self_test() -> int:
    fails = 0

    def check(name, cond):
        nonlocal fails
        print(('PASS ' if cond else 'FAIL ') + name)
        fails += 0 if cond else 1

    check('order 4 pages', order(4) == [(3, 0), (1, 2)])
    check('order 8 pages', order(8) == [(7, 0), (1, 6), (5, 2), (3, 4)])
    flat = sorted(i for pair in order(12) for i in pair)
    check('order 12 uses every page once', flat == list(range(12)))
    with tempfile.TemporaryDirectory() as d:
        d = pathlib.Path(d)
        w = PdfWriter()
        for _ in range(5):
            w.add_blank_page(width=595.28, height=841.89)
        src = d / 'Pack.pdf'
        with open(src, 'wb') as fh:
            w.write(fh)
        total = impose(src, d / 'Pack_A5_Booklet.pdf')
        b = PdfReader(str(d / 'Pack_A5_Booklet.pdf'))
        check('5 pages pad to 8, 4 sides', total == 8 and len(b.pages) == 4)
        check('sides are landscape A4', round(float(b.pages[0].mediabox.width)) == 842)
        check('A4 file untouched', len(PdfReader(str(src)).pages) == 5)
        lp = d / 'Pack_Large_Print.pdf'
        lp.write_bytes(src.read_bytes())
        check('large-print name refused', run(lp, None, 12, False, False) == 2)
        check('no measurable text refused', run(src, None, 12, False, False) == 2)
    print('self-test:', 'all passed' if not fails else f'{fails} failed')
    return 1 if fails else 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument('pdf', nargs='?')
    ap.add_argument('--out')
    ap.add_argument('--min-pt', type=float, default=12.0)
    ap.add_argument('--allow-small', action='store_true')
    ap.add_argument('--check', action='store_true')
    ap.add_argument('--self-test', action='store_true')
    a = ap.parse_args()
    if a.self_test:
        return self_test()
    if not a.pdf:
        ap.error('give a PDF')
    return run(pathlib.Path(a.pdf), pathlib.Path(a.out) if a.out else None, a.min_pt, a.allow_small, a.check)


if __name__ == '__main__':
    sys.exit(main())
