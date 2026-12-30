#!/usr/bin/env python3
"""Census every media-bearing element in a page, live against a candidate.

Order SX2R, September 2026.

An exported lesson can keep the prose while losing the diagram. Conversely,
a linked picture can become an inline SVG. Report element and reference
losses separately from likely format changes. Matching names and counts
cannot establish visual identity or prove that linked assets are reachable.

  python3 tools/sx2_media_census.py --live-ref origin/main --candidate DIR \\
      --files paths.json

Exit 1 for an unreviewed loss or an unreadable comparison. The optional
--allow list covers reviewed media changes only. Missing inputs always fail.
"""
from __future__ import annotations

import argparse
from collections import Counter
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

from lxml import etree, html as LH

# Every element that can put a picture, a diagram, a clip or an embed in front
# of a pupil. Counting <img> alone would have missed an inline <svg> model or a
# <picture> fallback, and the whole lesson of this order is that a census which
# only looks where you expect the loss is not a census.
CLASSES = {
    "img": "//img",
    "svg-inline": "//*[local-name()='svg']",
    "picture": "//picture",
    "source": "//source",
    "video": "//video",
    "audio": "//audio",
    "object": "//object",
    "embed": "//embed",
    "canvas": "//canvas",
    "iframe": "//iframe",
    "figure": "//figure",
}

# Referenced assets, counted separately: an element can survive while the thing
# it points at is swapped for nothing.
REFS = ("_model.svg", ".webp", ".png", ".svg", ".mp4", ".jpg")


def resolve_commit(ref: str, root: Path) -> str:
    return subprocess.check_output(
        ["git", "rev-parse", "--verify", "--end-of-options", ref + "^{commit}"],
        cwd=root, stderr=subprocess.PIPE, text=True).strip()


def git_text(commit: str, rel: str, root: Path) -> str:
    """Read one blob from the pinned baseline. Missing input must fail the audit."""
    return subprocess.check_output(
        ["git", "cat-file", "blob", f"{commit}:{rel}"],
        cwd=root, stderr=subprocess.PIPE).decode("utf-8")


def parse(src: str):
    if not src.strip() or "\0" in src:
        raise ValueError("empty page or unexpected NUL")
    return LH.fromstring(src)


def totals(doc, src: str) -> dict:
    counts = {name: len(doc.xpath(path)) for name, path in CLASSES.items()}
    for ref in REFS:
        counts["ref" + ref] = src.count(ref)
    return counts


def count(src: str) -> dict:
    return totals(parse(src), src)


def label(el, doc) -> str:
    """One label per picture, so repeated names retain their multiplicity."""
    if el.xpath("ancestor-or-self::*[@hidden or @aria-hidden='true' or self::template]"):
        return ""
    ids = el.get("aria-labelledby", "").split()
    if ids:
        pieces = []
        for key in ids:
            hits = doc.xpath("//*[@id=$key]", key=key)
            if len(hits) != 1:
                return ""
            pieces.append(hits[0].text_content())
        return " ".join(" ".join(pieces).split())
    name = el.get("aria-label", "").strip()
    if name:
        return name
    if el.tag == "img":
        return el.get("alt", "").strip()
    parent = el.getparent()
    if parent is not None and parent.get("role") == "img" and len(parent.xpath(".//svg")) == 1:
        name = parent.get("aria-label", "").strip()
        if name:
            return name
    return el.findtext("title", "").strip()


def inventory(doc):
    refs, drawings = Counter(), Counter()
    for el in doc.iter("img", "video", "audio", "source", "iframe", "embed", "object", "svg"):
        if el.tag == "svg":
            drawings[label(el, doc)] += 1
            continue
        name = label(el, doc) if el.tag == "img" else ""
        for attr in ("src", "poster", "srcset", "data"):
            value = el.get(attr, "").strip()
            if value:
                refs[el.tag, attr, value, name] += 1
    return refs, drawings


def compare(live_src: str, cand_src: str) -> list[tuple[str, int, int]]:
    a, b = count(live_src), count(cand_src)
    return [(key, a[key], b[key]) for key in sorted(a) if a[key] > b[key]]


def classify(live_src: str, cand_src: str) -> tuple[list, list]:
    """Match each removed reference at most once. Flag uncertain cases for review."""
    live, candidate = parse(live_src), parse(cand_src)
    a, b = totals(live, live_src), totals(candidate, cand_src)
    before, old_svg = inventory(live)
    after, new_svg = inventory(candidate)
    missing, added = before - after, after - before
    labels = new_svg - old_svg
    capacity = min(a["img"] - b["img"], b["svg-inline"] - a["svg-inline"])
    explained = Counter()
    inline = 0
    swaps, losses = [], []
    for key, amount in missing.items():
        tag, attr, url, name = key
        matched = 0
        if (tag == "img" and attr == "src" and name and capacity > inline
                and re.fullmatch(r"[^?#]+\.svg(?:[?#].*)?", url, re.I)):
            matched = min(amount, labels[name], capacity - inline)
            labels[name] -= matched
            inline += matched
        # Require the same element type, field, basename, label and URL suffix.
        if attr in {"src", "poster"} and tag in {"img", "source", "video"}:
            match = re.fullmatch(r"([^?#]+)\.(png|jpe?g|webp|avif)([?#].*)?", url, re.I)
            if match:
                for ext in ("png", "jpg", "jpeg", "webp", "avif"):
                    other = match[1] + "." + ext + (match[3] or "")
                    dest = tag, attr, other, name
                    n = min(amount - matched, added[dest])
                    if n:
                        added[dest] -= n
                        matched += n
                        swaps.append((f"{match[2]} -> {ext}", n, n))
        if matched < amount:
            losses.append((f"{tag}.{attr}", before[key], after[key] + matched))
        for ref in REFS:
            explained["ref" + ref] += matched * url.count(ref)

    for name in old_svg - new_svg:
        if name:
            losses.append(("svg.label", old_svg[name], new_svg[name]))
    if inline:
        swaps.append(("img -> inline svg, label retained", inline, inline))
        explained["img"] = inline
    for key in a:
        if a[key] > b[key] + explained[key]:
            losses.append((key, a[key], b[key] + explained[key]))
    return losses, swaps


def validate_paths(paths, *, nonempty=False):
    if not isinstance(paths, list) or (nonempty and not paths):
        raise ValueError("expected a JSON array of repository paths")
    for rel in paths:
        if not isinstance(rel, str) or not rel or "\\" in rel or "\0" in rel:
            raise ValueError("invalid repository path")
        p = Path(rel)
        if p.is_absolute() or ".." in p.parts or not p.parts or p.as_posix() != rel:
            raise ValueError(f"invalid repository path {rel!r}")
    if len(set(paths)) != len(paths):
        raise ValueError("duplicate repository path")


def run(files: list[str], live_ref: str, candidate: Path, root: Path,
        allow: set[str], verbose: bool) -> int:
    offenders, clean, gains, swapped = [], 0, [], []
    try:
        validate_paths(files, nonempty=True)
        if not allow.issubset(files):
            raise ValueError("allow list contains a path outside this audit")
        commit = resolve_commit(live_ref, root)
        candidate = candidate.resolve(strict=True)
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        print(f"FAIL: invalid census input ({exc})", file=sys.stderr)
        return 1
    for rel in files:
        try:
            live_src = git_text(commit, rel, root)
            cand = candidate / rel
            if not cand.is_file() or cand.resolve() != cand:
                raise ValueError("missing or linked candidate")
            losses, swaps = classify(live_src, cand.read_text(encoding="utf-8"))
        except (OSError, ValueError, etree.LxmlError, subprocess.CalledProcessError) as exc:
            print(f"Cannot compare {rel}: {exc}", file=sys.stderr)
            offenders.append((rel, [("INVALID INPUT", 1, 0)]))
            continue
        if swaps:
            swapped.append((rel, swaps))
        if losses and rel not in allow:
            offenders.append((rel, losses))
        elif losses:
            gains.append(rel)
        elif not swaps:
            clean += 1

    print("files censused        : %d" % len(files))
    print("no loss detected      : %d" % clean)
    print("format swaps          : %d" % len(swapped))
    print("declared-loss allowed : %d" % len(gains))
    print("LOSING MEDIA          : %d   (gate: 0)" % len(offenders))
    if offenders:
        print()
        for rel, losses in offenders:
            print("  %s" % rel)
            for key, la, lb in losses:
                print("      %-16s live=%-4d candidate=%-4d   lost %d" % (key, la, lb, la - lb))
    if swapped and verbose:
        print()
        print("format swaps, each element-for-element:")
        for rel, swaps in swapped:
            for what, lost, gained in swaps:
                print("  %-52s %s  (%d for %d)" % (rel.split("/")[-1], what, lost, gained))
    if gains and verbose:
        print()
        print("declared losses (--allow):")
        for rel in gains:
            print("  %s" % rel)
    print()
    if offenders:
        print("FAIL: %d file(s) have media losses or invalid input." % len(offenders))
        return 1
    print("PASS: no unreviewed media losses detected.")
    return 0


def self_test() -> int:
    """Red proofs. A census that cannot fail is not evidence."""
    checks, failures = [], []

    def check(name, ok, detail=""):
        checks.append((name, ok, detail))
        if not ok:
            failures.append(name)

    LIVE = ('<html><body><section class="s">'
            '<img src="resources/W7L3_model.svg" alt="model">'
            '<p>Model explanation and diagram</p>'
            '<video controls poster="a.png"><source src="a.mp4"></video>'
            '<svg viewBox="0 0 1 1"></svg>'
            '</section></body></html>')

    same = count(LIVE)
    check("a page does not lose media against itself", compare(LIVE, LIVE) == [])
    check("every class is counted", same["img"] == 1 and same["video"] == 1
          and same["svg-inline"] == 1 and same["source"] == 1)

    # THE PLANTED DROP: the exact defect this tool exists for - the prose stays,
    # the picture goes.
    dropped = LIVE.replace('<img src="resources/W7L3_model.svg" alt="model">', '')
    losses = dict((k, (a, b)) for k, a, b in compare(LIVE, dropped))
    check("a dropped <img> is caught", "img" in losses and losses["img"] == (1, 0))
    check("and its referenced model is caught too", "ref_model.svg" in losses)

    check("a dropped inline <svg> is caught",
          any(k == "svg-inline" for k, a, b in compare(LIVE, LIVE.replace('<svg viewBox="0 0 1 1"></svg>', ''))))
    check("a dropped <video> is caught",
          any(k == "video" for k, a, b in compare(LIVE, LIVE.replace('<video', '<div data-was-video'))))
    check("a swapped-out source is caught",
          any(k.startswith("ref") for k, a, b in compare(LIVE, LIVE.replace('a.mp4', ''))))
    check("added media is NOT a loss",
          compare(LIVE, LIVE.replace('</section>', '<img src="new.png"></section>')) == [])

    # A format swap is not a lost picture, and must not be reported as one -
    # but it must not be invisible either, or the census teaches people to
    # ignore it. Elements unchanged, one reference re-encoded.
    swapped = LIVE.replace('a.png', 'a.webp')
    losses, swaps = classify(LIVE, swapped)
    check("a png->webp swap is not a loss", losses == [])
    check("but the swap is still reported", len(swaps) == 1)
    # And a swap that also drops an element is still a loss.
    both = LIVE.replace('a.png', 'a.webp').replace('<img src="resources/W7L3_model.svg" alt="model">', '')
    losses2, _ = classify(LIVE, both)
    check("a swap that also drops an element stays a loss",
          any(k == "img" for k, a_, b_ in losses2))

    # An inline SVG keeps the accessible name of the original image.
    INLINED = LIVE.replace(
        '<img src="resources/W7L3_model.svg" alt="model">',
        '<div role="img" aria-label="model"><svg><title>model</title></svg></div>')
    li, sw = classify(LIVE, INLINED)
    check("img -> inline svg with the name preserved is NOT a loss", li == [])
    check("but the inlining is still reported", any("inline svg" in s[0] for s in sw))

    # And it is only inlining if the name survives. A picture swapped for an
    # unlabelled one is still a loss.
    STRIPPED = LIVE.replace(
        '<img src="resources/W7L3_model.svg" alt="model">',
        '<div><svg></svg></div>')
    li2, _ = classify(LIVE, STRIPPED)
    check("img -> unlabelled svg IS still a loss",
          any(k == "img" for k, a_, b_ in li2))

    # A different picture with a different name is a loss, not an inlining.
    OTHER = LIVE.replace(
        '<img src="resources/W7L3_model.svg" alt="model">',
        '<div role="img" aria-label="something else"><svg><title>other</title></svg></div>')
    li3, _ = classify(LIVE, OTHER)
    check("img -> a differently-named svg IS still a loss",
          any(k == "img" for k, a_, b_ in li3))

    def lost(before, after):
        return bool(classify(before, after)[0])

    check("inlining cannot conceal a missing video source",
          lost(LIVE, INLINED.replace("a.mp4", "")))
    check("inlining cannot conceal an unrelated poster loss",
          lost(LIVE, INLINED.replace("a.png", "")))
    check("poster conversion and inlining can coexist",
          not lost(LIVE, INLINED.replace("a.png", "a.webp")))
    check("a different reference with the same extension is flagged",
          lost(LIVE, LIVE.replace("a.mp4", "different.mp4")))
    check("a text reference cannot replace a video source",
          lost(LIVE, LIVE.replace("a.mp4", "").replace("</p>", " a.mp4</p>")))
    check("a different poster stem needs review",
          lost(LIVE, LIVE.replace("a.png", "other.webp")))
    check("a renamed asset in a query is not a format swap",
          lost(LIVE.replace("a.png", "a.bin?foo=.png"), LIVE.replace("a.png", "a.bin?foo=.webp")))
    pair = '<img alt="m" src="a.svg"><img alt="m" src="b.svg">'
    named = '<svg aria-label="m"></svg>'
    check("two labels require two replacements", lost(pair, named + "<svg></svg>"))
    check("two matched labels survive", not lost(pair, named * 2))
    check("a retained image need not also appear as SVG",
          not lost(pair, named + '<img alt="m" src="b.svg">'))
    check("an existing label cannot be reused",
          lost(pair + named, named * 2 + "<svg></svg>"))
    check("existing labelled SVGs are retained",
          lost(named, "<svg></svg>"))
    check("a hidden replacement cannot supply a label",
          lost(pair, named + '<svg aria-hidden="true" aria-label="m"></svg>'))
    check("an ambiguous label reference needs review",
          lost(pair, named + '<svg aria-labelledby="missing"><title>m</title></svg>'))
    check("a labelled title can supply the name",
          not lost(pair, named + '<svg aria-labelledby="t"><title id="t">m</title></svg>'))
    check("unrecognised media extensions are still checked",
          lost('<audio src="a.ogg"></audio>', '<audio></audio>'))

    # Exercise the same Git and filesystem path as the CLI, in an empty repo.
    import contextlib
    import io
    import os
    from unittest.mock import patch
    # An inherited index or worktree must never redirect the fixture's Git commands.
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, env, clear=True):
        root = Path(tmp)
        base = root / "base"
        base.mkdir()
        subprocess.run(["git", "init", "-q", str(base)], check=True)
        page = "sample lesson.html"
        (base / page).write_text(LIVE, encoding="utf-8")
        subprocess.run(["git", "add", page], cwd=base, check=True)
        subprocess.run(["git", "-c", "user.name=Test", "-c", "user.email=test@example.invalid",
                        "commit", "-qm", "synthetic baseline"], cwd=base, check=True)
        cand = root / "candidate"
        cand.mkdir()

        def audit(paths, ref="HEAD", allow=()):
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                return run(paths, ref, cand, base, set(allow), False)

        (cand / page).write_text(INLINED, encoding="utf-8")
        check("Git baseline and candidate read successfully", audit([page]) == 0)
        check("invalid Git reference fails", audit([page], "missing-ref") == 1)
        (cand / "absent.html").write_text(LIVE, encoding="utf-8")
        check("a missing baseline file cannot be allowed",
              audit(["absent.html"], allow=["absent.html"]) == 1)
        check("an empty list fails", audit([]) == 1)
        check("an escaping path fails", audit(["../base/" + page]) == 1)
        (cand / page).write_text(dropped, encoding="utf-8")
        check("an undeclared drop fails", audit([page]) == 1)
        check("an explicit review covers a known drop", audit([page], allow=[page]) == 0)
        (cand / page).write_bytes(b"\xff")
        check("unreadable input cannot be allowed", audit([page], allow=[page]) == 1)
        (cand / page).unlink()
        check("a missing candidate cannot be allowed", audit([page], allow=[page]) == 1)


    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        (root / "pages").mkdir()
        (root / "pages" / "one.html").write_text(dropped, encoding="utf-8")
        # run() reads live from git, so exercise compare() through the file leg only
        cand_losses = compare(LIVE, (root / "pages" / "one.html").read_text(encoding="utf-8"))
        check("the file leg reports the same loss", any(k == "img" for k, a, b in cand_losses))

    print("=" * 62)
    for name, ok, detail in checks:
        print("  [%s] %s%s" % ("PASS" if ok else "FAIL", name, (" - " + detail) if detail else ""))
    print("=" * 62)
    if failures:
        print("SELF-TEST FAILED: %d of %d" % (len(failures), len(checks)))
        return 1
    print("SELF-TEST PASS: %d checks, including the planted dropped image" % len(checks))
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--live-ref", default="origin/main")
    ap.add_argument("--candidate", type=Path)
    ap.add_argument("--files", type=Path, help="JSON list of repo-relative paths")
    ap.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    ap.add_argument("--allow", type=Path, help="JSON list of paths whose loss is reviewed")
    ap.add_argument("--self-test", action="store_true")
    ap.add_argument("--verbose", action="store_true")
    a = ap.parse_args()

    if a.self_test:
        return self_test()
    if not a.candidate or not a.files:
        ap.error("--candidate and --files are required unless --self-test is given")
    try:
        files = json.loads(a.files.read_text(encoding="utf-8"))
        allow = json.loads(a.allow.read_text(encoding="utf-8")) if a.allow else []
        validate_paths(allow)
    except (OSError, ValueError) as exc:
        ap.error(str(exc))
    return run(files, a.live_ref, a.candidate, a.root, set(allow), a.verbose)


if __name__ == "__main__":
    sys.exit(main())
