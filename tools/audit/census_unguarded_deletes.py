#!/usr/bin/env python3
"""A5 read-only review of deletes that might use a caller-supplied path.

Read local origin/main snapshots in Lessons, Site and Apps without checking out
or executing tracked files. Report locations only. A case pattern is a hint
for manual review, never evidence of containment. No findings is not a safety
verdict. This is a line-oriented regex inventory, with no scope, control flow,
multiline or cross-file analysis. Examples in docs and tests can match. Unknown
variables, complex quoting, indirect calls and changes of directory can mislead
it. Lines longer than 500 characters are counted and skipped.
Exit 2 means a snapshot or selected text could not be read.
"""
import argparse
import os
from pathlib import Path
import re
import subprocess
import sys

DELETE = [
    (re.compile(r'\brm\s+-[A-Za-z]*[rf][A-Za-z]*\b'), 'rm -rf'),
    (re.compile(r'\bshutil\.rmtree\s*\('), 'shutil.rmtree'),
    (re.compile(r'\bos\.(?:remove|unlink|rmdir|removedirs)\s*\('), 'os.remove'),
    (re.compile(r'(?<!\bos)(?<!\bfs)\.(?:unlink|rmdir)\s*\('), 'Path.unlink'),
    (re.compile(r'\bfs\.(?:rmSync|rmdirSync|unlinkSync|rm)\s*\(|fs\.promises\.rm\s*\('), 'fs.rm'),
    (re.compile(r'\brimraf\b|\bdel\s*\(\s*\['), 'rimraf/del'),
    (re.compile(r'-delete\b'), 'find -delete'),
    (re.compile(r'\bgit\s+clean\s+-[A-Za-z]*[dfx][A-Za-z]*\b'), 'git clean'),
]
TEXT_SUFFIX = {
    '.sh', '.bash', '.py', '.js', '.cjs', '.mjs', '.yml', '.yaml', '.json',
    '.toml', '.cfg', '.mk', '.make', '.md', '.txt', '.ts', '.rb', '.pl', '',
}
EXTERNAL = re.compile(
    r'\$\{?[1-9@*]|sys\.argv|os\.environ|process\.argv|process\.env'
    r'|\bargs\.[A-Za-z_]|\$\{\{\s*(?:inputs|github|env)\.')
VARIABLE = re.compile(r'\$\{?([A-Za-z_]\w*)')
ASSIGN = re.compile(r'\b([A-Za-z_]\w*)\s*=(?!=)\s*(.*)')
CD = re.compile(r'\bcd\s+(?:--\s+)?(\S+)')
CASE = re.compile(r'\bcase\s+"?\$\{?(\w+)\}?"?\s+in\s+/.*\*\).*\bexit\s+[1-9]')
# Bound work on minified lines and explicitly count the omitted lines.
SCAN_LINE_CAP = 500


def scan(text):
    assigned = set()
    cases = set()
    external_cwd = False
    for number, line in enumerate(text.splitlines(), 1):
        if len(line) > SCAN_LINE_CAP or line.lstrip().startswith('#'):
            continue
        # Keep later commands out of a delete's argument. Track assignments
        # after separators too, e.g. set -u; W=$1; SITE=$2; OUT=$4.
        for command in re.split(r'&&|\|\||;', line):
            for pattern, verb in DELETE:
                for match in pattern.finditer(command):
                    if verb == 'find -delete':
                        target = command[:match.start()]
                    elif verb == 'Path.unlink':
                        target = command
                    else:
                        target = command[match.end():]
                    names = assigned.intersection(VARIABLE.findall(target))
                    if EXTERNAL.search(target):
                        reason = 'external argument'
                    elif names:
                        reason = 'earlier external assignment'
                    elif external_cwd and verb in ('git clean', 'rm -rf', 'find -delete'):
                        # git clean may omit the path entirely or use -e tools/ .
                        path = re.sub(r'^\s*(?:-\S+\s+)*', '', target).lstrip('"\'')
                        if path.startswith('/'):
                            continue
                        reason = 'possible relative path after external cd'
                    else:
                        continue
                    status = 'CHECK CASE' if cases.intersection(names) else 'UNGUARDED'
                    yield number, verb, reason, status
            assignment = ASSIGN.search(command)
            if assignment:
                key, value = assignment.groups()
                cases.discard(key)
                if EXTERNAL.search(value) or assigned.intersection(VARIABLE.findall(value)):
                    assigned.add(key)
            cd = CD.search(command)
            if cd and (EXTERNAL.search(cd[1]) or assigned.intersection(VARIABLE.findall(cd[1]))):
                external_cwd = True
        guard = CASE.search(line)
        if guard:
            cases.add(guard[1])


def git(root, *args):
    # Do not implicitly fetch missing objects from a partial clone.
    return subprocess.check_output(
        ['git', '--no-replace-objects', '-C', root, *args],
        env={**os.environ, 'GIT_NO_LAZY_FETCH': '1', 'GIT_ALLOW_PROTOCOL': ''})


def census(name, root):
    if git(root, 'rev-parse', '--show-prefix').strip():
        raise ValueError(f'{root} is not a repository root')
    commit = git(root, 'rev-parse', '--verify', 'refs/remotes/origin/main^{commit}').decode().strip()
    print(name, commit)
    entries = git(root, 'ls-tree', '-rz', commit).split(b'\0')
    tracked = considered = binary = unreadable = long_lines = findings = examples = 0
    for entry in entries:
        if not entry:
            continue
        meta, raw_path = entry.split(b'\t', 1)
        mode, kind, oid = meta.split()
        tracked += 1
        path = os.fsdecode(raw_path)
        if kind != b'blob' or mode == b'120000' or Path(path).suffix.lower() not in TEXT_SUFFIX:
            continue
        try:
            data = git(root, 'cat-file', 'blob', oid.decode())
            if b'\0' in data:
                binary += 1
                continue
            text = data.decode('utf-8')
        except (subprocess.CalledProcessError, UnicodeDecodeError):
            print('Unreadable', name, ascii(path), file=sys.stderr)
            unreadable += 1
            continue
        considered += 1
        long_lines += sum(len(line) > SCAN_LINE_CAP for line in text.splitlines())
        # Separate this tool's own planted cases without ignoring the file
        # or trusting a matching filename in another snapshot.
        fixture_range = range(0)
        if (name == 'Lessons' and path == 'tools/audit/census_unguarded_deletes.py'
                and data == Path(__file__).read_bytes()):
            start = text.index('\nPLANT_UNGUARDED =')
            end = text.index('\n    for name, body, expected in fixtures:', start)
            fixture_range = range(text.count('\n', 0, start) + 2, text.count('\n', 0, end) + 2)
        for number, verb, reason, status in scan(text):
            if number in fixture_range:
                examples += 1
                continue
            findings += 1
            print(f'{status} {name} {ascii(path)}:{number} [{verb}] {reason}')
    print(f'{tracked} entries, {considered} text files, {binary} binary, {unreadable} unreadable, '
          f'{long_lines} lines over {SCAN_LINE_CAP} skipped, {examples} self-test hits, '
          f'{findings} candidates to review')
    return unreadable == 0


PLANT_UNGUARDED = """#!/bin/bash
# the exact shape ORDER TH1 A5 names
OUT="$2"
rm -rf "$OUT"
mkdir -p "$OUT"
"""
PLANT_CD = """#!/bin/bash
# the delete names nothing external; the cd above it does
W=$1
cd "$W" && git clean -qfd -e tools/ .
"""
PLANT_SEMICOLON = """#!/bin/bash
# four external assignments on one line, after a command
set -u; W=$1; SITE=$2; LAND=$3; OUT=$4; mkdir -p "$OUT"
rm -rf "$OUT/s24"
"""
PLANT_INTERNAL = """#!/bin/bash
# the value is a hardcoded loop list, not something the caller supplies
for T in T1 T2 T3; do
  rm -rf "drop_$T"
done
"""
PLANT_GUARDED = """#!/bin/bash
# the same delete, case pattern above the delete
OUT="$2"
case "$OUT" in /tmp/claude-0/*/scratchpad/*) ;; *) echo refusing; exit 2;; esac
rm -rf "$OUT"
mkdir -p "$OUT"
"""


def self_test():
    fixtures = [
        ('unguarded', PLANT_UNGUARDED, ['UNGUARDED']),
        ('guard pattern', PLANT_GUARDED, ['CHECK CASE']),
        ('internal', PLANT_INTERNAL, []),
        ('cd then clean', PLANT_CD, ['UNGUARDED']),
        ('semicolon assignments', PLANT_SEMICOLON, ['UNGUARDED']),
        ('later input', 'rm -f "$OUT"; OUT=$2', []),
        ('other command', 'rm -f literal && echo "$1"', []),
        ('other guard', PLANT_GUARDED.replace('case "$OUT"', 'case "$TEMP"'), ['UNGUARDED']),
        ('unrelated temp', 'TEMP=$(mktemp)\nrm -rf "$1"', ['UNGUARDED']),
        ('two commands', 'rm -rf "$1"; rm -f "$2"', ['UNGUARDED'] * 2),
        ('python', 'shutil.rmtree(args.path)', ['UNGUARDED']),
        ('node', 'fs.rmSync(process.argv[2])', ['UNGUARDED']),
        ('unlink', 'os.unlink(sys.argv[2])', ['UNGUARDED']),
        ('relative', 'cd "$1" && rm -rf subdir', ['UNGUARDED']),
        ('absolute', 'cd "$1" && rm -f /example/file', []),
        ('find', 'find "$1" -delete', ['UNGUARDED']),
    ]
    for name, body, expected in fixtures:
        actual = [row[-1] for row in scan(body)]
        if actual != expected:
            print('FAIL', name, actual, 'expected', expected)
            return 1
    print('PASS', len(fixtures), 'in-memory fixtures')
    return 0


def main():
    lessons = Path(__file__).resolve().parents[2]
    apps = lessons.parent / 'Matt-s-Apps-'
    if not apps.exists() and (lessons.parent / 'matt-s-apps-').exists():
        apps = lessons.parent / 'matt-s-apps-'
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--lessons', type=Path, default=lessons)
    parser.add_argument('--site', type=Path, default=lessons.parent / 'mattroper1977.github.io')
    parser.add_argument('--apps', type=Path, default=apps)
    parser.add_argument('--self-test', action='store_true', help='only scan in-memory examples')
    args = parser.parse_args()
    if args.self_test:
        return self_test()
    print('Manual review only. Case patterns do not prove safety.')
    complete = True
    for name, root in [('Lessons', args.lessons), ('Site', args.site), ('Apps', args.apps)]:
        try:
            if not census(name, root):
                complete = False
        except (OSError, ValueError, subprocess.CalledProcessError) as error:
            print('Incomplete snapshot', name, error, file=sys.stderr)
            complete = False
    return 0 if complete else 2


if __name__ == '__main__':
    raise SystemExit(main())
