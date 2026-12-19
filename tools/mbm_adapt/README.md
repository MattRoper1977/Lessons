# mbm-adapt: no-shame adaptive helper for lesson pages

An opt-in helper that lets the adult in the room adapt a lesson live. It changes
**scaffolding, timing and which optional steps run. It never changes the target.**
Everyone keeps the same question on the board.

- Client-side only, one file, no dependencies, works from `file://`.
- Memory only: no localStorage, sessionStorage, IndexedDB or cookies. Nothing
  about any pupil is held. Closing the tab wipes it.
- The teacher drives it from a small pill bottom-left (the board is not
  interactive). The panel closes after each choice so it never sits over the board.
- A page with no `data-mbm-*` markup is left exactly as it was.

## What the adult can do

| Control | What it does | Never does |
|---|---|---|
| **Time left: Full (40m) · Tight (20m) · Rescue (12m)** | Skips steps marked `data-mbm-trim`, in both directions, using the page's own Next/Back. The pill shows "Step 2 of 5" over the kept steps. | Trim a `data-mbm-keep` step (the spine: Arrival, Live Check, Solo Run, Sign-Off). |
| **Fade in / out: + Worked row 1 · + Word bank and stems · + Spoken or diagram route** | Each starts closed and toggles on and off live, so prompts fade as the room gets going. | Touch the question. |
| **Fade all → I** | Turns every toggle off at once when pens are moving. The collapsed pill names any toggle still live ("on: Stems"). | |
| **90s re-model** | Opens the check's `data-mbm-remodel` drawer (fresh visual counter-examples), with a silent 90-second pacing bar and "Close and re-poll", which resets the same question. | Show a countdown number or a sound. |
| **Help: Full help · Hint · Try first** | Shows or hides `full` / `hint` scaffolds. Full help opens the Bench spec; Try first closes it. At Hint the Bench spec opens on its own after its delay (default 40 s) and its key row glows. | |
| **Sharp** | Shows one stretch item (NS+). | |
| **Tagged hinge options** | The adult taps the option most of the room chose. A wrong option opens only the micro-repair (re-model) for its misconception and glows the part of the screen it points at; "Try the same question again" closes it. The right option shows "Banked". | Colour any option right or wrong. Show a score. |
| **Copy Arrival link** | Builds the next lesson's address with `#recall=` and the check tags the room tripped on (max 2). | Carry a name: the next page only accepts tags in its own recall bank. |

On the next lesson, `#recall=tag1,tag2` (or `?recall=`) fills Arrival's recall
slot with those retrieval items plus one older throwback, and sets the usual
warm-up aside. Unknown words in the address are dropped.

If the page keeps its Back button bottom-left, pass `"mount":".tools"` (or any toolbar selector) so the pill sits in the page's own teacher toolbar and opens downward.

The helper skips trimmed steps only when the adult steps with Next/Back or a nav key. A direct jump (a stage pill) to a trimmed step is the adult's choice and is honoured.

Keys (Alt so they never clash with the page or the Live-Teach kit):
Alt+1/2/3 time left, Alt+T open/close the pill, Alt+F fade all toggles, Alt+H open/close the 90 s re-model, Alt+S open/close the Bench spec, Esc closes the re-model (and re-polls) or the panel.

## Markup contract

See the header of `mbm-adapt.js` and the worked page `demo.html`. In short:

```html
<section data-mbm-step data-mbm-keep>…</section>            <!-- spine step -->
<section data-mbm-step data-mbm-trim="tight">…</section>    <!-- gone at Tight and Rescue -->
<section data-mbm-step data-mbm-trim="rescue">…</section>   <!-- gone at Rescue only -->
<div data-mbm-target>the question, read-only to the helper</div>
<p data-mbm-scaffold="worked|stems|route|full|hint">…</p>
<details data-mbm-spec data-mbm-spec-after="40"><summary>Bench spec</summary>… <tr data-mbm-spec-row>…</details>
<div data-mbm-check="mean-anomaly">
  <button data-mbm-opt data-correct>…</button>
  <button data-mbm-opt data-trap="kept-anomaly">…</button>
  <div data-mbm-repair="kept-anomaly" data-mbm-highlight="[data-mbm-spec-row]">… <button data-mbm-again>Try the same question again</button></div>
  <div data-mbm-clear>Banked …</div>
</div>
<script type="application/json" id="mbm-adapt-config">{"next":"#next","prev":"#prev","nextLesson":"../NEXT/NEXT.html"}</script>
```

Check tags and trap codes are short lowercase words (`a-z 0-9 _ -`, up to 32).

## Putting it in a page

```sh
python3 tools/mbm_adapt/inject.py PAGE.html            # inline it before </body>, idempotent
python3 tools/mbm_adapt/inject.py PAGE.html --check    # exit 1 if the inlined copy is stale
```

## Proving it works

```sh
node tools/mbm_adapt/gate.js                 # the demo page
node tools/mbm_adapt/gate.js path/to/page.html
```

46 checks over `file://`, including: kept steps only in Tight and Rescue (forward,
back and by arrow key), toggles fade in and out, Bench spec auto-open, each trap
opens only its repair with no right/wrong colouring, every target byte-identical
after all modes (with a negative control), recall drops unknown words, zero
storage or cookie touches, zero network requests, and a page with no markup is
untouched.

## Not in this helper, on purpose

- Pupil-input signals (rapid taps, blank-box freeze, pointer jitter): the board
  is driven by the adult, so these would measure the adult, not the pupil.
- Reading a pupil's six-axis record into a lesson: one pupil's profile on a
  shared board singles them out.
- Spaced repetition that remembers between lessons: needs storage.

## Adaptive-teaching lint (report only)

`adaptive_teaching_lint.py` (standard library only, read-only) reports on four
standards: anchored Arrival, diagnostic hinge, re-model + fade, and the
least-help-first adult ladder. It **never blocks**: exit code is 0 whatever it
finds. Run it on Week 7+ lessons only, never on observation-week pages.

```sh
python3 tools/mbm_adapt/adaptive_teaching_lint.py --selftest        # 17 checks
python3 tools/mbm_adapt/adaptive_teaching_lint.py PATH --counts-only
```

House tuning over the original: anchored recall (last lesson's rule or diagram
on screen, applied to a new case) satisfies the Arrival rule, so it agrees with
the pedagogy audit; it reads the helper's markup (`data-mbm-step`, `-opt`,
`-trap`, `-remodel`, `-scaffold`, `-spec`) and the school's "(I do)" / "(We do)"
labels; ladder rungs match the Week 7 staff-card wording; an adult scribing for
the pupil is flagged, not counted as a rung; a file's own name beats its folder
when grouping a lesson.

### What is not a lesson

Two kinds of page are left out of the lesson checks (both this lint and the
pedagogy audit), and each run says how many and which:

- **Companions** of a lesson board: `_give_out_cards` and `_staff_sheet` pages
  (with the other companion names already listed in the lint).
- **Tagged activity and test pages under `Revision/`**: a page that carries
  `<meta name="mbm-page-kind" content="activity">` (or `content="test"`) in its
  head. The tag is honoured only under a `Revision/` folder. Anywhere else it is
  reported as an error (`PAGE_KIND_OUTSIDE_REVISION`) and the page is still
  checked as a lesson, so a real lesson cannot opt itself out. The report line
  `not_a_lesson_page_kind=N` and the list under "Not a lesson (page-kind)" keep
  the exclusion visible from week to week.
