#!/usr/bin/env python3
"""
pack_leak_scan.py - read-only publish hygiene gate for lesson exports.

Finds build artefacts that must never reach a public PDF, Word file, slide
deck or web lesson:

  BRACKET_PLACEHOLDER   [SYS], [AWARD], [QUAL] anonymisation tokens
                        (chemistry such as [H+] or [NaCl] is ignored)
  CELL_LOCATOR_LEAK     scheme-of-work spreadsheet locators: "Weekly line C44",
                        "xlsx;", "LAUNCH Weekly - Autumn B44", "B44 Aut2·W6",
                        "; C44 above", "Sheet!C44"
  BUILD_PATH_LEAK       git revisions and authoring-tool paths
                        ("revision c4ca8ff...", "_authoring/", "_toolchain/")
  BLANK_VERSION_HEADER  "Version ______" or a bare "Version" after the
                        "Made from the web lesson" line
  BLANK_TEMPLATE_SLOT   an unfilled slot such as "record E for — against"
  PUPIL_MARKING_CODE    "(//)", "(VF)", "(NS(+))" printed on a pupil sheet
                        (tier packs, word pages, organisers, pupil resources)
  GIT_COMMIT_SHA        a raw 40-character commit hash
  GLUED_PATHWAY_HEADER  text glued onto a pathway badge ("I canBUILD.")
  STAFF_TIMETABLE_SLOT  an exact school clock slot ("Wednesday 10:00-10:40")
  STAFF_COVER_NAME      a personal first name in a cover folder or file name
  DUPLICATE_TERM_FOLDER (WARN) one half-term split across sibling folders
  TEMPLATE_SLOT_TOKEN   (WARN) an unfilled slot key in visible text
                        ("ORG_SLOT", "PRACTITIONER_SLOT", "EVENT_SLOT"); keys
                        inside <script> config are not visible and not flagged

Optional (--check-school-pathway, WARN only): the school pathway words BUILD,
GROW and LAUNCH in a public web lesson's visible text. The public words are
BASE, TRACK and SUMMIT; those are never flagged.

Merged from the two read-only checkers Matt supplied on 29 Nov 2026: same
extractors and self-test, plus slide decks, the extra leak families above,
and the pathway rule turned the right way round.

Dependencies: Python 3.9+ standard library + pypdf + python-docx
(+ python-pptx for .pptx). Zero file writes, zero network calls.

Usage:
  python3 tools/export_clean/pack_leak_scan.py Science/Build/Autumn_2_2026-27
  python3 tools/export_clean/pack_leak_scan.py FILE ... --include-html --counts-only
  python3 tools/export_clean/pack_leak_scan.py --list paths.txt --include-html
  python3 tools/export_clean/pack_leak_scan.py --selftest --verbose
Exit code 1 when any ERROR is found, so it works as a gate.
"""

from __future__ import annotations

import argparse
import csv
import dataclasses
import hashlib
import html.parser
import io
import json
import os
import re
import sys
import tempfile
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Set, Tuple

try:
    import pypdf
except ImportError:
    pypdf = None  # type: ignore[assignment]

try:
    import docx
except ImportError:
    docx = None  # type: ignore[assignment]

try:
    import pptx
except ImportError:
    pptx = None  # type: ignore[assignment]

SKIP_DIRS: Set[str] = {
    ".git", ".github", "__pycache__", "node_modules", ".venv", "venv",
    "tools", "docs", "reports",
}

W_NS = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
WHITESPACE_RE = re.compile(r"[ \t]+")

BRACKET_PLACEHOLDER_RE = re.compile(r"\[(?:SYS|AWARD|QUAL)\]", re.IGNORECASE)

CELL_LOCATOR_RE = re.compile(
    r"""
    \b(?i:Weekly\s+line)\s+[A-Z]{1,3}\d{1,4}\b
    | \b(?i:xlsx)\s*;
    | \b(?:BUILD|GROW|LAUNCH|BASE|TRACK|SUMMIT)(?:\s+W)?\s+(?i:Weekly)\s*[-–—]\s*(?i:Autumn|Spring|Summer)\s+[A-Z]{1,3}\d{1,4}\b
    | \b[A-Z]{1,3}\d{1,4}[ \t]+(?i:Aut|Spr|Sum)[12]?[ \t]*[·•.\-][ \t]*W\d{1,2}\b
    | ;[ \t]*[A-Z]{1,3}\d{1,4}[ \t]+(?i:above)\b
    | (?:\([ \t]*(?i:see)[ \t]+|\b(?i:SoW)[ \t]+(?i:cell|row|line)[ \t]+)[A-Z]{1,3}\d{1,4}\b
    | '[^'\n]{0,40}(?i:Weekly|Timetable|SoW)[^'\n]{0,40}'![A-Z]{1,3}\d{1,4}\b
    | \[[^\]\n]{0,30}(?i:Weekly|Timetable|SoW)[^\]\n]{0,30}\]![A-Z]{1,3}\d{1,4}\b
    | (?i:Weekly)[ \t]*-[ \t]*(?i:Autumn|Spring|Summer)'?![A-Z]{1,3}\d{1,4}\b
    """,
    re.VERBOSE,
)

BUILD_PATH_RE = re.compile(r"\brevision\s+[0-9a-f]{12,40}\b|\b_authoring/|\b_toolchain/")

BLANK_VERSION_RE = re.compile(
    r"""
    \bVersion[ \t]*:?[ \t]*(?:_{2,}|—{2,}|-{3,}|\.{4,})
    | (?i:Made\s+from\s+the\s+web\s+lesson)[ \t]+[A-Za-z0-9_-]+(?:[ \t]*[.·•|][ \t]*|[ \t]+)(?i:Version)[ \t]*:?[ \t]*(?=$|[\r\n]|(?i:Date|Name|Class|Page)\b)
    """,
    re.VERBOSE,
)

BLANK_SLOT_RE = re.compile(r"\b(?:for|of|to)\s+[—–]\s+(?:against|for|and)\b")

PUPIL_CODE_RE = re.compile(r"\((?://|VF|NS\(\+\))\)")
PUPIL_FILE_RE = re.compile(r"(Tier_Pack|Word_Page|Knowledge_Organiser|Pupil_Resources)[^/]*\.(pdf|docx)$")

SCHOOL_PATHWAY_RE = re.compile(r"\b(?:BUILD|GROW|LAUNCH)\b")

# Merged from the publish hygiene gate Matt supplied on 29 Nov 2026.
GIT_SHA_RE = re.compile(r"(?<![0-9a-fA-F])[0-9a-f]{40}(?![0-9a-fA-F])")
GLUED_PATHWAY_RE = re.compile(
    r"\b[A-Za-z]*[a-z](?:BUILD|GROW|LAUNCH|BASE|TRACK|SUMMIT)\b"
    r"|\b(?:BUILD|GROW|LAUNCH|BASE|TRACK|SUMMIT)(?:BUILD|GROW|LAUNCH|BASE|TRACK|SUMMIT)+\b")
TIMETABLE_SLOT_RE = re.compile(
    r"\b(?:Monday|Tuesday|Wednesday|Thursday|Friday|Mon|Tue|Tues|Wed|Thu|Thur|Thurs|Fri)\b"
    r"[\s,·•(:\-]{1,6}(?:[01]?\d|2[0-3]):[0-5]\d[ \t]*[–—\-][ \t]*(?:[01]?\d|2[0-3]):[0-5]\d\b",
    re.IGNORECASE)
UNCONFIRMED_RE = re.compile(r"\((?:unit|code|level|credit)s? unconfirmed\)", re.IGNORECASE)
PERIOD_SLOT_RE = re.compile(r"\bP[1-7]\b[\s,·•(:\-]{1,6}(?:[01]?\d|2[0-3]):[0-5]\d[ \t]*[–—\-][ \t]*(?:[01]?\d|2[0-3]):[0-5]\d\b")
# A personal first name in a cover folder or file name, e.g. "Alex_Cover_Autumn1".
STAFF_COVER_SEGMENT_RE = re.compile(r"^(?:(?:Mr|Mrs|Ms|Miss|Dr)[_ .-]+)?([A-Z][a-z]{2,18})[_ -]+Cover(?:[_ .-]|$)")
GENERIC_COVER_WORDS: Set[str] = {
    "teacher", "staff", "supply", "emergency", "general", "lesson", "science", "humanities",
    "art", "geography", "history", "maths", "english", "lifeskills", "vocational", "primary",
    "pshe", "rshe", "rse", "careers", "computing", "ict", "food", "pack", "print", "front",
    "back", "book", "sheet", "plan", "autumn", "spring", "summer", "winter", "term", "week",
    "daily", "weekly", "class", "group", "form", "tutor", "build", "grow", "launch", "base",
    "track", "summit", "cover", "and"}
TERM_DIR_RE = re.compile(r"^(Autumn|Spring|Summer)[ _-]?([12])(?:[ _-]?W0?(\d{1,2}))?(?:[ _-]?\d{4}(?:-\d{2})?)?$",
                         re.IGNORECASE)


@dataclasses.dataclass
class FindingGroup:
    severity: str
    code: str
    rel_file: str
    matched_text: str
    sample_snippet: str
    locations: List[str] = dataclasses.field(default_factory=list)

    @property
    def occurrences(self) -> int:
        return len(self.locations)

    def compact_locations(self, max_shown: int = 4) -> str:
        if len(self.locations) <= max_shown:
            return ", ".join(self.locations)
        head = ", ".join(self.locations[:max_shown])
        return f"{head} (+{len(self.locations) - max_shown} more)"


@dataclasses.dataclass
class FileScanResult:
    rel_file: str
    byte_size: int
    sha256: str
    findings: List[FindingGroup]


def _make_snippet(text: str, start: int, end: int, radius: int = 36) -> str:
    lo = max(0, start - radius)
    hi = min(len(text), end + radius)
    raw = text[lo:hi].replace("\r", " ").replace("\n", " ")
    compact = WHITESPACE_RE.sub(" ", raw).strip()
    return f"{'...' if lo > 0 else ''}{compact}{'...' if hi < len(text) else ''}"


SLOT_TOKEN_RE = re.compile(r"\b[A-Z][A-Z0-9]*(?:_[A-Z0-9]+)*_SLOT\b")


def scan_text_segments(rel_file: str, segments: Iterable[Tuple[str, str]],
                       check_school_pathway: bool = False) -> List[FindingGroup]:
    grouped: Dict[Tuple[str, str], FindingGroup] = {}
    rules: List[Tuple[str, str, re.Pattern[str]]] = [
        ("ERROR", "BRACKET_PLACEHOLDER", BRACKET_PLACEHOLDER_RE),
        ("ERROR", "CELL_LOCATOR_LEAK", CELL_LOCATOR_RE),
        ("ERROR", "BUILD_PATH_LEAK", BUILD_PATH_RE),
        ("ERROR", "BLANK_VERSION_HEADER", BLANK_VERSION_RE),
        ("ERROR", "BLANK_TEMPLATE_SLOT", BLANK_SLOT_RE),
    ]
    # In a web page the badge and the text beside it are separate elements, so
    # the extracted text runs together even when the page looks right: WARN there.
    rules.append(("WARN" if rel_file.endswith(".html") else "ERROR", "GLUED_PATHWAY_HEADER", GLUED_PATHWAY_RE))
    rules.append(("ERROR", "DRAFT_QA_STATUS", UNCONFIRMED_RE))
    rules.append(("ERROR", "STAFF_PERIOD_SLOT", PERIOD_SLOT_RE))
    rules.append(("ERROR", "STAFF_TIMETABLE_SLOT", TIMETABLE_SLOT_RE))
    rules.append(("ERROR", "GIT_COMMIT_SHA", GIT_SHA_RE))
    rules.append(("WARN", "TEMPLATE_SLOT_TOKEN", SLOT_TOKEN_RE))
    if PUPIL_FILE_RE.search(rel_file):
        rules.append(("ERROR", "PUPIL_MARKING_CODE", PUPIL_CODE_RE))
    if check_school_pathway and rel_file.endswith(".html"):
        rules.append(("WARN", "SCHOOL_PATHWAY_WORD", SCHOOL_PATHWAY_RE))
    for location, text in segments:
        if not text:
            continue
        for severity, code, pattern in rules:
            for match in pattern.finditer(text):
                matched = WHITESPACE_RE.sub(" ", match.group(0).strip())
                key = (code, matched)
                if key not in grouped:
                    grouped[key] = FindingGroup(severity, code, rel_file, matched,
                                                _make_snippet(text, match.start(), match.end()),
                                                [location])
                elif location not in grouped[key].locations:
                    grouped[key].locations.append(location)
    return list(grouped.values())


# ============================================================================
# READ-ONLY EXTRACTORS
# ============================================================================
def extract_pdf_segments(raw_bytes: bytes) -> List[Tuple[str, str]]:
    if pypdf is None:
        raise RuntimeError("Missing 'pypdf'. Install via: pip install pypdf")
    reader = pypdf.PdfReader(io.BytesIO(raw_bytes))
    if reader.is_encrypted:
        reader.decrypt("")
    segments = [(f"page {n}", page.extract_text() or "") for n, page in enumerate(reader.pages, start=1)]
    meta = reader.metadata or {}
    if meta.get("/Title"):
        segments.append(("pdf title", str(meta.get("/Title"))))
    return segments


def _extract_docx_tables(tables: Sequence[Any], prefix: str, seen_tcs: Set[Any],
                         out: List[Tuple[str, str]]) -> None:
    for t_idx, table in enumerate(tables, start=1):
        for r_idx, row in enumerate(table.rows, start=1):
            for c_idx, cell in enumerate(row.cells, start=1):
                tc = cell._tc
                if tc in seen_tcs:
                    continue
                seen_tcs.add(tc)
                lines = [p.text for p in cell.paragraphs if p.text and p.text.strip()]
                if lines:
                    out.append((f"{prefix}table {t_idx} r{r_idx}c{c_idx}", "\n".join(lines)))
                if cell.tables:
                    _extract_docx_tables(cell.tables, f"{prefix}table {t_idx}.", seen_tcs, out)


def extract_docx_segments(raw_bytes: bytes) -> List[Tuple[str, str]]:
    if docx is None:
        raise RuntimeError("Missing 'python-docx'. Install via: pip install python-docx")
    document = docx.Document(io.BytesIO(raw_bytes))
    segments: List[Tuple[str, str]] = []
    seen_tcs: Set[Any] = set()
    seen_hf: Set[Any] = set()
    hf_attrs = (("header", "header"), ("first_page_header", "first-header"),
                ("even_page_header", "even-header"), ("footer", "footer"),
                ("first_page_footer", "first-footer"), ("even_page_footer", "even-footer"))
    for s_idx, section in enumerate(document.sections, start=1):
        for attr, label in hf_attrs:
            hf = getattr(section, attr, None)
            if hf is None or hf._element in seen_hf:
                continue
            seen_hf.add(hf._element)
            paras = [p.text for p in hf.paragraphs if p.text and p.text.strip()]
            if paras:
                segments.append((f"sec {s_idx} {label}", "\n".join(paras)))
            if hf.tables:
                _extract_docx_tables(hf.tables, f"sec {s_idx} {label} ", seen_tcs, segments)
    for p_idx, para in enumerate(document.paragraphs, start=1):
        if para.text and para.text.strip():
            segments.append((f"para {p_idx}", para.text))
    _extract_docx_tables(document.tables, "", seen_tcs, segments)
    body = document.element.body
    if body is not None:
        for tb_idx, txbx in enumerate(body.iter(f"{W_NS}txbxContent"), start=1):
            lines = []
            for p_el in txbx.iter(f"{W_NS}p"):
                line = "".join(t.text or "" for t in p_el.iter(f"{W_NS}t")).strip()
                if line:
                    lines.append(line)
            if lines:
                segments.append((f"textbox {tb_idx}", "\n".join(lines)))
    return segments


def extract_pptx_segments(raw_bytes: bytes) -> List[Tuple[str, str]]:
    if pptx is None:
        raise RuntimeError("Missing 'python-pptx'. Install via: pip install python-pptx")
    prs = pptx.Presentation(io.BytesIO(raw_bytes))
    segments: List[Tuple[str, str]] = []
    for n, slide in enumerate(prs.slides, start=1):
        texts = []
        for shape in slide.shapes:
            if shape.has_text_frame:
                texts.append(shape.text_frame.text)
        segments.append((f"slide {n}", "\n".join(texts)))
        if slide.has_notes_slide:
            segments.append((f"notes {n}", slide.notes_slide.notes_text_frame.text))
    return segments


class _HTMLTextExtractor(html.parser.HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.chunks: List[str] = []
        self._skip = False

    def handle_starttag(self, tag, attrs):
        if tag.lower() in ("script", "style"):
            self._skip = True

    def handle_endtag(self, tag):
        t = tag.lower()
        if t in ("script", "style"):
            self._skip = False
        elif t in ("p", "div", "li", "tr", "h1", "h2", "h3", "h4", "header", "footer", "section"):
            self.chunks.append("\n")

    def handle_data(self, data):
        if not self._skip:
            self.chunks.append(data)


def extract_html_segments(raw_bytes: bytes) -> List[Tuple[str, str]]:
    parser = _HTMLTextExtractor()
    parser.feed(raw_bytes.decode("utf-8", errors="replace"))
    return [("html-body", "".join(parser.chunks))]


OFFLINE_RE = re.compile(r"\beval\s*\(|\bnew\s+Function\s*\(|\bfetch\s*\(\s*['\"`]https?://"
                        r"|<iframe\b[^>]*\bsrc=['\"]https?://")
SIZE_BUDGET = {".html": 1_000_000, ".pdf": 3_000_000, ".pptx": 3_000_000, ".docx": 2_000_000}


def _file_level_warnings(rel_label: str, raw: bytes, ext: str) -> List[FindingGroup]:
    out: List[FindingGroup] = []
    budget = SIZE_BUDGET.get(ext)
    if budget and len(raw) > budget:
        out.append(FindingGroup("WARN", "SIZE_BUDGET", rel_label, f"{len(raw)} B",
                                f"over the {budget} B budget for {ext}", ["file"]))
    if ext == ".html":
        m = OFFLINE_RE.search(raw.decode("utf-8", errors="replace"))
        if m:
            out.append(FindingGroup("WARN", "OFFLINE_PURITY", rel_label, m.group(0),
                                    "single-file lessons should not eval, build functions or fetch remote code",
                                    ["file"]))
    return out


def scan_single_file(file_path: Path, rel_label: str,
                     check_school_pathway: bool = False) -> FileScanResult:
    raw = file_path.read_bytes()
    sha256 = hashlib.sha256(raw).hexdigest()
    ext = file_path.suffix.lower()
    extra = _file_level_warnings(rel_label, raw, ext)
    try:
        if ext == ".pdf":
            segments = extract_pdf_segments(raw)
        elif ext == ".docx":
            segments = extract_docx_segments(raw)
        elif ext == ".pptx":
            segments = extract_pptx_segments(raw)
        elif ext == ".html":
            segments = extract_html_segments(raw)
        else:
            segments = []
    except Exception as exc:
        return FileScanResult(rel_label, len(raw), sha256, [FindingGroup(
            "ERROR", "FILE_READ_ERROR", rel_label, ext, f"Could not parse {ext} file: {exc}", ["file"])])
    return FileScanResult(rel_label, len(raw), sha256,
                          scan_text_segments(rel_label, segments, check_school_pathway) + extra)


def iter_target_files(targets: Sequence[Path], allowed_exts: Set[str]) -> Iterable[Tuple[Path, str]]:
    for target in targets:
        resolved = target.resolve()
        if resolved.is_file():
            if resolved.suffix.lower() in allowed_exts and not resolved.name.startswith("~$"):
                yield resolved, target.as_posix()
            continue
        if not resolved.is_dir():
            continue
        for cur_root, dirnames, filenames in os.walk(resolved, topdown=True):
            dirnames[:] = sorted(d for d in dirnames if not d.startswith(".") and d.lower() not in SKIP_DIRS)
            for fname in sorted(filenames):
                if fname.startswith((".", "~$")):
                    continue
                fpath = Path(cur_root) / fname
                if fpath.suffix.lower() in allowed_exts:
                    rel = fpath.relative_to(resolved).as_posix()
                    yield fpath, (f"{target.as_posix().rstrip('/')}/{rel}" if len(targets) > 1 else rel)


def scan_paths(paths: Sequence[Path]) -> List[FindingGroup]:
    """Folder and file NAME checks: personal cover names and split term folders."""
    out: List[FindingGroup] = []
    seen_dirs: Set[Path] = set()
    for target in paths:
        base = target.resolve()
        walk = [base] if base.is_dir() else [base.parent]
        for root in walk:
            for cur, dirnames, filenames in os.walk(root):
                dirnames[:] = sorted(d for d in dirnames if not d.startswith(".") and d.lower() not in SKIP_DIRS)
                cur_p = Path(cur)
                if cur_p in seen_dirs:
                    continue
                seen_dirs.add(cur_p)
                for name in list(dirnames) + filenames:
                    m = STAFF_COVER_SEGMENT_RE.match(name)
                    if m and m.group(1).lower() not in GENERIC_COVER_WORDS:
                        out.append(FindingGroup("ERROR", "STAFF_COVER_NAME", str(cur_p / name), m.group(0),
                                                "a personal name in a public folder or file name", ["path"]))
                terms: Dict[Tuple[str, str], List[str]] = {}
                for d in dirnames:
                    tm = TERM_DIR_RE.match(d)
                    if tm:
                        terms.setdefault((tm.group(1).lower(), tm.group(2)), []).append(d)
                for (term, half), names in terms.items():
                    if len(names) > 1:
                        out.append(FindingGroup("WARN", "DUPLICATE_TERM_FOLDER", str(cur_p), " + ".join(sorted(names)),
                                                f"{term.title()} {half} is split across {len(names)} sibling folders",
                                                ["path"]))
                if base.is_file():
                    break
    return out


# ============================================================================
# SELF-TEST
# ============================================================================
def _pdf_escape(line: str) -> bytes:
    enc = line.encode("cp1252", errors="replace")
    return enc.replace(b"\\", b"\\\\").replace(b"(", b"\\(").replace(b")", b"\\)")


def _build_minimal_pdf(pages_lines: Sequence[Sequence[str]]) -> bytes:
    page_count = len(pages_lines)
    total_objs = 4 + 2 * page_count
    kids = " ".join(f"{4 + 2 * i} 0 R" for i in range(page_count))
    bodies: Dict[int, bytes] = {
        1: b"<< /Type /Catalog /Pages 2 0 R >>",
        2: f"<< /Type /Pages /Kids [ {kids} ] /Count {page_count} >>".encode("ascii"),
        3: b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>",
    }
    for idx, lines in enumerate(pages_lines):
        ops: List[bytes] = [b"BT", b"/F1 11 Tf", b"50 790 Td"]
        for i, line in enumerate(lines):
            if i:
                ops.append(b"0 -18 Td")
            ops.append(b"(" + _pdf_escape(line) + b") Tj")
        ops.append(b"ET")
        data = b"\n".join(ops)
        bodies[4 + 2 * idx] = (f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] "
                               f"/Resources << /Font << /F1 3 0 R >> >> /Contents {5 + 2 * idx} 0 R >>").encode("ascii")
        bodies[5 + 2 * idx] = f"<< /Length {len(data)} >>\nstream\n".encode("ascii") + data + b"\nendstream"
    chunks: List[bytes] = [b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n"]
    offsets: Dict[int, int] = {}
    pos = len(chunks[0])
    for oid in range(1, total_objs):
        offsets[oid] = pos
        block = f"{oid} 0 obj\n".encode("ascii") + bodies[oid] + b"\nendobj\n"
        chunks.append(block)
        pos += len(block)
    chunks.append(f"xref\n0 {total_objs}\n".encode("ascii"))
    chunks.append(b"0000000000 65535 f \n")
    for oid in range(1, total_objs):
        chunks.append(f"{offsets[oid]:010d} 00000 n \n".encode("ascii"))
    chunks.append(f"trailer\n<< /Size {total_objs} /Root 1 0 R >>\nstartxref\n{pos}\n%%EOF\n".encode("ascii"))
    return b"".join(chunks)


def run_selftests(verbose: bool = False) -> int:
    missing = [n for n, m in (("pypdf", pypdf), ("python-docx", docx)) if m is None]
    if missing:
        print(f"[ERROR] Missing required package(s) for selftest: {', '.join(missing)}", file=sys.stderr)
        return 2
    tests_run = 0
    failures: List[str] = []

    def check(name: str, cond: bool, detail: str = "") -> None:
        nonlocal tests_run
        tests_run += 1
        if not cond:
            failures.append(f"FAIL: {name}" + (f" - {detail}" if detail else ""))
        elif verbose:
            print(f"  ok: {name}")

    with tempfile.TemporaryDirectory() as tmpdir:
        root = Path(tmpdir)
        leaky_pdf = root / "SCI_LAUNCH_A2_W06_L1_Staff_Answers.pdf"
        leaky_pdf.write_bytes(_build_minimal_pdf([
            ["Made from the web lesson SCI-LAUNCH-A2-W06. Version ______",
             "E requires an observable curriculum action on [SYS].",
             "Source evidence mapping remains [AWARD] [QUAL]; no unit claimed."],
            ["Made from the web lesson SCI-LAUNCH-A2-W06. Version",
             "Date __________",
             "xlsx; LAUNCH Weekly - Autumn B44 Aut2·W6; C44 above.",
             "revision c4ca8ffab98e6186a9ef2fed3921644b177f0d6d. Workbook: _authoring/x.xlsx",
             "At check-out, record E for — against the pupil's target."],
        ]))
        leaky_docx = root / "SCI_BUILD_A2_W06_L1_Plan.docx"
        d = docx.Document()
        ht = d.sections[0].header.add_table(rows=1, cols=2, width=docx.shared.Inches(6))
        ht.cell(0, 0).text = "SCI-BUILD-A2-W06"
        ht.cell(0, 1).text = "Made from the web lesson SCI-BUILD-A2-W06. Version ______"
        d.add_paragraph("Weekly line C44: Plan and carry out a simple fair test on rocks.")
        bt = d.add_table(rows=1, cols=2)
        c0, c1 = bt.cell(0, 0), bt.cell(0, 1)
        c0.merge(c1)
        c0.text = "Record valid spoken or written evidence on [SYS]."
        d.save(str(leaky_docx))
        pupil_pdf = root / "SCI_BUILD_A2_W06_L1_Tier_Pack_Standard.pdf"
        pupil_pdf.write_bytes(_build_minimal_pdf([["Hear feedback (VF) and one next step. Edit one part (//)."]]))
        staff_pdf = root / "SCI_BUILD_A2_W06_L1_TA_Brief.pdf"
        staff_pdf.write_bytes(_build_minimal_pdf([["Staff: give a verbal comment (VF) and invite a self-edit (//)."]]))
        clean_pdf = root / "SCI_GROW_A2_W06_Clean.pdf"
        clean_pdf.write_bytes(_build_minimal_pdf([[
            "Made from the web lesson SCI-GROW-A2-W06. Version 1.2",
            "Compare [H+] and [OH-] ion concentrations in aqueous [NaCl].",
            "Record ramp runs (27 cm and 29 cm) on A4 paper in Lesson L1 Period P2.",
            "Vitamin B12 and Carbon C14 are not spreadsheet cells.",
            "Pathways: BASE, TRACK and SUMMIT.",
        ]]))
        clean_docx = root / "HUM_LAUNCH_A2_W05_Clean.docx"
        dc = docx.Document()
        dc.sections[0].header.paragraphs[0].text = "Made from the web lesson HUM-LAUNCH-A2-W05. Version 2026-27"
        dc.add_paragraph("Save your fieldwork table as traffic_count.xlsx and plot a bar graph on A4.")
        dc.save(str(clean_docx))
        public_html = root / "SCI_BUILD_A2_W06.html"
        public_html.write_text("<html><body><p>Science · BASE · Week 6</p><p>Science · BUILD · Week 6</p></body></html>")
        slots = root / "ART_BUILD_A2_W06_P1.html"
        slots.write_text("<html><body><p>Invite ORG_SLOT and PRACTITIONER_SLOT to EVENT_SLOT.</p>"
                         "<script>var cfg={ORG_SLOT:'', EVENT_SLOT:''};</script></body></html>")
        glued = root / "VOC_BUILD_A2_W06_Glued.pdf"
        traces = root / "Kitchen_Handover.html"
        traces.write_text("<html><body><p>Trace: 'LAUNCH Weekly - Autumn'!C51.</p><p>[Sample Timetable]!E9</p>"
                          "<p>Enterprise unit (unit unconfirmed)</p><p>P4, 10:00-10:40</p>"
                          "<script>eval('1')</script></body></html>")
        glued.write_bytes(_build_minimal_pdf([["Today I canBUILD.", "Wednesday 10:00-10:40",
                                                "Lesson runs 40 minutes; BASE - TRACK - SUMMIT."]]))
        (root / "Alex_Cover_Autumn1_W3-W7").mkdir()
        (root / "Teacher_and_Cover_Plan.pdf").write_bytes(_build_minimal_pdf([["Plan"]]))
        (root / "Science" / "Autumn_2_2026-27").mkdir(parents=True)
        (root / "Science" / "Autumn2_W7_2026-27").mkdir(parents=True)
        tools_dir = root / "tools"
        tools_dir.mkdir()
        (tools_dir / "internal_note.pdf").write_bytes(_build_minimal_pdf([["[SYS] Weekly line C44 Version ______"]]))

        tracked = [p for p in root.rglob("*") if p.is_file()]
        before = {p: (hashlib.sha256(p.read_bytes()).hexdigest(), os.stat(p).st_mtime_ns) for p in tracked}
        results = [scan_single_file(f, r) for f, r in iter_target_files([root], {".pdf", ".docx"})]
        html_res = scan_single_file(public_html, public_html.name, check_school_pathway=True)
        glued_res = scan_single_file(glued, glued.name)
        trace_res = scan_single_file(traces, traces.name)
        slot_res = scan_single_file(slots, slots.name)
        path_res = scan_paths([root])
        after = {p: (hashlib.sha256(p.read_bytes()).hexdigest(), os.stat(p).st_mtime_ns) for p in tracked}

        check("strictly_read_only", before == after)
        check("skipped_tools_directory", len(results) == 8 and not any("internal_note" in r.rel_file for r in results), f"scanned {[r.rel_file for r in results]}")
        by = {r.rel_file: r for r in results}
        pr = by["SCI_LAUNCH_A2_W06_L1_Staff_Answers.pdf"]
        codes = {f.code for f in pr.findings}
        check("pdf_catches_all_leak_families",
              codes == {"BRACKET_PLACEHOLDER", "CELL_LOCATOR_LEAK", "BLANK_VERSION_HEADER",
                        "BUILD_PATH_LEAK", "BLANK_TEMPLATE_SLOT", "GIT_COMMIT_SHA"}, str(codes))
        check("pdf_catches_sys_award_qual", {"[SYS]", "[AWARD]", "[QUAL]"} <= {f.matched_text for f in pr.findings})
        check("pdf_catches_vector_blank_version_on_page_2",
              any(f.code == "BLANK_VERSION_HEADER" and "page 2" in f.locations for f in pr.findings))
        dr = by["SCI_BUILD_A2_W06_L1_Plan.docx"]
        check("docx_catches_header_table_c44_and_sys",
              {f.code for f in dr.findings} == {"BRACKET_PLACEHOLDER", "CELL_LOCATOR_LEAK", "BLANK_VERSION_HEADER"},
              str(dr.findings))
        sg = next((f for f in dr.findings if f.matched_text == "[SYS]"), None)
        check("docx_merged_cell_deduplicated", sg is not None and sg.occurrences == 1, str(sg))
        check("pupil_sheet_marking_codes_flagged",
              {f.code for f in by["SCI_BUILD_A2_W06_L1_Tier_Pack_Standard.pdf"].findings} == {"PUPIL_MARKING_CODE"})
        check("staff_sheet_marking_codes_allowed", not by["SCI_BUILD_A2_W06_L1_TA_Brief.pdf"].findings,
              str(by["SCI_BUILD_A2_W06_L1_TA_Brief.pdf"].findings))
        check("clean_science_pdf_zero_false_positives", not by["SCI_GROW_A2_W06_Clean.pdf"].findings,
              str(by["SCI_GROW_A2_W06_Clean.pdf"].findings))
        check("clean_humanities_xlsx_docx_zero_false_positives", not by["HUM_LAUNCH_A2_W05_Clean.docx"].findings,
              str(by["HUM_LAUNCH_A2_W05_Clean.docx"].findings))
        check("public_words_never_flagged_school_word_warned",
              [f.matched_text for f in html_res.findings] == ["BUILD"], str(html_res.findings))

        check("glued_badge_and_clock_slot_flagged",
              {f.code for f in glued_res.findings} == {"GLUED_PATHWAY_HEADER", "STAFF_TIMETABLE_SLOT"},
              str(glued_res.findings))
        check("sheet_traces_unconfirmed_period_and_eval_flagged",
              {f.code for f in trace_res.findings} == {"CELL_LOCATOR_LEAK", "DRAFT_QA_STATUS",
                                                        "STAFF_PERIOD_SLOT", "OFFLINE_PURITY"},
              str(trace_res.findings))
        check("visible_slot_tokens_warned_script_config_not",
              sorted((f.severity, f.matched_text, f.occurrences) for f in slot_res.findings)
              == [("WARN", "EVENT_SLOT", 1), ("WARN", "ORG_SLOT", 1), ("WARN", "PRACTITIONER_SLOT", 1)],
              str(slot_res.findings))
        check("personal_cover_folder_flagged_generic_cover_plan_not",
              [f.matched_text for f in path_res if f.code == "STAFF_COVER_NAME"] == ["Alex_Cover_"],
              str(path_res))
        check("split_term_folders_flagged",
              any(f.code == "DUPLICATE_TERM_FOLDER" for f in path_res), str(path_res))

    if failures:
        for line in failures:
            print(line, file=sys.stderr)
        print(f"SELFTEST FAILED ({len(failures)}/{tests_run} failed)", file=sys.stderr)
        return 1
    print(f"SELFTEST PASS ({tests_run}/{tests_run} checks ok)")
    return 0


# ============================================================================
# CLI
# ============================================================================
def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="pack_leak_scan.py", description=__doc__.split("\n\n")[0])
    p.add_argument("paths", nargs="*", type=Path)
    p.add_argument("--list", type=Path, help="file with one path per line to scan")
    p.add_argument("--include-html", action="store_true")
    p.add_argument("--check-school-pathway", action="store_true",
                   help="WARN on BUILD/GROW/LAUNCH in web lesson text (public words are never flagged)")
    p.add_argument("--no-path-checks", action="store_true", help="skip folder/file name checks")
    p.add_argument("--counts-only", action="store_true")
    p.add_argument("--json", action="store_true", dest="json_out")
    p.add_argument("--csv", action="store_true", dest="csv_out")
    p.add_argument("--selftest", action="store_true")
    p.add_argument("--verbose", action="store_true")
    return p


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    if args.selftest:
        return run_selftests(verbose=args.verbose)
    paths = list(args.paths)
    if args.list:
        paths += [Path(l.strip()) for l in args.list.read_text().splitlines() if l.strip()]
    if not paths:
        print("Provide at least one folder or file path, --list, or --selftest.", file=sys.stderr)
        return 2
    for t in paths:
        if not t.exists():
            print(f"[ERROR] Path not found: {t}", file=sys.stderr)
            return 2
    exts = {".pdf", ".docx", ".pptx"}
    if args.include_html:
        exts.add(".html")
    results = [scan_single_file(f, r, args.check_school_pathway) for f, r in iter_target_files(paths, exts)]
    path_findings = scan_paths(paths) if not args.no_path_checks else []
    findings = [f for r in results for f in r.findings] + path_findings
    errors = sum(1 for f in findings if f.severity == "ERROR")
    warns = sum(1 for f in findings if f.severity == "WARN")
    by_code: Dict[str, int] = {}
    for f in findings:
        by_code[f.code] = by_code.get(f.code, 0) + f.occurrences
    if args.json_out:
        print(json.dumps({"scanned_files": len(results), "error_groups": errors, "warn_groups": warns,
                          "counts_by_code": by_code,
                          "files": [{"file": r.rel_file, "sha256": r.sha256,
                                     "findings": [dataclasses.asdict(f) for f in r.findings]}
                                    for r in results if r.findings]}, indent=2, ensure_ascii=False))
        return 1 if errors else 0
    if args.csv_out:
        w = csv.writer(sys.stdout, lineterminator="\n")
        w.writerow(["severity", "code", "file", "occurrences", "locations", "matched_text", "snippet"])
        for r in results:
            for f in r.findings:
                w.writerow([f.severity, f.code, f.rel_file, f.occurrences, "; ".join(f.locations),
                            f.matched_text, f.sample_snippet])
        return 1 if errors else 0
    status = "PASS" if not errors and not warns else ("FAIL" if errors else "WARN")
    summary = "  ".join(f"{k}={v}" for k, v in sorted(by_code.items())) or "clean"
    print(f"[{status}] scanned={len(results)}  flagged_files={sum(1 for r in results if r.findings)}  "
          f"errors={errors}  warnings={warns}  ({summary})")
    if not args.counts_only:
        for f in path_findings:
            print(f"\n  {f.rel_file}\n    - [{f.severity}] {f.code} {f.matched_text!r} -> {f.sample_snippet}")
        for r in results:
            if r.findings:
                print(f"\n  {r.rel_file} ({r.byte_size} B, sha256={r.sha256[:12]}...)")
                for f in r.findings:
                    print(f"    - [{f.severity}] {f.code} [{f.compact_locations()}] {f.matched_text!r} -> {f.sample_snippet}")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
