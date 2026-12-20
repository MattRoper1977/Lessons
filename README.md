# Made by Matt • Lesson download release candidate

Review only. Never merge this branch into the website source. The existing production branch and service remain unchanged.

The candidate is built from Lessons `e1cc29ce844e0851952f00a5fd211e4520d5c4a4` with download tree `a2284e1b5a1653efa4dd4aec166507fd704e90ee`. It holds 5,086 public files totalling 1,002,147,146 bytes. The comparison retained 5,063 entries unchanged. Fifteen replacements keep their addresses. Eight have new filenames. Exact old bookmarks resolve to the reviewed versions through a digest lookup. No new personal or school identifiers are needed to resolve them.

Run `node build.mjs && node check.mjs` on a clean checkout. Then run the bookmark proof against the preceding source as shown in the workflow. The build validates the entire tree, total length, every served file, ranges, fallback and backup inventory. Neither the local tests nor the branch checks publish anything.

Keep this release as a draft until the source and publication checks are green, credits have been reviewed, and deployment is authorised. Retain the previous version for recovery.

Confirm the source and publication references against the hosted revisions before activation. If a storage part is missing for one of these 23 replacements, return an uncached error instead of trying to serve a stale original. Other addresses retain their usual fallback.

## Release verification

The source is the reviewed Lessons change in #1160. Its two publication references select Site revision `cb8a13c936a55fefa03937963c93e55c0398f59e`. The release inventory uses SHA-256 `321f35bd3049dbcc690422da74691b0e94f1925a1d6f1a22ce4065a119d525cd`. The previous delivery revision `5af26545768441245d87f66be2bcdd7fc4e4ab42` remains available for recovery.

The local rehearsal matched the 5,086 stored objects against the published downloads. It verified the 23 replacements, all eight former bookmarks, the previous 99 corrections and a full recovery archive. The presentation retains 13 full-resolution illustrations. Each of the ten QR codes in both formats opened the expected teaching guide.

Before switching production, compare the build result with the inventory above. Upload a version for review, retain the preceding version, then verify all 23 replacements and the eight older bookmarks on the public site. Check the remaining downloads with `python checks/baseline.py` from a freshly built checkout. Restore the preceding version if the new version does not serve the expected content. Do not merge this delivery branch into the source repository.
