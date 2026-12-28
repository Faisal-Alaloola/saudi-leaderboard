# Contributing

Small fixes: open a pull request. New features and changes to the ranking rules: open an issue first, so nobody builds something that won't be merged.

## Good first contributions

- **A city or a spelling is missing.** Add it to `places.py`, with an example in `test_places.py`. Check that no place outside Saudi Arabia has the same name.
- **A page looks wrong on your phone.** Say which phone and browser, or fix it in `site/`.
- **A text is unclear**, in English or in the Arabic names of cities.

If *your* rank or organization is wrong, you probably don't need a pull request: the site's "Get on the list" page checks your profile and says what to change.

## How to work on it

1. Fork the repository and create a branch.
2. `python3 build.py`, then `python3 -m http.server 8000 --bind 127.0.0.1 --directory public`. Build again after a change in `site/`.
3. `python3 -B -m unittest discover -q` runs all tests in a few seconds. Node is optional: one test uses it to compare the location rules in Python and in the browser.
4. Open the pull request. The tests must pass and one review is needed. Pull requests are merged as a single commit.

## Rules

- **Nothing about people.** No names, usernames, pictures or numbers of a person: not in code, tests, screenshots or issues. Tests use made-up names.
- **Leave `data/` alone.** Only the daily scan changes it.
- **Keep it simple.** Python's standard library, plain HTML, CSS and JavaScript. No packages, frameworks or trackers. The published site only counts visits, with Cloudflare Web Analytics and without cookies.
- **A change that moves ranks** also raises `RULES` in `scan.py` and updates the text in `site/how.template.html` and `README.md`.
- **Look at pages** 390 and 1280 pixels wide, and add screenshots.
- **Text on the site** is short, plain and professional.
- AI tools are fine. You are responsible for what you submit, so read it and test it. [CLAUDE.md](CLAUDE.md) has the notes they need.

## Decided already

These come up often and won't change without a good reason: the site is dark only, contributions have no cap, an organization needs two people, and organizations show how many people count but never who.

By contributing you agree that your work is under the [MIT license](LICENSE).
