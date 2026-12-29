# Saudi Arabia GitHub Leaderboard

Organizations and cities in Saudi Arabia, ranked by the GitHub contributions of their people over the last 365 days: public ones and, where someone shows them, private ones. It updates once a day.

**[gh-leaderboard.com](https://gh-leaderboard.com)**

Python's standard library and plain HTML. There is nothing to install.

## See it on your computer

```sh
python3 build.py
python3 -m http.server 8000 --bind 127.0.0.1 --directory public
```

Then open http://localhost:8000. This uses the latest numbers in `data/`, so it needs no scan and no GitHub token. Python 3.9 or newer is enough.

## How the ranking works

- **An organization's score** is the sum of the people who count for it: its public members, and people in Saudi Arabia who write `@organization` in the company field of their profile. The organization needs a Saudi location on GitHub.
- **Nobody counts twice.** Someone linked to several organizations counts for the only one they name with `@`, or for none.
- **It is listed** with at least 2 people counted, and only while no one makes up 95% or more of its score.
- **Cities** need 10 people who name them in their location, and no one with 80% or more of the score.
- **Steady scripted activity is subtracted.** A script leaves a level that the daily count keeps returning to. `baseline.py` finds it and keeps the work on top.
- **There are no caps**, and private counts can't be verified. Contributions measure activity, not quality.

The full rules are on the site's "How it works" page (`site/how.template.html`).

## Nothing about people

The site and this repository say how many people count for an organization, never who. To count them, the scan has to read public GitHub profiles, and what it reads stays in `local/`, which Git ignores. Please don't publish that folder.

**To leave the list**, [open an issue](https://github.com/Faisal-Alaloola/saudi-leaderboard/issues/new/choose) from the account you want removed. It is out from the next update.

## Files

| File | What it does |
|---|---|
| `site/index.html` | the leaderboard page; the other pages take their styles, header and footer from it |
| `site/*.template.html` | "Insights", "How it works", "Get on the list", the page for missing addresses, and `page`, the one for each organization and city |
| `site/badges/`, `site/fonts/` | badge pictures and fonts |
| `build.py` | builds the site in `public/` from `site/` and `data/`, with `llms.txt`, the text version |
| `search.py` | the page of each organization and city, and the schema.org data for search engines |
| `data/orgs.json`, `data/insights.json`, `data/history.csv` | the latest numbers, those of the charts, and the totals of each day since 27 December 2026 |
| `wrangler.jsonc`, `site/_headers` | the settings of the site on Cloudflare |
| `scan.py` | finds the accounts on GitHub, counts them, and writes the numbers |
| `places.py` | which locations are Saudi, and which city they name |
| `baseline.py` | steady automated activity, and the sums by month and period |
| `badges.py` | the badges: names, rules and who earned them |
| `insights.py` | the numbers behind the charts on the Insights page |
| `test_*.py` | the tests |

## Scan it yourself

```sh
export GITHUB_TOKEN=$(gh auth token)    # the GitHub CLI's token works
python3 scan.py --limit 200             # a small trial, a few minutes
```

The result is in `local/public/`. A full scan (`python3 scan.py`) read about 30,000 accounts in December 2026. It takes hours and most of your token's hourly limits, and you rarely need one: the numbers in `data/` are from the same code.

## Contribute

Corrections of place names, fixes and ideas are welcome. Read [CONTRIBUTING.md](CONTRIBUTING.md) first; it is short.

Built by [Faisal Alaloola](https://github.com/Faisal-Alaloola), with [@Vette1123](https://github.com/Vette1123).

[MIT license](LICENSE); the fonts and some icons have [their own](THIRD_PARTY.md). This is an independent project, not affiliated with GitHub or any government body. GitHub is a trademark of GitHub, Inc.
