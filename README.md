<h1><picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/brand/mark-dark.png">
  <img alt="Precentor" src="docs/brand/mark-light.png" width="400">
</picture></h1>

Precentor sets the psalms of the 1979 Book of Common Prayer for a parish choir, typeset with LilyPond, either to Anglican chant or to the Gregorian psalm tones. Texts and chants are kept apart, so any text can be sung to any chant. One short text file per Sunday becomes the choir's copy (a PDF) and cropped images for the service leaflet. A planner that runs in your web browser opens on the psalm the lectionary appoints, helps choose a chant by mood, key, and when it was last sung, and keeps the rest of the service (hymns, anthems, voluntaries, service music) as the parish's record of what was sung.

It was built for the weekly use of one parish, St. Peter's Episcopal Church in Cambridge, Massachusetts, and is shared in case it helps others. To look around first, there's a [demo of Precentor](https://choyun1.github.io/precentor/) for a made-up parish (it can't save). Anything particular to a parish lives in its own folder, apart from the tools, and a parish can add to the planner with plugins of its own.

<!-- Contents: one entry per ## section, in order (tools/check_readme.py checks it). -->
<table><tr><td>

<small><b>Contents</b><br>
1&ensp;Using it<br>
&emsp;1.1&ensp;[What it's for](#what-its-for)<br>
&emsp;1.2&ensp;[Getting started](#getting-started)<br>
&emsp;1.3&ensp;[Gallery](#gallery)<br>
2&ensp;Each week<br>
&emsp;2.1&ensp;[Planning a service](#planning-a-service)<br>
&emsp;2.2&ensp;[From the command line](#from-the-command-line)<br>
3&ensp;Reference<br>
&emsp;3.1&ensp;[Orders of service](#orders-of-service)<br>
&emsp;3.2&ensp;[Plainchant psalm tones](#plainchant-psalm-tones)<br>
&emsp;3.3&ensp;[The text format](#the-text-format)<br>
&emsp;3.4&ensp;[The tabs of Precentor](#the-tabs-of-precentor)<br>
&emsp;3.5&ensp;[Your parish folder](#your-parish-folder)<br>
4&ensp;The project<br>
&emsp;4.1&ensp;[Roadmap](#roadmap)<br>
&emsp;4.2&ensp;[Credits and license](#credits-and-license)</small>

</td></tr></table>

## What it's for

Precentor holds all 150 psalms and the 21 canticles of the Daily Office in the words of the 1979 BCP, in a plain-text format anyone can edit. `tools/check_texts.py` checks them word for word against digital copies of the book: the psalms against bcponline.org's text, and the canticles against the Venite project's.

It comes with 324 public-domain Anglican chants, single, double, and quadruple, of which 221 are from the *New Cathedral Psalter Chants* of 1909. Each has a row in a catalog (composer, dates, key, mode), and each can be shown in notation and played. The build checks that a double chant comes out even, lets the repeat of the chant's second half (marked by a † on a verse) fall where the Sunday needs it, and shows how the key moves at a change of chant.

It also has every tone and ending of the Gregorian psalm tones in the Liber usualis. A tone is set to any text automatically, by the natural stress of the words, with its intonation and flex.

The lectionary in Precentor is the psalm table of the Revised Common Lectionary (Episcopal) for Years A, B, and C, both tracks, with the verses as printed and the optional verses included.

To help choose a chant, every psalm has mood tags, and so does any chant you tag; the planner matches the two. It also shows what was sung the last time the same Sunday of the lectionary came round, and how long it has been since each chant was used. The Sunday files record the whole service each week, so the history of every chant, hymn, and anthem can be used in planning and downloaded as a table.

Pointing is the marking in a psalm's text that shows which syllables go to which note of the chant. The texts here are not pointed, because the pointing in printed psalters (the Anglican Chant Psalter and others) is the publishers' work and can't be shared. The plainchant tones need no pointing. For Anglican chant, you point the psalms you sing in the browser's pointing editor (or by hand, in the [text format](#the-text-format)), and your pointing is saved in your parish folder.

## Getting started

1. Install Python 3.9 or later and [LilyPond](https://lilypond.org) (2.26 is what the spacing is tuned for; another version works, with a note). If `lilypond` isn't on the PATH, set the `LILYPOND` environment variable to it.
2. Download this repository and double-click **Precentor.bat** (Windows) or run `precentor.sh` (Linux, macOS). It installs the Python packages it needs (`requirements.txt`) and opens Precentor in your web browser. Everything stays on your computer. To stop Precentor, close the launcher's window.
3. The first time, Precentor asks your parish's name, its lectionary track, its patronal feast, and whether to sing the bracketed verses. It then makes your parish folder, `parish/`. (You can also run `python tools/setup.py`, or copy `parish.example/` to `parish/` by hand.) The parish folder holds your Sunday files, pointing, ratings, and history. This repository ignores it, because it is a git repository of its own, which Undo uses. Once you give it a private copy on GitHub, **Sync** keeps the two alike. Everything Precentor asked can be changed later in `parish/parish.txt`, along with the liturgical colors, the Christmas psalms, and any plugins.

## Gallery

The first picture shows the service planner. When you pick a date, the appointed psalm comes up with its mood tags, followed by the chant, the †, and the rest of the service, laid out by that day's order of service.

![The service planner: the appointed psalm with its mood tags, the chant, and the rest of the service](docs/images/planner.png)

The next picture shows the chant picker. It shows every chant in notation, with playback, and can filter them by mood, key, mode, or rating and sort them by how well they match the psalm, by key, or by how long since each was used. The plainchant tones are offered there too.

![The chant picker](docs/images/chant-picker.png)

This picture shows a plainchant page, Psalm 22 set to Tone VIIa. The tone is printed on a four-line staff, and every verse below it is pointed for the tone in words. A stroke marks where the cadence begins, the accented syllables are in bold, and the intonation is in brackets. The whole PDF is [here](docs/examples/psalm-22-tone-VIIa.pdf).

<img src="docs/images/plainchant-page.png" alt="Psalm 22 set to Tone VIIa" width="640">

The Psalms tab (not pictured) shows every text with its pointing. With the launcher running, you can tick *edit the pointing* and click a verse to change it for good. The text as it was before its first change is kept (`parish/texts/originals/`), changed verses are marked ✱, and the original can always be put back.

The last picture shows the Chants tab, which lists every chant with its key, its moods, your rating, when you last used it, and where it comes from (the Anglican Chant Psalter, the New Cathedral Psalter Chants of 1909 …). Clicking a column's heading sorts the list by it, and clicking again reverses the order. Clicking a chant opens it, with the music, Play, the psalm the Anglican Chant Psalter sets it to, and your notes. In the notes, a chant they mention by its file name (Turle-2) shows by its name (Turle in D minor).

![The Chants tab](docs/images/chants.png)

## Planning a service

Double-click **Precentor.bat** and open the **Service planner** tab.

1. **Pick the date.** The planner fills in the lectionary psalm. In the Season after Pentecost it offers the track set in `parish.txt` first. *The text* opens exactly the verses appointed.
2. **Choose a chant.** **Choose…** opens the picker, and **Use** puts a chant in place. The menu beside it transposes the chant for this Sunday (for example to C minor, down 2), so that the PDF prints it in that key and ▶ Play plays it there (`chant: Turle-2 down 2` in the Sunday file). Chants are shown by the names service sheets use, such as *Turle in D minor*, with a number where one composer has two in a key, and the file name (Turle-2) underneath. A change of chant partway, or another psalm, is added the same way. Verses that the lectionary prints in brackets (`90:1-8,(9-11),12`) are left out unless you tick *sing the optional verses*; the default comes from `optional_verses:` in `parish.txt`.

   In *The text*, clicking a verse number puts the † on that verse or takes it off, for this Sunday only, and the planner says at once whether each double chant comes out even. The ✎ beside a verse points it differently for this service only. That writes a `verse:` line in the Sunday file, the text keeps its own pointing, and the build checks that the words still match the BCP.

   Under the chant in the preview, *change the music for this service* opens the music editor for this service only. You can leave a voice empty so that it doesn't sing, or take one note out of a divided chord (`<a f>2` to `a2`). The Sunday file keeps the changed voices (`music:   A_notes silent`), the chant itself is unchanged, and *put the chant's own music back* undoes the change.
3. **Check it.** *Preview* shows the page straight away, and **Exact PDF preview** runs LilyPond and shows the PDF itself. *Before on Proper 27* shows what was sung the last time these readings came round, three or six years ago, and on the same day in the other years of the cycle.
4. **Fill in the rest of the service,** such as the prelude, hymns, anthems, and postlude. When you type a hymn number (`390`, `LEVAS 114`), its title appears with the date it was last sung. The voluntary and anthem boxes suggest everything done before, and service music carries on from the last service of the same kind. An anthem's words, pasted once, are kept in `parish/anthems/`. If you keep a music library (`parish/library/`), its pieces are offered with where the copies are and a link to the PDF. The anthem boxes offer its choir pieces for the day's season first, the prelude and postlude offer its organ music, and an Evensong's Magnificat, Nunc dimittis, and Preces offer its canticle settings and responses.
5. **Save & build.** The PDF and the images for the leaflet appear as links. Any cards that your parish's plugins add (a weekly email, a music schedule) come below them.
6. **Sync with GitHub.** Saving keeps everything on your computer at once, and Undo works without GitHub. The number on the Sync button at the top is how many changes aren't online yet, and a green ✓ means there are none. The button asks for confirmation right beside it and then syncs, and the ⓘ next to it explains why syncing matters. Syncing keeps a backup of your parish folder in your own GitHub account. It also brings changes made on your other computers here and sends yours there, so sync before you switch computers. Finally, it brings in updates to the tools, and Precentor starts again by itself to use them. In the precentor folder itself, Sync only brings updates in. It never commits what you change there by hand, and it sends only what Precentor saved there (a public-domain chant, for example).

Every save is kept on your computer as you go, whether it is a Sunday, chant notes or a pin, a verse's pointing, an anthem's words, or marking a service as sung. **↶ Undo** at the top takes back the last one, and **Changes** lists them all, newest first, each with its own Undo. An undo is a change too, so it can be undone. (This uses git in your `parish/` folder. If that folder isn't a git repository yet, the launcher starts one there, kept on your computer only.)

A dot beside each date in Coming up, the planner, and History shows the day's liturgical color. The colors are the Episcopal Church's customary ones, by season, with the feasts that take their own. A parish changes any of them in `parish.txt` (`season_colors:`, `day_colors:`, `color_shades:`).

**No choir this week** (under Options) is for the Sundays when the psalm is said. The chant boxes are taken away, there's nothing to build, and the history and Coming up show "no choir" (`choir: no` in the Sunday file).

**No music this Sunday (N/A)** (under Options) is for a Sunday with no music at all. The psalm is said, the rest of the service is put aside (untick it to bring the service back), nothing is flagged as still empty, and Coming up and the history show "no music (N/A)" (`no music: yes` in the Sunday file). A parish plugin can act on it too: St. Peter's writes N/A in every row of its music schedule and writes no email. When only one place in the service has no music, type N/A in that field. It counts as filled in, it is never taken for a piece of music, and it goes to the music schedule as N/A. A date in an imported record that has N/A in every row is read as a Sunday without music.

**Psalm only**, at the top, hides the rest of the service, for a rehearsal or a one-off, with or without a date. A service in a free order, such as Lessons and Carols, where lessons, hymns, and carols come in any order, shows as a list to add to and rearrange. It can start from last year's list, and the lessons are numbered for you.

## From the command line

```
python tools/new_sunday.py 2026-11-08            # start the Sunday's file from the lectionary
python tools/build.py parish/sundays/2026-11-08.txt
```

`new_sunday.py` writes the day, the appointed psalm, and the alternatives, and suggests chants whose moods suit the text, leaving out any used in the last twelve weeks:

```
# Proper 27, Year A (Track 2)
date:    2026-11-08
psalm:   70
#   or:  78:1-7
chant:   ???                       # pick one; ideas below
```

To change chant partway, add `chant: Smart-1 from 9`. For a psalm tone, write `tone: 7a`. For Evensong or the Office, `service: Evensong` switches the Gloria Patri on (`gloria: yes` or `no` overrides it). Psalm lines take lectionary citations as printed: `72:1-7,18-19`, `34:1-8,(19-22)`, `119:9-16`. `examples/` has a worked example of every situation.

The build prints its checks (double chants coming out even, keys at a change of chant), then writes to `parish/output/2026-11-08/` the choir's PDF (a chant is printed again at the top of a page when its verses continue there), the LilyPond file behind it, and the cropped images, numbered in the order they're sung. `--check` shows only the checks, and `--pdf-only` skips the images. `python tools/lectionary.py 2026-11-08 8` lists the next eight Sundays' psalms.

Wherever the planner names a day (Proper 27, Year A), it links to that day's readings on the Episcopal Church's lectionary site. The site numbers its pages, so `python tools/lectionary_links.py` reads its month pages once and keeps the numbers in `reference/lectionary_links.csv` (the launcher runs it the first time); a day it hasn't found yet links to its month's calendar.

## Orders of service

What music a service has is written down once, in `services.txt`: one block per kind of service, one line per piece in the order it happens.

```
Evensong
  prelude:    Prelude
  opening:    Opening hymn                (hymn)
  preces:     Preces & Responses
  canticles:  Magnificat & Nunc dimittis
  anthem:     Anthem                      (anthem)
  closing:    Closing hymn                (hymn)
  postlude:   Postlude
```

The kind says how to treat what you type: `hymn` (hymn numbers, one or several), `anthem` (a hymn, or a piece whose words are kept), `service` (service music, carried on from the last service of that kind), `lesson` (a reading), or nothing for anything else. Three more words can follow the kind. `optional` hides a box until you ask for it (the Kyrie, in Lent). `words=magnificat` attaches fixed words to whatever setting is sung. `repeat` lets a piece come any number of times. The file comes with Eucharist, Evensong, Ash Wednesday, Palm Sunday, Maundy Thursday, Good Friday, the Easter Vigil, and Lessons and Carols. A parish that does things differently copies it to `parish/services.txt` and changes it. A Sunday file picks its order with a line such as `service: Evensong`. Without one, it takes the order named like the day (Palm Sunday, Christmas Eve), and otherwise the first order in the file.

In the Sunday file, the music goes under the same names (`examples/11-whole-service.txt`):

```
organist:  AYC
prelude:   Voluntary in A minor - Orlando Gibbons (1583-1625)
opening:   390                  # The Hymnal 1982 unless another book is named
gradual:   LEVAS 114
communion: O come, ye servants of the Lord - Christopher Tye (1505-1573)
gloria in excelsis: S278
also:      Processional hymn: 787 (WLP)
note:      The choir will sing from the gallery.
```

Hymn titles come from hymnal indexes (`<BOOK>.csv`, columns `number,title`, in `reference/hymnals/` or `parish/hymnals/`), and your own wording for a title goes in `parish/hymn_titles.csv`. The Sunday files are the music record: the History tab, hymn histories, and the planner's suggestions read them, and `python tools/service.py record` writes the lot, one row per piece, to `parish/schedule/record.csv`. For a short summary of what's planned, the planner's **Summary (.txt)** button (beside Save and the PDF buttons) lists every service from today on, with the day, the psalm and chant, and the music, with hymn titles spelled out. `python tools/summary.py` prints the same summary (`--from 2026-09-01`, `--all`, `-o file.txt`).

## Plainchant psalm tones

Put `tone: VIIa` (or any tone and ending of the Liber usualis: `1D`, `8G`, `4E`, `per`…) in place of `chant:`, or choose a tone and then one of its endings in the planner. The Chants tab's *Plainchant psalm tones* view shows each tone once, with its endings side by side, in notation, with playback, and the mode's traditional character. A tone's endings all share its first half. The Liber picks the ending that leads back into the antiphon, and without an antiphon the choice is yours. Endings belong to their own tone, so one tone's ending with another tone's mediant isn't a traditional tone.

The page prints the tone on a four-line staff with square notes, then every verse pointed for it in words. It uses a short stroke where the cadence begins, **bold** for the accented syllables, a small slur under a syllable sung to more than one note, † for a flex, and brackets and italic for the intonation, as in "*(My God),* my God, why have you forsaken me?" The intonation is sung on the first verse only, unless you tick *sing the tone's intonation on every verse* (`intonation: every verse`). When the last accent falls on the final syllable, the cadence stops on it. The accents follow the natural stress of the words, from a pronouncing dictionary, so no pointing is needed. The tone formulas (`reference/psalm_tones.json`) are from the public-domain jgabc project. Claude compared the formulas the planner uses with the table of tones in the 1961 Liber usualis (pages 112–117), note by note; one difference, the flex of Tone 5, was fixed. `reference/psalm_tones_check.md` lists what was compared and what wasn't (the extra ending 4 alt d, which isn't in that table, and how a dactyl is placed at some cadences).

## The text format

```
Psalm 19 | Caeli enarrant

1   The heavens declare the | glory . of | God, *
      and the | firma- . -ment | shows his | handiwork.

14  Let the words of my mouth and the meditation of my
    + heart be ac- | -ceptable . in your | sight, *
      O LORD, my | strength and | my re- | -deemer.
```

| Mark | Meaning |
|---|---|
| `\|` | bar line |
| `.` (standing alone) | the next note within the bar; two or more syllables on one note get a bracket |
| `*` | the mediant: lines up to and including the `*` are the first half of the verse |
| `=word` | a held syllable, sung to both notes of the bar |
| `re- \| -vives` | a word divided by the pointing; prints as re'vives |
| `magni- . -fy` | a word divided between the two notes of one bar; prints as magni·fy |
| `—` | an empty bar |
| `†` before the verse number | sing this verse to the second half of the chant again |
| `+` at the start of a line | a long line running over |
| `%` at the start of a line | a comment |

LORD, GOD, and YAHWEH are set in small capitals automatically, and straight quotes become curly ones. `python tools/check_texts.py` reports any word that differs from the 1979 BCP and any verse without exactly one `*`. Every typographic choice (typeface, bar height, brackets, indents, verse spacing) is a named setting at the top of `style/psalm-style.ily`.

## The tabs of Precentor

- **Coming up** lists the next Sundays and feasts, one line each; clicking one shows its psalms, moods, and chant ideas. Each line has a **Remove** button for a day your parish won't keep. A weekday feast (The Holy Name, say) is then left out every year, and a Sunday is left out just that once (`not observed:` in `parish.txt`). **Add back** at the foot of the list undoes it.
- The **Service planner** is described [above](#planning-a-service).
- **Psalms** shows every text (listed with its Latin opening words) with its mood tags, the chants that match them best, and what it was sung to before.
- **Chants** shows every chant in notation with playback, filtered by mood, mode, key, and rating, and the plainchant tones. Clicking a row (▸) opens its card, where you can mark a chant *favorite* (a heart; the stars are your rating), *to try* (a pushpin) or ⚑ *to check*.
- **History** lists every pairing on record and every whole service, with **Download the whole record (CSV)**. A Sunday joins the history once it's marked as sung.

Psalms and chants share one mood vocabulary (`moods.txt`), whose tags fall into four families: bright, calm, shadowed, and dark. A chant scores fully for each mood it shares with the text and partly for each one in the same family, and the text's first tag counts most. Ties go to the higher rating, then to the chant used least recently. Tag chants with *Edit mood, rating, notes* on the Chants tab. The psalm tags (`texts/moods.csv`) were assigned by reading each psalm, then checked against the NRC emotion lexicon; correct them as you see fit.

`python tools/browser.py` rebuilds the page after you change the catalog, moods, texts, or Sunday files (drawing notation only for new chants). The page also opens straight from the folder, offline; building and saving need the launcher.

## Your parish folder

| In `parish/` | |
|---|---|
| `parish.txt` | Name, lectionary track, patronal feast, days removed from Coming up, Christmas psalms, optional verses, liturgical colors, and any plugin's settings. |
| `sundays/` | One file per Sunday or service. |
| `texts/` | Your pointed texts, in place of the unpointed ones; pointing done in the browser is saved here. |
| `services.txt` | Your own orders of service, if they differ. |
| `chant_notes.csv` | Your ratings, mood tags, and notes on every chant. |
| `chants/` | Chants you may not publish (still under copyright), with their own `catalog.csv`. |
| `anthems/`, `hymnals/`, `hymn_titles.csv`, `lessons.csv` | Anthem words, hymnal indexes, your hymn titles, and readings for Lessons and Carols. |
| `library/` | The music library (optional): `catalog.csv`, one row per piece (a PDF, octavos, or a book; its season, where the copies are), and `library.txt`, how you keep your music. Start it from what's been sung and played, add or edit pieces from an anthem, prelude, or postlude box (or Edit in the Music library tab), or point it at folders of PDFs (`organ folders:` for organ music; `python tools/library.py`). Each piece has an ID; `links.csv` says which piece the record means when it names one another way. |
| `schedule/schedule.csv` | Past services brought in from elsewhere (date, occasion, organist, slot, item), read with the Sunday files. |
| `plugins/` | Your own additions to the planner (described below). |
| `output/`, `site/` | What the build makes, and Precentor built for your parish. |

A parish's own ways of doing things (a weekly email to the office, a music schedule spreadsheet, a volunteer schedule) belong in its folder, as plugins, not in Precentor. A plugin is a folder in `parish/plugins/` with up to three files: `plugin.txt` (lines it adds to Sunday files and orders of service), `plugin.py` (requests it answers for the planner) and `plugin.js` (a card or rows it adds to the planner). `tools/plugins.py` describes them. St. Peter's has two: its weekly email to the parish office, drafted in Gmail with the psalm images attached, and its music schedule, a Google Sheet each service is written into.

The precentor folder itself holds `texts/` and `chants/` (with `catalog.csv`), `moods.txt`, `services.txt`, `examples/`, `style/` (the LilyPond settings and EB Garamond), `reference/` (the 1979 psalter, the lectionary's psalm table, and the psalm tones), `tools/` (Precentor's page is in `tools/browser/`), `tests/`, and `parish.example/`. The unit tests run with `python -m unittest discover tests`. With music21 installed, they also check the MusicXML import against every chant and against Bach's chorales. `node tests/ui_check.mjs` walks through Precentor in a headless browser, and GitHub runs it on every push.

To add a chant, use **+ New chant** on the Chants tab (with the launcher running). You give its composer and source, then type the music voice by voice, with a picture that redraws as you type and a Play button. The chant goes in `chants/` with a row in `chants/catalog.csv`, or in `parish/chants/` if it's still under copyright. By hand, you copy a chant file in the layout of the others and add its catalog row.

A chant already typeset in MuseScore, Finale, Sibelius, or Dorico can start from its MusicXML export (*Start from a score*). Precentor reads the four voices, whether they are written as four parts, two staves of two voices, two staves of chords, or a mixture. Parts named Soprano, Alto, Tenor, and Bass are found by name, and an organ part is left out. The key, the time, and the composer come in too, with a warning for anything to check, and the chant opens in the editor. `python tools/musicxml.py score.musicxml` prints the chant file it makes.

**Edit details** and **Edit music…** on a chant's card correct a chant for good in the same editor, which checks that the voices agree phrase by phrase and that every bar adds up. To change a chant for one service only, use the planner, as described [above](#planning-a-service). A chant that turns out to be a copy of another, in another key, can go in `chants/aliases.csv` instead. Its old name then means the other chant, transposed, wherever it's used.

## Roadmap

Each planned idea has a ticket that says what would count as done.

- Anglican chant could be pointed automatically from the stress of the words, so that pointing can be shared ([#51](https://github.com/choyun1/precentor/issues/51)).
- The pointing of the plainchant tones could be compared with printed English psalters, and the Psalms tab could let you move an accent by hand ([#52](https://github.com/choyun1/precentor/issues/52)).
- More hymnals, other psalters (Coverdale, Common Worship), and other lectionaries would let more parishes use Precentor ([#53](https://github.com/choyun1/precentor/issues/53)).
- The chants and their metadata could be published as a dataset, along with the studies it allows ([#54](https://github.com/choyun1/precentor/issues/54)).

Performance marks on the choir copy may come later ([#55](https://github.com/choyun1/precentor/issues/55)).

## Credits and license

Precentor grew out of the LilyPond files Adrian Cho made to set the psalms each week at St. Peter's, Cambridge, and was developed with Claude (Anthropic) in 2026.

The code is under the MIT License ([LICENSE](LICENSE)). The mood tags, the chant catalog, and the other data are under Creative Commons Attribution 4.0 ([LICENSE-DATA.md](LICENSE-DATA.md)). The psalm texts are from the 1979 Book of Common Prayer, which is in the public domain, as are the chants included here. The canticle texts were taken from the Venite project (MIT) and compared word for word with bcponline.org's transcription of the BCP (`python tools/compare_canticles_online.py`), which found three slips, now fixed ("Pharoah" for "Pharaoh" in Canticle 8, "name" for "Name" in Canticle 2, and a missing period in Canticle 12). That comparison covers the words, capitals, and punctuation, but not where the asterisks fall. The Gloria in excelsis and the Te Deum are printed as prose in the BCP, and the editor divided them into verses for chanting. The psalm tones come from the jgabc project (public domain). The EB Garamond fonts are under the SIL Open Font License (`style/fonts/OFL.txt`).
