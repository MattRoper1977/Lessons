"""Text rules for cleaning build artefacts out of exported lesson files.

Every rule is a (regex, replacement, kinds) triple. `kinds` says which kind of
document the rule applies to:

  pupil  - Tier packs, word pages, knowledge organisers, pupil resources and
           the visible text of slide decks. Pupils never see marking codes.
  staff  - Staff answers, TA briefs, teacher and cover plans, teacher notes,
           speaker notes. Marking codes stay, and the footer carries a key.
  mixed  - Editable packs: staff and pupil pages in one document. Only the
           exact pupil sentences are rewritten; staff code guidance stays.

The rules are applied in order to one paragraph of text at a time.
"""
import re

ALL = {"pupil", "staff", "mixed"}
PUPIL = {"pupil"}
NOT_STAFF = {"pupil", "mixed"}

EVIDENCE_SYSTEM = "your school's evidence or tracking system"

# Provenance written by the authoring tool into staff answers, teacher notes
# and speaker notes: a source path and git revision, then a workbook path and
# a spreadsheet row/cell locator. PDFs sometimes split these into separate
# paragraphs, so each clause is its own rule.
_WORKBOOK = (
    r"Workbook:\s*\S+?\.xlsx;\s*(?:BUILD|GROW|LAUNCH)(?:\s+W)?\s+Weekly\s*-\s*"
    r"(?:Autumn|Spring|Summer)\s+(?:[A-Z]{1,2}\d{1,4}\s+\S+?;\s*)?[A-Z]{1,2}\d{1,4}"
)

# A quoted or bare sheet locator such as 'GROW Weekly - Autumn'!C143
_LOC = r"'?(?:BUILD|GROW|LAUNCH) Weekly - (?:Autumn|Spring|Summer)'?![A-Z]{1,2}\d{1,4}"

RULES = [
    # --- B: spreadsheet locators, git revisions, authoring paths -------------
    (re.compile(r"Source:\s*\S+?\.html;\s*revision\s+[0-9a-f]{7,40}\.\s*"), "", ALL),
    (re.compile(_WORKBOOK + r"\s+above\.\s*"), "", ALL),
    (re.compile(_WORKBOOK + r"\s*:?\s*"), "Scheme outcome: ", ALL),
    (re.compile(r"The workbook says online\.\s*Preserve the accepted prepared offline source-card route;\s*"),
     "Where schemes specify online research, use the prepared offline source cards; ", ALL),
    (re.compile(r"\bWeekly line [A-Z]{1,2}\d{1,4}:\s*"), "Scheme outcome: ", ALL),
    (re.compile(r"Workbook: (?:BUILD|GROW|LAUNCH) Weekly - (?:Autumn|Spring|Summer) [A-Z]{1,2}\d{1,4}:\s*"),
     "Scheme outcome: ", ALL),
    (re.compile(r"three workbook cells at once: " + _LOC + r", [A-Z]{1,2}\d{1,4} and [A-Z]{1,2}\d{1,4}\."),
     "three scheme outcomes at once.", ALL),
    (re.compile(r"Trace:\s*" + _LOC + r"(?:\s*\u00b7\s*" + _LOC + r")*\s*"), "", ALL),
    (re.compile(r"(SoW:\s*)" + _LOC + r"\s*[-\u2013\u2014]\s*"), r"\1", ALL),
    (re.compile(r"\s*\u00b7\s*" + _LOC), "", ALL),
    (re.compile(_LOC + r"\s*"), "", ALL),
    (re.compile(r"Inherited source: [^@]{0,160}@ [0-9a-f]{40}\.\s*"), "", ALL),
    (re.compile(r"Earlier W1 snapshot/W2\S{1,3}3 returned-pack limitation is preserved in "
                r"LESSON_SOURCE\.json; no later main-tree verification is asserted\.\s*"), "", ALL),

    # school timetable slots (period number and clock time) -------------------
    (re.compile(r"\s*\u00b7\s*P[1-7] \d{1,2}:\d{2}\s*[\u2013-]\s*\d{1,2}:\d{2}"
                r"(?: and P[1-7] \d{1,2}:\d{2}\s*[\u2013-]\s*\d{1,2}:\d{2})?"), "", ALL),
    (re.compile(r"\bP[1-7] \d{1,2}:\d{2}\s*[\u2013-]\s*\d{1,2}:\d{2}"
                r"(?: and P[1-7] \d{1,2}:\d{2}\s*[\u2013-]\s*\d{1,2}:\d{2})?"), "", ALL),

    # --- A: anonymisation tokens ---------------------------------------------
    (re.compile(r"Source evidence mapping remains \[AWARD\]\s*\[QUAL\];"),
     "Source evidence is mapped to specification criteria only;", ALL),
    (re.compile(r"\s*\[AWARD\]\s*\[QUAL\] names remain masked\."), "", ALL),
    (re.compile(r"No \[AWARD\] or \[QUAL\] assessment alignment is newly asserted\."),
     "No new assessment alignment is asserted.", ALL),
    (re.compile(r"grades or \[AWARD\] evidence"), "grades or award evidence", ALL),
    (re.compile(r"\[AWARD\]\s*\[QUAL\] route"), "Portfolio route", ALL),
    (re.compile(r"\[AWARD\]\s*\[QUAL\]"), "mapped specification criteria", ALL),
    (re.compile(r"\s?\[(?:AWARD|QUAL)\]"), "", ALL),
    (re.compile(r"\b(?:on|in)\s+\[SYS\]"), "in " + EVIDENCE_SYSTEM, ALL),
    (re.compile(r"\[SYS\]"), EVIDENCE_SYSTEM, ALL),

    # --- unfilled template slots ---------------------------------------------
    (re.compile(r"record E for — against the pupil’s target"),
     "record E against the pupil’s own target", ALL),
    (re.compile(r"record E for — against the pupil's target"),
     "record E against the pupil's own target", ALL),

    # glued week number in staff answers ("Week7 reviews ...") ---------------
    (re.compile(r"\bWeek(\d{1,2})\b"), r"Week \1", ALL),

    # --- C: a "Version" blank inside an evaluation line -----------------------
    (re.compile(r"Date(\s*_{3,}\s*)Version\s*_{3,}"), r"Date\1", ALL),
    (re.compile(r"Date/Version(\s*_{3,})"), r"Date\1", ALL),

    # --- E: marking codes on pupil text --------------------------------------
    (re.compile(r"Hear feedback \(VF\) and one next step \(NS\(\+\)\)\. Edit one part \(//\)\."),
     "Hear feedback and one next step. Edit one part.", ALL),
    (re.compile(r"VF: hear one comment\. NS\(\+\): name a next step\. //: edit one part\. \?: ask for a read-back\."),
     "Hear one comment. Name a next step. Edit one part. Ask for a read-back.", ALL),
    (re.compile(r"\s\(//\)"), "", PUPIL),
    (re.compile(r"\s\(VF\)"), "", PUPIL),
    (re.compile(r"\s\(NS\(\+\)\)"), "", PUPIL),
]

# C: the blank version stamp in the footer of every page.
VERSION_RE = re.compile(r"Version\s*_{3,}")

# The marking-code key that replaces the blank version stamp on staff pages.
KEY_STANDARD = [("Key:", ""), ("VF", "Verbal feedback"), ("WS", "With support"),
                ("I", "Independent"), ("NS(+)", "Next step/stretch"),
                ("E", "Evidence"), ("R", "Pupil response"), ("//", "Pupil edit"),
                ("?", "Revisit")]
KEY_COVER = [("Key (log only if seen):", "")] + KEY_STANDARD[1:]


def key_for(path):
    return KEY_COVER if "Teacher_and_Cover_Plan" in path else KEY_STANDARD


def key_text(key):
    """Plain-text key with a non-breaking space between each code and label."""
    head, rest = key[0][0], key[1:]
    return head + " " + " · ".join(c + " " + l for c, l in rest)


def kind_for(path, part="body"):
    name = path.rsplit("/", 1)[-1]
    if part == "notes":
        return "staff"
    if any(k in name for k in ("Staff_Answers", "TA_Brief", "Teacher_and_Cover_Plan",
                               "Teacher_Notes", "Teacher_Plan")):
        return "staff"
    if "Editable_Pack" in name:
        return "mixed"
    return "pupil"


def clean_text(text, kind):
    """Apply every rule for this kind. Returns the new text."""
    for rx, repl, kinds in RULES:
        if kind in kinds:
            text = rx.sub(repl, text)
    return text


def rule_matches(text, kind):
    """Yield (start, end, replacement) for the first rule that matches, in
    order, so callers that must edit text split across runs can apply one
    match at a time and re-scan."""
    for rx, repl, kinds in RULES:
        if kind not in kinds:
            continue
        m = rx.search(text)
        if m:
            return m.start(), m.end(), m.expand(repl) if "\\" in repl else repl
    return None
