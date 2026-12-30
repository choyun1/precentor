"""Gregorian psalm tones (Liber Usualis) applied to the pointed texts.

A tone is written as in the Liber: VIIa, 1D2, 8G, 4E, 2D, per (Tonus Peregrinus), and so on.
The formulas are in reference/psalm_tones.json (gabc notation, from the public-domain jgabc project).

How a half-verse is fitted to a cadence:
  * the cadence's accents fall on the last stressed syllables (taken from the Anglican pointing:
    the syllable after each | is stressed; unpointed texts fall back on a pronouncing dictionary);
  * syllables between accents go to the "open" note (written e.g. `jr`), however many there are;
  * fixed notes after the last accent each take a syllable; if there are too few syllables, the
    remaining notes are sung on the accented syllable (a melisma, marked with a slur);
  * preparatory notes take the syllables just before the first accent;
  * everything before is sung on the reciting note, the first verse starting with the intonation;
  * a line break inside the first half is a flex: its last stressed syllable drops to the flex note.
"""
import json, os, re, sys

TOOLS = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(TOOLS)
sys.path.insert(0, TOOLS)
import pointed, emit           # noqa: E402

import pyphen
try:
    import pronouncing
except ImportError:
    pronouncing = None

HYPHENATOR = pyphen.Pyphen(lang='en_US')
TONES = json.load(open(os.path.join(ROOT, 'reference', 'psalm_tones.json'), encoding='utf-8'))
ROMAN = {'i': 1, 'ii': 2, 'iii': 3, 'iv': 4, 'v': 5, 'vi': 6, 'vii': 7, 'viii': 8}
UNSTRESSED = set('a an the and or but nor of to in on at by for from with as is are was were be been am '
                 'his her its my your our their thy thine mine me him us them it he she we they you i '
                 'that which who whom whose shall will would should may might can could do does did '
                 'have has had not no so than then there when where while if upon unto into o'.split())


# ------------------------------------------------------------- tones
def tone(name):
    """'VIIa' / '7a' / 'Tone 1 D2' / 'per' -> dict(label, clef, mediant, termination)"""
    spec = re.sub(r'(?i)^tone\s*', '', name.strip()).replace(' ', '')
    if re.match(r'(?i)^per', spec):
        found = TONES['per.']
        return {'label': 'Tonus peregrinus', 'clef': found['clef'], 'mediant': found['mediant'], 'termination': found['termination']}
    match = re.match(r'(?i)^(viii|vii|vi|iv|v|iii|ii|i|[1-8])\.?(.*)$', spec)
    if not match:
        raise SystemExit(f'unknown tone {name!r}')
    n = int(match.group(1)) if match.group(1).isdigit() else ROMAN[match.group(1).lower()]
    ending = match.group(2)
    alt = ending.lower().startswith('alt')                    # "6alt": Tone VI's alternative mediant
    if alt:
        ending = ending[3:].lstrip('.')
    keys = ([f'{n}. alt'] if alt else [f'{n}.']) + ([f'{n}. alt'] if not alt and f'{n}. alt' in TONES else [])
    for key in keys:
        found = TONES[key]
        single = {2: 'D', 5: 'a', 6: 'F'}            # Liber names for tones with one ending
        terms = found.get('terminations') or {single.get(n, ''): found['termination']}
        if ending in terms or (ending == '' and len(terms) == 1):
            chosen = ending if ending in terms else next(iter(terms))
            roman = [roman_name for roman_name, value in ROMAN.items() if value == n][0].upper()
            return {'label': f'Tone {roman}{chosen}' + (' (alt.)' if key.endswith('alt') and n == 6 else ''), 'clef': found['clef'],
                    'mediant': found['mediant'], 'termination': terms[chosen], 'flex': found.get('flex')}
    avail = sorted({termination for tone_key in keys for termination in (TONES[tone_key].get('terminations') or {'': 0})})
    raise SystemExit(f'tone {n} has no ending {ending!r}; endings: {", ".join(termination or "(none)" for termination in avail)}')


def parse_token(tok):
    """gabc token -> dict(accent, open, notes=[(letter, flat)])"""
    acc = tok.startswith("'")
    text = tok.lstrip("'")
    is_open = bool(re.search(r'r\.*$', text))
    text = re.sub(r'r(\.*)$', r'\1', text)
    notes, flats, i = [], set(), 0
    while i < len(text):
        char = text[i]
        if char.lower() in 'abcdefghijklm':
            if i + 1 < len(text) and text[i + 1] in 'xy':
                (flats.add if text[i + 1] == 'x' else flats.discard)(char.lower())
                i += 2
                continue
            notes.append((char.lower(), char.lower() in flats))
        i += 1
    return {'accent': acc, 'open': is_open, 'notes': notes}


def formula(gabc):
    toks = [parse_token(gabc_token) for gabc_token in gabc.split()]
    first_open = next(i for i, gabc_token in enumerate(toks) if gabc_token['open'])
    intonation, tenor, rest = toks[:first_open], toks[first_open], toks[first_open + 1:]
    cad = []
    for token in rest:                       # consecutive open notes act as one
        if token['open'] and cad and cad[-1]['open']:
            continue
        cad.append(token)
    return {'intonation': intonation, 'tenor': tenor, 'cadence': cad}


def flex_note(tenor_letter, clef):
    """The flex: a tone below the tenor, or a minor third when the tone below is a semitone."""
    pitch = to_pitch(tenor_letter, clef)
    below = to_pitch(chr(ord(tenor_letter) - 1), clef)
    return chr(ord(tenor_letter) - (2 if (pitch - below) == 1 else 1))


def tone_flex(tone_entry):
    """The note a tone's flex drops to: the tone's own `flex` entry if it has one, else flex_note of its tenor."""
    tenor = formula(tone_entry['mediant'])['tenor']['notes'][0][0]
    return tone_entry.get('flex') or flex_note(tenor, tone_entry['clef'])


# ------------------------------------------------------------- pitch
STEP_SEMI = [0, 2, 4, 5, 7, 9, 11]


def _ref(clef):
    line = int(clef[-1])
    return 3 + 2 * (line - 1), (0 if clef[0] == 'c' else 3)   # letter index of the clef line, its scale step (C=0, F=3)


def to_pitch(letter, clef):
    """midi number of a gabc letter (c clef line = C5, f clef line = F4)."""
    ref_idx, ref_step = _ref(clef)
    steps = ord(letter) - ord('a') - ref_idx
    base_oct = 5 if clef[0] == 'c' else 4
    degree = ref_step + steps
    octv, step = base_oct + degree // 7, degree % 7
    return 12 * (octv + 1) + STEP_SEMI[step]


def to_lily(letter, flat, clef):
    ref_idx, ref_step = _ref(clef)
    degree = ref_step + ord(letter) - ord('a') - ref_idx
    base_oct = 5 if clef[0] == 'c' else 4
    octv, step = base_oct + degree // 7, degree % 7
    name = 'cdefgab'[step] + ('es' if flat and step != 2 and step != 5 else ('s' if flat else ''))
    if flat and step in (2, 5):           # e-flat / a-flat spellings
        name = 'cdefgab'[step] + ('s' if step == 5 else 's')
        name = {'e': 'ees', 'a': 'aes'}['cdefgab'[step]]
    marks = octv - 3
    return name + ("'" * marks if marks > 0 else ',' * (-marks))


# ------------------------------------------------------------- syllables
def _cmu_count(word):
    if not pronouncing:
        return None
    phones = pronouncing.phones_for_word(word.lower())
    return pronouncing.syllable_count(phones[0]) if phones else None


def _cmu_stress(word):
    if not pronouncing:
        return None
    phones = pronouncing.phones_for_word(word.lower())
    return pronouncing.stresses(phones[0]) if phones else None


def split_word(core):
    """Letters of one word -> syllables (strings)."""
    if core.upper() in ('LORD', "LORD'S", 'GOD', "GOD'S"):
        return [core]
    parts = HYPHENATOR.inserted(core).split('-') if len(core) > 3 else [core]
    want = _cmu_count(re.sub(r"'s$", '', core))
    if want and len(parts) < want:
        # split further at vowel-group boundaries until the count matches the dictionary
        out = []
        for part in parts:
            groups = [match.start() for match in re.finditer(r'[aeiouy]+', part, re.I)]
            out.append(part) if len(groups) < 2 else out.extend(_vsplit(part))
        if len(out) <= want:
            parts = out
    return [piece for piece in parts if piece]


def _vsplit(word):
    vowels = list(re.finditer(r'[aeiouy]+', word, re.I))
    cuts = []
    for left, right in zip(vowels, vowels[1:]):
        gap = word[left.end():right.start()]
        cuts.append(left.end() + (len(gap) // 2 if gap else 0))
    if not cuts and len(vowels) == 2:
        cuts = [vowels[0].end()]
    out, prev = [], 0
    for cut in cuts:
        if 0 < cut < len(word) and cut > prev:
            out.append(word[prev:cut])
            prev = cut
    out.append(word[prev:])
    return out


def line_syllables(text):
    """One printed line of pointed text -> list of syllables dict(text, word, stress, join).

    join: how this syllable attaches to the previous one ('' inside a word, '-' after a hyphen, ' ' new word)."""
    toks = pointed.tokens(text)
    words, stress_next = [], False         # words: list of [text, [boundary offsets that are stressed], hyphen_before]
    for token in toks:
        if token == '|':
            stress_next = True
            continue
        if token in ('.', '*', '—'):
            continue
        token = token.replace('=', '')
        if words and words[-1][0].endswith('-') and token.startswith('-'):        # re- | -vives
            last = words[-1]
            off = len(last[0]) - 1
            last[0] = last[0][:-1] + token[1:]
            if stress_next:
                last[1].append(off)
        elif words and words[-1][0].endswith('-') and words[-1][0] != '-':    # loving- | kindness
            words.append([token, [0] if stress_next else [], True])
        else:
            words.append([token, [0] if stress_next else [], False])
        stress_next = False
    out = []
    for word_index, (last, stressed, hyph) in enumerate(words):
        lead = re.match(r'^[^A-Za-z]*', last).group(0)
        trail = re.search(r'[^A-Za-z\']*$', last).group(0)
        core = last[len(lead):len(last) - len(trail)] if trail else last[len(lead):]
        if not core:
            if out:
                out[-1]['text'] += last
            continue
        sylls, joins, offs, pos = [], [], [], len(lead)
        for part_index, part in enumerate(core.split('-')):          # a hyphen inside the word (white-robed) stays
            for syllable_index, syllable in enumerate(split_word(part) if part else []):
                sylls.append(syllable)
                joins.append('-' if part_index and not syllable_index else '')
                offs.append(pos)
                pos += len(syllable)
            pos += 1
        sylls[0] = lead + sylls[0]
        sylls[-1] = sylls[-1] + trail
        offs[0] = 0
        marked = set()
        for boundary in stressed:
            start = max(i for i, offset in enumerate(offs) if offset <= max(boundary, 0)) if boundary else 0
            marked.add(start)
        for i, syllable in enumerate(sylls):
            out.append({'text': syllable, 'word': word_index, 'stress': i in marked, 'pointed': bool(stressed),
                        'join': joins[i] if i else ('-' if hyph else ' '), 'core': core})
    return out


def word_stress(sylls):
    """Mark the stressed syllables of a line.

    Word stress comes from the pronouncing dictionary (primary and secondary stress); little words
    (the, of, my, you ...) are unstressed. Where the dictionary doesn't know a word, the Anglican
    pointing (the syllable after a bar) or else the first syllable is used."""
    words = {}
    for i, syllable in enumerate(sylls):
        words.setdefault(syllable['word'], []).append(i)
    for word, idx in words.items():
        core = re.sub(r"'s$", '', sylls[idx[0]]['core'])
        pointed_here = [i for i in idx if sylls[i]['stress']]
        for i in idx:
            sylls[i]['stress'] = False
        if core.lower() in UNSTRESSED:
            continue
        if len(idx) == 1:
            sylls[idx[0]]['stress'] = True
            continue
        stress = _cmu_stress(core)
        if stress and len(stress) == len(idx):
            for position, i in enumerate(idx):
                sylls[i]['stress'] = stress[position] == '1'
        elif pointed_here:
            sylls[pointed_here[0]]['stress'] = True
        else:
            sylls[idx[0]]['stress'] = True
    return sylls


# ------------------------------------------------------------- fitting
def fit_region(notes, toks):
    """Fit m syllables to a token run (open tokens take any number). -> (list of note-lists, leftover notes)"""
    fixed = [fixed_token for fixed_token in toks if not fixed_token['open']]
    if notes >= len(fixed):
        extra, out, used_extra = notes - len(fixed), [], False
        for token in toks:
            if token['open']:
                if not used_extra:
                    out += [('open', token['notes'])] * extra
                    used_extra = True
            else:
                out.append(('fin', token['notes']))
        if not used_extra and extra:                      # no open note: repeat the first note
            out = [('open', fixed[0]['notes'])] * extra + out
        return out, []
    keep = fixed[len(fixed) - notes:] if notes else []
    left = [n for fixed_token in fixed[:len(fixed) - notes] for n in fixed_token['notes']]
    return [('fin', fixed_token['notes']) for fixed_token in keep], left


def apply(sylls, part, clef, intonation=False):
    """Give each syllable of a half-verse its notes and role. Changes sylls in place."""
    parts = formula(part)
    cad = parts['cadence']
    acc_tok = [i for i, cadence_note in enumerate(cad) if cadence_note['accent']]
    accented = len(acc_tok)
    n = len(sylls)
    for syllable in sylls:
        syllable['notes'], syllable['role'] = parts['tenor']['notes'], 'ten'
    # accent syllables: the last k stressed syllables
    stressed = [i for i, stressed_syllable in enumerate(sylls) if stressed_syllable['stress']]
    acc = stressed[-accented:] if len(stressed) >= accented else []
    if len(acc) < accented:                                   # not enough stresses: count back in twos
        acc = sorted({max(0, n - 1 - 2 * j) for j in range(accented)})
    # after each accent
    bounds = acc + [n]
    for j in range(accented):
        accent = acc[j]
        toks = cad[acc_tok[j] + 1: acc_tok[j + 1] if j + 1 < accented else len(cad)]
        between = bounds[j + 1] - accent - 1
        notes, left = fit_region(between, toks)
        if j == accented - 1 and accent == n - 1:
            left = []      # an abrupt cadence: the half-verse ends on its accent, which takes the accent note only
        sylls[accent]['notes'] = cad[acc_tok[j]]['notes'] + left
        sylls[accent]['role'] = 'acc'
        for i, (role, nts) in enumerate(notes):
            sylls[accent + 1 + i]['notes'], sylls[accent + 1 + i]['role'] = nts, role
    # preparatory notes before the first accent
    prep = [cadence_note for cadence_note in cad[:acc_tok[0]] if not cadence_note['open']] if accented else []
    start = acc[0] if accented else n
    count = min(len(prep), start)
    for i in range(count):
        sylls[start - count + i]['notes'] = prep[len(prep) - count + i]['notes']
        sylls[start - count + i]['role'] = 'prep'
    cad_start = start - count
    # intonation
    if intonation and parts['intonation'] and cad_start >= len(parts['intonation']):
        for i, note in enumerate(parts['intonation']):
            sylls[i]['notes'], sylls[i]['role'] = note['notes'], 'int'
    return sylls


def point_verse(verse, tone_entry, first=False):
    """A verse -> dict(n, dagger, halves=[[line sylls, ...], [line sylls, ...]], flex=[...])."""
    halves = [[], []]
    for line_entry in verse['lines']:
        half = halves[line_entry['half'] - 1]
        syllables = line_syllables(line_entry['text'])
        if line_entry['wrap'] and half:
            if syllables:
                syllables[0]['join'] = ' '
            half[-1].extend(syllables)
        else:
            half.append(syllables)
    for half in halves:
        for line in half:
            word_stress(line)
    flex = tone_flex(tone_entry)
    for half_index, half in enumerate(halves):
        if not half:
            continue
        part = tone_entry['mediant'] if half_index == 0 else tone_entry['termination']
        for line_index, line in enumerate(half):
            if line_index < len(half) - 1:
                ten = formula(part)['tenor']['notes']
                for syllable in line:
                    syllable['notes'], syllable['role'] = ten, 'ten'
                if half_index == 0:
                    # the flex (Liber usualis): the last accent stays on the reciting note and the voice drops
                    # on the syllables after it; on a final accented syllable (a monosyllable) it drops there
                    stressed = [i for i, intonation_syllable in enumerate(line) if intonation_syllable['stress']] or [len(line) - 1]
                    last = stressed[-1]
                    for i in range(last + 1 if last < len(line) - 1 else last, len(line)):
                        line[i]['notes'], line[i]['role'] = [(flex, False)], 'flex'
                    line[last]['flexacc'] = True
                    line[-1]['flexend'] = True
                if half_index == 0 and line_index == 0 and first:      # the intonation opens the verse, even before a flex
                    ints = formula(part)['intonation']
                    if ints and len(line) > len(ints) and all(line[i]['role'] == 'ten' for i in range(len(ints))):
                        for i, note in enumerate(ints):
                            line[i]['notes'], line[i]['role'] = note['notes'], 'int'
                        line[0]['int_open'] = line[len(ints) - 1]['int_close'] = True
            else:
                apply(line, part, tone_entry['clef'], intonation=(first and half_index == 0 and line_index == 0))
                ints = [intonation_syllable for intonation_syllable in line if intonation_syllable['role'] == 'int']
                if ints:
                    ints[0]['int_open'], ints[-1]['int_close'] = True, True
    return {'n': verse['n'], 'dagger': verse['dagger'], 'halves': halves}


# ------------------------------------------------------------- text output
def syl_markup(syllable, cad_mark):
    text, tail = syllable['text'], ''
    if syllable['role'] == 'int' and syllable.get('int_close'):          # (My God), my God: punctuation after the bracket
        match = re.match(r'^(.*?)([,;:.!?\'"’”]*)$', text)
        text, tail = match.group(1), match.group(2)
    pieces = emit._text(emit.curly(text))
    markup = emit._cat(pieces)
    if syllable['role'] in ('acc',) or syllable.get('flexacc'):
        markup = '\\bold ' + markup
    if syllable['role'] in ('acc', 'fin', 'prep', 'open', 'int') and len(syllable['notes']) > 1:
        markup = '\\slurunder ' + markup
    if syllable['role'] == 'int':                    # the intonation: in brackets and italic, (My God), my God …
        markup = '\\italic ' + markup
        if syllable.get('int_open') or syllable.get('int_close'):
            close = (' ' + emit.lystr(')' + emit.curly(tail))) if syllable.get('int_close') else ''
            markup = '\\concat { %s%s%s }' % ('"(" ' if syllable.get('int_open') else '', markup, close)
    if cad_mark:
        markup = '\\concat { \\tonebar ' + markup + ' }'
    return markup


def line_markup(sylls, star=False):
    words, cur = [], []
    first_cad = next((i for i, cadence_syllable in enumerate(sylls) if cadence_syllable['role'] in ('prep', 'acc')), None)
    for i, syllable in enumerate(sylls):
        if syllable['join'] == ' ' and cur:
            words.append(cur)
            cur = []
        if syllable['join'] == '-' and cur and not sylls[i - 1]['text'].endswith('-'):   # loving- | kindness has its hyphen already
            cur.append('"-"')
        cur.append(syl_markup(syllable, i == first_cad))
    if cur:
        words.append(cur)
    out = ' '.join(('\\concat { ' + ' '.join(word) + ' }') if len(word) > 1 else word[0] for word in words)
    if sylls and sylls[-1].get('flexend'):
        out += ' \\flexmark'
    if star:
        out += ' "*"'
    return out


def verse_lines(pointed):
    lines = []
    for half_index, half in enumerate(pointed['halves']):
        for line_index, line in enumerate(half):
            star = half_index == 0 and line_index == len(half) - 1
            body = line_markup(line, star)
            if half_index == 0 and line_index == 0:
                lead = '\\vstart %s ##f' % emit.lystr(str(pointed['n']))
            elif half_index == 0:
                lead = "\\ind #'flex"
            else:
                lead = "\\ind #'second"
            lines.append('  \\line { %s %s }' % (lead, body))
    return lines


def single_block(title, pvs):
    rows = []
    for i, pointed in enumerate(pvs):
        if i:
            rows.append('  \\versegap')
        rows += verse_lines(pointed)
    text = '\\psalmtext {\n' + '\n'.join(rows) + '\n}'
    if not title:
        return '\\markup ' + text
    # the title stays its own size; only the verses are set at text-size
    return ('\\markup { \\override #(cons \'baseline-skip line-spacing) \\column {\n  ' + title +
            '\n  \\vspace #(* 0.5 verse-gap)\n' + text + '\n} }')


def verse_markup(pointed):
    lines = []
    for half_index, half in enumerate(pointed['halves']):
        for line_index, line in enumerate(half):
            star = half_index == 0 and line_index == len(half) - 1
            body = line_markup(line, star)
            if half_index == 0 and line_index == 0:
                lead = '\\vstart %s ##f' % emit.lystr(str(pointed['n']))
            elif half_index == 0:
                lead = "\\ind #'flex"
            else:
                lead = "\\ind #'second"
            lines.append('  \\line { %s %s }' % (lead, body))
    return '\\markup \\psalmtext {\n' + '\n'.join(lines) + '\n}'


# ------------------------------------------------------------- notation
def _notes_ly(notes, clef, dur, slur=True):
    pitches = [to_lily(letter, flag, clef) for letter, flag in notes]
    if len(pitches) == 1:
        return pitches[0] + dur
    return pitches[0] + dur + ('(' if slur else '') + ' ' + ' '.join(pitches[1:]) + (')' if slur else '')


def _lyric(text):
    return '"' + text.replace('\\', '\\\\').replace('"', '\\"') + '"'


def verse_score(pointed, tone_entry):
    """Verse fully set to the notes: reciting text under one long note, cadence syllable by syllable."""
    clef = tone_entry['clef']
    music, lyr = [], []
    for half_index, half in enumerate(pointed['halves']):
        # lines of the second half run on (no flex); first-half lines are kept apart by their flex
        if half_index == 1 and len(half) > 1:
            merged = []
            for line in half:
                if merged and line:
                    line = [dict(line[0], join=' ')] + line[1:]
                merged.extend(line)
            half = [merged]
        for line_index, line in enumerate(half):
            i = 0
            while i < len(line):
                syllable = line[i]
                if syllable['role'] == 'ten':
                    j = i
                    while j < len(line) and line[j]['role'] == 'ten':
                        j += 1
                    txt = ''.join((x['join'] if index else (x['join'].strip() and x['join'])) + x['text'] for index, x in enumerate(line[i:j]))
                    music.append(_notes_ly(syllable['notes'], clef, '1'))
                    lyr.append('\\once \\override LyricText.self-alignment-X = #LEFT ' + _lyric(emit.curly(txt.strip())))
                    i = j
                    continue
                music.append(_notes_ly(syllable['notes'], clef, '4'))
                txt = emit.curly(syllable['text'])
                nxt = line[i + 1] if i + 1 < len(line) else None
                hyph = nxt is not None and nxt['join'] == ''
                lyr.append(_lyric(txt) + (' --' if hyph else ''))
                i += 1
            if line_index < len(half) - 1:
                music.append('\\bar "\'"' if half_index == 0 else '')
        music.append('\\bar "|"' if half_index == 0 else '\\bar "||"')
    return music, lyr


def formula_score(tone_entry, parts=('mediant', 'termination')):
    """The tone itself: intonation, reciting note, mediant || reciting note, termination (or just some parts)."""
    clef = tone_entry['clef']
    out = []
    for part in parts:
        cadence_parts = formula(tone_entry[part])
        toks = (cadence_parts['intonation'] if part == 'mediant' else []) + [cadence_parts['tenor']] + cadence_parts['cadence']
        for token in toks:
            if token is cadence_parts['tenor']:
                out.append(_notes_ly(token['notes'], clef, '1'))
                continue
            note = _notes_ly(token['notes'], clef, '4')
            if token['open']:
                note = '\\parenthesize ' + note
            if token['accent']:
                note = note.replace('4', '4^\\markup { \\fontsize #-2 "´" }', 1)
            out.append(note)
        out.append('\\bar "|"' if part == 'mediant' else '\\bar "||"')
    return out


SCORE_LAYOUT = r'''
  \layout {
    indent = 0
    #(layout-set-staff-size 27)
    \context { \Staff \remove "Time_signature_engraver"
      \override StaffSymbol.line-count = 4
      \override Clef.font-size = #2
      \override Accidental.alteration-glyph-name-alist = #alteration-vaticana-glyph-name-alist }
    \context { \Voice
      \override NoteHead.style = #'vaticana.punctum
      \override NoteHead.font-size = #3.5
      \override Stem.transparent = ##t \override Flag.transparent = ##t
      \override Slur.transparent = ##t }
    \context { \Score \override SpacingSpanner.base-shortest-duration = #(ly:make-moment 1/32) }
    \context { \Lyrics \override LyricSpace.minimum-distance = #1.0 \override LyricText.font-size = #-2.6
      \override StanzaNumber.font-size = #-2.6 }
  }'''


def clef_ly(clef):
    """A movable C (or F) clef on the gabc line, on a four-line staff: only the relative pitch matters."""
    line = int(clef[-1])
    pos = -3 + 2 * (line - 1)
    if clef[0] == 'c':
        return ('\\set Staff.clefGlyph = "clefs.vaticana.do" \\set Staff.clefPosition = #%d '
                '\\set Staff.middleCPosition = #%d' % (pos, pos - 7))
    return ('\\set Staff.clefGlyph = "clefs.vaticana.fa" \\set Staff.clefPosition = #%d '
            '\\set Staff.middleCPosition = #%d' % (pos, pos - 3))


def score_ly(music, lyrics=None, label=None, stanza=None, clef='c4'):
    notes = ' '.join(x for x in music if x)
    score = '\\score {\n  <<\n    \\new Staff {\n      \\cadenzaOn ' + clef_ly(clef) + '\n'
    score += '      \\new Voice = "v" { ' + notes + ' }\n    }\n'
    if lyrics:
        stanza_set = ('\\set stanza = %s ' % _lyric(stanza)) if stanza else ''
        score += '    \\new Lyrics \\lyricsto "v" { ' + stanza_set + ' '.join(lyrics) + ' }\n'
    score += '  >>' + SCORE_LAYOUT + '\n}'
    return score
