# Changelog

Changes that someone using Precentor would notice, newest first. A change to existing output (a PDF, the page, a
suggestion) says how much changed and how that was measured. Started on 2026-12-30; earlier changes are in the git
history.

## Unreleased

- Fixed: choosing a mood on the Chants tab, or in the planner's chant picker, stopped with an error in the page
  ("F is not defined", "P is not defined") and left the list as it was. The renaming of the page's globals on
  2026-12-30 (`F` to `CHANT_FILTER`, `P` to `PICKER`) missed one use in each filter. Now a mood narrows the list
  again; for example, on St. Peter's page one mood tag shows 4 of 385 chants. A new step in `tests/ui_check.mjs`
  picks a mood in both places, and it fails on the code before this fix.
- Fixed: when `parish/` is a link to a parish's clone kept elsewhere, every build failed, because LilyPond could not
  find `style/psalm-style.ily` (the path in the `.ly` file was counted from the link, and LilyPond counts it from
  the real folder). The path is now counted between the real folders. Where `parish/` is an ordinary folder, as in
  St. Peter's setup, the `.ly` files are unchanged; this was checked by building the 11 examples and St. Peter's
  three Sundays from 2026-12-20 to 2026-12-25, and the three `.ly` files differ from the committed ones only where
  the Alcock-6 chant was corrected on 2026-12-22.
- A unit test of the calendar (`Calendar.test_a_weekday_feast_not_observed_is_left_out`) failed when St. Peter's
  folder was linked as `parish/`, because it kept St. Peter's own "not observed" list (which removes Epiphany).
  The test now starts from an empty list.

- A Sunday can be marked as having no music: **no music this Sunday (N/A)** under Options in the Service planner
  (`no music: yes` in the Sunday file). The psalm is then said, the rest of the service is put aside, nothing is
  listed as still empty, and Coming up, the record, and "Before on" say "no music (N/A)". N/A typed in a single
  field is now taken as "nothing here": it counts as filled in, gets no library or "not done here before" hint,
  and never enters the repertoire. Changes to existing output: in St. Peter's record, the three dates with N/A in
  every row (2025-07-20, 2025-07-27, and 2025-08-03) now open as Sundays without music instead of as empty
  services, and the page's data gains a `noMusic` field on each service and planned Sunday. No other service's
  data changes; this was checked by listing the dates `service.all_services()` marks as without music, and by
  counting N/A entries in `service.repertoire()` (0). Tested by three unit tests (`tests/test_tools.py`,
  `Service`) and a new step in `tests/ui_check.mjs`.
- The tools' and the page's local names are now words (for example `match` instead of `m`, `chant` instead of
  `c`). 1,135 lines of the page's scripts and 2,742 lines of the Python tools and tests change. What the
  tools and the page do is unchanged: the unit tests and the headless page check (`tests/ui_check.mjs`) pass as
  before.
- Wording on the page: some hints that were a label and a colon are now full sentences (for example "Showing the
  first 80: narrow the filters to see others." is now "Only the first 80 are shown. Narrow the filters to see the
  others."), the Sync tooltip's list is written in sentences, and lists of three or more take the Oxford comma
  ("Single, double, or quadruple"). 23 lines of the page's scripts change; what the page does is unchanged.
- The demo's welcome note is reworded into plain sentences (one sentence of the page's text; nothing else on the
  page changes). The README is reworded the same way, with no change to what it says, and its section on the tabs
  is now headed "The tabs of Precentor".
- The launcher shows the build's progress while you wait at startup ("drawing the music of 324 chants…",
  "20 of 324" and so on), and says when there is no parish folder. A fresh copy with no `parish/` draws every
  chant first, which took about 3 minutes on a test machine, and before it printed nothing in that time, so it
  looked stuck. With a parish folder whose pictures are committed, the same step took under a second. No change to
  the page or any other output. The startup build also no longer stops after 15 minutes on a slow computer.
- Music library: the Magnificat, Nunc dimittis, and Preces slots of an Evensong now suggest the library's canticle
  settings and responses, the way the anthem boxes suggest choir pieces. A piece counts as one by its "Used as"
  (new values: canticle, responses) or else its title (Magnificat, Nunc dimittis, Evening Service, Canticum
  Simeonis, Meine Seele erhebt; Preces, Responses), unless its voicing says organ. A setting of both canticles is
  named for each in its own slot ("Magnificat in B flat", "Nunc dimittis in B flat"), and picking it in one slot
  fills the other if empty. What changes in St. Peter's library (measured by running `library.rows_for_page`
  before and after on the parish's 778 rows plus the sheet-music catalog): 2 rows move out of the anthem
  suggestions into the Magnificat (Pachelbel's Magnificat in D major and H. Praetorius's Magnificat quinti toni,
  both sung as Advent carols; "Used as: choir" puts them back); with the St. Peter's plugin change, 44 more pieces
  appear (31 canticle settings, 13 sets of responses). A slot's "done N× before" now also counts the dates
  the record has for the library's piece under another name (links.csv), where the exact name was never sung.
- Music library: whether a piece is for the choir, the organ, or both is decided in one place. The planner's list
  doesn't change (0 of St. Peter's 720 rows). Where a PDF added in the planner is filed can: 15 of those rows, with
  no voicing and an organ title (Improvisation, Voluntary IV, BWV 721), now go to the organ folder, as the list
  already showed them. A piece marked "Used as: choir" is no longer filed as organ music because of its voicing.
- Music library: two saves at once can no longer lose one, and a PDF is taken out again if the catalog can't be
  written.
- The chant editor starts a new chant as private (in `parish/chants/`). Choosing public now says that Sync
  publishes it. Before, public was chosen unless you changed it.
- python-ly is no longer needed: `tools/relative.py` converts LilyPond's relative pitches itself. No output
  changes: on all 617 chant files in precentor and St. Peter's and on 500 random phrases, it gives the same text
  as python-ly in both directions (`tests/test_relative.py`).
- Wording: the README says what the texts were checked against (digital copies of the 1979 BCP), and
  `LICENSE-DATA.md` says how the 1909 New Cathedral Psalter chants were transcribed and that they are being proofed.
