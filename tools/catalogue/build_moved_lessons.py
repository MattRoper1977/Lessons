#!/usr/bin/env python3
"""Build assets/catalogue/moved-lessons.json from the rename map.

The Lessons hub keeps saved and recently opened lessons by address, in the
reader's own browser. When a page moves, that stored address no longer matches
a catalogue row, so the lesson drops out of the Saved list. This file lets
assets/catalogue/hub.js find the page again.

Each key is the first 16 hex characters of the SHA-256 of the old address; the
value is the present address. Only pages that are catalogue rows today are
listed. The old address itself is never written, because some held listed names.

  python3 tools/catalogue/build_moved_lessons.py --write   rebuild the file
  python3 tools/catalogue/build_moved_lessons.py --check   fail if it is stale
"""
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'assets/catalogue/moved-lessons.json'
KEY_LENGTH = 16


def load(path):
    return json.loads((ROOT / path).read_text(encoding='utf-8'))


def digest(address):
    return hashlib.sha256(address.encode('utf-8')).hexdigest()[:KEY_LENGTH]


def build():
    pairs = load('tools/catalogue/M1_RENAME_MAP.json')['pairs']
    rows = {row.get('file') for row in load('resources.json')}
    rows |= {row.get('file') for row in load('assets/catalogue/lesson-order.json').get('supplements', [])}
    moved = {}
    for old, new in pairs.items():
        seen = {old}
        while new in pairs:  # a page that moved twice goes straight to its last address
            if new in seen:
                raise SystemExit(f'[FAIL] the rename map loops at {digest(old)}')
            seen.add(new)
            new = pairs[new]
        if new not in rows or old in rows:
            continue
        key = digest(old)
        if key in moved:
            raise SystemExit(f'[FAIL] two old addresses share the key {key}')
        moved[key] = new
    text = json.dumps({'schema': 1, 'moved': dict(sorted(moved.items()))}, ensure_ascii=False, separators=(',', ':'))
    return text.replace('","', '",\n"') + '\n', len(moved)


def main():
    if sys.argv[1:] not in (['--write'], ['--check']):
        raise SystemExit(__doc__)
    text, count = build()
    if sys.argv[1] == '--write':
        OUT.write_text(text, encoding='utf-8')
        print(f'[DONE] {count} moved lessons listed')
        return
    if not OUT.is_file() or OUT.read_text(encoding='utf-8') != text:
        raise SystemExit('[FAIL] moved-lessons.json is stale: run tools/catalogue/build_moved_lessons.py --write')
    print(f'[PASS] {count} moved lessons listed, and every one is a catalogue row')


if __name__ == '__main__':
    main()
