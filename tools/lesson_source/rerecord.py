#!/usr/bin/env python3
"""Rewrite the lesson source records to pass check_lesson_sources.py.

Ruling 21 Dec 2026 (r1262): the records are served, so
  * every string (keys and values) goes through the public words mapper:
    names become their general wording, blank-mapped names go, and a web
    address that carries a listed name is replaced whole;
  * every scheme workbook reference whose digest no longer matches the tree
    keeps the digest the lesson was written from and is marked
    "superseded": true, with "current" naming the tree copy (path, sha256,
    bytes), or "current": null when no copy of that workbook is kept.
Each file keeps its own JSON layout. Run with --write; without it, it lists
what would change. Idempotent: a second run changes nothing.
"""
import argparse
import hashlib
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import public_names as pn  # noqa: E402
import check_lesson_sources as cls  # noqa: E402

NOTE = ('The lesson was written from the workbook bytes in sha256. That workbook was later '
        'reworded to neutral names; current gives the copy now kept in the tree.')
NOTE_GONE = ('The lesson was written from the workbook bytes in sha256. No copy of that '
             'workbook is kept in the tree.')


def layout(text, data):
    for indent in (2, 1, 4, None):
        for ascii_ in (False, True):
            for nl in ('\n', ''):
                if json.dumps(data, indent=indent, ensure_ascii=ascii_) + nl == text:
                    return indent, ascii_, nl
    raise ValueError('unrecognised JSON layout')


def scrub(o, names, keep):
    """keep(s) is True for a string that is a served tree path; it stays as it is."""
    if isinstance(o, dict):
        return {(k if keep(k) else pn.map_record_text(k, names)): scrub(v, names, keep) for k, v in o.items()}
    if isinstance(o, list):
        return [scrub(v, names, keep) for v in o]
    if isinstance(o, str):
        return o if keep(o) else pn.map_record_text(o, names)
    return o


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--root', default=str(pn.ROOT))
    ap.add_argument('--write', action='store_true')
    a = ap.parse_args()
    root = Path(a.root)
    names = pn.load_names(root / 'assets/catalogue/public-words.js')
    files = cls.tree_files(root)
    fileset = set(files)
    by_base = {}
    for f in files:
        by_base.setdefault(os.path.basename(f), []).append(f)
    dirs = cls.folders(files)
    changed = marked = 0
    for rel in sorted(f for f in files if os.path.basename(f).endswith(cls.RECORD)):
        path = root / rel
        text = path.read_text(encoding='utf-8')
        data = json.loads(text)
        fmt = layout(text, data)
        new = scrub(data, names, lambda s: cls.tree_path(s, rel, fileset, dirs))
        for p, obj in cls.workbook_refs(new):
            hit = cls.resolve(p, fileset, by_base)
            if hit:
                b = (root / hit).read_bytes()
                sha, size = hashlib.sha256(b).hexdigest(), len(b)
                if obj.get('sha256') == sha and obj.get('bytes', size) == size and not obj.get('superseded'):
                    continue
                current = {'path': hit, 'sha256': sha, 'bytes': size}
                if obj.get('superseded') is True and obj.get('current') == current:
                    continue
                obj['superseded'], obj['current'], obj['superseded_note'] = True, current, NOTE
            else:
                if obj.get('superseded') is True and obj.get('current', 'x') is None:
                    continue
                obj['superseded'], obj['current'], obj['superseded_note'] = True, None, NOTE_GONE
            marked += 1
        out = json.dumps(new, indent=fmt[0], ensure_ascii=fmt[1]) + fmt[2]
        if out != text:
            changed += 1
            if a.write:
                path.write_text(out, encoding='utf-8')
    print('%d record(s) %s, %d workbook reference(s) marked superseded'
          % (changed, 'rewritten' if a.write else 'would change', marked))
    return 0


if __name__ == '__main__':
    sys.exit(main())
