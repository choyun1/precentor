# Precentor: notes for coding agents

Precentor sets the psalms of the 1979 BCP for a parish choir (LilyPond), with a service planner that runs in the
browser. This file is the source of truth for agent instructions; `CLAUDE.md` only points here. The README is for
people and says how it's used.

## Layout

- `tools/`: everything that runs. `tools/paths.py` says where everything lives; `tools/serve.py` is the launcher
  (port 8765); `tools/build.py` builds a Sunday; `tools/plugins.py` loads a parish's plugins.
- `tools/browser/`: the Precentor page (`page.html`, `style.css`, `js/` by tab); `python tools/browser.py` puts it
  into one file.
- `texts/`: the 1979 BCP psalms and canticles, unpointed. `chants/`: public-domain chants, with `chants/catalog.csv`.
- `moods.txt`: the mood vocabulary. `services.txt`: the default orders of service.
- `parish.example/`: the template for a parish folder. `parish/` is each user's own folder (often its own private
  repository), git-ignored here and never committed.
- `tests/`: unit tests (`test_*.py`) and `ui_check.mjs`, a headless walk through the page.

## Run and test

- Launch: `precentor.sh` (Linux, macOS) or `Precentor.bat` (Windows); or `pip install -r requirements.txt` and
  `python tools/serve.py` (`--no-open` when headless).
- After changing the tools: `python -m unittest discover tests` (quick, no LilyPond needed). Add a test there for
  any bug fixed.
- After any text edit: `python tools/check_texts.py`. After editing the README's sections: `python tools/check_readme.py`.
- UI: `python tools/browser.py && node tests/ui_check.mjs` (needs Playwright). It runs in a throwaway copy, so it
  doesn't touch `parish/` or its git history.
- Building PDFs needs LilyPond (2.26; set `LILYPOND` if it isn't on the PATH).

## Rules

- `texts/*.txt` must match the 1979 BCP word for word.
- Never add pointing copied from a printed psalter (the Anglican Chant Psalter and others are under copyright) to
  `texts/`. A parish's own pointed copies go in `parish/texts/`, which take the place of the unpointed ones.
- Only public-domain chants go in `chants/` (with a row in `chants/catalog.csv`); anything still under copyright
  goes in a parish's `parish/chants/`.
- Use only the tags in `moods.txt` in `texts/moods.csv` and in the Mood column of a parish's chant notes.
- Anything specific to one parish (name, track, orders of service, plugins such as an email to the office or a
  music schedule spreadsheet, a personal sheet-music catalog) belongs in its `parish/` folder, not in code.
  Precentor must work for a user with no parish plugins at all (e.g. the music library falls back to
  `parish/library/catalog.csv`).
- Never store a password, web-app address, or secret (a plugin's either) in a repository; `tools/keystore.py` keeps
  them in the OS keyring or `~/.precentor/`.
- Saving in the planner makes real git commits in `parish/` (`tools/history.py`). When testing against a real
  parish folder, undo those commits afterward.
- Commits are authored as Adrian Cho, with a `Co-Authored-By` trailer for the AI assistant. A cloud container
  defaults to another name, so set `git config user.name "Adrian Cho"` and Cho's email before the first commit.
- Work on a branch and open a pull request; Cho reviews and merges each one. A change to existing output (a PDF,
  the page, a suggestion) is tested, noted in `CHANGELOG.md` with its size, and said in the pull request.
- Use American spelling everywhere (favorite, color, catalog; St. Peter's), as the Episcopal Church does.
