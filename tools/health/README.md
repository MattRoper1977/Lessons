# Website Health Centre

The Lessons workflow checks a pull request when the catalogue, selected classroom pages, or these tools change. On main it can run manually and on Mondays at 06:25 UTC. It reads the exact Site builder pin and that builder’s Apps fallback, then runs the ordinary education build. Games provides a source-size comparison only. No deployment, cleanup, history rewrite or pupil records are involved.

## Reading a result

Open Website Health Centre under Actions. Read the job summary and download the small report for the run. Open index.html locally for the review queue and the 40 largest lesson assets. The JSON contains all the findings. The split rehearsal produces split.json only after checking the pinned inventory and serving each file on loopback. See [the split guide](../catalogue/DOWNLOAD_SPLIT.md) before interpreting that number.

An over-budget projection is advisory. The default scenario reserves 200 decimal MB for new files. A missing file, failed normal build or stale split inventory needs checking before publication. The published byte counts are sums of the files in the staged folders. They differ from compressed uploads and Git history. A failed build may yield a partial report. Never publish from this job.

The check identifies missing local destinations, catalogue members, pinned download overrides, moves, printed short routes, app viewports, inline app syntax and exact digest differences. Manually confirm redirects, external access, interactive controls, print layouts and any member-only routes. A script syntax check is not a real phone or laptop test. Missing references can be intentional, especially for destinations provided by another service.

## Reproduce locally

Place the four checkouts in sibling folders called Site, Lessons, Apps and Games. Use the revisions reported by the workflow. From their parent directory, after running the ordinary publication builds into Site/domain-split/output, run the commands below with Python 3.12, lxml 6.0.1, Git and Node 22. Choose an empty output directory. Use the real outcome of the ordinary build in place of unknown.

    python -m unittest discover -s Lessons/tools/health
    python Lessons/tools/health/centre.py --root . --out health --build-status unknown --reserve-mb 200

Only reports belong in the output directory. They contain source paths, so keep them with the maintainer. The report is separate from the pupil site.

The final catalogue checks use both project checkouts and the exact Site publisher. They verify lesson evidence, exercise the catalogue and run the existing preservation controls in temporary fixtures. A failed catalogue step blocks a green check even if the size report and download rehearsal succeeded. Check the workflow result alongside the report.
