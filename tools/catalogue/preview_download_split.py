#!/usr/bin/env python3
"""Preview splitting a built education-lessons folder without changing its contents.

No source edits, uploads, live deletes, URL replacements or workflow changes.
Use only on a finished, trusted education-lessons output. See DOWNLOAD_SPLIT.md.
"""
import argparse
import csv
import gzip
import hashlib
import http.client
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import mimetypes
from pathlib import Path
import re
import shutil
import sys
import tempfile
import threading
from urllib.parse import quote, unquote, urlsplit

REVISION = "37e45afd969d500cdd0666bf26a9f3d471b6d020"
SITE = "a4a49b50b7330ecda670cfb746f0429373695500"
TABLE = Path(__file__).with_name("download_allowlist.tsv.gz")
PIN = "8ed9701aac399f129f2f7ce9f7442512dc36b4e5c531d23c938356d754a087af"
SCOPES = {"zips": 1, "autumn-editable": 2, "autumn-all": 3, "all-non-spring": 4}
PREFIX = "/Lessons/"
BUDGET = 800_000_000
CHUNK = 1024 * 1024


def check(ok, message):
    if not ok:
        raise ValueError(message)


def clean(name):
    check(name and not name.startswith("/") and "\\" not in name
          and not any(ord(c) < 32 for c in name)
          and not any(part in ("", ".", "..", ".git") for part in name.split("/")),
          "Unexpected or unsafe path: " + repr(name))
    return name


def allowlist():
    # Verify the actual, decompressed allowlist. Compression times may vary.
    content = gzip.decompress(TABLE.read_bytes())
    check(hashlib.sha256(content).hexdigest() == PIN, "Allowlist changed. Re-audit the download set.")
    result = {}
    for row in content.decode("utf-8").splitlines():
        level, size, oid, path = row.split("\t")
        check(path not in result and Path(path).suffix.lower() in (".zip", ".pptx", ".docx", ".pdf"),
              "Bad download record: " + path)
        result[clean(path)] = (int(level), int(size), oid)
    return result


def inventory(folder):
    check(folder.is_dir() and not folder.is_symlink(), "Expected a plain directory: " + str(folder))
    paths = {}
    for item in folder.rglob("*"):
        name = clean(item.relative_to(folder).as_posix())
        check(not item.is_symlink(), "No symlinks in a rehearsal: " + name)
        if not item.is_dir():
            check(item.is_file(), "Unexpected file type: " + name)
            paths[name] = item
    return paths


def hashes(path):
    size = path.stat().st_size
    # Git blob IDs are SHA-1 over a typed length header plus the actual file bytes.
    git = hashlib.sha1(f"blob {size}\0".encode(), usedforsecurity=False)
    strong = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(CHUNK), b""):
            git.update(block)
            strong.update(block)
    return size, git.hexdigest(), strong.hexdigest()


def scan(files, selected, table):
    records = {}
    for name, path in sorted(files.items()):
        n, blob, sha = hashes(path)
        if name in selected:
            check((n, blob) == table[name][1:], "Changed binary. Review before moving: " + name)
        records[name] = {"bytes": n, "sha256": sha, "store": "downloads" if name in selected else "core"}
    return records


def choose(files, scope, table, only):
    check("index.html" in files and "resources.json" in files,
          "Use the built education-lessons folder containing index.html and resources.json.")
    eligible = {n for n, (rank, _, _) in table.items() if rank <= SCOPES[scope]}
    selected = {clean(n) for n in only} if only else eligible
    extra = selected - eligible
    if extra:
        raise ValueError("Not allowed by this scope: " + sorted(extra)[0])
    missing = selected - files.keys()
    if missing:
        raise ValueError(f"{len(missing)} expected download(s) absent, starting with {sorted(missing)[0]}")
    # Honour new catalogue changes even if a file's contents have not changed.
    rows = json.loads(files["resources.json"].read_text(encoding="utf-8-sig"))
    check(isinstance(rows, list), "Unexpected resources.json format")
    for row in rows:
        targets = [(row.get("file", ""), row)] + [(item["path"], item) for item in row.get("files", [])]
        for link, item in targets:
            path = unquote(urlsplit(link).path).removeprefix(PREFIX).removeprefix("./")
            if path in selected:
                for value in [row.get("halfTerm"), item.get("halfTerm")]:
                    check(not re.search(r"spring|\bs[12]\b", str(value), re.I),
                          "Now assigned to Spring: " + path)
                check(not item.get("download"), "Already archived: " + path)
    # Keep the established archive independent, including files that aren't in the main row.
    archive = Path(__file__).with_name("PUBLICATION_ARCHIVE.json")
    if archive.is_file():
        listed = set(json.loads(archive.read_text(encoding="utf-8"))["files"])
        check(not listed.intersection(files), "A previously archived asset appears in the build.")
    return selected


def summary(records, table=None, level=None):
    total = sum(r["bytes"] for r in records.values())
    moved = [r for name, r in records.items() if r["store"] == "downloads"
             and (table is None or table[name][0] <= level)]
    separate = sum(r["bytes"] for r in moved)
    return dict(files=len(records), input_bytes=total, downloads=len(moved),
                download_bytes=separate, core_bytes=total - separate,
                margin_to_800MB=BUDGET - (total - separate))


def scenarios(records, table, scope):
    # Reuse the measured bytes. Report only the narrower, fully verified candidate sets.
    return {key: summary(records, table, level)
            for key, level in SCOPES.items() if level <= SCOPES[scope]}


def copies(paths, records, dest, split):
    for name, source in paths.items():
        target = dest / records[name]["store"] / name if split else dest / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)
        size, _, digest = hashes(target)
        check((size, digest) == (records[name]["bytes"], records[name]["sha256"]),
              "Copy mismatch: " + name)


def new_folder(output, source, builder):
    out = output.absolute()
    check(not out.exists() and not out.is_symlink(), "Use a NEW output directory.")
    check(out.parent.is_dir(), "Create the output parent directory first.")
    check(not out.resolve().is_relative_to(source.resolve()), "Output cannot be inside the input.")
    with tempfile.TemporaryDirectory(dir=out.parent, prefix=".rehearsal-") as tmp:
        staged = Path(tmp) / "result"
        staged.mkdir()
        builder(staged)
        check(not out.exists() and not out.is_symlink(), "Output appeared during the rehearsal.")
        staged.rename(out)


def routes(records):
    for name, data in records.items():
        if data["store"] == "downloads":
            yield [PREFIX + quote(name, safe="/"), "downloads/" + name, data["bytes"], data["sha256"]]


def report(meta):
    print("PREVIEW ONLY. The core folder cannot be deployed on its own.")
    print(json.dumps(meta["summary"], indent=2))
    print("Exact uncompressed file sizes. Both stores are still needed.")


def split(source, scope, only, output):
    table = allowlist()
    files = inventory(source)
    selected = choose(files, scope, table, only)
    records = scan(files, selected, table)
    meta = dict(format=1, deployable=False, allowlist_revision=REVISION, site_reference=SITE,
                scope=scope, subset=bool(only), summary=summary(records),
                scenarios={} if only else scenarios(records, table, scope), files=records)
    report(meta)
    if output is None:
        print("Dry run. No files created.")
        return
    def write(dest):
        copies(files, records, dest, True)
        (dest / "preview.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        with (dest / "routes.csv").open("w", encoding="utf-8", newline="") as stream:
            writer = csv.writer(stream)
            writer.writerow(["public_url_path", "relative_target", "bytes", "sha256"])
            writer.writerows(routes(records))
        (dest / "PREVIEW_ONLY.txt").write_text(
            "Keep both folders. Do not publish core alone. All routes require same-path serving.\n",
            encoding="utf-8")
    new_folder(output, source, write)
    print("Wrote verified copies in", output)


def verify(folder):
    meta = json.loads((folder / "preview.json").read_text(encoding="utf-8"))
    check(meta.get("format") == 1 and meta.get("deployable") is False
          and meta["allowlist_revision"] == REVISION, "Wrong rehearsal format or revision.")
    table = allowlist()
    files = inventory(folder / "core")
    separate = inventory(folder / "downloads")
    check(not set(files).intersection(separate), "Ambiguous route in both folders.")
    files.update(separate)
    selected = choose(files, meta["scope"], table, list(separate) if meta["subset"] else [])
    check(selected == set(separate), "Download path set changed.")
    records = scan(files, selected, table)
    outcomes = {} if meta["subset"] else scenarios(records, table, meta["scope"])
    check(records == meta["files"] and summary(records) == meta["summary"] and outcomes == meta["scenarios"],
          "Manifest mismatch. Recreate the preview from its original build.")
    with (folder / "routes.csv").open(encoding="utf-8", newline="") as stream:
        saved = list(csv.reader(stream))
    expected = [["public_url_path", "relative_target", "bytes", "sha256"]]
    expected.extend([str(x) for x in row] for row in routes(records))
    check(saved == expected, "The route list does not match the original paths.")
    report(meta)
    return files, records


def local_server(files, port=0):
    class Preview(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"
        disable_nagle_algorithm = True

        def log_message(self, fmt, *args):
            pass

        def do_HEAD(self):
            self.do_GET(headers_only=True)

        def do_GET(self, headers_only=False):
            path = unquote(urlsplit(self.path).path)
            if not path.startswith(PREFIX):
                self.send_error(404)
                return
            name = path[len(PREFIX):]
            if not name or name.endswith("/"):
                name += "index.html"
            file = files.get(name)
            if not file or file.is_symlink() or not file.is_file():
                self.send_error(404)
                return
            with file.open("rb") as incoming:
                self.send_response(200)
                self.send_header("Content-Type", mimetypes.guess_type(name)[0] or "application/octet-stream")
                self.send_header("Content-Length", str(file.stat().st_size))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                if not headers_only:
                    shutil.copyfileobj(incoming, self.wfile)
    return ThreadingHTTPServer(("127.0.0.1", port), Preview)


def http_check(files, records):
    with local_server(files) as server:
        worker = threading.Thread(target=server.serve_forever, daemon=True)
        worker.start()
        conn = http.client.HTTPConnection(*server.server_address, timeout=30)
        try:
            count = 0
            for path, _, size, sha in routes(records):
                conn.request("GET", path)
                with conn.getresponse() as resp:
                    check(resp.status == 200 and resp.getheader("Content-Length") == str(size),
                          "Local URL failed: " + path)
                    digest = hashlib.sha256()
                    for block in iter(lambda: resp.read(CHUNK), b""):
                        digest.update(block)
                    check(digest.hexdigest() == sha, "Local download differs: " + path)
                    count += 1
            print(f"Passed {count} local HTTP downloads at the original URL paths.")
        finally:
            conn.close()
            server.shutdown()
            worker.join()


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("folder", type=Path, help="Built education-lessons, or a previous split for verify/serve/restore.")
    ap.add_argument("--scope", choices=SCOPES, help="Cumulative selection. Default zips.")
    ap.add_argument("--only", action="append", default=[], metavar="PATH", help="Limit to one exact relative path. Repeatable.")
    ap.add_argument("--output", type=Path, help="New detached directory. Omit to measure only.")
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--verify", action="store_true", help="Rehash both trees and GET every offloaded path on loopback.")
    mode.add_argument("--serve", action="store_true", help="Serve both stores locally. Stop with Ctrl+C.")
    mode.add_argument("--restore", type=Path, metavar="NEW_DIR", help="Reassemble the verified original build in a new directory.")
    args = ap.parse_args()
    if not (args.verify or args.serve or args.restore):
        split(args.folder, args.scope or "zips", args.only, args.output)
        return
    if args.scope or args.only or args.output:
        ap.error("Do not mix split options with --serve, --verify or --restore.")
    files, records = verify(args.folder)
    if args.restore:
        new_folder(args.restore, args.folder, lambda dest: copies(files, records, dest, False))
        print("Restored all original files and checked their SHA-256 digests in", args.restore)
    elif args.serve:
        with local_server(files) as server:
            print(f"http://127.0.0.1:{server.server_port}/Lessons/   Stop with Ctrl+C.", flush=True)
            server.serve_forever()
    else:
        http_check(files, records)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
    except (OSError, KeyError, ValueError, TypeError, http.client.HTTPException) as exc:
        sys.exit(f"Stopped: {exc}")
