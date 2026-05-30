#!/usr/bin/env bash
# Fix common push errors and push to GitHub.
set -euo pipefail

cd "$(dirname "$0")/.."

BRANCH=$(git branch --show-current)
echo "Current branch: $BRANCH"

if ! git remote get-url origin &>/dev/null; then
  echo ""
  echo "No 'origin' remote. Create a repo on GitHub first, then run:"
  echo ""
  echo "  git remote add origin https://github.com/YOUR_USER/retail-vision-analytics.git"
  echo "  git push -u origin $BRANCH"
  echo ""
  echo "Or with SSH:"
  echo "  git remote add origin git@github.com:YOUR_USER/retail-vision-analytics.git"
  exit 1
fi

# Push current branch (main or master — NOT hardcoded wrong name)
git push -u origin "$BRANCH"
echo ""
echo "Done. Open GitHub → Actions → 'Submission Gate' to verify CI."
