#!/usr/bin/env bash
# Push this repository to YOUR GitHub remote. Nothing is pushed unless you run this yourself.
#   ./scripts/publish_to_github.sh git@github.com:<you>/atlasrag.git
#   ./scripts/publish_to_github.sh https://github.com/<you>/atlasrag.git
set -euo pipefail
cd "$(dirname "$0")/.."
URL="${1:-}"
[ -n "$URL" ] || { echo "usage: $0 <git-remote-url>"; exit 2; }

[ -d .git ] || { git init -b main; }
git rev-parse --abbrev-ref HEAD | grep -q '^main$' || git branch -M main

# refuse to publish secrets / datasets
if git ls-files | grep -Eq '(^|/)\.env$|^data/(benchmarks|uploads|qdrant)|\.db$'; then
  echo "ERROR: secrets, datasets or local DBs are tracked. Remove them from the index first."; exit 1
fi
git add -A
if ! git diff --cached --quiet; then
  git commit -m "chore: snapshot before publish"
fi

if git remote get-url origin >/dev/null 2>&1; then
  echo "remote 'origin' already set to: $(git remote get-url origin)"
  [ "$(git remote get-url origin)" = "$URL" ] || { echo "ERROR: differs from $URL (run: git remote set-url origin $URL)"; exit 1; }
else
  git remote add origin "$URL"
fi

echo "About to push branch 'main' to: $URL"
read -r -p "Type 'push' to continue: " ans
[ "$ans" = "push" ] || { echo "aborted"; exit 1; }
git push -u origin main
echo "Done. Add GitHub Actions secrets only if you enable external LLM providers (see README)."
