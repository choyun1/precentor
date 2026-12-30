# Psalm tones: check against the Liber usualis

`psalm_tones.json` holds the psalm-tone formulas in gabc, taken from the public-domain jgabc project. On 2026-12-30
Claude (an AI assistant) compared each formula the planner uses with the table of psalm tones in *The Liber Usualis,
with Introduction and Rubrics in English* (Desclée, 1961), pages 112–117, from the scan on the Internet Archive
(item `TheLiberUsualis1961`, PDF pages 224–229). Cho has not yet checked this comparison.

## How it was compared

Each page was rendered at 500 dpi, each staff was cropped with its four lines marked, and the notes were read off by
eye: their place on the staff (gabc writes places, not pitches: d on the first line, f on the second, h on the third,
j on the fourth), which notes are hollow, and where the accent marks fall. The clef of each tone was read the same
way. The reading was done once, by Claude; nobody has checked it a second time.

The gabc and the Liber write a cadence differently but sing the same notes. The Liber prints a hollow note for the
extra syllable of a dactyl and then the note after the accent; the gabc writes one hollow note (`hr`) that takes every
syllable between an accent and what follows (`tools/tones.py`, `formula`). Where the Liber's hollow note and the note
after it have the same pitch, as they do everywhere in this table, the two say the same thing.

## What was compared, and the result

| Formula | Liber page | Result |
|---|---|---|
| Tone 1: intonation, tenor, flex, mediant | 113 | same |
| Tone 1 endings D, D (`D-` here), D², f, g, g², g³, a, a², a³ | 113 | same |
| Tone 2: intonation, tenor, flex, mediant; ending D | 114 | same |
| Tone 3: intonation, tenor, flex, mediant; endings b, a, a², g, g² | 114 | same |
| Tone 4: intonation, tenor, flex, mediant; endings g, E | 115 | same |
| Tone 4, the Liber's "other position" (`4. alt` here): intonation, tenor, flex, mediant; endings c, A, A* | 115 | same |
| Tone 4 alt ending `d` | — | not in the Liber's table; it comes from jgabc and was not checked |
| Tone 5: intonation, tenor, mediant; ending a | 115 | same |
| Tone 5 flex | 115 | **differed**: the file gave `g` (B, a semitone below the tenor C); the Liber drops a minor third to `f` (A). Fixed on 2026-12-30 by removing the entry, so `tools/tones.py` works the flex out as for every other tone. |
| Tone 6: intonation, tenor, flex, mediant; ending F | 116 | same |
| Tone 6, "another formula" (`6. alt` here): mediant | 116 | same |
| Tone 7: intonation, tenor, flex, mediant; endings a, b, c, c², d | 116 | same |
| Tone 8: intonation, tenor, flex, mediant; endings G, G*, c | 117 | same |
| Tonus peregrinus: intonation, tenor, flex, mediant (with the optional *sol* of the footnote), ending | 117 | same |

The flex was compared as `tools/tones.py` sings it (the file's `flex` entry where there is one, otherwise a tone
below the tenor, or a minor third when the tone below is a semitone). `tests/test_tools.py` (`test_tone_flex`) pins
the flex of every tone to what the Liber prints.

## Not compared

- The `solemn` and `shortSolemn` formulas (the ornate canticle intonations and mediants) and `shortMediant`. The
  planner does not use them.
- The Liber's special rule for a dactyl at the mediant of Tone 3 and at endings 1 D² and 4 E: the extra syllable takes
  the note of the accent, and the clivis moves to the next syllable. The pitches in the file match the Liber; whether
  `tools/tones.py` places a dactyl's syllables this way was not checked.
- The Liber's alternative endings for a monosyllable or Hebrew word at the mediant (the "B" forms on pages 114–117).
