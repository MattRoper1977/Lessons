# Made by Matt • Lessons download store

This is an independent delivery branch. Do not merge it into main. The website source stays on main. The recovery branch recovery-pre-storage-745f3d13 holds the original published source.

The downloads directory identifies 5,086 existing public files at the exact Git object IDs and relative paths from Lessons commit 745f3d13115a25713cb0d5692d748458156504d3. Its Git tree is 87e6de2a582906be18dcef2738555de2ac24809d. Ten downloads used in live publication checks stay on GitHub Pages. The selection is limited to PDF, ZIP, Word and PowerPoint files already included in the public release. The existing publication archive remains separate.

## Validate and stage

Use a fresh checkout of this branch with Node 22 or later. Run `node build.mjs && node check.mjs`. The build fails if paths or objects drift. A large download becomes internal 8 MiB parts, then the original address returns the complete binary with its original file type. Each deployment contains its own route table and parts. The worker passes other requests through to the existing origin on madebymatt.uk. Test hosts cannot proxy other paths. No browser-side routing, service worker install or account is required.

The Workers build command is `node build.mjs && node check.mjs` and the deploy command is `npx --yes wrangler@4.57.0 deploy`. The supplied configuration has no domain routes. Stage it without a production route. Keep the source site complete throughout the first deployment. Check the staging host and then the original URLs with the verifier in the deployment change before trimming any Pages output. Watch out for changes to an existing route when redeploying. Preserve the original origin and TLS and leave unrelated DNS, mail and Play alone.

## Recovery and updates

Keep this release pinned while live. For a subsequent release, generate a new verified store from reviewed public output, test the new version before switching, and retain the previous branch and Worker version. Do not append files directly to this branch. If a cutover is reversed, first restore the full matching publication or its equivalent on a host with capacity, verify it, then remove routing. Never withdraw the only serving copy. The same path must always return the original bytes.

This branch is public. No credentials belong in it.
