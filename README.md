# Lesson download release without the retired Humanities cover pack

This is a separate delivery branch. Never merge it into the Lessons site source.

It takes 69 retired downloads out of the store and changes nothing else. The remaining 5,017 downloads are identical to the previous release at `ead49665265b70c4ba609ac89fa2b87f7fcd3cfc`, and every one matches Lessons #1165 at `080c26a5c9579ec99739893134d3d7293d56bb49`. Keep the previous revision for recovery. The retired addresses are not listed here and have no redirects.

The download tree is `f0fbbcc84d9d99b4d1aa974ef8ae7a08f2e45762` with 5,017 paths and 983,161,396 bytes. The recovery inventory SHA-256 is `2c2e55d028e1cf9b033e5cbf79d24de185dcf2863e088000b4930a71cde977f3`. The 23 replacement routes and the eight older bookmarks are unchanged.

## Order

1. Merge and publish the matching Site and Lessons changes first (Lessons #1165). A retired address that is not in the store falls through to the website, so it only stops answering once the website has dropped it too.
2. Then make this release the active version, keeping the previous one ready to restore.
3. Run `python checks/baseline.py`, and check that the 69 retired addresses answer 404. Allow ten minutes for cached copies.

Run `node build.mjs && node check.mjs` in a clean checkout. A branch push runs checks only.
