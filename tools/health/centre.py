"""Build a small, offline Website Health Centre from disposable education outputs."""
import argparse
from collections import Counter, defaultdict
from datetime import datetime, timezone
import hashlib
from html import escape
import json
from pathlib import Path
import posixpath
import re
import subprocess
from urllib.parse import unquote, urljoin, urlsplit

from lxml import html


PREFIXES = {"site": "/", "lessons": "/Lessons/", "apps": "/Matt-s-Apps-/"}
HOME = "https://madebymatt.uk"
LIMIT = 1_000_000_000
M = 1_000_000


def load(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def by_size(n):
    return f"{n / M:,.2f} MB"


def tracked(repo):
    output = subprocess.check_output(["git", "-C", str(repo), "ls-tree", "-rlz", "HEAD"])
    sizes = []
    for item in output.split(b"\0"):
        if not item:
            continue
        meta, name = item.split(b"\t", 1)
        _, kind, _, size = meta.split()
        if kind == b"blob":
            sizes.append((int(size), name.decode("utf8", "replace")))
    return dict(revision=subprocess.check_output(["git", "-C", str(repo), "rev-parse", "HEAD"],
                                                text=True).strip(),
                files=len(sizes), bytes=sum(s for s, _ in sizes),
                largest=sorted(sizes, reverse=True)[:10])


def fingerprint(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def duplicates(items):
    groups = defaultdict(list)
    for path, (size, digest) in items.items():
        groups[size, digest].append(path)
    return sorted(((n * (len(paths) - 1), paths) for (n, _), paths in groups.items()
                   if len(paths) > 1), reverse=True)


def target(origin, raw):
    """Use the staged public URL namespace. Never fetch a user-supplied URL."""
    try:
        parts = urlsplit(urljoin(HOME + origin, raw))
        if parts.hostname not in ("madebymatt.uk", "www.madebymatt.uk"):
            return None
        path = unquote(parts.path)
        return posixpath.normpath(path) + ("/" if path.endswith("/") and path != "/" else "")
    except ValueError:
        return "/[invalid address]"


def resolve(url, files):
    if url in files:
        return url
    index = url.rstrip("/") + "/index.html"
    return index if index in files else None


def summarise(tree, registry, issues):
    files = {}
    sizes = Counter()
    metadata = {}
    drift = []
    for name, prefix in PREFIXES.items():
        root = tree / ("education-" + name)
        if not (root / "index.html").is_file():
            raise ValueError("Incomplete publication tree " + name)
        expected = registry["trees"]["education-" + name]
        actual = set()
        total = 0
        for obj in sorted(root.rglob("*")):
            if obj.is_symlink():
                raise ValueError("Unexpected link in output " + str(obj))
            if not obj.is_file():
                continue
            rel = obj.relative_to(root).as_posix()
            actual.add(rel)
            path = prefix + rel
            if path in files:
                # The main site contains historic Games forwarders below /Lessons/.
                # The mounted project is the authoritative tree for that namespace.
                # Keep both measured and report the overlap for a maintainer.
                issues.add(("Overlapping route", path, "Checked the mounted project copy"))
            files[path] = obj
            n = obj.stat().st_size
            digest = fingerprint(obj)
            ok = expected.get(rel)
            if digest not in (ok if isinstance(ok, list) else [ok]):
                drift.append([name, rel, digest])
                print("Review SHA256", name, rel, digest)
            total += n
            if name == "lessons":
                metadata[path] = (n, digest)
        for rel in sorted(expected.keys() - actual):
            if "ARRIVING" not in expected[rel]:
                drift.append([name, rel, "missing"])
        sizes[name] = total
    for name, rel, digest in drift:
        issues.add(("File review", name, rel + " " + digest))
    return files, sizes, metadata, drift


def check_routes(site, files, issues):
    moves = load(site / "lesson-moves.json")["routes"]
    qr = load(site / "short-links.json")["links"]
    for kind, pairs in [("Legacy", moves), ("QR", qr)]:
        for key, dest in pairs.items():
            old = "/Lessons/" + key if kind == "Legacy" else "/go/" + key + "/index.html"
            new = "/Lessons/" + dest
            if old not in files or new not in files:
                issues.add((kind, old, new))
            elif new not in unquote(files[old].read_text(encoding="utf8")):
                issues.add((kind + " forwarding", old, new))
    return {"QR routes": len(qr), "Legacy routes": len(moves)}


def catalogue(lessons, files, issues):
    rows = load(files["/Lessons/resources.json"])
    arc = load(lessons / "tools/catalogue/PUBLICATION_ARCHIVE.json")
    archive = arc["files"]
    seen, members, overrides = set(), 0, 0
    for row in rows:
        primary = row.get("file") or row.get("url") or ""
        for key in ("file", "companionOf"):
            raw = primary if key == "file" else row.get(key)
            if not raw:
                continue
            route = target("/Lessons/", raw)
            if not route:
                continue
            if not resolve(route, files):
                match = next((x for x in row.get("files", []) if x.get("path") == raw), {})
                if raw in archive and unquote(match.get("download", "")) == arc["base"] + raw:
                    overrides += 1
                else:
                    issues.add(("Catalogue", str(row.get("id", "")), route))
        for member in row.get("files", []):
            members += 1
            path = member["path"]
            if path in archive:
                seen.add(path)
                if unquote(member.get("download", "")) != arc["base"] + path:
                    issues.add(("Archive URL", path, "Check pinned address"))
            elif "/Lessons/" + path not in files:
                issues.add(("Missing pack file", str(row.get("id", "")), path))
    for entry in archive.keys() - seen:
        issues.add(("Archive", entry, "Check catalogue membership"))
    for route in ("/data/mbm-search-index.json", "/data/mbm-unified-search.json"):
        if route not in files:
            issues.add(("Search", route, "Index missing"))
            continue
        for row in load(files[route])["entries"]:
            raw = row.get("route", "")
            if raw.startswith(("/Lessons/", "/Matt-s-Apps-/")):
                local = target("/", raw)
                if local and not resolve(local, files):
                    issues.add(("Search", route, local))
    return {"Catalogue rows": len(rows), "Pack members": members, "Pinned members": len(seen),
            "Archived primary downloads": overrides}


def inspect_pages(files, issues):
    count, refs, external, applications, scripts = 0, 0, 0, 0, 0
    parser = html.HTMLParser(no_network=True, recover=True, encoding="utf8")
    for path, page in files.items():
        if page.suffix.lower() not in {".html", ".htm"}:
            continue
        count += 1
        src = page.read_bytes()
        if not src.strip():
            issues.add(("Empty page", path, "No HTML"))
            continue
        try:
            doc = html.document_fromstring(src, parser=parser)
        except (ValueError, html.etree.ParserError) as exc:
            issues.add(("HTML parse", path, type(exc).__name__))
            continue
        base = doc.find(".//base[@href]")
        origin = path
        if base is not None:
            origin = target(path, base.get("href"))
        if origin:
            for node in doc.xpath("//a[@href]|//link[@href]|//img[@src]|//script[@src]|//video[@src]|//source[@src]|//iframe[@src]|//audio[@src]"):
                raw = (node.get("href") or node.get("src") or "").strip()
                if not raw or raw.startswith(("#", "data:", "javascript:", "mailto:", "tel:", "blob:")):
                    continue
                dest = target(origin, raw)
                if dest is None:
                    external += 1
                    continue
                refs += 1
                if not resolve(dest, files):
                    issues.add(("Local reference", path, dest[:360]))
        if path.startswith("/Matt-s-Apps-/"):
            applications += 1
            if not doc.xpath('//meta[@name="viewport"]'):
                issues.add(("App layout", path, "Review mobile viewport"))
            for block in doc.xpath("//script[not(@src)]"):
                kind = (block.get("type") or "").lower().strip()
                if kind not in ("", "text/javascript", "application/javascript", "module"):
                    continue
                scripts += 1
                mode = "module" if kind == "module" else "commonjs"
                result = subprocess.run(["node", "--input-type=" + mode, "--check"],
                                        input=block.text or "", text=True, capture_output=True, timeout=25)
                if result.returncode:
                    issues.add(("Script syntax", path, "Inline block " + str(block.sourceline)))
    return {"HTML pages": count, "Local references": refs, "External links skipped": external,
            "App pages": applications, "Inline app scripts": scripts}


def catalogue_fingerprints(rows):
    """Compare public resource definitions without copying titles, traffic or personal records."""
    fingerprints = {}
    for row in rows:
        key = row["resource_id"]
        if not re.fullmatch(r"[0-9a-f]{64}", key) or key in fingerprints:
            raise ValueError("Missing or duplicate public resource identifier")
        payload = json.dumps(row, ensure_ascii=False, sort_keys=True).encode("utf-8")
        fingerprints[key] = hashlib.sha256(payload).hexdigest()
    return fingerprints


def measure(root, status, reserve):
    site = root / "Site/domain-split"
    lessons = root / "Lessons"
    issues = set()
    files, totals, meta, drift = summarise(site / "output",
                                          load(site / "education-publication-admission.json"), issues)
    counts = check_routes(site, files, issues)
    counts.update(catalogue(lessons, files, issues))
    counts.update(inspect_pages(files, issues))
    dups = duplicates(meta)
    by_ext = Counter()
    for path, (n, _) in meta.items():
        by_ext[Path(path).suffix.lower() or "other"] += n
    return dict(time=datetime.now(timezone.utc).isoformat(timespec="seconds"), build=status,
                published_bytes=totals, reserve_mb=reserve, counts=counts, issues=sorted(issues),
                drift=drift, duplicates=dups, extensions=by_ext.most_common(),
                largest=sorted(((s, p) for p, (s, _) in meta.items()), reverse=True)[:40],
                sources={repo: tracked(root / repo) for repo in ("Lessons", "Site", "Apps", "Games")})


def write(result, out):
    out.mkdir(exist_ok=True, parents=True)
    (out / "health.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf8")
    size = result["published_bytes"]["lessons"]
    extra = result["reserve_mb"] * M
    margin = LIMIT - size - extra
    status = result["build"]
    count = len(result["issues"])
    headline = "Build needs attention" if status != "success" else (
        "Above the working budget" if margin < 0 else ("Review findings" if count else "Within budget"))
    note = (f"Lessons uses {by_size(size)} of staged files. With {by_size(extra)} reserved for new lessons, "
            f"the projection is {by_size(size+extra)}, {by_size(abs(margin))} "
            + ("over" if margin < 0 else "under") + " the decimal 1 GB planning limit.")
    md = ["## Website Health Centre", "", "**" + headline + "**", "", note, "",
          f"Build result **{status}**. {count:,} findings to review. See the offline report for paths.",
          "", "| Check | Count |", "| --- | ---: |"]
    md.extend(f"| {k} | {n:,} |" for k, n in result["counts"].items())
    md += ["", "A successful audit only confirms measurement. Live access and classroom devices require a separate check."]
    (out / "summary.md").write_text("\n".join(md) + "\n", encoding="utf8")

    def table(labels, rows):
        cells = lambda tag, values: "".join("<" + tag + ">" + escape(str(v)) + "</" + tag + ">" for v in values)
        return ("<table><thead><tr>" + cells("th", labels) + "</tr></thead><tbody>"
                + "".join("<tr>" + cells("td", row) + "</tr>" for row in rows) + "</tbody></table>")

    parts = ["""<!doctype html><html lang="en-GB"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Website Health Centre</title>
<style>body{margin:auto;padding:20px;max-width:960px;font:16px/1.5 system-ui;color:#183549}
header{background:#12364b;color:white;border-radius:15px;padding:24px}h1,h2{line-height:1.15}
small{color:#a2edd4}h2{margin-top:28px}table{width:100%;border-collapse:collapse;margin:12px 0}
td,th{font-size:.94rem;text-align:left;padding:8px;border-bottom:1px solid #cddee3;overflow-wrap:anywhere}
th{background:#ebf6f4}details{margin:12px 0}summary{cursor:pointer;font-weight:bold;padding:10px;background:#e5f0f1}
@media(max-width:600px){body{padding:10px}td,th{padding:6px;font-size:.84rem}header{padding:15px}}</style>
<header><small>MADE BY MATT &nbsp; / &nbsp; WEBSITE HEALTH CENTRE</small>""",
             "<h1>" + headline + "</h1><p>" + note + "</p>Build " + escape(status) + " · " + result["time"] + "</header>",
             "<p>The figures cover staged files before upload compression. The reserve is a scenario. "
             "A release needs separate checks for school access, browser behaviour and printing.</p>",
             "<h2>Review queue</h2><p>Inspect flagged paths before changing anything. Some are intentional dynamic routes. "
             "External links, runtime navigation and saved work are outside this static check.</p>"]
    for kind, n in Counter(x[0] for x in result["issues"]).most_common():
        rows = [(s, t) for k, s, t in result["issues"] if k == kind]
        parts.append(f"<details><summary>{escape(kind)} · {n}</summary>"
                     + table(["From", "Check"], rows[:300]) + "</details>")
    if not count:
        parts.append("<p>No findings in the checks completed.</p>")
    parts += ["<p>Up to 300 findings per group appear here. The JSON file contains every finding.</p>",
              "<h2>Coverage</h2>", table(["Check", "Count"], result["counts"].items()),
              "<h2>Source checkouts</h2>", table(["Repository", "Commit", "Files", "Source size"],
              [(k, v["revision"][:10], v["files"], by_size(v["bytes"])) for k, v in result["sources"].items()]),
              "<h2>Publication folders</h2>", table(["Site", "Staged size"],
              [(k, by_size(n)) for k, n in result["published_bytes"].items()]),
              "<h2>Lessons by file type</h2>", table(["Type", "Total"], [(k, by_size(n)) for k, n in result["extensions"]]),
              "<details><summary>Largest lesson files</summary>", table(["Size", "Path"],
              [(by_size(n), p) for n, p in result["largest"]]), "</details>",
              "<details><summary>Identical files to review</summary><p>Keep copies needed by offline packs. "
              "The extra bytes are a theoretical maximum.</p>", table(["Extra", "Copies", "Example"],
              [(by_size(n), len(ps), ps[0]) for n, ps in result["duplicates"]]), "</details></html>"]
    (out / "index.html").write_text("\n".join(parts), encoding="utf8")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--root", type=Path, required=True)
    cli.add_argument("--out", type=Path, required=True)
    cli.add_argument("--build-status", choices=["success", "failure", "cancelled", "unknown"], default="unknown")
    cli.add_argument("--reserve-mb", type=int, default=200)
    args = cli.parse_args()
    if args.reserve_mb < 0:
        cli.error("Use a non-negative reserve")
    result = measure(args.root, args.build_status, args.reserve_mb)
    write(result, args.out)
    if any(name == "site" and path == "data/usage-registry.json"
           for name, path, digest in result["drift"] if digest != "missing"):
        catalogue = args.root / "Site/domain-split/output/education-site/data/usage-registry.json"
        fingerprints = catalogue_fingerprints(load(catalogue))
        (args.out / "resource-fingerprints.json").write_text(
            json.dumps(fingerprints, sort_keys=True) + "\n", encoding="utf8")
