# Changelog

Changes that someone using Precentor would notice, newest first. A change to existing output (a PDF, the page, a
suggestion) says how much changed and how that was measured. Started on 2026-12-30; earlier changes are in the git
history.

## Unreleased

- The chant editor starts a new chant as private (in `parish/chants/`). Choosing public now says that Sync
  publishes it. Before, public was chosen unless you changed it.
- python-ly is no longer needed: `tools/relative.py` converts LilyPond's relative pitches itself. No output
  changes: on all 617 chant files in precentor and St. Peter's and on 500 random phrases, it gives the same text
  as python-ly in both directions (`tests/test_relative.py`).
- Wording: the README says what the texts were checked against (digital copies of the 1979 BCP), and
  `LICENSE-DATA.md` says how the 1909 New Cathedral Psalter chants were transcribed and that they are being proofed.
