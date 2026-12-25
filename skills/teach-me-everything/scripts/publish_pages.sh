#!/usr/bin/env bash
# Publish a built study book to GitHub Pages using an already authenticated GitHub CLI.
# Usage: bash publish_pages.sh path/to/index.html repo-name [subfolder]
# Only run this after the person has explicitly agreed to publish (it makes the book public).
# Every failure stops the script with a message saying what went wrong; it never fails silently.
set -euo pipefail

fail() { echo "ERROR: $*" >&2; exit 1; }

HTML="${1:?path to the built index.html}"
REPO="${2:?repository name, e.g. study-books}"
SUB="${3:-}"
SUB="${SUB#/}"; SUB="${SUB%/}"

command -v gh >/dev/null || { echo "The GitHub CLI (gh) is not installed. Use the manual steps in references/github-pages.md."; exit 2; }
command -v git >/dev/null || { echo "git is not installed. Use the manual steps in references/github-pages.md."; exit 2; }
gh auth status >/dev/null 2>&1 || { echo "gh is not signed in. Ask the person to run 'gh auth login' themselves (never handle their token)."; exit 2; }
[ -f "$HTML" ] || { echo "No file at $HTML"; exit 2; }
# Make the path absolute now: the script changes folder before it copies the file.
HTML="$(cd "$(dirname "$HTML")" && pwd)/$(basename "$HTML")"

OWNER="$(gh api user --jq .login 2>/dev/null)" || fail "could not read your GitHub user name (gh api user). Check 'gh auth status'."
[ -n "$OWNER" ] || fail "GitHub returned an empty user name."
FULL="$OWNER/$REPO"
WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT

if gh repo view "$FULL" >/dev/null 2>&1; then
  echo "Updating existing repository $FULL"
  if ! OUT="$(gh repo clone "$FULL" "$WORK/repo" -- --depth 1 2>&1)"; then
    fail "could not clone $FULL:
$OUT"
  fi
else
  echo "Creating public repository $FULL"
  if ! OUT="$(gh repo create "$FULL" --public --description "Study books" 2>&1)"; then
    fail "could not create $FULL:
$OUT"
  fi
  mkdir -p "$WORK/repo" && git -C "$WORK/repo" init -q -b main
  git -C "$WORK/repo" remote add origin "https://github.com/$FULL.git"
fi

cd "$WORK/repo"
git checkout -q -B main
DEST="${SUB:+$SUB/}index.html"
mkdir -p "$(dirname "$DEST")"
cp "$HTML" "$DEST"
touch .nojekyll
git add "$DEST" .nojekyll
if git diff --cached --quiet; then
  echo "No changes to publish: the book online is already this version."
else
  git -c user.name="$OWNER" -c user.email="$OWNER@users.noreply.github.com" commit -q -m "Update study book${SUB:+ $SUB}"
  if ! OUT="$(git push -q -u origin main 2>&1)"; then
    fail "could not push to $FULL:
$OUT"
  fi
fi

# Turn on Pages from main / root. "Already enabled" is fine; anything else is reported.
if ! gh api "repos/$FULL/pages" >/dev/null 2>&1; then
  if ! OUT="$(gh api -X POST "repos/$FULL/pages" -f "source[branch]=main" -f "source[path]=/" 2>&1)"; then
    fail "the book was pushed, but GitHub Pages could not be turned on:
$OUT
Turn it on by hand: repository Settings > Pages > Source: Deploy from a branch > main / (root)."
  fi
fi

URL="https://$OWNER.github.io/$REPO/${SUB:+$SUB/}"
echo "Published. The book will be live at $URL in about a minute."
