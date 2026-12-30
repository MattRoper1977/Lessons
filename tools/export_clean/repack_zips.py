#!/usr/bin/env python3
"""Refresh tracked export copies after cleaning loose files. Preview by default.

Run from the repository root with --base REV and one or more pack directories.
Use --write only after reviewing the preview. No files are added to archives.
"""
import argparse
import copy
import hashlib
import io
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import zipfile


EXPORTS = {".docx", ".pptx", ".pdf", ".html"}


def git(*args):
    return subprocess.check_output(["git", "--literal-pathspecs", *args])


def sha(data):
    return hashlib.sha256(data).hexdigest()


def records(value):
    if isinstance(value, list):
        for item in value:
            yield from records(item)
    elif isinstance(value, dict):
        if "file" in value and "sha256" in value:
            yield value
        for item in value.values():
            yield from records(item)


def render(raw, obj):
    # Refuse to reformat unrelated metadata or silently discard duplicate keys.
    def dump(value):
        text = json.dumps(value, ensure_ascii=False, indent=2)
        return text.encode() + (b"\n" if raw.endswith(b"\n") else b"")
    if dump(json.loads(raw)) != raw:
        raise ValueError("unexpected manifest formatting")
    return dump(obj)


def repack(raw, lookup, members):
    with zipfile.ZipFile(io.BytesIO(raw)) as src:
        if len(set(src.namelist())) != len(src.infolist()):
            raise ValueError("duplicate archive member")
        replacements = {}
        for info in src.infolist():
            name = info.filename
            if Path(name).suffix.lower() not in EXPORTS:
                continue
            data = src.read(info)
            pair = lookup(name, data, members)
            if pair:
                replacements[name] = pair[1]
        if not replacements:
            return raw, 0
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as dst:
            dst.comment = src.comment
            for info in src.infolist():
                name = info.filename
                payload = replacements[name] if name in replacements else src.read(info)
                dst.writestr(copy.copy(info), payload)
        with zipfile.ZipFile(buf) as check:
            if check.namelist() != src.namelist() or check.testzip() is not None:
                raise ValueError("archive verification failed")
    return buf.getvalue(), len(replacements)


def plan(base, roots):
    if not roots:
        raise ValueError("specify at least one pack directory")
    if git("rev-parse", "--show-prefix").strip():
        raise ValueError("run from repository root")
    base = git("rev-parse", "--verify", "--end-of-options", base + "^{commit}").decode().strip()
    for root in roots:
        path = Path(root)
        if (path.is_absolute() or ".." in path.parts or not path.parts or not path.is_dir()
                or path.resolve() != path.absolute()):
            raise ValueError(f"expected a pack directory: {root}")

    def paths(*args):
        return {Path(os.fsdecode(f)) for f in git(*args, "-z", "--", *roots).split(b"\0") if f}

    tracked = paths("ls-files")
    exports = {p for p in tracked if p.suffix.lower() in EXPORTS}
    changed = exports & paths("diff", "--name-only", "--no-renames", base)
    if not changed:
        return {}
    before = {}
    pending = {}

    def read(p):
        if p not in before:
            if p not in tracked or p.resolve() != p.absolute() or not p.is_file():
                raise ValueError(f"unsafe or missing file: {p}")
            before[p] = p.read_bytes()
        return before[p]

    # Include unchanged twins when detecting ambiguous legacy bundles.
    names = {p.name for p in changed}
    base_paths = paths("ls-tree", "-r", "--name-only", base)
    originals = {p: git("show", f"{base}:{p.as_posix()}") for p in base_paths
                 if p.name in names}
    loose = {p: (originals[p], read(p)) for p in changed if p in originals
             and originals[p] != read(p)}
    if not loose:
        return {}

    indexes = {}
    routes = {}
    for idx in sorted(tracked):
        if idx.name != "DOWNLOAD_INDEX.json":
            continue
        indexes[idx] = json.loads(read(idx))
        for row in records(indexes[idx]):
            if not row["file"].lower().endswith(".zip"):
                continue
            archive = idx.parent / row["file"]
            if archive in routes:
                raise ValueError(f"duplicate index entry: {archive}")
            routes[archive] = (idx.parent, row)

    root_dirs = set(map(Path, roots))

    def pack_root(p):
        for directory in p.parents:
            if directory in root_dirs or directory / "DOWNLOAD_INDEX.json" in indexes:
                return directory
        raise ValueError(f"file outside pack: {p}")

    # An unindexed collection must not match another loose file on a second run.
    for z in sorted(p for p in tracked if p.suffix.lower() == ".zip"):
        directory, row = routes.get(z, (pack_root(z), {}))

        def lookup(name, data, members):
            if name in members:
                source = directory / members[name]
                if source.name == Path(name).name and source in loose and data == loose[source][0]:
                    return loose[source]
                return None
            if members:
                return None
            candidates = [p for p, old in originals.items() if p.name == Path(name).name
                          and pack_root(p) == directory and old == data]
            if not any(p in loose for p in candidates):
                return None
            if len(candidates) != 1 or any(
                p.name == candidates[0].name and pack_root(p) == directory
                and old == loose[candidates[0]][1] for p, old in originals.items()
            ):
                raise ValueError(f"ambiguous loose file: {z} / {name}")
            return loose[candidates[0]]

        new, count = repack(read(z), lookup, row.get("members", {}))
        if count:
            if row and row["sha256"] != sha(read(z)):
                raise ValueError(f"index differs from current archive: {z}")
            pending[z] = new
            if row:
                row["sha256"] = sha(new)
                row["bytes"] = len(new)

    for idx, obj in indexes.items():
        if obj != json.loads(read(idx)):
            pending[idx] = render(read(idx), obj)

    files = {p: pair[1] for p, pair in loose.items()} | pending
    for sums in tracked:
        if sums.name != "SHA256SUMS.txt":
            continue

        def refresh(match):
            path = sums.parent / match[2]
            return sha(files[path]) if path in files else match[0]

        text = read(sums).decode()
        result = re.sub(r"^[0-9a-f]{64}(?=([ \t]+\*?)(?:\./)?([^\r\n]+)\r?$)", refresh, text, flags=re.M)
        if result != text:
            pending[sums] = result.encode()
    return {p: (before[p], data) for p, data in pending.items()}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--base", required=True)
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--dry-run", action="store_true", help="preview only (default)")
    mode.add_argument("--write", action="store_true", help="apply the reviewed changes")
    ap.add_argument("roots", nargs="+")
    args = ap.parse_args(argv)
    changes = plan(args.base, args.roots)
    for path, (old, new) in sorted(changes.items()):
        print(path, sha(old), sha(new))
    if not args.write:
        print(f"preview only: {len(changes)} files")
        return
    staged = {}
    try:
        for path, (_, new) in changes.items():
            with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
                staged[path] = Path(tmp.name)
                tmp.write(new)
            staged[path].chmod(path.stat().st_mode & 0o777)
        for path, (old, _) in changes.items():
            if path.resolve() != path.absolute() or path.read_bytes() != old:
                raise ValueError(f"changed during preparation: {path}")
        for path, temp in staged.items():
            temp.replace(path)
    finally:
        for temp in staged.values():
            temp.unlink(missing_ok=True)


if __name__ == "__main__":
    main()
