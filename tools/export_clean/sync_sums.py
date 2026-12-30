#!/usr/bin/env python3
"""Refresh SHA256SUMS.txt lines for files changed in the working tree.

For each changed file (git diff), the nearest SHA256SUMS.txt in its folder or
any parent folder that lists it gets the new hash. Lines for other files are
left alone. Prints how many lines changed and any listed file whose hash still
does not match.
"""
import hashlib
import os
import re
import subprocess


def main():
    changed = [l for l in subprocess.check_output(["git", "diff", "--name-only"]).decode().split()
               if not l.endswith("SHA256SUMS.txt")]
    fixed = 0
    for f in changed:
        d = os.path.dirname(f)
        while True:
            s = os.path.join(d, "SHA256SUMS.txt")
            if os.path.exists(s):
                rel = os.path.relpath(f, d)
                t = open(s, encoding="utf-8").read()
                new = hashlib.sha256(open(f, "rb").read()).hexdigest()
                m = re.search(r"^([0-9a-f]{64})(\s+\*?)(\./)?" + re.escape(rel) + r"$", t, re.M)
                if m:
                    if m.group(1) != new:
                        open(s, "w", encoding="utf-8").write(t[:m.start(1)] + new + t[m.end(1):])
                        fixed += 1
                    break
            if d in ("", "."):
                break
            d = os.path.dirname(d)
    bad = 0
    for s in subprocess.check_output(["git", "diff", "--name-only"]).decode().split():
        if not s.endswith("SHA256SUMS.txt"):
            continue
        d = os.path.dirname(s)
        for line in open(s, encoding="utf-8"):
            m = re.match(r"([0-9a-f]{64})\s+\*?(?:\./)?(.+)$", line.strip())
            if m:
                p = os.path.join(d, m.group(2))
                if os.path.exists(p) and hashlib.sha256(open(p, "rb").read()).hexdigest() != m.group(1):
                    bad += 1
                    print("MISMATCH", s, m.group(2))
    print(f"sums lines refreshed: {fixed}; mismatches in touched sums files: {bad}")


if __name__ == "__main__":
    main()
