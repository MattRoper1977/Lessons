#!/usr/bin/env python3
"""Lesson source records: no listed name, and no silent workbook drift.

Every LESSON_SOURCE.json (and *_LESSON_SOURCE.json) in the tree is served beside its lesson, so:

  N  no listed name from the public words list (assets/catalogue/public-words.js,
     held as 16-hex keys) may appear anywhere in a record's text, keys and
     values alike. Words are joined whatever separates them, so a name inside
     a path, an id or a web address is found too. One exception: a string
     that IS the path of a file or folder in this tree (the record pointing
     at a served page) is left as it is, because the name is then part of a
     served folder name, which only a folder rename can change. Those are
     counted and reported, never hidden.
  D  every scheme workbook reference (an object with a .xlsx path and a
     sha256) must either
       - resolve to a workbook in the tree with that sha256 (and bytes, when
         recorded), or
       - say "superseded": true, keeping the digest the lesson was written
         from, and carry "current": the tree copy's path, sha256 and bytes,
         which must match the tree now; or "current": null when no copy of
         that workbook is kept in the tree.
     So when a workbook changes again, the records that point at it go red
     until they are re-recorded.

Findings never print a name. --self-test plants each case first.
Usage: python3 tools/lesson_source/check_lesson_sources.py [--root .] [--self-test]
"""
import argparse
import hashlib
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import public_names as pn  # noqa: E402

PATH_KEYS = ('path', 'relative_path', 'source_file')
RECORD = 'LESSON_SOURCE.json'


def tree_files(root):
    out = []
    for d, dirs, files in os.walk(root):
        dirs[:] = [x for x in dirs if x != '.git']
        for f in files:
            out.append(os.path.relpath(os.path.join(d, f), root).replace(os.sep, '/'))
    return out


def folders(files):
    out = set()
    for f in files:
        d = os.path.dirname(f)
        while d and d not in out:
            out.add(d)
            d = os.path.dirname(d)
    return out


def tree_path(s, record, files, dirs):
    """True when the string is itself a file or folder path in the tree."""
    if ' ' in s.strip() and '/' not in s:
        return False
    p = s.strip().split('#')[0].split('?')[0].lstrip('/')
    if p.startswith('Lessons/'):
        p = p[len('Lessons/'):]
    rel = os.path.normpath(os.path.join(os.path.dirname(record), p)).replace(os.sep, '/')
    return any(x in files or x.rstrip('/') in dirs for x in (p, rel)) if p else False


def strings(obj):
    if isinstance(obj, dict):
        for k, v in obj.items():
            yield k
            yield from strings(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from strings(v)
    elif isinstance(obj, str):
        yield obj


def resolve(ref_path, files, by_base):
    """The tree copy a workbook reference names: the exact path, else the one
    file ending in that relative path, else the one file with that name."""
    if ref_path in files:
        return ref_path
    tail = [f for f in files if f.endswith('/' + ref_path)]
    if len(tail) == 1:
        return tail[0]
    same = by_base.get(os.path.basename(ref_path), [])
    return same[0] if len(same) == 1 else None


def workbook_refs(obj):
    if isinstance(obj, dict):
        p = next((obj[k] for k in PATH_KEYS if isinstance(obj.get(k), str)), None)
        if p and p.lower().endswith('.xlsx') and 'sha256' in obj:
            yield p, obj
        for v in obj.values():
            yield from workbook_refs(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from workbook_refs(v)


def check(root, names=None):
    root = Path(root)
    names = pn.load_names(root / 'assets/catalogue/public-words.js') if names is None else names
    files = tree_files(root)
    fileset = set(files)
    by_base = {}
    for f in files:
        by_base.setdefault(os.path.basename(f), []).append(f)
    digest = {}

    def measure(p):
        if p not in digest:
            b = (root / p).read_bytes()
            digest[p] = (hashlib.sha256(b).hexdigest(), len(b))
        return digest[p]

    dirs = folders(files)
    findings, records, refs, kept = [], 0, 0, 0
    for rel in sorted(f for f in files if os.path.basename(f).endswith(RECORD)):
        records += 1
        ref = 'record-' + hashlib.sha256(rel.encode()).hexdigest()[:16]
        text = (root / rel).read_text(encoding='utf-8')
        try:
            data = json.loads(text)
        except ValueError:
            findings.append('%s: the record is not valid JSON' % ref)
            continue
        found = 0
        for s in strings(data):
            n = len(pn.hits(s, names))
            if n and tree_path(s, rel, fileset, dirs):
                kept += n
            else:
                found += n
        if found:
            findings.append('%s: N the record holds %d listed name(s)' % (ref, found))
        for p, obj in workbook_refs(data):
            refs += 1
            if obj.get('superseded') is True:
                cur = obj.get('current', 'missing')
                if cur is None:
                    if resolve(p, fileset, by_base):
                        findings.append('%s: D a superseded workbook says no tree copy, but one exists' % ref)
                    continue
                if not isinstance(cur, dict) or cur.get('path') not in fileset:
                    findings.append('%s: D a superseded workbook has no current tree copy recorded' % ref)
                    continue
                sha, size = measure(cur['path'])
                if cur.get('sha256') != sha or cur.get('bytes') != size:
                    findings.append('%s: D the current workbook copy changed since it was recorded' % ref)
                continue
            hit = resolve(p, fileset, by_base)
            if not hit:
                findings.append('%s: D a workbook is not in the tree and is not marked superseded' % ref)
                continue
            sha, size = measure(hit)
            if obj.get('sha256') != sha or ('bytes' in obj and obj['bytes'] != size):
                findings.append('%s: D a workbook digest does not match the tree and is not marked superseded' % ref)
    return findings, records, refs, kept


def self_test():
    ok = True

    def control(label, cond):
        nonlocal ok
        ok = ok and cond
        print(('ok   ' if cond else 'FAIL ') + label)

    planted = 'Zqplant Hollow'
    names = {pn.key(planted.split()): 'a place', pn.key(['Zqboard']): ''}
    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        (t / 'wb').mkdir()
        (t / 'wb/SOW.xlsx').write_bytes(b'workbook v2')
        sha = hashlib.sha256(b'workbook v2').hexdigest()

        def write(rec):
            (t / 'L').mkdir(exist_ok=True)
            (t / 'L' / RECORD).write_text(json.dumps(rec, indent=2), encoding='utf-8')
            return check(t, names)[0]

        (t / 'Zqplant_Hollow').mkdir()
        (t / 'Zqplant_Hollow/page.html').write_text('x')
        control('green: a string that is a served tree path is kept (and counted)',
                write({'link': 'Zqplant_Hollow/page.html'}) == [] and check(t, names)[3] == 1)
        control('red: the same name in prose beside it',
                any(': N ' in f for f in write({'link': 'Zqplant_Hollow/page.html', 'note': 'In Zqplant Hollow.'})))

        control('green: a current workbook reference and clean text',
                write({'sources': [{'path': 'wb/SOW.xlsx', 'sha256': sha}], 'title': 'Soil'}) == [])
        control('green: superseded, current copy recorded and matching',
                write({'s': {'path': 'old/SOW.xlsx', 'sha256': '0' * 64, 'superseded': True,
                             'current': {'path': 'wb/SOW.xlsx', 'sha256': sha, 'bytes': 11}}}) == [])
        control('green: superseded with no tree copy',
                write({'s': {'path': 'gone/OTHER.xlsx', 'sha256': '0' * 64, 'superseded': True, 'current': None}}) == [])
        red = write({'sources': [{'path': 'wb/SOW.xlsx', 'sha256': '1' * 64}]})
        control('red: a stale workbook digest', any(': D ' in f for f in red))
        red = write({'s': {'path': 'gone/OTHER.xlsx', 'sha256': '0' * 64}})
        control('red: a workbook missing from the tree, not marked superseded', any(': D ' in f for f in red))
        red = write({'s': {'path': 'old/SOW.xlsx', 'sha256': '0' * 64, 'superseded': True,
                           'current': {'path': 'wb/SOW.xlsx', 'sha256': '2' * 64, 'bytes': 11}}})
        control('red: the current copy changed after it was recorded', any(': D ' in f for f in red))
        red = write({'s': {'path': 'x/SOW.xlsx', 'sha256': '0' * 64, 'superseded': True, 'current': None}})
        control('red: "no tree copy" while a copy exists', any(': D ' in f for f in red))
        for label, text in (('in prose', 'A trip to %s.' % planted),
                            ('inside a path', 'repo/Science_%s/a.html' % planted.replace(' ', '_')),
                            ('in a web address', 'https://qualifications.zqboard.com/spec.pdf'),
                            ('in a key', None)):
            rec = {('note_' + planted.replace(' ', '_')) if text is None else 'note': text or 'x'}
            red = write(rec)
            control('red: a listed name %s' % label, any(': N ' in f for f in red))
            control('a finding never prints the name (%s)' % label,
                    not any(planted.split()[0].lower() in f.lower() or 'zqboard' in f.lower() for f in red))
        # The mapper rewrites what the check refuses.
        mapped = pn.map_record_text('Zqboard GCSE, see https://qualifications.zqboard.com/a.pdf; visit %s.' % planted, names)
        control('mapper: blank-mapped words go, the address is replaced whole, the place is generalised',
                mapped == 'GCSE, see the published document; visit a place.')
        control('mapper output passes the names rule', pn.hits(mapped, names) == [])
        control('real list loads', len(pn.load_names()) > 0)
    print('self-test:', 'PASS' if ok else 'FAIL')
    return ok


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--root', default=str(pn.ROOT))
    ap.add_argument('--self-test', action='store_true')
    a = ap.parse_args()
    if a.self_test:
        return 0 if self_test() else 1
    findings, records, refs, kept = check(a.root)
    for f in findings:
        print('  ' + f)
    print('lesson source records: %d records, %d workbook references, %d listed name(s) kept inside served tree paths, '
          '%d finding(s): %s' % (records, refs, kept, len(findings), 'PASS' if not findings else 'FAIL'))
    return 1 if findings else 0


if __name__ == '__main__':
    sys.exit(main())
