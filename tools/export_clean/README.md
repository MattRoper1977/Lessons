# Export cleaner and publish hygiene gate

The lesson exports (PDF, Word, slides, web pages) were baked by an outside
authoring tool that is not in this repository. These tools clean the exported
files in place and check that nothing internal reaches a public file.

| file | what it does |
|---|---|
| `rules.py` | the wording rules, one list, applied to one paragraph at a time |
| `clean_exports.py` | rewrites files in place: PDF content streams (keeps fonts and line layout), Word and slide XML runs (keeps formatting), web page text outside scripts |
| `pack_leak_scan.py` | read-only gate; exit 1 on any ERROR; `--selftest` proves it |
| `repack_zips.py` | previews or refreshes matching tracked ZIP members, indexes and listed checksums in selected packs |
| `sync_sums.py` | refreshes `SHA256SUMS.txt` lines for changed files |

## What the cleaner changes

- `[SYS]` -> "your school's evidence or tracking system"; `[AWARD] [QUAL]` -> "mapped specification criteria" (or the sentence is dropped where it only said the names are masked).
- Spreadsheet locators (`Weekly line C44:`, `Workbook: ... .xlsx; LAUNCH Weekly - Autumn B44 ...`, `'GROW Weekly - Autumn'!C143`), git revisions and authoring paths are removed; an outcome keeps the label "Scheme outcome:".
- The blank `Version ______` footer is removed on pupil sheets. On staff pages (staff answers, TA briefs, teacher and cover plans, editable packs) it is replaced by the marking-code key: codes bold, labels slate, a non-breaking space between each code and its label. Cover plans get the "log only if seen" wording.
- Pupil sheets lose the bracketed codes `(//)`, `(VF)`, `(NS(+))`; staff guidance keeps them.
- Unfilled `record E for —` slots and school period times (`P5 12:50–13:30`) are removed.

A changed PDF paragraph is re-wrapped with the font's own widths and never
grows: it is squeezed horizontally (down to 85%) instead. Each paragraph's
tagged `/ActualText` copy is cleaned too, so screen readers and search engines
see the same words. PDFs from the other generators are fixed line by line.

## Use

```sh
python3 tools/export_clean/clean_exports.py --dry-run PATH ...   # list what would change
python3 tools/export_clean/clean_exports.py PATH ...
python3 tools/export_clean/sync_sums.py
python3 tools/export_clean/pack_leak_scan.py --selftest
python3 tools/export_clean/pack_leak_scan.py --include-html PATH ...
```

Needs `pymupdf` for the cleaner and `pypdf python-docx python-pptx` for the gate.
The gate never flags BASE, TRACK or SUMMIT; `--check-school-pathway` warns on
BUILD, GROW and LAUNCH in web lesson text.

### Science export maintenance

For older exports, the optional --legacy-science-folder argument takes the
reviewed old directory name without slashes. Omit it to leave folder names
alone. It applies to visible text and PDF link targets. Only links to this
Lessons repository, the Education site and relative routes are eligible.
Check the destinations and generated pages before distributing any files.

From the repository root, preview repacking after cleaning loose files in an
isolated working tree. Use a base revision containing the original files and
select the complete pack directory containing its index and checksum list.

    python3 tools/export_clean/repack_zips.py --base HEAD --dry-run Science/Teaching_Packs
    python3 tools/export_clean/test_export_clean.py

Review the loose changes and preview before replacing --dry-run with --write.
Only tracked PDF, DOCX, PPTX and HTML copies with the original name and
bytes are eligible. Indexed ZIPs use their member maps. Older collections
without a map require a unique match in the pack. The tool leaves source
records alone. It does not publish downloads or update publication approvals.
