#!/usr/bin/env python3
"""
adaptive_teaching_lint.py — Read-only stdlib-only adaptive-teaching linter
for madebymatt.uk HTML and DOCX lessons, Spine Sheets, and TA Briefs.

Standard library only (Python 3.9+): inspects .docx via zipfile + ElementTree.
Zero file writes, zero network calls.

Audits 4 classroom adaptive-teaching standards:
  1. arrival   : Attendance-safe Arrival anchors (clues/data/spec on screen;
                 zero cold-memory threats that lock out absent pupils).
  2. hinge     : Diagnostic Hinge Checks (pollable 1-3 finger / A-B-C choices
                 mapped to misconceptions; blocks 'Does everyone understand?').
  3. remodel   : Re-Model Pivots & WS -> I Fading (90s visual counter-example +
                 re-poll + temporary scaffolds that start hidden and fade to I).
  4. ta_ladder : Least-Help-First 4-Rung TA Ladders (1. Silent Spec -> 2. Locate
                 Cue VF -> 3. Parallel Scrap Model WS->I -> 4. Modality Switch;
                 blocks Velcro-TA over-prompting wording).

Usage:
  python3 adaptive_teaching_lint.py --selftest --verbose
  python3 adaptive_teaching_lint.py Lessons/Science --counts-only
  python3 adaptive_teaching_lint.py Lessons/Science --checks arrival,hinge
  python3 adaptive_teaching_lint.py Lessons --csv > adaptive_audit.csv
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
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Set, Tuple

SKIP_DIRS: Set[str] = {
    ".git",
    ".github",
    "__pycache__",
    "node_modules",
    ".venv",
    "venv",
    "tools",
    "docs",
    "reports",
}

SKIP_COMPANION_HINTS: Tuple[str, ...] = (
    "staff_answers",
    "word_page",
    "knowledge_organiser",
    "review_record",
    "start_here",
    "index",
    "harness",
    # Lesson companions (v17 ruling 14 Dec 2026): the give-out cards and staff sheet
    # beside a board page are not separate lessons.
    "give_out_cards",
    "staff_sheet",
)

STAFF_PLAN_OR_TA_HINTS: Tuple[str, ...] = (
    "ta_brief",
    "teacher_and_cover_plan",
    "teacher_plan",
    "cover_plan",
    "staff_guide",
)

BENCH_CARDS_ONLY_HINTS: Tuple[str, ...] = (
    "bench_cards",
)

EDITABLE_PACK_HINTS: Tuple[str, ...] = (
    "editable_pack",
    "spine_and_bench_cards",
)

ROLE_STRIP_SUFFIX_RE = re.compile(
    r"(?:_|-)(?:ta_brief|teacher_and_cover_plan|teacher_plan|cover_plan|"
    r"editable_pack|spine_and_bench_cards|spine_sheet|bench_cards|"
    r"tier_pack(?:_supported|_standard|_stretch|_aspire)?|pupil_resources|slides|pupil)$",
    re.IGNORECASE,
)

W_NS = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
MC_NS = "{http://schemas.openxmlformats.org/markup-compatibility/2006}"
WHITESPACE_RE = re.compile(r"\s+")

# Unit grouping patterns (normalises GROW_SCI_A2_W06_P1 and SCI_GROW_A2_W06_L1 together)
SUBJECT_RE = re.compile(
    r"\b(SCI|HUM|ART|ENG|VOC|GEO|HIS|LIFE|ASDAN|CAREERS|DT|FOOD|ICT|PSHE|RSHE)\b",
    re.IGNORECASE,
)
PATHWAY_RE = re.compile(
    r"\b(BUILD|GROW|LAUNCH|BASE|TRACK|SUMMIT|SEEDLING|SAPLING|OAK)\b",
    re.IGNORECASE,
)
TERM_RE = re.compile(
    r"(?:^|[_\-\s/])(A1|A2|AUT(?:UMN)?[\s_-]?[12]|SPR(?:ING)?[\s_-]?[12]|SUM(?:MER)?[\s_-]?[12])(?:$|[_\-\s/])",
    re.IGNORECASE,
)
WEEK_RE = re.compile(r"(?:^|[_\-\s/])W(?:EEK)?[\s_-]?0?(\d{1,2})(?:$|[_\-\s/L\.P])", re.IGNORECASE)
LESSON_SLOT_RE = re.compile(r"(?:^|[_\-\s/W\d])[LP]0?(\d{1,2})(?:$|[_\-\s/\.])", re.IGNORECASE)

# ============================================================================
# REGEX RULES FOR THE 4 ADAPTIVE-TEACHING STANDARDS
# ============================================================================

# --- Phase heading classifiers ---
ARRIVAL_HEADING_RE = re.compile(
    r"\b(?:arrival|do\s+now|retrieval|settler|the\s+brief|flashback|opening\s+check)\b",
    re.IGNORECASE,
)
HINGE_HEADING_RE = re.compile(
    r"\b(?:live\s+check|hinge|diagnostic\s+check|we\s+do|guided\s+check|check\s+together|shared\s+check)\b",
    re.IGNORECASE,
)
REMODEL_HEADING_RE = re.compile(
    r"\b(?:re[\s-]?model|diagnostic\s+pivot|if\s+split|contingency|teach\s+hud|bench\s+card)\b",
    re.IGNORECASE,
)
TA_HEADING_RE = re.compile(
    r"\b(?:ta\s+brief|ta\s+role|ta\s+\d[\s-]?rung|least[\s-]?help[\s-]?first|adult\s+support|support\s+ladder|cover\s+guidance)\b",
    re.IGNORECASE,
)
OTHER_PHASE_HEADING_RE = re.compile(
    r"\b(?:solo\s+run|independent|main\s+task|sign[\s-]?off|exit\s+ticket|plenary|checkpoint\s+0[123])\b",
    re.IGNORECASE,
)

# --- 1. Arrival Anchor Rules ---
UNANCHORED_MEMORY_RE = re.compile(
    r"\b(?:what\s+do\s+(?:you|we)\s+remember(?:\s+from|\s+about)?"
    r"|think\s+back\s+to\s+(?:last\s+(?:lesson|week)|yesterday|tuesday|monday|wednesday|thursday|friday)"
    r"|without\s+looking\s+at\s+(?:your\s+)?(?:notes|book|sheet)"
    r"|from\s+memory\s*,?\s*(?:write|list|name|state)"
    r"|if\s+you\s+were\s+(?:in|here)\s+last\s+(?:lesson|week))\b",
    re.IGNORECASE,
)
ARRIVAL_TEXT_ANCHOR_RE = re.compile(
    r"\b(?:clues?\s+on\s+(?:screen|page|board|sheet)"
    r"|in\s+the\s+(?:table|diagram|chart|rig\s+log|box|source|extract|graph|spec)\s*(?:below|above|opposite|on\s+screen)?"
    r"|look\s+at\s+(?:the\s+)?(?:table|diagram|rig|data|figure|chart|model|source|numbers|smooth|rough)"
    r"|using\s+the\s+(?:bench\s+spec|table|diagram|data|rig|source|extract|equation|rule)"
    r"|bench\s+spec"
    r"|spot\s+the\s+rigged\s+test|every\s+clue\s+on\s+the\s+picture|look\s+at\s+the\s+picture"
    r"|use\s+(?:the|last\s+lesson'?s)\s+(?:rule|diagram)\s+on\s+(?:a|this)\s+new\s+case"
    r"|attendance[\s-]?safe"
    r"|shown\s+(?:below|on\s+screen|in\s+the\s+box))\b",
    re.IGNORECASE,
)
NUMERIC_OR_FORMULA_ANCHOR_RE = re.compile(
    r"\b\d+(?:\.\d+)?\s*(?:cm|mm|m|km|s|ms|min|g|kg|N|J|W|V|A|°C|%)\b"
    r"|\b(?:mean|spread|range|speed|force|voltage)\s*=",
    re.IGNORECASE,
)

# --- 2. Diagnostic Hinge Rules ---
NON_DIAGNOSTIC_HINGE_RE = re.compile(
    r"\b(?:does\s+everyone\s+(?:understand|get\s+it)"
    r"|any\s+questions\s+before\s+we"
    r"|thumbs\s+up\s+if\s+you\s+(?:understand|get\s+it|are\s+ready)"
    r"|nod\s+if\s+you\s+(?:understand|are\s+happy)"
    r"|traffic\s+light\s+how\s+(?:you\s+feel|confident))\b",
    re.IGNORECASE,
)
DIAGNOSTIC_OPTIONS_RE = re.compile(
    r"\b(?:1\s*,?\s*2\s*,?\s*(?:or\s+)?3\s+fingers?"
    r"|1\s+or\s+2\s+fingers?"
    r"|finger\s+vote"
    r"|hold\s+up\s+1"
    r"|1\s+finger\b.*\b2\s+fingers?\b"
    r"|option\s+a\b.*\boption\s+b\b"
    r"|pick\s+a\s*,\s*b\s*,?\s*(?:or\s+)?c"
    r"|verdict\s+cards?"
    r"|show\s+a\s*,\s*b\s*,?\s*(?:or\s+)?c\s+on\s+(?:mini[\s-]?)?whiteboards?)\b",
    re.IGNORECASE | re.DOTALL,
)
MISCONCEPTION_MAP_RE = re.compile(
    r"\b(?:misconception|distractor|trap|anomaly|normal\s+spread|identical"
    r"|runoff|part\s+vs\s+whole|confus(?:e|es|ing)|skew(?:s|ed)?|drag(?:s|ged)?"
    r"|fix\s+[123][\s-]?finger)\b",
    re.IGNORECASE,
)

# --- 3. Re-Model Pivot & WS -> I Scaffold Fade Rules ---
REMODEL_PIVOT_RE = re.compile(
    r"\b(?:re[\s-]?model|re[\s-]?poll|split\s+vote|under\s+\d{2}%"
    r"|new\s+analogy|fresh\s+(?:visual|model|example)|counter[\s-]?example"
    r"|tabletop\s+huddle|90[\s-]?(?:second|sec|s)\b"
    r"|if\s+(?:pupils?|learners?|room|votes?)\s+(?:split|stall|vote\s+[23]))\b",
    re.IGNORECASE,
)
REPEAT_SAME_SCRIPT_RE = re.compile(
    r"\b(?:repeat\s+the\s+(?:same\s+)?(?:slide|explanation)"
    r"|read\s+the\s+slide\s+(?:again|louder)"
    r"|explain\s+the\s+same\s+example\s+again"
    r"|go\s+back\s+and\s+re[\s-]?read\s+slide)\b",
    re.IGNORECASE,
)
SCAFFOLD_FADE_RE = re.compile(
    r"(?:\bWS\s*(?:->|→|to)\s*(?:I|FADE)\b"
    r"|\bfade\s+(?:all|to\s+I|rule|once|out|away|scaffolds?)\b"
    r"|\bslide\s+card\s+(?:off|away)\b"
    r"|\bflip\s+card\s+face[\s-]?down\b"
    r"|\bstarts?\s+solo\s*\(\s*I\s*\)"
    r"|\bBENCH\s+A[1-4]\b)",
    re.IGNORECASE,
)

# --- 4. TA Least-Help-First 4-Rung Ladder & Anti-Pattern Rules ---
TA_OVERPROMPT_RE = re.compile(
    r"\b(?:help\s+(?:the\s+)?(?:pupil|student|learner)s?\s+(?:to\s+)?finish\s+the\s+(?:sheet|work|task|page)"
    r"|tell\s+(?:them|the\s+pupil|the\s+learner)\s+what\s+to\s+write"
    r"|dictate\s+the\s+(?:answer|sentence)s?(?:\s+for\s+them)?"
    r"|write\s+the\s+answer\s+for\s+(?:them|the\s+pupil)\s+to\s+copy"
    r"|stay\s+beside\s+(?:one|the\s+same)\s+pupil\s+all\s+lesson"
    r"|prompt\s+(?:the\s+pupil\s+)?line\s+by\s+line"
    r"|(?:verbatim\s+)?adult\s+scrib(?:e|es|ing))\b",
    re.IGNORECASE,
)

TA_RUNG_PATTERNS: Tuple[Tuple[str, re.Pattern[str]], ...] = (
    (
        "Rung 1 (Silent Spec Anchor)",
        re.compile(
            r"\b(?:tap\s+(?:the\s+)?(?:bench\s+)?spec|point\s+to\s+(?:the\s+)?(?:bench\s+)?spec"
            r"|silent\s+anchor|10\s*s(?:ec(?:ond)?s?)?\s+silent|wait\s+10\s*s(?:ec(?:ond)?s?)?"
            r"|silently\s+point\s+to\s+(?:the\s+)?bench\s+spec)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "Rung 2 (Locate Cue / VF Question)",
        re.compile(
            r"\b(?:locate\s+cue|cue\s+the\s+rule|diagnostic\s+question"
            r"|ask\s+(?:one\s+)?locate|check\s+the\s+column\s+heading"
            r"|cue\s+rule\s*\(\s*VF\s*\)|ask\s+.*\s*\(\s*VF\s*\)"
            r"|locate[\s-]the[\s-]clue)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "Rung 3 (Parallel Scrap Model & Wipe WS->I)",
        re.compile(
            r"\b(?:parallel\s+(?:scrap\s+)?model|scrap\s+model\s*(?:&|and)?\s*wipe"
            r"|mini[\s-]?whiteboard.*wipe|flip\s+card\s+face[\s-]?down"
            r"|model\s+one\s+parallel.*wipe"
            r"|parallel\s+example)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "Rung 4 (Modality Switch / Card A3)",
        re.compile(
            r"\b(?:modality\s+(?:switch|pivot)|switch\s+to\s+card\s+a3|card\s+a3"
            r"|oral\s*/\s*diagram|annotated\s+diagram\s+arrows"
            r"|spoken\s+ruling|switch\s+to\s+(?:a\s+)?(?:diagram|spoken)|spoken\s+or\s+diagram)\b",
            re.IGNORECASE,
        ),
    ),
)


@dataclasses.dataclass(frozen=True)
class Finding:
    severity: str   # "ERROR" or "WARN"
    check: str      # "arrival", "hinge", "remodel", "ta_ladder"
    code: str
    unit_key: str
    rel_file: str
    message: str
    fix: str


@dataclasses.dataclass
class ParsedArtifact:
    rel_file: str
    abs_path: Path
    byte_size: int
    sha256: str
    unit_key: str
    role: str  # "lesson", "editable_pack", "staff_ta_plan", "bench_cards"
    all_text: str
    phase_text: Dict[str, str]
    # Structural DOM / XML flags
    arrival_has_visual_or_spec_dom: bool = False
    has_bench_spec_anywhere: bool = False
    has_remodel_dom: bool = False
    has_fade_dom: bool = False
    scaffold_dom_total: int = 0
    scaffold_dom_unhidden: List[str] = dataclasses.field(default_factory=list)
    mbm_opts: int = 0
    mbm_traps: int = 0
    parse_error: Optional[str] = None

# Page kind (v17 ruling, 14 Dec 2026). A page can declare it is not a lesson with
# <meta name="mbm-page-kind" content="activity"> (or "test"). The tag is honoured ONLY
# for pages under a Revision/ folder: there the page is left out of the lesson checks and
# listed in its own "not a lesson (page-kind)" count, so it never silently shrinks the
# lesson totals. Anywhere else the tag is an ERROR (PAGE_KIND_OUTSIDE_REVISION) and the
# page is still checked as a lesson, so the tag cannot be used to hide a real lesson.
PAGE_KINDS: Tuple[str, ...] = ("activity", "test")
_META_TAG_RE = re.compile(r"<meta\b[^>]*>", re.IGNORECASE)
_META_ATTR_RE = re.compile(r"""([a-zA-Z_:-]+)\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s>]+))""")


def read_page_kind(file_path: Path) -> Optional[str]:
    """Return "activity" or "test" when an HTML page declares mbm-page-kind, else None."""
    if file_path.suffix.lower() != ".html":
        return None
    try:
        with open(file_path, "rb") as fh:
            head = fh.read(65536).decode("utf-8", errors="replace")
    except OSError:
        return None
    for tag in _META_TAG_RE.findall(head):
        attrs = {m.group(1).lower(): (m.group(2) or m.group(3) or m.group(4) or "") for m in _META_ATTR_RE.finditer(tag)}
        if attrs.get("name", "").strip().lower() == "mbm-page-kind":
            kind = attrs.get("content", "").strip().lower()
            return kind if kind in PAGE_KINDS else None
    return None


def is_under_revision(file_path: Path) -> bool:
    return "Revision" in file_path.resolve().parts


def clean_ws(text: str) -> str:
    return WHITESPACE_RE.sub(" ", text).strip()


def classify_file_role(file_path: Path, explicit_single_target: bool = False) -> Optional[str]:
    stem_low = file_path.stem.lower()
    if not explicit_single_target and any(h in stem_low for h in SKIP_COMPANION_HINTS):
        return None
    if any(h in stem_low for h in STAFF_PLAN_OR_TA_HINTS):
        return "staff_ta_plan"
    if any(h in stem_low for h in BENCH_CARDS_ONLY_HINTS) and "spine" not in stem_low:
        return "bench_cards"
    if any(h in stem_low for h in EDITABLE_PACK_HINTS):
        return "editable_pack"
    return "lesson"


def derive_unit_key(rel_posix: str) -> str:
    """Normalise GROW_SCI_A2_W06_P1 and SCI_GROW_A2_W06_L1_TA_Brief to one unit key."""
    # The file name wins over folder names: a W06 file filed in a W05 folder is W06.
    name_only = Path(rel_posix).name
    def _first(rx: "re.Pattern[str]", a: str, b: str):
        return rx.search(a) or rx.search(b)
    norm = rel_posix.replace("_", " ").replace("-", " ")
    norm_name = name_only.replace("_", " ").replace("-", " ")
    m_subj = _first(SUBJECT_RE, norm_name, norm)
    subj = m_subj.group(1).upper() if m_subj else ""
    if not subj:
        low = rel_posix.lower()
        for word, code in (
            ("science", "SCI"),
            ("humanities", "HUM"),
            ("english", "ENG"),
            ("art", "ART"),
            ("vocational", "VOC"),
            ("asdan", "ASDAN"),
        ):
            if word in low:
                subj = code
                break

    m_pw = _first(PATHWAY_RE, norm_name, norm)
    pw = m_pw.group(1).upper() if m_pw else ""
    pw = {"BASE": "BUILD", "TRACK": "GROW", "SUMMIT": "LAUNCH"}.get(pw, pw)

    m_term = _first(TERM_RE, name_only, rel_posix)
    term = "T0"
    if m_term:
        raw_t = re.sub(r"[\s_-]+", "", m_term.group(1).upper())
        term = {
            "AUTUMN1": "A1", "AUT1": "A1",
            "AUTUMN2": "A2", "AUT2": "A2",
            "SPRING1": "SPR1", "SPRING2": "SPR2",
            "SUMMER1": "SUM1", "SUMMER2": "SUM2",
        }.get(raw_t, raw_t)

    m_wk = _first(WEEK_RE, name_only, rel_posix)
    wk = f"W{int(m_wk.group(1)):02d}" if m_wk else ""

    m_slot = _first(LESSON_SLOT_RE, name_only, rel_posix)
    slot = str(int(m_slot.group(1))) if m_slot else "1"

    if subj and pw and wk:
        return f"{subj}|{pw}|{term}|{wk}|{slot}"

    # Fallback: parent directory + stripped base stem
    p = Path(rel_posix)
    base_stem = ROLE_STRIP_SUFFIX_RE.sub("", p.stem).lower()
    parent = p.parent.as_posix()
    return f"{parent}/{base_stem}" if parent != "." else base_stem


def detect_heading_phase(text: str) -> Optional[str]:
    # Check specific adaptive phases before generic ones
    if TA_HEADING_RE.search(text):
        return "ta"
    if REMODEL_HEADING_RE.search(text):
        return "remodel"
    if HINGE_HEADING_RE.search(text):
        return "hinge"
    if ARRIVAL_HEADING_RE.search(text):
        return "arrival"
    if OTHER_PHASE_HEADING_RE.search(text):
        return "other"
    return None


# ============================================================================
# 1. HTML PARSER (SLIDES + HIDDEN HUD / REMODEL DRAWERS + SCAFFOLD STATE)
# ============================================================================
class AdaptiveHTMLParser(html.parser.HTMLParser):
    SKIP_TEXT_TAGS: Set[str] = {"script", "style", "noscript"}
    HEADING_LIKE_TAGS: Set[str] = {"h1", "h2", "h3", "h4"}
    KICKER_CLASSES: Tuple[str, ...] = (
        "step-badge", "panel-tag", "box-kicker", "bc-code", "scaf-head",
    )

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.all_chunks: List[str] = []
        self.phase_chunks: Dict[str, List[str]] = {
            "arrival": [],
            "hinge": [],
            "remodel": [],
            "ta": [],
            "other": [],
        }

        self.arrival_has_visual_or_spec_dom: bool = False
        self.has_bench_spec_anywhere: bool = False
        self.has_remodel_dom: bool = False
        self.has_fade_dom: bool = False
        self.scaffold_dom_total: int = 0
        self.scaffold_dom_unhidden: List[str] = []
        self.mbm_opts: int = 0
        self.mbm_traps: int = 0

        self._skip_depth: int = 0
        self._cur_phase: str = "other"
        self._step_index: int = -1
        self._capturing_label: bool = False
        self._label_buf: List[str] = []
        self._label_tag: Optional[str] = None

    def _in_arrival_scope(self) -> bool:
        return self._cur_phase == "arrival" or self._step_index == 0

    def handle_starttag(self, tag: str, attrs: List[Tuple[str, Optional[str]]]) -> None:
        t = tag.lower()
        if self._skip_depth > 0:
            if t in self.SKIP_TEXT_TAGS:
                self._skip_depth += 1
            return
        if t in self.SKIP_TEXT_TAGS:
            self._skip_depth = 1
            return

        amap = {k.lower(): (v if v is not None else "") for k, v in attrs}
        attr_keys = {k.lower() for k, _ in attrs}
        cls = amap.get("class", "").lower()
        el_id = amap.get("id", "").lower()

        # Detect top-level step transitions
        if ("data-step-panel" in attr_keys or "data-step" in attr_keys or "data-mbm-step" in attr_keys
                or "lesson-step" in cls.split()):
            self._step_index += 1
            self._cur_phase = "arrival" if self._step_index == 0 else "other"

        # Detect explicit remodel / HUD / staff containers
        if (
            "data-open-remodel" in attr_keys
            or "data-remodel-tab" in attr_keys
            or "remodel" in el_id
            or "remodel-sheet" in cls
            or "remodel-backdrop" in cls
            or "data-mbm-remodel" in attr_keys
        ):
            self.has_remodel_dom = True
            if ("remodel" in el_id or "remodel-backdrop" in cls or "remodel-sheet" in cls
                    or "data-mbm-remodel" in attr_keys):
                self._cur_phase = "remodel"

        if "teach-hud" in cls or "teach-bar" in cls:
            self._cur_phase = "remodel"

        if "teacher-note" in cls or "ta-note" in cls or "data-staff-only" in attr_keys:
            self._cur_phase = "ta"

        # Detect live scaffold toggles & fade buttons
        if "data-scaf-btn" in attr_keys or el_id == "btn-fade-all":
            self.has_fade_dom = True

        if "data-mbm-opt" in attr_keys:
            self.mbm_opts += 1
            if "data-trap" in attr_keys:
                self.mbm_traps += 1

        if "data-mbm-scaffold" in attr_keys:
            # The helper closes worked/stems/route toggles at boot; full/hint are help levels.
            self.has_fade_dom = True
            kind = amap.get("data-mbm-scaffold", "")
            if kind in ("worked", "stems", "route"):
                self.scaffold_dom_total += 1

        if "data-scaffold" in attr_keys:
            scaf_name = amap.get("data-scaffold") or "unnamed"
            self.scaffold_dom_total += 1
            self.has_fade_dom = True
            is_hidden = (
                "hidden" in attr_keys
                or amap.get("aria-hidden", "").lower() == "true"
            )
            if not is_hidden:
                self.scaffold_dom_unhidden.append(scaf_name)

        # Detect Bench Spec or visual/table anchors
        if ("card-box--spec" in cls or "panel--spec" in cls or "data-bench-spec" in attr_keys
                or "data-mbm-spec" in attr_keys or "bench-spec" in cls):
            self.has_bench_spec_anywhere = True
            if self._in_arrival_scope():
                self.arrival_has_visual_or_spec_dom = True

        if t in ("table", "svg", "img", "figure", "canvas") and self._in_arrival_scope():
            self.arrival_has_visual_or_spec_dom = True

        # Start capturing heading / kicker text to switch phases cleanly
        if t in self.HEADING_LIKE_TAGS or any(k in cls for k in self.KICKER_CLASSES):
            self._capturing_label = True
            self._label_tag = t
            self._label_buf = []

    def handle_endtag(self, tag: str) -> None:
        t = tag.lower()
        if self._skip_depth > 0:
            if t in self.SKIP_TEXT_TAGS:
                self._skip_depth -= 1
            return

        if self._capturing_label and t == self._label_tag:
            self._capturing_label = False
            lbl_text = clean_ws(" ".join(self._label_buf))
            self._label_tag = None
            self._label_buf = []
            if lbl_text:
                if "bench spec" in lbl_text.lower():
                    self.has_bench_spec_anywhere = True
                    if self._in_arrival_scope():
                        self.arrival_has_visual_or_spec_dom = True
                detected = detect_heading_phase(lbl_text)
                if detected is not None:
                    self._cur_phase = detected
                    self.phase_chunks[self._cur_phase].append(lbl_text)

        if t in ("p", "li", "div", "section", "aside", "td", "th", "h1", "h2", "h3", "h4"):
            self.all_chunks.append(" ")
            self.phase_chunks[self._cur_phase].append(" ")

    def handle_data(self, data: str) -> None:
        if self._skip_depth > 0:
            return
        if self._capturing_label:
            self._label_buf.append(data)
        self.all_chunks.append(data)
        self.phase_chunks[self._cur_phase].append(data)


# ============================================================================
# 2. STDLIB-ONLY DOCX PARSER (zipfile + ElementTree)
# ============================================================================
def _collect_p_text(elem: ET.Element, out: List[str], is_root_p: bool = False) -> None:
    if not is_root_p and elem.tag == f"{W_NS}p":
        return
    if elem.tag == f"{MC_NS}AlternateContent":
        choice = elem.find(f"{MC_NS}Choice")
        target = choice if choice is not None else elem.find(f"{MC_NS}Fallback")
        if target is not None:
            _collect_p_text(target, out, is_root_p=False)
        return
    if elem.tag == f"{W_NS}t" and elem.text:
        out.append(elem.text)
    elif elem.tag in (f"{W_NS}tab", f"{W_NS}br", f"{W_NS}cr"):
        out.append(" ")
    for child in elem:
        _collect_p_text(child, out, is_root_p=False)


def _iter_docx_body_blocks(body: ET.Element) -> Iterable[Tuple[str, ET.Element]]:
    """Yield top-level ('p', p_el) and ('tbl', tbl_el) in reading order."""
    for child in body:
        if child.tag == f"{W_NS}p":
            yield ("p", child)
        elif child.tag == f"{W_NS}tbl":
            yield ("tbl", child)


def parse_docx_artifact(
    file_path: Path,
    rel_label: str,
    raw_bytes: bytes,
    sha256: str,
    role: str,
    unit_key: str,
) -> ParsedArtifact:
    phase_chunks: Dict[str, List[str]] = {
        "arrival": [], "hinge": [], "remodel": [], "ta": [], "other": [],
    }
    all_chunks: List[str] = []
    cur_phase = "ta" if role == "staff_ta_plan" else "other"
    arrival_has_table_or_spec = False
    has_bench_spec = False
    seen_any_table_early = False
    block_idx = 0

    with zipfile.ZipFile(io.BytesIO(raw_bytes), "r") as zf:
        names = zf.namelist()
        members = [
            n for n in sorted(names)
            if n == "word/document.xml"
            or (n.startswith("word/header") and n.endswith(".xml"))
            or (n.startswith("word/footer") and n.endswith(".xml"))
        ]
        members.sort(key=lambda n: (0 if n == "word/document.xml" else 1, n))

        for member in members:
            root = ET.fromstring(zf.read(member))
            if member == "word/document.xml":
                body = root.find(f"{W_NS}body")
                if body is None:
                    continue
                for kind, elem in _iter_docx_body_blocks(body):
                    block_idx += 1
                    if kind == "tbl":
                        if block_idx <= 8 or cur_phase == "arrival":
                            seen_any_table_early = True
                        for p_el in elem.iter(f"{W_NS}p"):
                            buf: List[str] = []
                            _collect_p_text(p_el, buf, is_root_p=True)
                            txt = clean_ws(" ".join(buf))
                            if txt:
                                if "bench spec" in txt.lower():
                                    has_bench_spec = True
                                det = detect_heading_phase(txt[:70])
                                if det:
                                    cur_phase = det
                                all_chunks.append(txt)
                                phase_chunks[cur_phase].append(txt)
                    else:
                        buf = []
                        _collect_p_text(elem, buf, is_root_p=True)
                        txt = clean_ws(" ".join(buf))
                        if not txt:
                            continue
                        if "bench spec" in txt.lower():
                            has_bench_spec = True
                            if cur_phase == "arrival" or block_idx <= 6:
                                arrival_has_table_or_spec = True

                        ppr = elem.find(f"{W_NS}pPr")
                        pstyle = ppr.find(f"{W_NS}pStyle") if ppr is not None else None
                        sval = (pstyle.attrib.get(f"{W_NS}val") or "").lower() if pstyle is not None else ""
                        is_heading = sval.startswith(("heading", "title", "subtitle"))

                        # Check heading OR bold prefix like "Arrival:" / "We Do:" / "TA Brief:"
                        probe = txt if is_heading else txt[:65]
                        det = detect_heading_phase(probe)
                        if det is not None and (is_heading or ":" in txt[:45] or "·" in txt[:45]):
                            cur_phase = det

                        all_chunks.append(txt)
                        phase_chunks[cur_phase].append(txt)
            else:
                for p_el in root.iter(f"{W_NS}p"):
                    buf = []
                    _collect_p_text(p_el, buf, is_root_p=True)
                    txt = clean_ws(" ".join(buf))
                    if txt:
                        all_chunks.append(txt)
                        phase_chunks[cur_phase].append(txt)

    return ParsedArtifact(
        rel_file=rel_label,
        abs_path=file_path,
        byte_size=len(raw_bytes),
        sha256=sha256,
        unit_key=unit_key,
        role=role,
        all_text=clean_ws(" ".join(all_chunks)),
        phase_text={k: clean_ws(" ".join(v)) for k, v in phase_chunks.items()},
        arrival_has_visual_or_spec_dom=(arrival_has_table_or_spec or seen_any_table_early),
        has_bench_spec_anywhere=has_bench_spec,
    )


def load_artifact(file_path: Path, rel_label: str, role: str) -> ParsedArtifact:
    raw = file_path.read_bytes()
    sha256 = hashlib.sha256(raw).hexdigest()
    unit_key = derive_unit_key(rel_label)
    ext = file_path.suffix.lower()

    try:
        if ext == ".html":
            text = raw.decode("utf-8")
            parser = AdaptiveHTMLParser()
            parser.feed(text)
            return ParsedArtifact(
                rel_file=rel_label,
                abs_path=file_path,
                byte_size=len(raw),
                sha256=sha256,
                unit_key=unit_key,
                role=role,
                all_text=clean_ws(" ".join(parser.all_chunks)),
                phase_text={k: clean_ws(" ".join(v)) for k, v in parser.phase_chunks.items()},
                arrival_has_visual_or_spec_dom=parser.arrival_has_visual_or_spec_dom,
                has_bench_spec_anywhere=parser.has_bench_spec_anywhere,
                has_remodel_dom=parser.has_remodel_dom,
                has_fade_dom=parser.has_fade_dom,
                scaffold_dom_total=parser.scaffold_dom_total,
                scaffold_dom_unhidden=parser.scaffold_dom_unhidden,
                mbm_opts=parser.mbm_opts,
                mbm_traps=parser.mbm_traps,
            )
        if ext == ".docx":
            return parse_docx_artifact(file_path, rel_label, raw, sha256, role, unit_key)
    except Exception as exc:
        return ParsedArtifact(
            rel_file=rel_label,
            abs_path=file_path,
            byte_size=len(raw),
            sha256=sha256,
            unit_key=unit_key,
            role=role,
            all_text="",
            phase_text={"arrival": "", "hinge": "", "remodel": "", "ta": "", "other": ""},
            parse_error=str(exc),
        )

    raise ValueError(f"Unsupported extension: {ext}")


# ============================================================================
# 3. FOUR ADAPTIVE-TEACHING EVALUATORS
# ============================================================================
def audit_arrival_on_artifact(art: ParsedArtifact) -> List[Finding]:
    findings: List[Finding] = []
    arr_txt = art.phase_text.get("arrival", "")

    if not arr_txt:
        findings.append(
            Finding(
                severity="ERROR",
                check="arrival",
                code="ARRIVAL_SECTION_MISSING",
                unit_key=art.unit_key,
                rel_file=art.rel_file,
                message="No Arrival / Do Now / Brief-Arrival section detected.",
                fix="Add an attendance-safe Arrival Check paired with a Bench Spec or on-screen data table.",
            )
        )
        return findings

    has_anchor = (
        art.arrival_has_visual_or_spec_dom
        or bool(ARRIVAL_TEXT_ANCHOR_RE.search(arr_txt))
        or bool(NUMERIC_OR_FORMULA_ANCHOR_RE.search(arr_txt))
    )
    m_mem = UNANCHORED_MEMORY_RE.search(arr_txt)
    # Anchored recall is the house standard: the pedagogy audit wants Arrival to recall the
    # last lesson, this one wants nobody locked out. Last lesson's rule or diagram on screen,
    # applied to a new case, satisfies both, so recall wording is only flagged when unanchored.
    if m_mem and not has_anchor:
        findings.append(
            Finding(
                severity="ERROR",
                check="arrival",
                code="ARRIVAL_UNANCHORED_MEMORY",
                unit_key=art.unit_key,
                rel_file=art.rel_file,
                message=f"Arrival uses cold-memory / attendance-dependent phrasing: {m_mem.group(0)!r}.",
                fix="Put last lesson's core rule/diagram in the Bench Spec and ask an application question using clues on screen.",
            )
        )

    if not has_anchor:
        findings.append(
            Finding(
                severity="ERROR",
                check="arrival",
                code="ARRIVAL_NO_ONPAGE_ANCHOR",
                unit_key=art.unit_key,
                rel_file=art.rel_file,
                message="Arrival prompt has no visible table, diagram, figure, dataset, or Bench Spec reference.",
                fix="Include an on-page anchor (e.g. 'Look at the table below...' or a corner Bench Spec) so absent pupils can start immediately.",
            )
        )

    return findings


def audit_hinge_on_artifact(art: ParsedArtifact, unit_blob: str) -> List[Finding]:
    findings: List[Finding] = []
    hinge_txt = art.phase_text.get("hinge", "")

    if not hinge_txt:
        findings.append(
            Finding(
                severity="ERROR",
                check="hinge",
                code="HINGE_MISSING",
                unit_key=art.unit_key,
                rel_file=art.rel_file,
                message="No Live Check / Diagnostic Hinge / We Do section found.",
                fix="Add a 3-Finger or A/B/C Diagnostic Hinge Check before the independent Solo Run.",
            )
        )
        return findings

    m_bad = NON_DIAGNOSTIC_HINGE_RE.search(hinge_txt)
    if m_bad:
        findings.append(
            Finding(
                severity="ERROR",
                check="hinge",
                code="HINGE_NON_DIAGNOSTIC",
                unit_key=art.unit_key,
                rel_file=art.rel_file,
                message=f"Non-diagnostic check used in Live Check: {m_bad.group(0)!r}.",
                fix="Replace self-report checks with a 1-3 finger or A/B/C diagnostic poll where each wrong option maps to a specific misconception.",
            )
        )

    if not DIAGNOSTIC_OPTIONS_RE.search(hinge_txt) and art.mbm_opts < 2:
        findings.append(
            Finding(
                severity="ERROR",
                check="hinge",
                code="HINGE_LACKS_OPTIONS",
                unit_key=art.unit_key,
                rel_file=art.rel_file,
                message="Live Check / Hinge section has no pollable diagnostic choices (e.g. 1-3 fingers, Option A/B/C, Verdict Cards).",
                fix="Provide 2-3 concrete pollable options so you can read every learner's thinking in 5 seconds.",
            )
        )
    else:
        # Check if misconception mapping appears either in the hinge or in the unit's remodel/teacher notes
        combined_hinge_context = f"{hinge_txt} {art.phase_text.get('remodel', '')} {unit_blob}"
        if not MISCONCEPTION_MAP_RE.search(combined_hinge_context) and art.mbm_traps < 1:
            findings.append(
                Finding(
                    severity="WARN",
                    check="hinge",
                    code="HINGE_NO_MISCONCEPTION_MAP",
                    unit_key=art.unit_key,
                    rel_file=art.rel_file,
                    message="Hinge options found, with no explicit misconception/trap notes detected.",
                    fix="Tag each wrong finger/option with the underlying trap (e.g. 'normal spread vs identical' or 'part vs whole').",
                )
            )

    return findings


def audit_remodel_on_artifact(
    art: ParsedArtifact,
    unit_artifacts: Sequence[ParsedArtifact],
    unit_blob: str,
) -> List[Finding]:
    findings: List[Finding] = []

    # 1. Check HTML [data-scaffold] hidden-at-boot rule directly on this file
    if art.scaffold_dom_unhidden:
        names = ", ".join(repr(n) for n in art.scaffold_dom_unhidden[:3])
        findings.append(
            Finding(
                severity="WARN",
                check="remodel",
                code="SCAFFOLD_NOT_HIDDEN_AT_BOOT",
                unit_key=art.unit_key,
                rel_file=art.rel_file,
                message=f"[data-scaffold] block(s) {names} lack the 'hidden' attribute on initial load.",
                fix="Start [data-scaffold] blocks with 'hidden' so confident pupils get 60s of unprompted solo thinking (I) before toggling WS.",
            )
        )

    # 2. Flag 'repeat the same slide louder' anti-pattern on this file
    m_rep = REPEAT_SAME_SCRIPT_RE.search(art.all_text)
    if m_rep:
        findings.append(
            Finding(
                severity="WARN",
                check="remodel",
                code="REMODEL_REPEATS_SAME_SCRIPT",
                unit_key=art.unit_key,
                rel_file=art.rel_file,
                message=f"Contingency advises repeating the same script/slide: {m_rep.group(0)!r}.",
                fix="Switch to a fresh concrete visual analogy (e.g. 90s Hinge Re-Model drawer) and re-poll.",
            )
        )

    # 3. Re-Model pivot presence (credit either this lesson file or a paired Plan/Bench-Card file in the unit)
    any_remodel = any(a.has_remodel_dom for a in unit_artifacts) or bool(REMODEL_PIVOT_RE.search(unit_blob))
    if not any_remodel:
        findings.append(
            Finding(
                severity="ERROR",
                check="remodel",
                code="REMODEL_PIVOT_MISSING",
                unit_key=art.unit_key,
                rel_file=art.rel_file,
                message="No 90s Hinge Re-Model drawer, fresh counter-example, tabletop huddle, or re-poll pivot found.",
                fix="Add a 90s Re-Model contingency (in the TEACH HUD or Teacher Plan) for split hinge votes.",
            )
        )

    # 4. Live WS -> I scaffold fade presence
    any_fade = any(a.has_fade_dom for a in unit_artifacts) or bool(SCAFFOLD_FADE_RE.search(unit_blob))
    if not any_fade:
        findings.append(
            Finding(
                severity="ERROR",
                check="remodel",
                code="SCAFFOLD_FADE_MISSING",
                unit_key=art.unit_key,
                rel_file=art.rel_file,
                message="No temporary scaffold fade mechanism (WS -> I, Fade All, data-scaffold, or Bench Cards) detected.",
                fix="Add toggleable board scaffolds ('Fade All -> I') or A6 Bench Cards with an explicit slide-away rule.",
            )
        )

    return findings


def count_ta_rungs(text: str) -> Tuple[List[str], List[str]]:
    present: List[str] = []
    missing: List[str] = []
    for rung_name, pat in TA_RUNG_PATTERNS:
        if pat.search(text):
            present.append(rung_name)
        else:
            missing.append(rung_name)
    return present, missing


def audit_ta_ladder_for_unit(
    unit_key: str,
    unit_artifacts: Sequence[ParsedArtifact],
    require_ta_on_all: bool = False,
) -> List[Finding]:
    findings: List[Finding] = []

    # 1. Always flag Velcro-TA over-prompting anti-patterns on ANY file in the unit
    for art in unit_artifacts:
        m_anti = TA_OVERPROMPT_RE.search(art.all_text)
        if m_anti:
            findings.append(
                Finding(
                    severity="ERROR",
                    check="ta_ladder",
                    code="TA_OVERPROMPT_ANTIPATTERN",
                    unit_key=unit_key,
                    rel_file=art.rel_file,
                    message=f"Over-prompting / task-completion wording found: {m_anti.group(0)!r}.",
                    fix="Use the 4-Rung Least-Help-First ladder: 1. Tap Spec (10s silent) -> 2. Locate cue (VF) -> 3. Parallel scrap model & wipe (WS->I) -> 4. Modality switch.",
                )
            )

    staff_files = [a for a in unit_artifacts if a.role == "staff_ta_plan"]
    pack_files = [a for a in unit_artifacts if a.role in ("editable_pack", "bench_cards")]

    # Case A: Dedicated TA_Brief / Teacher_Plan files exist -> audit each staff file directly
    if staff_files:
        for sf in staff_files:
            present, missing = count_ta_rungs(sf.all_text)
            if len(present) <= 1:
                findings.append(
                    Finding(
                        severity="ERROR",
                        check="ta_ladder",
                        code="TA_LADDER_MISSING",
                        unit_key=unit_key,
                        rel_file=sf.rel_file,
                        message=f"Staff/TA document contains {len(present)}/4 Least-Help-First rungs.",
                        fix="Add the 4-rung TA ladder: 1. Silent Spec Anchor (10s) -> 2. Locate Cue (VF) -> 3. Parallel Scrap Model & Wipe (WS->I) -> 4. Modality Switch (Card A3).",
                    )
                )
            elif len(present) < 4:
                findings.append(
                    Finding(
                        severity="WARN",
                        check="ta_ladder",
                        code="TA_LADDER_INCOMPLETE",
                        unit_key=unit_key,
                        rel_file=sf.rel_file,
                        message=f"Staff/TA ladder has {len(present)}/4 rungs; missing: {', '.join(missing)}.",
                        fix=f"Add missing rung(s) ({', '.join(missing)}) so adult support consistently fades toward I.",
                    )
                )
        return findings

    # Case B: No dedicated TA_Brief file; evaluate combined unit text (Editable Pack / Bench Cards / HTML notes)
    unit_blob = " ".join(a.all_text for a in unit_artifacts)
    present, missing = count_ta_rungs(unit_blob)
    primary_target = (pack_files[0] if pack_files else unit_artifacts[0])

    if len(present) == 4:
        return findings

    if len(present) >= 2:
        findings.append(
            Finding(
                severity="WARN",
                check="ta_ladder",
                code="TA_LADDER_INCOMPLETE",
                unit_key=unit_key,
                rel_file=primary_target.rel_file,
                message=f"Unit TA ladder has {len(present)}/4 rungs; missing: {', '.join(missing)}.",
                fix=f"Complete all 4 Least-Help-First rungs by adding: {', '.join(missing)}.",
            )
        )
    else:
        # Missing (0-1 rungs): ERROR on Editable Packs or when --require-ta-on-all is set; WARN on standalone HTML
        sev = "ERROR" if (pack_files or require_ta_on_all) else "WARN"
        findings.append(
            Finding(
                severity=sev,
                check="ta_ladder",
                code="TA_LADDER_MISSING",
                unit_key=unit_key,
                rel_file=primary_target.rel_file,
                message="No 4-rung Least-Help-First TA ladder found in this lesson or a paired TA_Brief.",
                fix="Include a paired TA_Brief or embed the 4-rung Least-Help-First cue (Tap Spec -> Locate Cue VF -> Scrap Model & Wipe WS->I -> Modality Switch).",
            )
        )

    return findings


def run_adaptive_audit(
    paths: Sequence[Path],
    enabled_checks: Set[str],
    require_ta_on_all: bool = False,
    page_kind_out: Optional[List[str]] = None,
) -> Tuple[List[ParsedArtifact], Dict[str, List[ParsedArtifact]], List[Finding]]:
    artifacts: List[ParsedArtifact] = []
    allowed_exts = {".html", ".docx"}
    page_kind_findings: List[Finding] = []

    def page_kind_gate(fpath: Path, label: str) -> bool:
        """True when the page is honoured as not-a-lesson (skip it); records misuse."""
        kind = read_page_kind(fpath)
        if kind is None:
            return False
        if is_under_revision(fpath):
            if page_kind_out is not None:
                page_kind_out.append(f"{label} ({kind})")
            return True
        page_kind_findings.append(
            Finding(
                severity="ERROR",
                check="page_kind",
                code="PAGE_KIND_OUTSIDE_REVISION",
                unit_key=derive_unit_key(label),
                rel_file=label,
                message=f'mbm-page-kind "{kind}" is only honoured under a Revision/ folder; this page is still checked as a lesson.',
                fix="Remove the mbm-page-kind meta tag, or move the page under Revision/ if it really is a revision activity or test.",
            )
        )
        return False

    for target in paths:
        resolved = target.resolve()
        if resolved.is_file():
            if resolved.suffix.lower() in allowed_exts and not resolved.name.startswith((".", "~$")):
                role = classify_file_role(resolved, explicit_single_target=True)
                if role and not page_kind_gate(resolved, target.as_posix()):
                    artifacts.append(load_artifact(resolved, target.as_posix(), role))
            continue

        if not resolved.is_dir():
            continue

        for cur_root, dirnames, filenames in os.walk(resolved, topdown=True):
            dirnames[:] = sorted(
                d for d in dirnames if not d.startswith(".") and d.lower() not in SKIP_DIRS
            )
            for fname in sorted(filenames):
                if fname.startswith((".", "~$")):
                    continue
                fpath = Path(cur_root) / fname
                if fpath.suffix.lower() not in allowed_exts:
                    continue
                role = classify_file_role(fpath, explicit_single_target=False)
                if role is None:
                    continue
                rel = fpath.relative_to(resolved).as_posix()
                label = f"{target.as_posix().rstrip('/')}/{rel}" if len(paths) > 1 else rel
                if page_kind_gate(fpath, label):
                    continue
                artifacts.append(load_artifact(fpath, label, role))

    units: Dict[str, List[ParsedArtifact]] = {}
    for art in artifacts:
        units.setdefault(art.unit_key, []).append(art)

    findings: List[Finding] = list(page_kind_findings)

    for ukey in sorted(units.keys()):
        u_arts = units[ukey]
        for art in u_arts:
            if art.parse_error:
                findings.append(
                    Finding(
                        severity="ERROR",
                        check="arrival",
                        code="FILE_PARSE_ERROR",
                        unit_key=ukey,
                        rel_file=art.rel_file,
                        message=f"Could not parse file: {art.parse_error}",
                        fix="Verify valid UTF-8 HTML or valid .docx ZIP structure.",
                    )
                )

        valid_arts = [a for a in u_arts if not a.parse_error]
        if not valid_arts:
            continue

        unit_blob = " ".join(a.all_text for a in valid_arts)
        lesson_or_pack_arts = [a for a in valid_arts if a.role in ("lesson", "editable_pack")]

        if "arrival" in enabled_checks:
            for art in lesson_or_pack_arts:
                # Skip Spine+Cards printable sheet from Hinge/Remodel only, still check Arrival!
                findings.extend(audit_arrival_on_artifact(art))

        if "hinge" in enabled_checks:
            for art in lesson_or_pack_arts:
                if "spine_and_bench_cards" in art.abs_path.stem.lower():
                    continue
                findings.extend(audit_hinge_on_artifact(art, unit_blob))

        if "remodel" in enabled_checks:
            for art in lesson_or_pack_arts:
                if "spine_and_bench_cards" in art.abs_path.stem.lower():
                    continue
                findings.extend(audit_remodel_on_artifact(art, valid_arts, unit_blob))

        if "ta_ladder" in enabled_checks:
            findings.extend(
                audit_ta_ladder_for_unit(ukey, valid_arts, require_ta_on_all=require_ta_on_all)
            )

    return artifacts, units, findings


# ============================================================================
# 4. BUILT-IN SELFTEST SUITE (--selftest)
# ============================================================================
def _write_test_docx(path: Path, lines: Sequence[Tuple[Optional[str], str]], include_table: bool = False) -> None:
    w_decl = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'
    body_parts: List[str] = []
    for idx, (style, text) in enumerate(lines):
        ppr = f'<w:pPr><w:pStyle w:val="{style}"/></w:pPr>' if style else ""
        esc = text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        body_parts.append(f"<w:p>{ppr}<w:r><w:t>{esc}</w:t></w:r></w:p>")
        if include_table and idx == 1:
            body_parts.append(
                "<w:tbl><w:tr><w:tc><w:p><w:r><w:t>Wet Polymer: 46, 44, 45 cm</w:t></w:r></w:p></w:tc></w:tr></w:tbl>"
            )

    doc_xml = (
        f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        f"<w:document {w_decl}><w:body>{''.join(body_parts)}</w:body></w:document>"
    )
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr(
            "[Content_Types].xml",
            '<?xml version="1.0" encoding="UTF-8"?>'
            '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
            '<Default Extension="xml" ContentType="application/xml"/></Types>',
        )
        zf.writestr("word/document.xml", doc_xml)


def run_selftests(verbose: bool = False) -> int:
    tests_run = 0
    failures: List[str] = []

    def check(name: str, cond: bool, detail: str = "") -> None:
        nonlocal tests_run
        tests_run += 1
        if not cond:
            failures.append(f"FAIL: {name}" + (f" — {detail}" if detail else ""))
        elif verbose:
            print(f"  ok: {name}")

    with tempfile.TemporaryDirectory() as tmpdir:
        root = Path(tmpdir)
        clean_dir = root / "Grow_W06"
        broken_dir = root / "Build_W05"
        partial_dir = root / "Hum_W06"
        clean_dir.mkdir()
        broken_dir.mkdir()
        partial_dir.mkdir()

        # --- UNIT 1: Clean Adaptive Unit (HTML Deck + Paired TA_Brief.docx + Skipped Word_Page.docx) ---
        clean_html = clean_dir / "GROW_SCI_A2_W06_P1.html"
        clean_html.write_text(
            "<!DOCTYPE html><html lang='en-GB'><head><title>Braking & Tyre Grip Lab</title></head><body>"
            "<section class='lesson-step' data-step-panel='0'>"
            "<span class='step-badge'>Step 1 · The Brief & Arrival</span>"
            "<p>Attendance-safe Arrival Check (clues on screen): Look at Wet Polymer in the table below (46, 44, 45 cm).</p>"
            "<table><tr><th>Surface</th><th>Run 1 (cm)</th></tr><tr><td>Wet Polymer</td><td>46</td></tr></table>"
            "<aside class='card-box--spec'>Bench Spec: Mean = sum of valid runs / count</aside>"
            "</section>"
            "<section class='lesson-step' data-step-panel='1'>"
            "<span class='step-badge'>Step 2 · 2 · Live Check (Diagnostic Hinge)</span>"
            "<h2>Hold up 1, 2, or 3 fingers:</h2>"
            "<p>1 Finger: Keep 27 & 29 cm (normal spread); circle 9 cm anomaly. "
            "2 Fingers: Rub out 29 cm so numbers are identical. 3 Fingers: Average all 3 runs.</p>"
            "<button data-open-remodel='f2'>Fix 2-Finger Vote</button>"
            "</section>"
            "<section class='lesson-step' data-step-panel='2'>"
            "<span class='step-badge'>Step 3 · Solo Run</span>"
            "<aside data-scaffold='worked' hidden>Parallel Model (Bench A2): WS -> Fade to I</aside>"
            "<aside data-scaffold='stems' hidden>Paired Data Stem (Bench A3)</aside>"
            "</section>"
            "<div id='remodel-backdrop' hidden>90-Second Hinge Re-Model: New analogy sprint stopwatch & Close and Re-Poll.</div>"
            "<aside class='teach-hud'><button id='btn-fade-all'>Fade All -> I</button></aside>"
            "</body></html>",
            encoding="utf-8",
        )
        clean_ta = clean_dir / "SCI_GROW_A2_W06_P1_TA_Brief.docx"
        _write_test_docx(
            clean_ta,
            [
                ("Heading1", "TA Brief — Least-Help-First 4-Rung Ladder"),
                (None, "Rung 1: Tap the Bench Spec box and wait 10s silent."),
                (None, "Rung 2: Ask one locate cue question (VF) pointing to the column heading."),
                (None, "Rung 3: Show one parallel scrap model & wipe on a mini-whiteboard so pupil writes solo (WS -> I)."),
                (None, "Rung 4: Modality switch to Oral/Diagram route on Card A3 if handwriting stalls."),
            ],
        )
        skipped_wp = clean_dir / "SCI_GROW_A2_W06_P1_Word_Page.docx"
        _write_test_docx(skipped_wp, [(None, "Glossary only — should be skipped automatically.")])

        # --- UNIT 2: Broken Unit (Triggers every Arrival, Hinge, Remodel, Scaffold & TA error/warn) ---
        bad_html = broken_dir / "SCI_BUILD_A2_W05_L1.html"
        bad_html.write_text(
            "<!DOCTYPE html><html lang='en-GB'><head><title>Materials</title></head><body>"
            "<section class='lesson-step' data-step-panel='0'>"
            "<h2>Arrival</h2>"
            "<p>Think back to Tuesday: without looking at your notes, what do you remember about rocks?</p>"
            "</section>"
            "<section class='lesson-step' data-step-panel='1'>"
            "<h2>We Do: Live Check</h2>"
            "<p>Does everyone understand? Put thumbs up if you get it or ask any questions before we start.</p>"
            "</section>"
            "<section class='lesson-step' data-step-panel='2'>"
            "<h2>Solo Run</h2>"
            "<p>If pupils are stuck, read the slide again louder.</p>"
            "<aside data-scaffold='stems'>Pre-exposed stem missing hidden attribute</aside>"
            "</section>"
            "</body></html>",
            encoding="utf-8",
        )
        # Note: also erase data-scaffold fade credit on a second broken file to test SCAFFOLD_FADE_MISSING cleanly
        bad_nofade_docx = broken_dir / "SCI_BUILD_A2_W06_L1_Editable_Pack.docx"
        _write_test_docx(
            bad_nofade_docx,
            [
                ("Title", "Rock Test Pack"),
                ("Heading2", "Arrival"),
                (None, "Look at the table below showing 3 pipette drops on chalk."),
                ("Heading2", "Live Check"),
                (None, "Hold up 1 or 2 fingers: 1 Finger = permeable soak; 2 Fingers = edge runoff trap."),
                ("Heading2", "TA Role"),
                (None, "Stay beside one pupil all lesson, tell them what to write, and help the pupil finish the sheet."),
            ],
            include_table=True,
        )

        # --- UNIT 3: Partial 2-of-4 TA Ladder DOCX -> TA_LADDER_INCOMPLETE (WARN) ---
        partial_ta = partial_dir / "HUM_GROW_A2_W06_L1_TA_Brief.docx"
        _write_test_docx(
            partial_ta,
            [
                ("Heading1", "TA Support Ladder"),
                (None, "1. Tap the Bench Spec and wait 10 seconds silent."),
                (None, "2. Ask one locate cue question (VF)."),
            ],
        )

        tracked = [clean_html, clean_ta, skipped_wp, bad_html, bad_nofade_docx, partial_ta]
        sigs_before = {
            p: (hashlib.sha256(p.read_bytes()).hexdigest(), os.stat(p).st_mtime_ns)
            for p in tracked
        }

        artifacts, units, findings = run_adaptive_audit(
            [root], {"arrival", "hinge", "remodel", "ta_ladder"}
        )

        sigs_after = {
            p: (hashlib.sha256(p.read_bytes()).hexdigest(), os.stat(p).st_mtime_ns)
            for p in tracked
        }

        check("strictly_read_only", sigs_before == sigs_after)
        check("skipped_word_page_companion", len(artifacts) == 5, f"got {[a.rel_file for a in artifacts]}")
        check(
            "paired_grow_html_and_ta_docx_into_one_unit",
            len(units.get("SCI|GROW|A2|W06|1", [])) == 2,
            f"units={list(units.keys())}",
        )

        clean_findings = [f for f in findings if f.unit_key == "SCI|GROW|A2|W06|1"]
        check("clean_unit_passes_zero_findings", len(clean_findings) == 0, str(clean_findings))

        w05_codes = {f.code for f in findings if f.unit_key == "SCI|BUILD|A2|W05|1"}
        w06_codes = {f.code for f in findings if f.unit_key == "SCI|BUILD|A2|W06|1"}
        hum_findings = [f for f in findings if f.unit_key == "HUM|GROW|A2|W06|1"]

        check(
            "catches_arrival_memory_and_missing_anchor",
            {"ARRIVAL_UNANCHORED_MEMORY", "ARRIVAL_NO_ONPAGE_ANCHOR"} <= w05_codes,
            str(w05_codes),
        )
        check(
            "catches_non_diagnostic_hinge_and_missing_options",
            {"HINGE_NON_DIAGNOSTIC", "HINGE_LACKS_OPTIONS"} <= w05_codes,
            str(w05_codes),
        )
        check(
            "catches_missing_remodel_repeat_script_and_unhidden_scaffold",
            {
                "REMODEL_PIVOT_MISSING",
                "REMODEL_REPEATS_SAME_SCRIPT",
                "SCAFFOLD_NOT_HIDDEN_AT_BOOT",
            } <= w05_codes,
            str(w05_codes),
        )
        check(
            "catches_missing_scaffold_fade_and_ta_overprompt",
            {
                "REMODEL_PIVOT_MISSING",
                "SCAFFOLD_FADE_MISSING",
                "TA_OVERPROMPT_ANTIPATTERN",
                "TA_LADDER_MISSING",
            } <= w06_codes,
            str(w06_codes),
        )
        check(
            "catches_partial_ta_ladder_and_names_missing_rungs",
            len(hum_findings) == 1
            and hum_findings[0].code == "TA_LADDER_INCOMPLETE"
            and "Rung 3" in hum_findings[0].message
            and "Rung 4" in hum_findings[0].message,
            str(hum_findings),
        )

        # --- House-standard units (mbm-adapt helper markup + Week 7 Addendum wording) ---
        house_dir = root / "House_W07"
        house_dir.mkdir()
        house_html = house_dir / "SCI_LAUNCH_A2_W07_L1.html"
        house_html.write_text(
            "<!DOCTYPE html><html lang='en-GB'><body>"
            "<section data-mbm-step data-mbm-keep><h2>Arrival</h2>"
            "<details data-mbm-spec><summary>Bench spec</summary><p>Last lesson's rule: leave out an anomaly.</p></details>"
            "<p>What do you remember about anomalies? Use the rule on this new case: 5.0, 5.2, 9.9.</p></section>"
            "<section data-mbm-step><h2>1 · Model (I do)</h2><p>Worked example.</p></section>"
            "<section data-mbm-step data-mbm-keep><h2>2 · Live Check (We do)</h2>"
            "<div data-mbm-check='mean'><button data-mbm-opt data-correct>3.9</button>"
            "<button data-mbm-opt data-trap='kept-anomaly'>4.65</button>"
            "<div data-mbm-remodel hidden>Fresh picture: darts.</div></div>"
            "<p data-mbm-scaffold='stems'>Stems</p></section>"
            "<section data-mbm-step data-mbm-keep><h2>3 · Solo Run (Independent)</h2></section>"
            "</body></html>",
            encoding="utf-8",
        )
        house_ta = house_dir / "SCI_LAUNCH_A2_W07_L1_TA_Brief.docx"
        _write_test_docx(
            house_ta,
            [
                ("Heading1", "Support adult"),
                (None, "(1) silently point to the Bench spec box and wait 10 seconds; (2) ask one locate-the-clue question; "
                       "(3) model a parallel example on a mini-whiteboard, wipe it, and let the pupil do the real one; "
                       "(4) switch to diagram or spoken answer if writing is the barrier."),
            ],
        )
        _, _, house_findings = run_adaptive_audit([house_dir], {"arrival", "hinge", "remodel", "ta_ladder"})
        check("house_markup_and_anchored_recall_clean", len(house_findings) == 0, str(house_findings))
        scribe_dir = root / "Scribe_W07"
        scribe_dir.mkdir()
        _write_test_docx(scribe_dir / "SCI_BUILD_A2_W07_L1_TA_Brief.docx",
                         [("Heading1", "TA Role"), (None, "If writing stalls, use verbatim adult scribing.")])
        _, _, scribe_findings = run_adaptive_audit([scribe_dir], {"ta_ladder"})
        check("adult_scribing_flagged", any(f.code == "TA_OVERPROMPT_ANTIPATTERN" for f in scribe_findings), str(scribe_findings))
        check("report_only_exit_zero", main([str(scribe_dir), "--counts-only"]) == 0)

        # Verify --checks filter isolation
        _, _, only_ta = run_adaptive_audit([root], {"ta_ladder"})
        check(
            "checks_flag_isolates_ta_ladder_only",
            len(only_ta) > 0 and all(f.check == "ta_ladder" for f in only_ta),
            str(only_ta),
        )

        # v17 ruling 14 Dec 2026: lesson companions and the page-kind tag.
        pk_root = root / "PageKind"
        (pk_root / "Revision" / "Last_week").mkdir(parents=True)
        (pk_root / "Lessons_W07").mkdir(parents=True)
        bare = "<!DOCTYPE html><html><head>{meta}<title>T</title></head><body><h2>Main task</h2><p>Sort the cards.</p></body></html>"
        tag = '<meta name="mbm-page-kind" content="activity">'
        (pk_root / "Revision" / "Last_week" / "CD_MON_P1.html").write_text(bare.format(meta=tag), encoding="utf-8")
        (pk_root / "Revision" / "Last_week" / "CD_MON_P2.html").write_text(
            bare.format(meta="<meta content='TEST' name='mbm-page-kind'>"), encoding="utf-8")
        (pk_root / "Revision" / "Last_week" / "CD_MON_P3.html").write_text(bare.format(meta=""), encoding="utf-8")
        (pk_root / "Lessons_W07" / "SCI_GROW_A2_W07_P1.html").write_text(bare.format(meta=tag), encoding="utf-8")
        (pk_root / "Lessons_W07" / "SCI_GROW_A2_W07_P1_give_out_cards.html").write_text(bare.format(meta=""), encoding="utf-8")
        (pk_root / "Lessons_W07" / "SCI_GROW_A2_W07_P1_staff_sheet.html").write_text(bare.format(meta=""), encoding="utf-8")
        pk_skipped: List[str] = []
        pk_arts, _, pk_findings = run_adaptive_audit([pk_root], {"arrival", "hinge", "remodel", "ta_ladder"},
                                                     page_kind_out=pk_skipped)
        pk_files = sorted(Path(a.rel_file).name for a in pk_arts)
        check("companions_give_out_cards_and_staff_sheet_skipped",
              not any("give_out_cards" in f or "staff_sheet" in f for f in pk_files), str(pk_files))
        check("page_kind_honoured_under_revision_both_kinds_any_attr_order",
              sorted(Path(s.split(" (")[0]).name for s in pk_skipped) == ["CD_MON_P1.html", "CD_MON_P2.html"]
              and "CD_MON_P1.html" not in pk_files and "CD_MON_P2.html" not in pk_files, f"{pk_skipped} {pk_files}")
        check("untagged_revision_page_still_a_lesson", "CD_MON_P3.html" in pk_files, str(pk_files))
        check("page_kind_outside_revision_is_error_and_still_checked",
              any(f.code == "PAGE_KIND_OUTSIDE_REVISION" and f.severity == "ERROR"
                  and f.rel_file.endswith("SCI_GROW_A2_W07_P1.html") for f in pk_findings)
              and "SCI_GROW_A2_W07_P1.html" in pk_files, f"{pk_findings} {pk_files}")

    if failures:
        for line in failures:
            print(line, file=sys.stderr)
        print(f"SELFTEST FAILED ({len(failures)}/{tests_run} failed)", file=sys.stderr)
        return 1

    print(f"SELFTEST PASS ({tests_run}/{tests_run} checks ok)")
    return 0


# ============================================================================
# 5. CLI ENTRYPOINT & REPORTING
# ============================================================================
def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="adaptive_teaching_lint.py",
        description=(
            "Read-only stdlib-only linter auditing attendance-safe Arrival anchors, "
            "diagnostic Hinge Checks, Re-Model pivots / WS->I fading, and "
            "Least-Help-First TA ladders across HTML and DOCX files."
        ),
    )
    p.add_argument("paths", nargs="*", type=Path, help="Lesson folder(s) or .html/.docx file(s).")
    p.add_argument(
        "--checks",
        default="all",
        help="Comma-separated checks: arrival,hinge,remodel,ta_ladder or 'all' (default: all).",
    )
    p.add_argument(
        "--require-ta-on-all",
        action="store_true",
        help="Treat missing TA ladders on standalone HTML lessons (with no paired TA_Brief) as ERROR.",
    )
    p.add_argument("--strict-warnings", action="store_true", help="Exit non-zero on WARN as well as ERROR.")
    p.add_argument("--counts-only", action="store_true", help="Print one-line summary counts only.")
    p.add_argument("--json", action="store_true", dest="json_out", help="Emit JSON report to stdout.")
    p.add_argument("--csv", action="store_true", dest="csv_out", help="Emit RFC-4180 CSV to stdout.")
    p.add_argument("--selftest", action="store_true", help="Run built-in unit tests and exit.")
    p.add_argument("--verbose", action="store_true", help="Verbose selftest output.")
    return p


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.selftest:
        return run_selftests(verbose=args.verbose)

    if not args.paths:
        parser.error("Provide at least one folder or file path, or pass --selftest.")

    for p in args.paths:
        if not p.exists():
            print(f"[ERROR] Path not found: {p}", file=sys.stderr)
            return 2

    valid_checks = {"arrival", "hinge", "remodel", "ta_ladder"}
    if args.checks.strip().lower() == "all":
        enabled = set(valid_checks)
    else:
        enabled = {c.strip().lower() for c in args.checks.split(",") if c.strip()}
        unknown = enabled - valid_checks
        if unknown:
            parser.error(
                f"Unknown check(s): {', '.join(sorted(unknown))} "
                "(choose from arrival,hinge,remodel,ta_ladder,all)"
            )

    page_kind_skipped: List[str] = []
    artifacts, units, findings = run_adaptive_audit(
        args.paths,
        enabled_checks=enabled,
        require_ta_on_all=args.require_ta_on_all,
        page_kind_out=page_kind_skipped,
    )

    errors = sum(1 for f in findings if f.severity == "ERROR")
    warns = sum(1 for f in findings if f.severity == "WARN")
    by_check: Dict[str, int] = {}
    for f in findings:
        by_check[f.check] = by_check.get(f.check, 0) + 1

    failed = errors > 0 or (args.strict_warnings and warns > 0)

    if args.json_out:
        print(
            json.dumps(
                {
                    "scanned_files": len(artifacts),
                    "lesson_units": len(units),
                    "errors": errors,
                    "warnings": warns,
                    "counts_by_check": by_check,
                    "not_a_lesson_page_kind": page_kind_skipped,
                    "findings": [dataclasses.asdict(f) for f in findings],
                },
                indent=2,
                ensure_ascii=False,
            )
        )
        return 0  # report-only: findings never block

    if args.csv_out:
        writer = csv.writer(sys.stdout, lineterminator="\n")
        writer.writerow(["severity", "check", "code", "unit", "file", "message", "fix"])
        for f in findings:
            writer.writerow(
                [f.severity, f.check, f.code, f.unit_key, f.rel_file, f.message, f.fix]
            )
        return 0  # report-only: findings never block

    status = "FINDINGS" if failed else ("WARN" if warns > 0 else "PASS")
    summary = "  ".join(f"{k}={v}" for k, v in sorted(by_check.items())) if by_check else "clean"
    print(
        f"[{status}] files={len(artifacts)}  units={len(units)}  "
        f"errors={errors}  warnings={warns}  not_a_lesson_page_kind={len(page_kind_skipped)}  ({summary})"
    )
    if not args.counts_only and page_kind_skipped:
        print(f"\n  Not a lesson (page-kind), left out of the lesson checks: {len(page_kind_skipped)}")
        for item in page_kind_skipped:
            print(f"    - {item}")

    if not args.counts_only and findings:
        cur_unit: Optional[str] = None
        for f in findings:
            if f.unit_key != cur_unit:
                cur_unit = f.unit_key
                print(f"\n  Unit: {cur_unit}")
            print(f"    - [{f.severity}/{f.check}] {f.code} @ {f.rel_file}: {f.message}")
            print(f"      Fix: {f.fix}")

    return 0  # report-only: findings never block


if __name__ == "__main__":
    sys.exit(main())

