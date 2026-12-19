#!/usr/bin/env python3
"""Warning-only names gate for new or changed document, slide, spreadsheet, and PDF files.

Reuses the coded 16-hex name list from assets/catalogue/public-words.js
(FNV-1a, two bases, over 1..3 lower-cased words joined by one space), so no
real names are stored in this file or printed in its output.

Checks:
  1. File name (stem tokens split on punctuation, underscores, hyphens, camelCase)
     for coded-list name hits.
  2. OOXML hidden properties:
     - docProps/core.xml: creator, lastModifiedBy, title, subject, description
     - docProps/app.xml:  Manager, Company
  3. PDF hidden properties:
     - Info dictionary: /Author, /Creator, /Title, /Subject, /Keywords
       (supports literal strings, octal escapes, UTF-16BE/LE BOM, and hex strings)
     - Uncompressed XMP blocks: dc:creator, dc:title

Author / modifier / manager / company values outside the explicit safe
non-person allowlist are reported by field name and SHA-256 prefix (8 hex) only;
raw values are never printed.

Modes:
  --self-test           Run planted-failure and clean-control checks (exit 1 on bug)
  --base REF            Scan added/changed/renamed files (ACMR) in git diff REF...HEAD
  --all                 Scan every supported file under --root
  --warn-only           Emit warnings (and GitHub Actions annotations) and exit 0
  --strict              Exit 1 when any finding is reported
  FILE [FILE ...]       Scan specific file paths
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
    "creator",
    "lastModifiedBy",
    "app:Manager",
    "app:Company",
    "PDF:Author",
    "XMP:creator",
}

KNOWN_SAFE_VALUES = {
    "",
    "lesson resource",
    "made by matt",
    "walnut exporter",
    "python-docx",
    "python-pptx",
    "openpyxl",
    "grow computing",
    "anonymous",
    "bridge works",
    "reportlab",
    "libreoffice",
    "pypdf",
    "fpdf",
    "matplotlib",
    "pandoc",
    "weasyprint",
    "cairo",
    "latex",
    "pdfkit",
    "apache poi",
    "word",
    "excel",
    "powerpoint",
    "writer",
    "calc",
    "impress",
    "google",
    "canva",
    "chromium",
    "skia/pdf",
    "microsoft word",
    "microsoft excel",
    "microsoft powerpoint",
    "microsoft office word",
    "microsoft office excel",
    "microsoft office powerpoint",
}

KNOWN_SAFE_PREFIXES = (
    "mozilla/",
    "skia/",
    "cairo",
    "reportlab",
    "pypdf",
    "libreoffice",
    "microsoft ",
    "google ",
    "wkhtml",
    "headlesschrome",
    "chromium",
    "chrome",
    "adobe ",
    "pdfium",
    "qt ",
    "ghostscript",
    "made by matt",
    "lesson resource",
    "walnut",
    "canva",
)


def fnv(text: str, basis: int) -> str:
    h = basis
    for ch in text:
        h ^= ord(ch)
        h = (h * 16777619) & 0xFFFFFFFF
    return "%08x" % h


def pair_key(words: list[str]) -> str:
    s = " ".join(words).lower()
    return fnv(s, 2166136261) + fnv(s, 3735928559)


def load_coded_names(rules_js_path: Path) -> dict[str, str]:
    txt = rules_js_path.read_text(encoding="utf-8")
    a = txt.find(START)
    b = txt.find(END)
    if a < 0 or b < a:
        raise ValueError(f"Rules markers missing in {rules_js_path}")
    rules = json.loads(txt[a + len(START):b])
    names = rules.get("names", {})
    for k in names:
        if not re.fullmatch(r"[0-9a-f]{16}", k):
            raise ValueError(f"Malformed name hash key: {k}")
    return names


def split_tokens(text: str) -> list[str]:
    spaced = CAMEL_RE.sub(r"\1 \2", text)
    spaced = re.sub(r"[_\-\.\(\)\[\]/\\,:;|]+", " ", spaced)
    return WORD_RE.findall(spaced)


def find_coded_hits(text: str, coded_names: dict[str, str]) -> list[tuple[str, str]]:
    toks = split_tokens(text)
    hits: list[tuple[str, str]] = []
    seen: set[str] = set()
    n = len(toks)
    i = 0
    while i < n:
        matched = 0
        for span in range(min(MAX_RUN, n - i), 0, -1):
            k = pair_key(toks[i:i + span])
            if k in coded_names:
                if k not in seen:
                    seen.add(k)
                    hits.append((k, coded_names[k] or "listed-name"))
                matched = span
                break
        i += matched or 1
    return hits


def is_safe_person_value(val: str) -> bool:
    nl = re.sub(r"\s+", " ", val or "").strip().lower()
    if not nl or nl in KNOWN_SAFE_VALUES:
        return True
    return any(nl.startswith(p) for p in KNOWN_SAFE_PREFIXES)


def sha8(val: str) -> str:
    return hashlib.sha256(val.strip().lower().encode("utf-8")).hexdigest()[:8]


def decode_pdf_literal(raw_bytes: bytes) -> str:
    out = bytearray()
    i = 0
    ln = len(raw_bytes)
    while i < ln:
        ch = raw_bytes[i:i + 1]
        if ch == b"\\" and i + 1 < ln:
            nxt = raw_bytes[i + 1:i + 2]
            if nxt in b"01234567":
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
    data = bytes(out)
    if data.startswith(b"\xfe\xff"):
        return data[2:].decode("utf-16-be", "replace")
    if data.startswith(b"\xff\xfe"):
        return data[2:].decode("utf-16-le", "replace")
    return data.decode("latin-1", "replace")


def decode_pdf_hex(hex_bytes: bytes) -> str:
    cleaned = re.sub(rb"\s+", b"", hex_bytes)
    if len(cleaned) % 2 == 1:
        cleaned += b"0"
    try:
        data = bytes.fromhex(cleaned.decode("ascii"))
    except ValueError:
        return ""
    if data.startswith(b"\xfe\xff"):
        return data[2:].decode("utf-16-be", "replace")
    if data.startswith(b"\xff\xfe"):
        return data[2:].decode("utf-16-le", "replace")
    return data.decode("latin-1", "replace")


def extract_ooxml_meta(data: bytes) -> list[tuple[str, str]]:
    found: list[tuple[str, str]] = []
    with zipfile.ZipFile(io.BytesIO(data), "r") as z:
        names = set(z.namelist())
        if "docProps/core.xml" in names:
            try:
                tree = ET.fromstring(z.read("docProps/core.xml"))
                for el in tree.iter():
                    tag = el.tag.split("}")[-1]
                    if tag in ("creator", "lastModifiedBy", "title", "subject", "description") and el.text:
                        found.append((tag, re.sub(r"\s+", " ", el.text).strip()))
            except ET.ParseError:
                found.append(("core.xml", "<parse-error>"))
        if "docProps/app.xml" in names:
            try:
                tree = ET.fromstring(z.read("docProps/app.xml"))
                for el in tree.iter():
                    tag = el.tag.split("}")[-1]
                    if tag in ("Manager", "Company") and el.text:
                        found.append(("app:" + tag, re.sub(r"\s+", " ", el.text).strip()))
            except ET.ParseError:
                found.append(("app.xml", "<parse-error>"))
    return found


def extract_pdf_meta(data: bytes) -> list[tuple[str, str]]:
    found: list[tuple[str, str]] = []
    for key in (b"Author", b"Creator", b"Title", b"Subject", b"Keywords"):
        for m in re.finditer(rb"/" + key + rb"\s*\(([^)]{0,400})\)", data):
            val = re.sub(r"\s+", " ", decode_pdf_literal(m.group(1))).strip()
            if val:
                found.append(("PDF:" + key.decode("ascii"), val))
        for m in re.finditer(rb"/" + key + rb"\s*<([0-9A-Fa-f\s]{2,800})>", data):
            val = re.sub(r"\s+", " ", decode_pdf_hex(m.group(1))).strip()
            if val:
                found.append(("PDF:" + key.decode("ascii"), val))
    for m in re.finditer(rb"<dc:(creator|title)[^>]*>(.*?)</dc:\1>", data, re.S):
        inner = re.sub(rb"<[^>]+>", b" ", m.group(2)).decode("utf-8", "replace")
        val = re.sub(r"\s+", " ", inner).strip()
        if val:
            found.append(("XMP:" + m.group(1).decode("ascii"), val))
    return found


def scan_file(path: Path, display_path: str, coded_names: dict[str, str]) -> list[str]:
    findings: list[str] = []
    # 1. File name stem
    for h, rep in find_coded_hits(path.stem, coded_names):
        findings.append(f"{display_path}: filename matches coded name {h} ({rep})")

    # 2. Metadata
    ext = path.suffix.lower()
    try:
        data = path.read_bytes()
    except OSError as exc:
        findings.append(f"{display_path}: unreadable file ({exc.__class__.__name__})")
        return findings

    meta_items: list[tuple[str, str]] = []
    if ext in (".docx", ".pptx", ".xlsx"):
        try:
            meta_items = extract_ooxml_meta(data)
        except (zipfile.BadZipFile, OSError):
            findings.append(f"{display_path}: invalid archive container")
            return findings
    elif ext == ".pdf":
        meta_items = extract_pdf_meta(data)

    for field, val in meta_items:
        if val == "<parse-error>":
            findings.append(f"{display_path}: malformed metadata XML in {field}")
            continue
        coded = find_coded_hits(val, coded_names)
        for h, rep in coded:
            findings.append(f"{display_path}: metadata {field} matches coded name {h} ({rep})")
        if field in PERSON_FIELDS and not is_safe_person_value(val) and not coded:
            findings.append(
                f"{display_path}: metadata {field} holds non-standard value (sha8={sha8(val)}, words={len(val.split())})"
            )
    return findings


def git_changed_files(root: Path, base_ref: str) -> list[Path]:
    res = subprocess.run(
        ["git", "-C", str(root), "diff", "--name-only", "--diff-filter=ACMR", f"{base_ref}...HEAD"],
        capture_output=True,
        text=True,
        check=True,
    )
    out: list[Path] = []
    for line in res.stdout.splitlines():
        rel = line.strip()
        if not rel:
            continue
        p = root / rel
        if p.suffix.lower() in TARGET_EXTS and p.is_file():
            out.append(p)
    return out


def make_ooxml(path: Path, creator: str = "Lesson resource", last_mod: str = "", company: str = "") -> None:
    core = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" '
        'xmlns:dc="http://purl.org/dc/elements/1.1/">'
        f"<dc:creator>{creator}</dc:creator>"
        f"<cp:lastModifiedBy>{last_mod}</cp:lastModifiedBy>"
        "</cp:coreProperties>"
    )
    app = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Properties xmlns="http://schemas.openxmlformats.org/officeDocument/2006/extended-properties">'
        f"<Company>{company}</Company>"
        "</Properties>"
    )
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("docProps/core.xml", core.encode("utf-8"))
        z.writestr("docProps/app.xml", app.encode("utf-8"))


def make_pdf(path: Path, author_raw: bytes) -> None:
    content = b"%PDF-1.4\n1 0 obj\n<< /Author " + author_raw + b" >>\nendobj\n%%EOF\n"
    path.write_bytes(content)


def run_self_test() -> int:
    planted_phrase = "Sample Planted"
    planted_hash = pair_key(["sample", "planted"])
    synthetic_names = {planted_hash: "planted-test"}
    with tempfile.TemporaryDirectory(prefix="mbm_names_gate_") as td:
        tmp = Path(td)
        # Clean controls
        clean_docx = tmp / "clean_plan.docx"
        make_ooxml(clean_docx, creator="Lesson resource", last_mod="", company="")
        clean_pdf = tmp / "clean_sheet.pdf"
        # UTF-16BE BOM encoded "Made by Matt"
        mbm_u16 = (b"\xfe\xff" + "Made by Matt".encode("utf-16-be")).hex().upper().encode("ascii")
        make_pdf(clean_pdf, b"<" + mbm_u16 + b">")

        assert scan_file(clean_docx, clean_docx.name, synthetic_names) == [], "clean docx must pass"
        assert scan_file(clean_pdf, clean_pdf.name, synthetic_names) == [], "clean UTF-16BE pdf must pass"

        # Planted failure 1: coded name in filename
        bad_fn = tmp / "Sample_Planted_W01.xlsx"
        make_ooxml(bad_fn, creator="Lesson resource", last_mod="")
        f1 = scan_file(bad_fn, bad_fn.name, synthetic_names)
        assert any(planted_hash in x and "filename" in x for x in f1), f"filename hit missed: {f1}"
        assert planted_phrase.lower() not in " ".join(f1).lower(), "raw name leaked in output"

        # Planted failure 2: personal name in lastModifiedBy
        bad_mod = tmp / "plan_mod.docx"
        make_ooxml(bad_mod, creator="Lesson resource", last_mod="Jordan Example")
        f2 = scan_file(bad_mod, bad_mod.name, synthetic_names)
        assert any("lastModifiedBy" in x and "sha8=" in x for x in f2), f"lastModifiedBy hit missed: {f2}"
        assert "jordan" not in " ".join(f2).lower(), "raw lastModifiedBy leaked in output"

        # Planted failure 3: personal name in app:Company
        bad_co = tmp / "deck_co.pptx"
        make_ooxml(bad_co, creator="Lesson resource", company="Example Trust Ltd")
        f3 = scan_file(bad_co, bad_co.name, synthetic_names)
        assert any("app:Company" in x and "sha8=" in x for x in f3), f"app:Company hit missed: {f3}"

        # Planted failure 4: UTF-16BE PDF /Author personal name
        bad_pdf = tmp / "handout.pdf"
        u16_bad = (b"\xfe\xff" + "Casey Example".encode("utf-16-be")).hex().upper().encode("ascii")
        make_pdf(bad_pdf, b"<" + u16_bad + b">")
        f4 = scan_file(bad_pdf, bad_pdf.name, synthetic_names)
        assert any("PDF:Author" in x and "sha8=" in x for x in f4), f"UTF-16BE PDF Author hit missed: {f4}"
        assert "casey" not in " ".join(f4).lower(), "raw PDF Author leaked in output"

        # Planted failure 5: coded name in PDF /Title
        bad_pdf_title = tmp / "title_hit.pdf"
        bad_pdf_title.write_bytes(b"%PDF-1.4\n<< /Author (Lesson resource) /Title (Sample Planted Pack) >>\n%%EOF\n")
        f5 = scan_file(bad_pdf_title, bad_pdf_title.name, synthetic_names)
        assert any("PDF:Title" in x and planted_hash in x for x in f5), f"PDF Title hit missed: {f5}"

    print("PASS check_office_pdf_names --self-test (5 planted failures caught, 2 clean controls passed, 0 raw names printed)")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", type=Path, default=Path(__file__).resolve().parent.parent)
    ap.add_argument("--rules", type=Path, default=None)
    ap.add_argument("--base", help="Git ref to diff added/changed/renamed files against")
    ap.add_argument("--all", action="store_true", help="Scan all target files under --root")
    ap.add_argument("--warn-only", action="store_true", help="Print warnings and exit 0")
    ap.add_argument("--strict", action="store_true", help="Exit 1 on findings")
    ap.add_argument("--self-test", action="store_true", help="Run planted-failure self-test")
    ap.add_argument("files", nargs="*")
    args = ap.parse_args()

    if args.self_test:
        return run_self_test()

    root = args.root.resolve()
    rules_path = (args.rules or (root / "assets/catalogue/public-words.js")).resolve()
    coded_names = load_coded_names(rules_path)

    targets: list[Path] = []
    if args.files:
        for f in args.files:
            p = Path(f).resolve()
            if p.suffix.lower() in TARGET_EXTS and p.is_file():
                targets.append(p)
    elif args.base:
        targets = git_changed_files(root, args.base)
    elif args.all:
        for dirpath, dirs, files in os.walk(root):
            dirs[:] = [d for d in dirs if d != ".git"]
            for name in files:
                p = Path(dirpath) / name
                if p.suffix.lower() in TARGET_EXTS:
                    targets.append(p)
    else:
        ap.error("Pass --self-test, --base REF, --all, or file paths")

    if not targets:
        print("check_office_pdf_names: 0 target files to scan.")
        return 0

    all_findings: list[str] = []
    for p in sorted(targets):
        try:
            disp = p.relative_to(root).as_posix()
        except ValueError:
            disp = p.name
        all_findings.extend(scan_file(p, disp, coded_names))

    if not all_findings:
        print(f"PASS check_office_pdf_names: {len(targets)} file(s) scanned, 0 finding(s).")
        return 0

    prefix = "[WARN]" if (args.warn_only and not args.strict) else "[FAIL]"
    for line in all_findings:
        print(f"{prefix} {line}")
        if args.warn_only and not args.strict and os.environ.get("GITHUB_ACTIONS") == "true":
            fname = line.split(":", 1)[0]
            print(f"::warning file={fname}::{line}")

    print(f"{prefix} check_office_pdf_names: {len(all_findings)} finding(s) across {len(targets)} file(s).")
    if args.warn_only and not args.strict:
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
