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
    r"(?:Autumn|Spring|Summer)\s+(?:[A-Z]{1,2}\d{1,4}\s+\S+?\s*[;,/]\s*)?[A-Z]{1,2}\d{1,4}"
)

# A quoted or bare sheet locator such as 'GROW Weekly - Autumn'!C143
_LOC = r"'?(?:BUILD|GROW|LAUNCH) Weekly - (?:Autumn|Spring|Summer)'?![A-Z]{1,2}\d{1,4}"

# Only a reviewed folder supplied explicitly for this clean-up is eligible.
# Do not infer the old place name from arbitrary URLs or other Science folders.
_URI_RULES = []


def set_science_folder(folder=None):
    if folder is not None and (
        not re.fullmatch(r"Science_[A-Z][a-z]+", folder)
        or folder in {"Science_Build", "Science_Grow", "Science_Launch"}
    ):
        raise ValueError("expected the legacy Science directory name only")
    _URI_RULES.clear()
    if folder:
        old = re.escape(folder) + r"/\s*"
        served = "https://madebymatt.uk/Lessons/Science/"
        blob = r"https://github\.com/MattRoper1977/Lessons/blob/[0-9A-Za-z._-]+/\s*"
        site = r"https://madebymatt\.uk/Lessons/"
        _URI_RULES.extend([
            (re.compile("(?:" + blob + "|" + site + ")" + old), served),
            (re.compile(r"(/Lessons/|(?:\.\.?/)*)" + old), r"\1Science/"),
        ])


def clean_uri(uri):
    """Only rewrite the opening route. Leave wording, queries and fragments alone."""
    for rx, repl in _URI_RULES:
        m = rx.match(uri)
        if m:
            return m.expand(repl) + uri[m.end():]
    return uri


def _text_rules():
    # In visible text require a token boundary, never a substring of a URL.
    for rx, repl in _URI_RULES:
        yield re.compile(r"(?<![^\s(\"'<>])" + rx.pattern), repl, ALL
    yield from RULES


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

    # a served URL that the generator wrapped after a slash
    (re.compile(r"(https://madebymatt\.uk/Lessons/Science/[A-Za-z]+/)\s+(?=\S+\.html)"), r"\1", ALL),
    # conversion records in the older Autumn 1 teaching packs
    (re.compile(r"(?:Source file|Historical conversion source) Git blob:\s*[0-9a-f]{40}\b\.?\s*"), "", ALL),
    (re.compile(r"Historical conversion source:\s*[0-9a-f]{40}\b\.?\s*"), "", ALL),
    (re.compile(r"Current source link \(mutable\):\s*"), "Lesson link: ", ALL),
    # a clock slot given as the day a lesson is taught
    (re.compile(r"\b(?:Mon|Tues|Wednes|Thurs|Fri)day P[1-7], \d{1,2}:\d{2}\s*[-\u2013]\s*\d{1,2}:\d{2}\.\s*"), "", ALL),
    (re.compile(r"(Lesson [AB]) on (?:Mon|Tues|Wednes|Thurs|Fri)day\s+\d{1,2}:\d{2}\s*[-\u2013]\s*\d{1,2}:\d{2}"),
     r"\1 in its usual slot", ALL),

    # school timetable slots (period number and clock time) -------------------
    (re.compile(r"\s*\u00b7\s*P[1-7] \d{1,2}:\d{2}\s*[\u2013-]\s*\d{1,2}:\d{2}"
                r"(?: and P[1-7] \d{1,2}:\d{2}\s*[\u2013-]\s*\d{1,2}:\d{2})?"), "", ALL),
    (re.compile(r"\bP[1-7] \d{1,2}:\d{2}\s*[\u2013-]\s*\d{1,2}:\d{2}"
                r"(?: and P[1-7] \d{1,2}:\d{2}\s*[\u2013-]\s*\d{1,2}:\d{2})?"), "", ALL),

    # --- A: anonymisation tokens ---------------------------------------------
    # In the Science staff packs one [SYS] token stands for several different
    # cut names (a school-science safety body, the pupil's individual plan,
    # the evidence app), so the sentence-shaped rules come first and the
    # generic fallbacks at the end only catch what is left.
    (re.compile(r"publicly accessible \[SYS\]\s+\[QUAL\]\s+Enzymes\s+and\s+\[QUAL\]\s+Iodine"),
     "publicly accessible school-science safety guidance on enzymes and iodine", ALL),
    (re.compile(r"full member-only \[QUAL\] method and \[SYS\] were"),
     "full member-only safety method and guidance were", ALL),
    (re.compile(r"risk assessment and \[SYS\] guidance"),
     "risk assessment and school-science safety guidance", ALL),
    (re.compile(r"(pupil|learner)(['’]s) own \[SYS\] target"), r"\1\2 own plan target", ALL),
    (re.compile(r"the \[SYS\] carries their (?:EHCP|\[SYS\])-linked and \[SYS\] targets"),
     "the app carries their EHCP-linked and other plan targets", ALL),
    (re.compile(r"(pupil|learner)(['’]s) \[SYS\] where"), r"\1\2 individual plan where", ALL),
    (re.compile(r"\[SYS\] strategies"), "Individual plan strategies", ALL),
    (re.compile(r"\[AWARD\]\s+\[QUAL\]\s+Paper 1 \(\[QUAL\]\) topic tests"), "GCSE Paper 1 topic tests", ALL),
    (re.compile(r"\[AWARD\]\s+\[QUAL\]\s+Paper 1 foundation"), "GCSE Paper 1 foundation", ALL),
    (re.compile(r"\[AWARD\]\s+\[QUAL\]\s+foundation topic tests and science units"),
     "GCSE foundation topic tests and qualification science units", ALL),
    (re.compile(r"\[AWARD\]\s+\[QUAL\]\s+science units"), "qualification science units", ALL),
    (re.compile(r"\[AWARD\]\s+\[QUAL\]\s+introductory science route"),
     "introductory science qualification route", ALL),
    (re.compile(r"\[AWARD\]\s+\[QUAL\]\s+(Biology Paper 1|Foundation Biology)"), r"GCSE \1", ALL),
    (re.compile(r"Assessment references \[AWARD\]\s+\[QUAL\]\s+topic checks and end-of-unit evidence "
                r"are masked as required\."),
     "Assessment uses qualification topic checks and end-of-unit evidence.", ALL),
    (re.compile(r"Source curriculum mapping is masked \[AWARD\]/\[QUAL\]\."),
     "Source curriculum mapping is to specification criteria only.", ALL),
    (re.compile(r"Planning bridge: \[AWARD\]\s+\[QUAL\]\."), "Planning bridge: qualification specification.", ALL),
    (re.compile(r"\[AWARD\]\s+\[QUAL\];\s+\[AWARD\]\s+\[QUAL\]\."), "mapped specification criteria.", ALL),
    (re.compile(r"\[AWARD\]\s+(Entry Level)"), r"\1", ALL),
    (re.compile(r"\[QUAL\]\s+Biology"), "GCSE Biology", ALL),
    (re.compile(r"centre-approved \[AWARD\] method"), "centre-approved method", ALL),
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

    # --- C: a "Version" blank after the lesson code in older footers --------
    (re.compile(r"Date and Version stay blank\."), "Date stays blank.", ALL),
    (re.compile(r"\s*·\s*[Vv]ersion\s*_{3,}"), "", ALL),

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
    for rx, repl, kinds in _text_rules():
        if kind in kinds:
            text = rx.sub(repl, text)
    return text


def rule_matches(text, kind):
    """Yield (start, end, replacement) for the first rule that matches, in
    order, so callers that must edit text split across runs can apply one
    match at a time and re-scan."""
    for rx, repl, kinds in _text_rules():
        if kind not in kinds:
            continue
        m = rx.search(text)
        if m:
            return m.start(), m.end(), m.expand(repl) if "\\" in repl else repl
    return None
