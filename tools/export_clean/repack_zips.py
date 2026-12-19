#!/usr/bin/env python3
"""Refresh download ZIPs after loose files were cleaned.

A teaching pack folder keeps each file twice: loose, and inside one or more
download ZIPs. After the loose copies are cleaned, the ZIPs still hold the old
bytes. For every ZIP under the given folders, each member whose bytes equal
the *base* version of a loose file (same name, same hash at --base) is
replaced by that loose file's current bytes. Everything else about the member
is kept: order, name, date, compression, attributes.

Then any DOWNLOAD_INDEX.json beside or above a changed ZIP gets the new
"bytes" and "sha256" for that ZIP, and the nearest SHA256SUMS.txt lines are
refreshed with sync_sums.py.

  python3 tools/export_clean/repack_zips.py --base origin/main Science/Teaching_Packs
"""
import argparse
import hashlib
import io
import json
import os
import subprocess
import sys
import zipfile


def git_bytes(rev, path):
    try:
        return subprocess.check_output(["git", "show", f"{rev}:{path}"], stderr=subprocess.DEVNULL)
    except subprocess.CalledProcessError:
        return None


def sha(b):
    return hashlib.sha256(b).hexdigest()


def changed_loose(base, roots):
    """{(basename, old_sha): new_bytes} for loose files that differ from base."""
    out = {}
    files = subprocess.check_output(["git", "ls-files", "-m", "--"] + roots).decode().splitlines()
    files += subprocess.check_output(["git", "diff", "--name-only", base, "--"] + roots).decode().splitlines()
    for f in sorted(set(files)):
        if f.endswith((".zip", "SHA256SUMS.txt", "DOWNLOAD_INDEX.json")) or not os.path.isfile(f):
            continue
        old = git_bytes(base, f)
        new = open(f, "rb").read()
        if old is not None and old != new:
            out[(os.path.basename(f), sha(old))] = new
    return out


def repack(zpath, swaps):
    src = zipfile.ZipFile(zpath)
    buf = io.BytesIO()
    n = 0
    with zipfile.ZipFile(buf, "w") as dst:
        for info in src.infolist():
            data = src.read(info)
            key = (os.path.basename(info.filename), sha(data))
            if key in swaps:
                data = swaps[key]
                n += 1
            ni = zipfile.ZipInfo(info.filename, date_time=info.date_time)
            ni.compress_type = info.compress_type
            ni.external_attr = info.external_attr
            ni.create_system = info.create_system
            ni.comment = info.comment
            dst.writestr(ni, data)
        dst.comment = src.comment
    if not n:
        return 0
    with open(zpath, "wb") as fh:
        fh.write(buf.getvalue())
    return n


def update_index(zpath, notes):
    d = os.path.dirname(zpath)
    while d and d != os.path.dirname(d):
        idx = os.path.join(d, "DOWNLOAD_INDEX.json")
        if os.path.exists(idx):
            raw = open(idx, encoding="utf-8").read()
            data = json.loads(raw)
            rel = os.path.relpath(zpath, d)
            b = open(zpath, "rb").read()
            hits = []

            def walk(o):
                if isinstance(o, dict):
                    if o.get("file") == rel and "sha256" in o:
                        o["sha256"] = sha(b)
                        if "bytes" in o:
                            o["bytes"] = len(b)
                        hits.append(o)
                    for v in o.values():
                        walk(v)
                elif isinstance(o, list):
                    for v in o:
                        walk(v)
            walk(data)
            if hits:
                indent = 2 if "\n  " in raw else None
                text = json.dumps(data, ensure_ascii=False, indent=indent)
                if raw.endswith("\n"):
                    text += "\n"
                open(idx, "w", encoding="utf-8").write(text)
                notes.append(f"{idx}: {len(hits)} entr{'y' if len(hits) == 1 else 'ies'} for {rel}")
            return
        d = os.path.dirname(d)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--base", required=True, help="git revision the loose files were cleaned from")
    ap.add_argument("roots", nargs="+")
    a = ap.parse_args(argv)
    swaps = changed_loose(a.base, a.roots)
    print(f"loose files changed since {a.base}: {len(swaps)}")
    zips = [z for z in subprocess.check_output(["git", "ls-files", "--"] + a.roots).decode().splitlines()
            if z.endswith(".zip")]
    notes, total, nz = [], 0, 0
    for z in zips:
        n = repack(z, swaps)
        if n:
            nz += 1
            total += n
            update_index(z, notes)
    for n in notes:
        print("  index", n)
    print(f"zips repacked: {nz}; members replaced: {total}")
    here = os.path.dirname(os.path.abspath(__file__))
    subprocess.call([sys.executable, os.path.join(here, "sync_sums.py")])


if __name__ == "__main__":
    main()
