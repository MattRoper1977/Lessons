# Rehearse a smaller Lessons publication

This tool measures an existing Lessons build and can copy it into two folders for testing. The original and the source repository stay untouched. **Keep both folders together. Publishing `core/` alone would break downloads.**

Use Python 3.11 or newer. No extra packages or remote service are needed. Run these commands from the Lessons checkout. Point `BUILD` at the finished, checked `education-lessons` output containing `index.html` and `resources.json`. You can also extract a trusted build review artifact into a new directory and use that directory.

## Check the size

```sh
BUILD=../Site/domain-split/output/education-lessons
TOOL=tools/catalogue/preview_download_split.py
python -I -B "$TOOL" "$BUILD" --scope all-non-spring
```

This reads the build without making a copy. The totals count actual file bytes before compression. A positive `margin_to_800MB` means the remaining core is below the planning target of 800,000,000 bytes. This is a target for this rehearsal. Git history, source checkout size and combined hosting needs are unchanged.

The scopes are cumulative. Each row adds the files described to the previous row.

| Scope | Files added | Total moved | Bytes moved |
| --- | --- | ---: | ---: |
| `zips` (default) | 71 linked teaching packs | 71 | 300,938,048 |
| `autumn-editable` | 1,615 Autumn Word files and slide decks | 1,686 | 528,195,019 |
| `autumn-all` | 2,791 Autumn PDFs | 4,477 | 941,345,054 |
| `all-non-spring` | 619 other Word files, decks and PDFs needing review | 5,096 | 1,067,117,337 |

The final scope is a size experiment. Some materials have no term in their path or catalogue entry and may still be used in Spring. All 71 ZIPs have links on current hubs. These files still need to be available.

For a single pack, add `--only` with its exact path. Repeat this option to select more than one file in the chosen scope.

```sh
python -I -B "$TOOL" "$BUILD" --only "Science/Teaching_Packs/GROW/downloads/GROW_Science_Autumn1_W3-W7_DOCX_Collection.zip"
```

## Copy, check and recover

Choose a new folder outside the input and outside repositories. The parent directory must exist. Allow roughly one full build of free space for each split or restore.

```sh
WORK=$(mktemp -d)
python -I -B "$TOOL" "$BUILD" --scope all-non-spring --output "$WORK/split"
python -I -B "$TOOL" "$WORK/split" --verify
```

The first command using the tool writes verified copies in `core/` and `downloads/` under the split folder. It stages them temporarily in the same parent directory. Each file goes into one store. No page, catalogue entry or file content is rewritten.

The second command checks the file inventory, SHA-256 digests, summary, scenarios and route list, then makes a local HTTP GET for every moved file at its original encoded `/Lessons/…` path. Each response must return 200 with the expected byte length and SHA-256 digest. No requests go to the live site.

- `preview.json` contains `summary` for the chosen scope, `scenarios` for all fully checked scopes up to it, and a `files` manifest. An explicit `--only` selection leaves `scenarios` empty.
- `routes.csv` gives each original URL path, local target, size and SHA-256 digest.
- To inspect pages, run `python -I -B "$TOOL" "$WORK/split" --serve`. Open the printed local address and press Ctrl+C to stop. Only Lessons is served. Other sites, apps and remote assets are outside this test.
- To reassemble all original file paths and bytes, run `python -I -B "$TOOL" "$WORK/split" --restore "$WORK/restored"`. The tool checks the restored bytes against the manifest. You can independently compare the result with `diff -qr "$BUILD" "$WORK/restored"` on Linux. File timestamps, permissions and empty directories are outside the check.
- Run `python -I -B tools/catalogue/test_download_split.py` for the small unit tests. These use temporary files.

To keep a small report in CI, use a fresh working directory under `RUNNER_TEMP`. Run the same copy and verify steps there. Read `summary` and `scenarios` from the manifest only after verification succeeds. For example, if jq is available, run `jq '{scope,summary,scenarios}' "$WORK/split/preview.json"`. Leave the two trees on the temporary runner and out of the publishing step.

## Review the selection

The compressed allowlist is based on [Lessons 37e45afd](https://github.com/MattRoper1977/Lessons/tree/37e45afd969d500cdd0666bf26a9f3d471b6d020), the [published path inventory](https://github.com/MattRoper1977/Lessons/actions/runs/48996943817/job/150704291889) and [Site a4a49b50](https://github.com/MattRoper1977/mattroper1977.github.io/tree/a4a49b50b7330ecda670cfb746f0429373695500). Only ZIP, PPTX, DOCX and PDF files present in both the source tree and the build inventory were eligible. Paths and catalogue links marked Spring were excluded. Autumn names determine the middle scopes. The remaining 619 files stay in a separate review group.

Read `download_allowlist.tsv.gz` with `gzip -dc`. Each UTF-8 line has four tab-separated fields in order, with no header. They are the first eligible scope number (1 to 4), byte length, Git blob SHA-1 and exact path. Lines are sorted by scope then path. The tool checks the SHA-256 of the decompressed table, computes each selected Git blob ID from the actual build bytes, and records SHA-256 for every file. An unlisted new file stays in core. A missing, changed, newly archived or newly Spring-labelled selection stops the run. If the audit becomes stale, compare new source, catalogue and build paths and review the changed set before regenerating the table and its digest.

Leave `PUBLICATION_ARCHIVE.json` intact. Its 338 earlier versions are already served from a pinned revision. The companion catalogue and Site builder have separate checks for those files. They are excluded from this rehearsal.

## Before changing live hosting

The two folders need a host that can serve the original address from the right store, including direct bookmarks and school links. A static HTML redirect in place of a ZIP or PDF would return the wrong content. The largest downloads store alone exceeds 1 GB.

Keep the current full publication available for rollback. On a separate staging host, test original URLs, encoded names, query strings, file types, PDF range requests, school devices, offline behaviour and downloads from the hubs. Check the content digests and adapt publication checks for both stores before considering a switch. The local server demonstrates URL mapping only. It does not change live hosting or establish that an external host supports these routes.
