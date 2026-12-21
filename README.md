# Lesson download release for GROW Science

This is a separate delivery branch. Never merge it into the Lessons site source.

The ten worksheets for weeks 3A to 7B come from Lessons #1164 at `ba81d16e4dab4a206875d497c78165830bad882f`. Their addresses are unchanged. The remaining 5,076 downloads match the previous release at `8dbf2b3c4a33a5172ffa1ab35cf5a99ea0ce1b82`. Keep that revision for recovery. No Humanities files or bookmark mappings change.

The download tree is `1706bd6e4eb36ec1e5c4f99fd3c7fb56e2d675a4` with 5,086 paths and 1,002,168,233 bytes. The recovery inventory SHA-256 is `d7223f506527782c1084736c8dbc7d8312aa4aace292586fe183b320e7218f03`. All 23 replacement routes, including the ten updated versions, refuse missing or incomplete storage to avoid sending a superseded copy.

Run `node build.mjs && node check.mjs` in a clean checkout. Follow the workflow to verify all eight older bookmarks, the local Worker, and the recovery archive. A branch push runs checks only. Require a matching website admission and successful checks before changing the active version. Compare the public service with `python checks/baseline.py` after activation and restore the previous working version on failure.
