#!/usr/bin/env python3
"""Check changed document names and readable metadata. Reports use codes only.

This is a warning screen, not a clearance decision. It checks names against the
existing public coded rules, and separately flags unknown author fields. It
does not read document body text, render files or follow embedded links.
Encrypted or compressed PDF properties may need a separate local inspection.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import unicodedata
import warnings
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

START = "/*MBM-PUBLIC-WORDS-RULES*/"
END = "/*END-MBM-PUBLIC-WORDS-RULES*/"
TARGET_EXTS = {".docx", ".pptx", ".xlsx", ".pdf"}
WORD_RE = re.compile(r"[A-Za-z][A-Za-z0-9]*")
CAMEL_RE = re.compile(r"([a-z0-9])([A-Z])")
MAX_RUN = 3

PERSON_FIELDS = {
    "creator", "lastModifiedBy", "app:Manager", "app:Company",
    "PDF:Author", "PDF:Creator", "XMP:creator",
}

# Exact codes for the pre-existing safe values. A prefix alone never exempts
# the rest of a field. A coded-list match always takes priority.
SAFE_CODES = {
    "811c9dc5deadbeef", "ff433d7f74d14ca1", "e835d7c5ef143b93", "38904aff8eaf4a49",
    "058e09e86bda295e", "56c30b1295eb0c40", "1f1d3ce200c0e2ac", "da44b294f0d5ee16",
    "72d9da2ee94fd098", "7196d8aaeddeb524", "0fc7a18a26f522f0", "e6747759126dd6ef",
    "d65f62305001c0f2", "c3879e81d7f5c19b", "826fd9091e3be2cb", "8e113602d35c7670",
    "c441722f1245aaf9", "09bf4bbbd43758ad", "583ac31be3d0eea1", "f28069075d88b1e9",
    "5ebf934f0d88ccd9", "6a98e9fd3912d383", "75a64070147e185a", "8337cdf8494b7bb6",
    "84cc956aea7c8060", "bcf192d40c74579e", "db9f2e72e03b584c", "9da4e586ccf0c340",
    "e603de18a1210e6a", "6dba6ab1a517d047", "809d57e448bd6e06", "f59c725d348fe4b3",
    "d2e99f50e57fca4a", "c5dd4358929c3186", "64bb093f3302e6c9", "f484a83e79ad5fa4",
    "265f56ea6c7ce9ac",
}
MAX_FILE = 32 * 1024 * 1024
MAX_XML = 512 * 1024
MAX_STRING = 16384
MAX_FIELDS = 512
MAX_REPORT = 100
FIELDS = {
    "docprops/core.xml": ("", {"creator", "lastModifiedBy", "title", "subject", "description", "keywords"}),
    "docprops/app.xml": ("app:", {"Manager", "Company"}),
}

def fnv(text: str, basis: int) -> str:
    h = basis
    for ch in text:
        h ^= ord(ch)
        h = (h * 16777619) & 0xFFFFFFFF
    return "%08x" % h


def pair_key(words: list[str]) -> str:
    s = " ".join(words).lower()
    return fnv(s, 2166136261) + fnv(s, 3735928559)


def load_coded_names(rules_js_path: Path) -> set[str]:
    if rules_js_path.is_symlink() or rules_js_path.stat().st_size > MAX_FILE:
        raise ValueError
    txt = rules_js_path.read_text(encoding="utf-8")
    a = txt.index(START) + len(START)
    b = txt.index(END, a)
    names = json.loads(txt[a:b])["names"]
    if not isinstance(names, dict) or not names or not all(re.fullmatch(r"[0-9a-f]{16}", k) for k in names):
        raise ValueError
    return set(names)  # Never retain or print the rule descriptions.


def split_tokens(text: str) -> list[str]:
    spaced = CAMEL_RE.sub(r"\1 \2", text)
    spaced = re.sub(r"([A-Z])([A-Z][a-z])", r"\1 \2", spaced)
    return WORD_RE.findall(spaced)


def find_coded_hits(text: str, coded_names: set[str]) -> list[str]:
    # Preserve the original spelling as well as the filename split. For
    # example an internal capital must not hide a single-token list match.
    words = unicodedata.normalize("NFKC", text)
    hits = set()
    groups = (WORD_RE.findall(words), split_tokens(words),
              split_tokens(re.sub(r"[0-9]+", " ", words)))
    for toks in {tuple(group) for group in groups}:
        for i in range(len(toks)):
            for span in range(1, min(MAX_RUN, len(toks) - i) + 1):
                key = pair_key(list(toks[i:i + span]))
                if key in coded_names:
                    hits.add(key)
    return sorted(hits)


def is_safe_person_value(val: str) -> bool:
    value = " ".join(val.lower().split())
    return not value or pair_key([value]) in SAFE_CODES


def file_id(path: str) -> str:
    return hashlib.sha256(os.fsencode(path)).hexdigest()[:16]


def decode_pdf_bytes(data: bytes) -> str:
    if data.startswith((b"\xfe\xff", b"\xff\xfe")):
        return data.decode("utf-16")
    if data.startswith(b"\xef\xbb\xbf"):
        return data.decode("utf-8-sig")
    return data.decode("latin-1")


def decode_pdf_literal(raw_bytes: bytes) -> str:
    out = bytearray()
    i = 0
    ln = len(raw_bytes)
    while i < ln:
        ch = raw_bytes[i:i + 1]
        if ch == b"\\" and i + 1 < ln:
            nxt = raw_bytes[i + 1:i + 2]
            if nxt in (b"\r", b"\n"):
                i += 3 if raw_bytes[i + 1:i + 3] == b"\r\n" else 2
            elif nxt in b"01234567":
                j = i + 1
                while j < min(ln, i + 4) and raw_bytes[j:j + 1] in b"01234567":
                    j += 1
                out.append(int(raw_bytes[i + 1:j], 8) & 0xFF)
                i = j
            else:
                esc = {b"n": 10, b"r": 13, b"t": 9, b"b": 8, b"f": 12, b"(": 40, b")": 41, b"\\": 92}
                out.append(esc.get(nxt, nxt[0]))
                i += 2
        else:
            out.append(raw_bytes[i])
            i += 1
    return decode_pdf_bytes(bytes(out))


def decode_pdf_hex(hex_bytes: bytes) -> str:
    cleaned = re.sub(rb"\s+", b"", hex_bytes)
    if len(cleaned) % 2:
        cleaned += b"0"
    return decode_pdf_bytes(bytes.fromhex(cleaned.decode("ascii")))


def read_xml(data: bytes) -> ET.Element:
    if not data or len(data) > MAX_XML:
        raise ValueError
    enc = "utf-16" if data.startswith((b"\xfe\xff", b"\xff\xfe")) else "utf-8-sig"
    text = data.decode(enc)
    if "\0" in text or re.search(r"<!\s*(?:DOCTYPE|ENTITY)\b", text, re.I):
        raise ValueError
    return ET.fromstring(text)


def add_field(out: list[tuple[str, str]], field: str, value: str) -> None:
    if len(out) >= MAX_FIELDS or len(value) > MAX_STRING:
        raise ValueError
    if value.strip():
        out.append((field, " ".join(value.split())))


def extract_ooxml_meta(data: bytes) -> list[tuple[str, str]]:
    found = []
    with zipfile.ZipFile(io.BytesIO(data)) as package:
        seen = set()
        for info in package.infolist():
            part = info.filename.casefold()
            if part not in FIELDS:
                continue
            if part in seen or info.file_size > MAX_XML or info.flag_bits & 1:
                raise ValueError
            seen.add(part)
            prefix, tags = FIELDS[part]
            with package.open(info) as stream:
                tree = read_xml(stream.read(MAX_XML + 1))
            for el in tree:
                tag = el.tag.split("}")[-1]
                if tag in tags:
                    add_field(found, prefix + tag, "".join(el.itertext()))
    return found


def pdf_string(data: bytes, start: int) -> str:
    # Parse nested/escaped parentheses with a bounded, single forward walk.
    limit = min(len(data), start + 2 * MAX_STRING + 2)
    if data[start:start + 1] == b"<":
        end = data.index(b">", start + 1, limit)
        return decode_pdf_hex(data[start + 1:end])
    depth = 1
    i = start + 1
    while i < limit:
        c = data[i]
        if c == 92:
            i += 2
            continue
        if c == 40:
            depth += 1
        if c == 41:
            depth -= 1
            if depth == 0:
                return decode_pdf_literal(data[start + 1:i])
        i += 1
    raise ValueError


PDF_FIELD = re.compile(rb"/(Author|Creator|Title|Subject|Keywords|Producer)\s*(?=\(|<(?!<))")
XMP_FIELD = re.compile(rb"<dc:(creator|title|description|subject)\b")


def extract_pdf_meta(data: bytes) -> list[tuple[str, str]]:
    if b"%PDF-" not in data[:1024]:
        raise ValueError
    found = []
    for i, m in enumerate(PDF_FIELD.finditer(data)):
        if i >= MAX_FIELDS:
            raise ValueError
        add_field(found, "PDF:" + m[1].decode("ascii"), pdf_string(data, m.end()))
    # Read ordinary, uncompressed XMP. Treat the list items separately to
    # preserve the name boundaries and decode entity references as text.
    for i, m in enumerate(XMP_FIELD.finditer(data)):
        if i >= MAX_FIELDS:
            raise ValueError
        close = b"</dc:" + m[1] + b">"
        end = data.index(close, m.end(), m.start() + MAX_XML) + len(close)
        body = data[m.start():end]
        wrapper = b'<r xmlns:dc="urn:dc" xmlns:rdf="urn:rdf">' + body + b'</r>'
        tree = read_xml(wrapper)
        values = [e for e in tree.iter() if e.tag.split("}")[-1] == "li"]
        for node in values or [tree]:
            add_field(found, "XMP:" + m[1].decode("ascii"), "".join(node.itertext()))
    if (re.search(rb"/Encrypt\b|/Type\s*/ObjStm\b", data) or
            (re.search(rb"/Metadata\s+\d+\s+\d+\s+R\b", data)
             and not any(k.startswith("XMP:") for k, _ in found))):
        found.append(("PDF:limited", "1"))
    return found


def scan_file(path: Path, display_path: str, coded_names: set[str]) -> list[str]:
    code = file_id(display_path)
    findings = set()
    for key in find_coded_hits(path.stem, coded_names):
        findings.add(f"{code} filename {key}")
    try:
        if path.is_symlink() or not path.is_file() or path.stat().st_size > MAX_FILE:
            raise ValueError
        with path.open("rb") as stream:
            data = stream.read(MAX_FILE + 1)
        if len(data) > MAX_FILE:
            raise ValueError
        if path.suffix.lower() == ".pdf":
            meta = extract_pdf_meta(data)
        else:
            meta = extract_ooxml_meta(data)
        if sum(len(value) for _, value in meta) > MAX_XML:
            raise ValueError
        for field, val in meta:
            if field == "PDF:limited":
                findings.add(f"{code} metadata partial")
                continue
            coded = find_coded_hits(val, coded_names)
            for key in coded:
                findings.add(f"{code} metadata {field} {key}")
            if field in PERSON_FIELDS and not coded and not is_safe_person_value(val):
                findings.add(f"{code} metadata {field} review")
    except Exception:
        # Library exceptions can contain hostile metadata or paths.
        findings.add(f"{code} unreadable-or-unsupported")
    return sorted(findings)


def git_changed_files(root: Path, base_ref: str) -> list[Path]:
    result = subprocess.run(
        ["git", "-C", str(root), "diff", "--no-ext-diff", "--no-textconv",
         "--name-only", "-z", "--diff-filter=ACMRT", "--end-of-options",
         f"{base_ref}...HEAD", "--"],
        capture_output=True, check=True,
    )
    return [root / os.fsdecode(p) for p in result.stdout.split(b"\0")
            if p and Path(os.fsdecode(p)).suffix.lower() in TARGET_EXTS]


def safe_target(path: Path, root: Path) -> bool:
    try:
        relative = path.relative_to(root)
        if ".." in relative.parts:
            return False
        current = root
        for part in relative.parts:
            current = current / part
            if current.is_symlink():
                return False
        return True
    except (OSError, ValueError):
        return False


def report(lines, count: int, warning: bool) -> int:
    # All details have a closed vocabulary. No annotations bound to a path.
    prefix = "[WARN]" if warning else "[FAIL]"
    if not lines:
        print(f"PASS {count} scanned")
        return 0
    for line in lines[:MAX_REPORT]:
        print(f"{prefix} {line}")
        if warning and os.environ.get("GITHUB_ACTIONS") == "true":
            print(f"::warning::{line}")
    print(f"{prefix} {len(lines)} findings across {count} targets")
    return 0 if warning else 1


def run_self_test() -> int:
    from contextlib import redirect_stdout

    key = pair_key(["qvxm", "zrwp"])
    assert key == "e4e01b58268511be"
    names = {key}
    checks = 0
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        def check(name, data, expect=None):
            nonlocal checks
            path = root / name
            path.write_bytes(data)
            lines = scan_file(path, name, names)
            if expect is None:
                assert not lines
            else:
                assert any(expect in x for x in lines)
            buf = io.StringIO()
            with redirect_stdout(buf):
                assert report(lines, 1, True) == 0
                assert report(lines, 1, False) == int(bool(lines))
            shown = buf.getvalue().lower()
            for raw in (name, td, "qvxm", "zrwp", "qzkx", "file=", "%0a"):
                assert raw.lower() not in shown
            checks += 1

        def props(core="", app=""):
            buf = io.BytesIO()
            with zipfile.ZipFile(buf, "w") as z:
                z.writestr("docProps/core.xml", "<r>" + core + "</r>")
                z.writestr("docProps/app.xml", "<r>" + app + "</r>")
            return buf.getvalue()

        def pdf(body):
            return b"%PDF-1.7\n1 0 obj\n<< " + body + b" >>\nendobj\n%%EOF\n"

        check("a.docx", props("<creator>Lesson resource</creator>"))
        check("b.pdf", pdf(b"/Author (Anonymous) /Title (topic review)"))
        check("c.xlsx", props("<title>topic 4</title>"))
        check("Qvxm_Zrwp_02.xlsx", props(), "filename " + key)
        check("qvxmZrwp%0a,::\n31.pptx", props(), "filename " + key)
        check("d.docx", props("<lastModifiedBy>qzkx</lastModifiedBy>"), "lastModifiedBy review")
        check("e.pptx", props(app="<Company>qzkx</Company>"), "app:Company review")
        check("f.xlsx", props("<title>qvxm&#32;zrwp</title>"), "title " + key)
        check("g.docx", props("<creator>Lesson resource qzkx</creator>"), "creator review")
        check("h.pdf", pdf(br"/Title (x\) (qvxm zrwp) y)"), "PDF:Title " + key)
        check("i.pdf", pdf(br"/Author (qvxm\040zrwp)"), "PDF:Author " + key)
        for enc in ("utf-16-be", "utf-16-le"):
            data = "\ufeffqvxm zrwp".encode(enc).hex().encode("ascii")
            check("j.pdf", pdf(b"/Author <" + data + b">"), "PDF:Author " + key)
        check("k.pdf", pdf(b"/Creator (qzkx)"), "PDF:Creator review")
        check("l.pdf", pdf(b"<dc:title><rdf:Alt><rdf:li>qvxm&#32;zrwp</rdf:li></rdf:Alt></dc:title>"), "XMP:title " + key)
        check("m.pdf", pdf(b"/Title (" + b"x " * 400 + b"qvxm zrwp)"), "PDF:Title " + key)
        check("n.pdf", pdf(b"/Encrypt 2 0 R"), "partial")
        check("o.docx", props("<title>"), "unreadable")
        check("p.pdf", pdf(b"/Author ("), "unreadable")
        check("q.xlsx", props("<!DOCTYPE r>"), "unreadable")
        check("r.pptx", props("x" * MAX_XML), "unreadable")
        check("s.docx", b"qzkx", "unreadable")
        assert not safe_target(root / ".." / "escape.pdf", root)
        link = root / "t.pdf"
        link.symlink_to(root / "b.pdf")
        assert not safe_target(link, root)
        assert any("unreadable" in x for x in scan_file(link, "t.pdf", names))
    print(f"PASS {checks} synthetic cases")
    return 0


class Parser(argparse.ArgumentParser):
    def error(self, message):
        raise ValueError


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    warn = "--warn-only" in argv and "--strict" not in argv and "--self-test" not in argv
    try:
        ap = Parser(prog="metadata-check")
        ap.add_argument("--root", type=Path, default=Path(__file__).resolve().parent.parent)
        ap.add_argument("--rules", type=Path, default=None)
        ap.add_argument("--base")
        ap.add_argument("--all", action="store_true")
        mode = ap.add_mutually_exclusive_group()
        mode.add_argument("--warn-only", action="store_true")
        mode.add_argument("--strict", action="store_true")
        ap.add_argument("--self-test", action="store_true")
        ap.add_argument("files", nargs="*")
        args = ap.parse_args(argv)
        if args.self_test:
            if not __debug__:
                return 1
            return run_self_test()
        root = args.root.resolve()
        rules_path = (root / args.rules) if args.rules else (root / "assets/catalogue/public-words.js")
        if not safe_target(rules_path, root):
            raise ValueError
        codes = load_coded_names(rules_path)
        if sum(bool(v) for v in (args.files, args.base, args.all)) != 1:
            raise ValueError
        if args.files:
            targets = [root / Path(s) for s in args.files if Path(s).suffix.lower() in TARGET_EXTS]
        elif args.base:
            targets = git_changed_files(root, args.base)
        else:
            targets = []
            for directory, dirs, files in os.walk(root):
                dirs[:] = [s for s in dirs if s != ".git"]
                targets.extend(Path(directory) / s for s in files if Path(s).suffix.lower() in TARGET_EXTS)
        findings = []
        for path in sorted(set(targets)):
            if not safe_target(path, root):
                findings.append(f"{file_id(str(path))} unsupported-path")
                continue
            relative = path.relative_to(root).as_posix()
            findings.extend(scan_file(path, relative, codes))
        return report(findings, len(targets), warn)
    except Exception:
        return report(["check-incomplete"], 0, warn)


if __name__ == "__main__":
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        raise SystemExit(main())
