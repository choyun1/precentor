"""LilyPond's relative octave entry, both ways: \\relative music to absolute pitches, and back.

Written from the rule as LilyPond's Notation Reference gives it ("Relative octave entry"), not from any other
program's code. Inside \\relative, each note goes in the octave that puts it within a fourth of the note before
it, counting note names only (an accidental doesn't change which octave is nearer). Each ' then moves it up an
octave and each , down one. In a chord, each note follows the one before it in the chord, and the note after the
chord follows the chord's first note. Rests and skips don't move the reference. A note written with = and marks
(an octave check, c=') is put in that octave. The pitch after \\key names a key, not a note, and words in
\\markup or lyrics aren't notes.

This takes the place of python-ly, whose GPL license doesn't fit precentor's MIT one. tests/test_relative.py
checks both directions against python-ly, run only as an outside reference, wherever it is installed.

Pitch names are Dutch, as in the chant files (cis, es, bes). The two spellings LilyPond accepts for E flat and A
flat, ees and aes (and eeses, aeses), are written es and as (eses, ases), as the chant files have them.
"""
import re

STEPS = 'cdefgab'
ALIASES = {'ees': 'es', 'eeses': 'eses', 'aes': 'as', 'aeses': 'ases'}
NAMES = {letter + accidental for letter in STEPS for accidental in ('', 'is', 'isis', 'es', 'eses')}
NAMES = (NAMES - {'ees', 'eeses', 'aes', 'aeses'}) | {'es', 'eses', 'as', 'ases'} | set(ALIASES)

# One token at a time. Comments, strings, and Scheme values are kept whole so that nothing inside them is read as
# a note. A word starting with a-g is a note only if it is one of NAMES.
TOKEN = re.compile(r"""
    (?P<block_comment>%\{.*?%\})
  | (?P<comment>%[^\n]*)
  | (?P<string>"(?:\\.|[^"\\])*")
  | (?P<scheme>\#)
  | (?P<command>\\[A-Za-z][A-Za-z-]*|\\\\)
  | (?P<open>\{|<<)
  | (?P<close>\}|>>)
  | (?P<chord_open><(?!<))
  | (?P<chord_close>>(?!>))
  | (?P<word>(?<![A-Za-z])[a-z]+[',]*(?:=[',]*)?[!?]?)
  | (?P<other>.)
""", re.X | re.S)
NOTE = re.compile(r"^(?P<name>[a-g][a-z]*)(?P<marks>[',]*)(?P<check>=[',]*)?(?P<cautionary>[!?]?)$")
SKIP_GROUP = {'\\markup', '\\markuplist', '\\lyricmode', '\\lyrics', '\\addlyrics', '\\lyricsto'}


def _octave(marks):
    """',,' -> -2, "''" -> 2."""
    return marks.count("'") - marks.count(',')


def _marks(octave):
    return "'" * octave if octave > 0 else ',' * -octave


def _scheme_end(text, i):
    """The end of the Scheme value that starts at text[i] (just after its #)."""
    while i < len(text) and text[i] in "#'`":
        i += 1
    if i < len(text) and text[i] == '(':
        depth = 0
        for j in range(i, len(text)):
            if text[j] == '"':
                close = re.compile(r'"(?:\\.|[^"\\])*"').match(text, j)
                if close:
                    continue
            if text[j] == '(':
                depth += 1
            elif text[j] == ')':
                depth -= 1
                if depth == 0:
                    return j + 1
        return len(text)
    if i < len(text) and text[i] == '"':
        match = re.compile(r'"(?:\\.|[^"\\])*"').match(text, i)
        return match.end() if match else len(text)
    match = re.compile(r'[^\s{}<>()]*').match(text, i)
    return match.end()


def _tokens(text):
    """(kind, text, start, end) for each token, with Scheme values whole."""
    i = 0
    while i < len(text):
        match = TOKEN.match(text, i)
        kind = match.lastgroup
        if kind == 'scheme':
            end = _scheme_end(text, match.end())
            yield 'scheme', text[i:end], i, end
            i = end
            continue
        yield kind, match.group(0), i, match.end()
        i = match.end()


def _is_note(word):
    match = NOTE.match(word)
    return match if match and match.group('name') in NAMES else None


def _skip_group(tokens, index):
    """The index just past the argument that starts at tokens[index] (a {…} group, or one word or string),
    passing over whitespace, comments and, for \\lyricsto, the voice's name before the group."""
    depth = 0
    while index < len(tokens):
        kind = tokens[index][0]
        if kind == 'open':
            depth += 1
        elif kind == 'close':
            depth -= 1
            if depth <= 0:
                return index + 1
        elif depth == 0 and kind in ('word', 'string', 'command', 'scheme'):
            if kind == 'string' and index + 1 < len(tokens):
                rest = index + 1
                while rest < len(tokens) and tokens[rest][1].isspace():
                    rest += 1
                if rest < len(tokens) and tokens[rest][0] == 'open':     # \lyricsto "name" { … }
                    index = rest
                    continue
            return index + 1
        index += 1
    return index


def _nearest_octave(reference, step):
    """The octave of the note named by step (0 = c … 6 = b) within a fourth of reference, a diatonic number
    (7 * octave + step, with c below middle C = 0)."""
    return (reference - step + 3) // 7


def to_absolute(text):
    """The LilyPond text with each \\relative block written in absolute pitches, and its \\relative <pitch>
    taken away; everything else as it was."""
    tokens = list(_tokens(text))
    out, i = [], 0
    while i < len(tokens):
        kind, tok, start, end = tokens[i]
        if kind == 'command' and tok == '\\relative':
            i, written = _relative_block(tokens, i + 1)
            out.append(written)
            continue
        out.append(tok)
        i += 1
    return ''.join(out)


def _relative_block(tokens, i):
    """From just after a \\relative: (the index after its music, the music in absolute pitches)."""
    j = i
    while j < len(tokens) and tokens[j][1].isspace():
        j += 1
    reference = STEPS.index('f')       # no starting pitch: from f, the first note reads as absolute
    if j < len(tokens) and tokens[j][0] == 'word' and _is_note(tokens[j][1]):
        note = _is_note(tokens[j][1])
        reference = 7 * _octave(note.group('marks')) + STEPS.index(note.group('name')[0])
        j += 1
        while j < len(tokens) and tokens[j][1].isspace():
            j += 1
    out, depth, in_chord, chord_first, skip_key = [], 0, False, None, False
    while j < len(tokens):
        kind, tok, _, _ = tokens[j]
        if kind == 'open':
            depth += 1
        elif kind == 'close':
            depth -= 1
        elif kind == 'command' and tok in SKIP_GROUP:
            end = _skip_group(tokens, j + 1)
            out.extend(token[1] for token in tokens[j:end])
            j = end
            continue
        elif kind == 'command' and tok == '\\key':
            skip_key = True
        elif kind == 'chord_open':
            in_chord, chord_first = True, None
        elif kind == 'chord_close':
            in_chord = False
            if chord_first is not None:
                reference = chord_first
        elif kind == 'word' and _is_note(tok):
            if skip_key:
                skip_key = False
            else:
                note = _is_note(tok)
                name = ALIASES.get(note.group('name'), note.group('name'))
                step = STEPS.index(name[0])
                if note.group('check') is not None:
                    octave = _octave(note.group('check')[1:])
                else:
                    octave = _nearest_octave(reference, step) + _octave(note.group('marks'))
                reference = 7 * octave + step
                if in_chord and chord_first is None:
                    chord_first = reference
                tok = name + _marks(octave) + note.group('cautionary')
        out.append(tok)
        j += 1
        if depth == 0 and kind in ('close', 'word'):
            break
    return j, ''.join(out)


def to_relative(absolute):
    """Absolute pitches -> (the starting pitch, the same music for \\relative <starting pitch> { … }).
    The starting pitch is the c within a fourth of the first note, so the first note needs no octave marks."""
    tokens = list(_tokens(absolute))
    notes = [i for i, token in enumerate(tokens) if token[0] == 'word' and _is_note(token[1])]
    if not notes:
        return None, absolute
    first = _is_note(tokens[notes[0]][1])
    first_diatonic = 7 * _octave(first.group('marks')) + STEPS.index(first.group('name')[0])
    start_octave = _nearest_octave(first_diatonic, 0)
    reference = 7 * start_octave
    out, in_chord, chord_first, skip_key, i = [], False, None, False, 0
    while i < len(tokens):
        kind, tok, _, _ = tokens[i]
        if kind == 'command' and tok in SKIP_GROUP:
            end = _skip_group(tokens, i + 1)
            out.extend(token[1] for token in tokens[i:end])
            i = end
            continue
        if kind == 'command' and tok == '\\key':
            skip_key = True
        elif kind == 'chord_open':
            in_chord, chord_first = True, None
        elif kind == 'chord_close':
            in_chord = False
            if chord_first is not None:
                reference = chord_first
        elif kind == 'word' and _is_note(tok):
            if skip_key:
                skip_key = False
            else:
                note = _is_note(tok)
                name = ALIASES.get(note.group('name'), note.group('name'))
                step = STEPS.index(name[0])
                octave = _octave(note.group('marks'))
                tok = name + _marks(octave - _nearest_octave(reference, step)) + note.group('cautionary')
                reference = 7 * octave + step
                if in_chord and chord_first is None:
                    chord_first = reference
        out.append(tok)
        i += 1
    return 'c' + _marks(start_octave), ''.join(out)
