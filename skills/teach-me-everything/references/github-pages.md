# Publishing to GitHub Pages

GitHub Pages gives the book a permanent public address like `https://<user>.github.io/<repo>/`, free, which works on any device.

## Before you publish

- **Ask first, every time.** Publishing makes the book public on the internet. Only push when the person has explicitly said yes in this conversation, naming GitHub Pages.
- **Check what is in it.** If the book quotes or closely reproduces their course material (textbook pages, lecture slides, a teacher's notes, past papers), tell them it may not be theirs to publish and suggest a private option (an artifact link, or the HTML file) instead. A book you wrote from public sources with citations is fine.
- **Never handle their GitHub password or token yourself.** Use an already signed-in `gh` CLI or a GitHub connector. If neither is available, give them the manual steps below.

## With the GitHub CLI (Claude Code or any shell where `gh auth status` succeeds)

```bash
bash "<skill-dir>/scripts/publish_pages.sh" <book-dir>/index.html <repo-name> [subfolder]
```

The script creates the repository if it does not exist (public, because free Pages needs a public repo on free plans), commits the HTML as `index.html` (or `<subfolder>/index.html`, so one repository can hold several books), turns on Pages from the `main` branch, and prints the address. The first deployment takes about a minute. Re-run the same command to update the book.

Several books in one repository: use one subfolder per book (`study-books` repo, subfolders `daa-unit1`, `physics-waves`), so each gets `https://<user>.github.io/study-books/<subfolder>/`.

## Manual steps (no CLI)

1. Sign in at github.com → **New repository** → name it (for example `study-books`) → Public → Create.
2. **Add file → Upload files** → drag in `index.html` → Commit.
3. **Settings → Pages → Build and deployment → Source: Deploy from a branch → Branch: main / (root) → Save.**
4. Wait about a minute; the address appears at the top of the Pages settings.

## The open Study library

The Study library (https://atharva557.github.io/book-library/, source https://github.com/atharva557/book-library) is an open directory of books made with this skill, grouped by subject, where anyone can find and read them. Adding a book means opening a pull request; the maintainer reviews it before it appears.

Only offer this for books written from public sources with citations: never for books built from someone's course material, textbook or notes. Opening the pull request is public, so show the person what will be submitted (title, category, their GitHub username) and get a yes first.

With a signed-in `gh` CLI:

```bash
gh api user --jq .login                                   # their GitHub username, for about.json
gh repo fork atharva557/book-library --clone --remote     # makes their copy and clones it
cd book-library
git checkout -b add-<slug>
mkdir -p books/<slug>
cp <book-dir>/index.html books/<slug>/index.html
```

Write `books/<slug>/about.json` (`<slug>`: lowercase words joined by hyphens, like `operating-system-scheduling`):

```json
{ "author": "<their-github-username>", "added": "YYYY-MM-DD", "category": "<one category from the list below>" }
```

Categories: `AI and machine learning`, `Computer science`, `Data and statistics`, `Mathematics`, `Science and engineering`, `Business, finance and economics`, `History, society and culture`, `Languages and writing`, `Other`.

Then check, commit and open the pull request:

```bash
python build_catalog.py --check          # must print "look good"; fix anything it reports
git add books/<slug>
git commit -m "Add <book title>"
git push -u origin add-<slug>
gh pr create --repo atharva557/book-library --title "Add <book title>" --body "Adds <book title> (<category>). Written from public sources, which the book cites."
```

Give the person the pull request link and say it appears in the library once it is merged. Without `gh`, point them to the step-by-step upload guide in the library's CONTRIBUTING.md (it needs only a browser).

## Notes

- Progress (finished topics, flashcard schedule, test history) is saved in each visitor's own browser; nothing is sent anywhere.
- Fonts and math are inside the file, so a book that has been opened or saved once also works without internet.
