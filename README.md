# Made by Matt • Lesson download release candidate

Review only. Never merge this branch into the website source. The existing production branch and service remain unchanged.

The candidate is built from Lessons `e1cc29ce844e0851952f00a5fd211e4520d5c4a4` with download tree `a2284e1b5a1653efa4dd4aec166507fd704e90ee`. It holds 5,086 public files totalling 1,002,147,146 bytes. The comparison retained 5,063 entries unchanged. Fifteen replacements keep their addresses. Eight have new filenames. Exact old bookmarks resolve to the reviewed versions through a digest lookup. No new personal or school identifiers are needed to resolve them.

Run `node build.mjs && node check.mjs` on a clean checkout. Then run the bookmark proof against the preceding source as shown in the workflow. The build validates the entire tree, total length, every served file, ranges, fallback and backup inventory. Neither the local tests nor the branch checks publish anything.

Keep this release as a draft until the source and publication checks are green, credits have been reviewed, and deployment is authorised. Retain the previous version for recovery.

Confirm the source and publication references against the hosted revisions before activation. If a storage part is missing for one of these 23 replacements, return an uncached error instead of trying to serve a stale original. Other addresses retain their usual fallback.
