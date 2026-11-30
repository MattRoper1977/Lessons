# mbm-read: paper tints, reading ruler and a print QR for lesson pages

An opt-in helper for pupils who find dense text hard to track or glaring to read.
It is not injected into any lesson by this folder. Landing it on live lessons goes
through the lesson swap route, one batch at a time.

- Client-side only, one file, no dependencies, works from `file://`.
- Memory only, like mbm-adapt: no localStorage, sessionStorage, IndexedDB or cookies.
  Closing the tab resets it. Nothing about any pupil is held.
- Does nothing until the **Aa** button (bottom-left) is pressed. It sits above the
  mbm-adapt pill when both are on a page.
- Never changes lesson content. Plain arrow keys are left to the lesson.

## What it does

| Control | What it does |
|---|---|
| **Paper tint: Off · Cream · Sage · Sky · Rose** | A click-through layer that multiplies the page colours, so it works on any lesson design. High Contrast outranks it: under `.hc` or `[data-contrast=high]` the tint stands down. |
| **Reading ruler** (Alt+R) | Dims the page above and below a clear band that follows the pointer. Alt+↑ / Alt+↓ move it one line; Alt+[ / Alt+] narrow or widen it. |
| **Print QR** (inject with `--qr`) | Print-only footer: a QR code and the readable address of the live page, so a pupil holding paper can reopen the lesson. Hidden on screen. |

The QR is drawn at build time as an inline SVG (`pip install segno` on the machine
that runs the injector). The page carries no QR library and does no work for it.
The live address is built from the page's path under `https://madebymatt.uk/Lessons/`.
`--qr` refuses (skips the page, exit 2) any page that asks not to be indexed, and any
`_` working folder, Games, staff, teacher, TA, answer or review-record path, so a QR
never points paper at a hidden page.

## Use

```sh
python3 tools/mbm_read/inject.py PAGE.html                    # reading aids
python3 tools/mbm_read/inject.py PAGE.html --qr               # + print QR footer
python3 tools/mbm_read/inject.py PAGE.html --out COPY.html    # write a copy
python3 tools/mbm_read/inject.py PAGE.html --check            # exit 1 if stale or missing
python3 tools/mbm_read/inject.py --self-test
```

Idempotent: the block between `<!-- mbm-read:start -->` and `<!-- mbm-read:end -->`
is replaced on a re-run. Injecting changes the page bytes, so re-sync the folder's
SHA256SUMS.txt in the same change.

## Known limits

- Most paper that reaches pupils is the PDF packs (Pupil Resources, Tier Packs),
  not the browser print of a lesson page. Several lesson pages print as a blank
  page today, so with `--qr` they print the QR alone. Stamping the QR on the PDF
  packs belongs in the pack engine, which is frozen until after 11 Dec.
- The tint is a multiply layer. On a dark page it darkens the light text slightly;
  that is expected and Off is one tap away.
