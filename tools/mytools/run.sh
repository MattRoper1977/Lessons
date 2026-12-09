#!/usr/bin/env bash
# Runs the My tools suites against the shipped page (or a copy).
#
#   tools/mytools/run.sh                      # the page in this repo
#   tools/mytools/run.sh path/to/My_tools.html
#
# Fictional data only. Exits non-zero if any suite fails.
set -uo pipefail
cd "$(dirname "$0")"
TARGET="${1:-}"
if ! node -e "require.resolve('playwright')" 2>/dev/null; then
  GROOT="$(npm root -g 2>/dev/null || true)"
  if [ -n "$GROOT" ] && [ -d "$GROOT/playwright" ]; then
    export NODE_PATH="${NODE_PATH:-}${NODE_PATH:+:}$GROOT"
  else
    echo "playwright not found. Install it with:  npm i -g playwright" >&2
    exit 2
  fi
fi
fail=0
for t in messy-friday direct-choices mid-lesson watch-skill adults voice ta-view task-code recap fair-chance confidence-rag; do
  printf '%-22s\n' "$t"
  node "$t.test.js" ${TARGET:+"$TARGET"} || fail=1
done
exit $fail
