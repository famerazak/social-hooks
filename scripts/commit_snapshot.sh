#!/usr/bin/env bash
set -euo pipefail

git add data/notion
if git diff --cached --quiet; then
  echo 'No content changes.'
  exit 0
fi
git config user.name 'github-actions[bot]'
git config user.email '41898282+github-actions[bot]@users.noreply.github.com'
git commit -m 'Refresh Notion content snapshot'

for attempt in 1 2 3; do
  git fetch origin main
  if ! git rebase origin/main; then
    git rebase --abort
    echo '::error::Snapshot conflicts with newer commits; remote content preserved.'
    exit 1
  fi
  if git push origin HEAD:refs/heads/main; then
    exit 0
  fi
  echo "Snapshot push attempt ${attempt}/3 failed; fetching latest main before retry."
done
echo '::error::Could not push snapshot after 3 attempts.'
exit 1
