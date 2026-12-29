# Saudi Arabia GitHub Leaderboard

A static site that ranks organizations and cities in Saudi Arabia by GitHub contributions. `README.md` explains the files, `CONTRIBUTING.md` the rules, and `site/how.template.html` states the ranking rules for visitors.

## Never
- Put anything about a person in this repository: no names, usernames, pictures or numbers of one person. It is public. `test_publish.py`, `test_insights.py` and `test_repository.py` check this; don't weaken them.
- Commit `local/`, `public/` or a token, or edit `data/` by hand.
- Start a full scan (`python3 scan.py`) without being asked. It takes hours and uses the account's GitHub limits.

## Commands
- `python3 -B -m unittest discover -q`: all tests, a few seconds. Run them before every commit.
- `python3 -B build.py`: build `public/` from `site/` and `data/`, without calling GitHub.
- `python3 -B -m http.server 8000 --bind 127.0.0.1 --directory public`: look at it.
- `python3 -B scan.py --limit 200`: a small trial with `GITHUB_TOKEN` set. Everything it saves goes into `local/`.

## How the pages fit together
- Edit `site/`, never `public/`, which is generated.
- The header, footer, light mode button and shared styles live in `site/index.html`, between marker comments. `build.py` copies them into the other pages, so keep the markers.
- `<!--slot name-->…<!--/slot-->` marks a text that `build.py` can replace. Keep the markers.
- Some code in `site/index.html` handles kinds of lists that aren't used now. Leave it in place.
- Insights has its own styles and header in `site/insights.template.html`, and its numbers are inside the page. It names organizations, never people, and its titles stay true when the ranking changes.
- Nothing moves while a page loads or after a click: what comes late (fonts, numbers, answers from GitHub) finds its place kept, and a button that says "Copied" keeps its width. The fallback fonts in `site/index.html` are sized like the real ones, so measure them again if a font changes.
- Class names are often built in JavaScript, so search the script before calling a style unused.
- The profile check in `site/join.template.html` repeats `counts_for` from `scan.py`. Change both together.

## When changing things
- A change that moves ranks needs a higher `RULES` in `scan.py`, and matching text in `site/how.template.html` and `README.md`.
- Python uses the standard library only, and the site has no build tools or frameworks. Keep both.
- Check pages at 390 and 1280 pixels wide.
- Text on the site is short, plain and professional.
- Ramadan and Eid dates in `badges.py`, also used by `insights.py`, change once they are announced: replace `RAMADAN`, and add to the end of `EIDS`, al-Fitr then al-Adha.

## Decided, don't undo
- Dark only. The light mode button is a joke.
- Contributions have no cap. Steady automated activity is subtracted and shown.
- An organization needs two people counted, and isn't listed while one makes up 95% or more of its score.
- Someone in several organizations counts only for the one they name with `@` and its exact username.
- Rows of organizations say how many people count, never who.
- Links to GitHub open in a new tab.
