"""Pitch names and numbers, in one place: LilyPond's Dutch names (bes, fis, as) and the catalog's (Bb, F#)."""
import re

SEMITONES = {'c': 0, 'd': 2, 'e': 4, 'f': 5, 'g': 7, 'a': 9, 'b': 11}     # each letter, above c
# a Dutch name's ending: as and es are A flat and E flat, so their s alone is a flat (ases, eses: two)
ACCIDENTALS = {'': 0, 'is': 1, 'isis': 2, 'es': -1, 's': -1, 'eses': -2, 'ses': -2, 'sas': -2}
LILY_NAME = re.compile(r"^([a-g])((?:isis|eses|ses|sas|is|es|s)?)([',]*)$")


def semitones(name):
    """'bes' -> 10, 'as' -> 8, 'cis' -> 1: a Dutch name's semitones above c (may be -1 or 12, for ces or bis)."""
    match = LILY_NAME.match(name)
    if not match or match.group(3):
        raise ValueError(f'not a pitch name: {name!r}')
    return SEMITONES[match.group(1)] + ACCIDENTALS[match.group(2)]


def midi(pitch):
    """LilyPond's absolute pitch as a MIDI number: 'c' (below middle C) -> 48, "c'" -> 60, 'aes' -> 56."""
    match = LILY_NAME.match(pitch)
    if not match:
        raise ValueError(f'not a pitch: {pitch!r}')
    marks = match.group(3)
    return 48 + 12 * (marks.count("'") - marks.count(',')) + SEMITONES[match.group(1)] + ACCIDENTALS[match.group(2)]


def catalog_semitones(letter, accidental=''):
    """The catalog's way: 'B', 'b' -> 10 (B flat); '#' or '♯' a sharp, 'b' or '♭' a flat."""
    return SEMITONES[letter.lower()] + (1 if accidental in ('#', '♯') else -1 if accidental in ('b', '♭') else 0)
