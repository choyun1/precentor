"""A chant from MusicXML (exported by MuseScore, Finale, Sibelius, Dorico…), in the layout of the chant files.

    python tools/musicxml.py chant.musicxml          # print the chant file it makes (and any warnings)

The four voices are found however the score is laid out: four parts (Soprano, Alto, Tenor, Bass), or two
staves with two voices each (an SATB "closed score"), or two staves of two-note chords, or a mixture (chords
in one bar, two voices in the next, one note for both in unison). In each staff the higher voice is the upper
one; parts named Soprano, Alto, Tenor, and Bass are taken by their names. Further staves (an organ part) are
left out, with a warning. Each voice becomes a voice of the chant (S_notes … B_notes) in LilyPond's relative
notes, with its bars; a double barline ends a phrase (\\bar "||"), as does an empty bar between two (as some
exporters write a double bar). Without any, a chant of 7 bars is taken as single (3 + 4) and of 14 as double
(3 + 4 + 3 + 4). The key, the time, and the composer come from the score too.
"""
import io, os, re, sys, zipfile
from fractions import Fraction as F
import xml.etree.ElementTree as ET

TOOLS = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, TOOLS)
import pitch   # noqa: E402

FIFTHS_MAJOR = ['ces', 'ges', 'des', 'aes', 'ees', 'bes', 'f', 'c', 'g', 'd', 'a', 'e', 'b', 'fis', 'cis']   # -7 … 7
FIFTHS_MINOR = ['aes', 'ees', 'bes', 'f', 'c', 'g', 'd', 'a', 'e', 'b', 'fis', 'cis', 'gis', 'dis', 'ais']
NAMES = {'S_notes': ('soprano', 'sopranos', 's', 's.', 'treble', 'trebles'), 'A_notes': ('alto', 'altos', 'a', 'a.', 'contralto'),
         'T_notes': ('tenor', 'tenors', 't', 't.'), 'B_notes': ('bass', 'basses', 'b', 'b.', 'baritone')}
LABELS = [('S_notes', 'Soprano'), ('A_notes', 'Alto'), ('T_notes', 'Tenor'), ('B_notes', 'Bass')]
MAX_SCORE = 20 * 2 ** 20                                   # bytes of MusicXML: a chant is a few dozen KB
NOTE = re.compile(r"^(<[^>]*>|[a-gr](?:is|es)*[',]*)(\\breve|\d+\.*)?(~?)$")     # a note as written here


def read(data, filename=''):
    """The score's XML from a .musicxml/.xml file or a compressed .mxl (bytes)."""
    if data[:2] == b'PK' or filename.lower().endswith('.mxl'):
        try:
            archive = zipfile.ZipFile(io.BytesIO(data))
        except zipfile.BadZipFile:
            raise ValueError('not a MusicXML file (a .mxl is a zip, and this isn\'t one)')
        names = archive.namelist()
        path = None
        if 'META-INF/container.xml' in names:
            container = ET.fromstring(archive.read('META-INF/container.xml'))
            path = next((element.get('full-path') for element in container.iter() if element.tag.split('}')[-1] == 'rootfile'), None)
        if path not in names:
            path = next((n for n in names if n.lower().endswith(('.xml', '.musicxml')) and not n.startswith('META-INF')), None)
        if not path:
            raise ValueError('no score inside the .mxl file')
        with archive.open(path) as file:                         # read no more than a score could be (not a zip bomb)
            data = file.read(MAX_SCORE + 1)
        if len(data) > MAX_SCORE:
            raise ValueError(f'the score inside the .mxl file is over {MAX_SCORE // 2 ** 20} MB, far more than a chant')
    try:
        root = ET.fromstring(data)
    except ET.ParseError as error:
        raise ValueError(f'not a MusicXML file ({error})')
    for error in root.iter():                               # namespaces aside
        if isinstance(error.tag, str):
            error.tag = error.tag.split('}')[-1]
    if root.tag == 'score-timewise':
        raise ValueError('this is "timewise" MusicXML; export it again as ordinary ("partwise") MusicXML')
    if root.tag != 'score-partwise':
        raise ValueError('not a MusicXML score')
    return root


# ------------------------------------------------------------------ notes
def number(text, what, bar='', low=None, high=None, kind=int):
    """A number from the score, or a ValueError that says where (a file damaged, or written by hand)."""
    try:
        x = kind(float((text or '').strip()))
    except (ValueError, OverflowError):
        x = None
    if x is None or x != x or (low is not None and x < low) or (high is not None and x > high):
        raise ValueError(f'{"bar " + str(bar) + ": " if bar else ""}{what} {(text or "").strip()!r} isn\'t one the importer can read')
    return x


def pitch_of(element, bar=''):
    """A <pitch> -> (LilyPond name, MIDI number): ('fis'', 66)."""
    step = (element.findtext('step') or '').strip().lower()
    if step not in pitch.SEMITONES:
        raise ValueError(f'{"bar " + str(bar) + ": " if bar else ""}a note named {step!r}')
    octave = number(element.findtext('octave'), 'an octave', bar, 0, 9)
    alter = round(number(element.findtext('alter') or '0', 'an alteration', bar, -2, 2, float))
    marks = octave - 3                                     # LilyPond's c is the C below middle C (octave 3)
    name = step + {-2: 'eses', -1: 'es', 0: '', 1: 'is', 2: 'isis'}[alter] + ("'" * marks if marks > 0 else "," * -marks)
    return name, 12 * (octave + 1) + pitch.SEMITONES[step] + alter


def lily_pitch(element):
    return pitch_of(element)[0]


def lily_dur(divs, per_quarter):
    """A length in divisions -> LilyPond's 2, 4., 8 … (None if it isn't a plain or dotted note)."""
    whole = F(divs, per_quarter * 4)
    for base in (1, 2, 4, 8, 16, 32, 64):
        for dots in range(4):
            if F(1, base) * (2 - F(1, 2 ** dots)) == whole:
                return str(base) + '.' * dots
    return None                                            # (longer than a whole note: a chant hasn't such)


class Event:
    """A note, a chord, or a rest in one voice: pitches [(name, midi)], length (divisions, of a quarter), tie."""
    def __init__(self, pitches, divs, per_quarter, tie, bar):
        self.pitches, self.divs, self.per_quarter, self.tie, self.bar = pitches, divs, per_quarter, tie, bar

    @property
    def length(self):
        return F(self.divs, self.per_quarter * 4)

    def text(self, pitch=None):
        duration = lily_dur(self.divs, self.per_quarter)
        if duration is None:
            what = 'a note longer than a whole note' if self.length > 1 else 'a note of an unusual length (in a tuplet?)'
            raise ValueError(f'bar {self.bar}: {what}, which a chant doesn\'t have; change it in the score and export it again')
        if not self.pitches:
            return 'r' + duration
        if len(self.pitches) > 1:                           # a divided voice, the top note first, as in the chant files: <fis d>2
            return '<' + ' '.join(n for n, _ in sorted(self.pitches, key=lambda pitch_pair: -pitch_pair[1])) + '>' + duration + ('~' if self.tie else '')
        return self.pitches[0][0] + duration + ('~' if self.tie else '')

    def copy(self, pitch):
        return Event([pitch], self.divs, self.per_quarter, self.tie, self.bar)


# ------------------------------------------------------------------ reading the score
def parse(root):
    """-> (staves, bars, meta). staves: [(part name, staff number, [{voice: [Event]} per bar], part index)], in
    score order; bars: per part, [{'double': bool, 'number': str}] per bar; meta: key, time, warnings."""
    names = {score_part.get('id'): (score_part.findtext('part-name') or '').strip() for score_part in root.iter('score-part')}
    order = [score_part.get('id') for score_part in root.iter('score-part')]
    meta = {'fifths': None, 'mode': 'major', 'time': None, 'warnings': []}
    staves, all_bars = [], []
    parts = sorted(root.findall('part'), key=lambda part: order.index(part.get('id')) if part.get('id') in order else len(order))
    for part_index, part in enumerate(parts):
        per_quarter = 1
        by_staff = {}                                     # staff -> [{voice: [Event]} per bar]
        measures = part.findall('measure')
        bars = [{'double': False, 'number': bar_element.get('number') or str(bar_number + 1)} for bar_number, bar_element in enumerate(measures)]
        all_bars.append(bars)
        for bar_index, measure in enumerate(measures):
            num = bars[bar_index]['number']
            for element in measure:
                if element.tag == 'attributes':
                    if element.find('divisions') is not None:
                        per_quarter = number(element.findtext('divisions'), 'divisions', num, 1, 10 ** 6)
                    key, time = element.find('key'), element.find('time')
                    if key is not None and key.find('fifths') is not None:
                        fifths = number(key.findtext('fifths'), 'a key signature of', num, -7, 7)
                        if meta['fifths'] is None:
                            meta['fifths'], meta['mode'] = fifths, (key.findtext('mode') or 'major').strip().lower()
                        elif fifths != meta['fifths'] and part_index == 0:
                            meta['warnings'].append(f'bar {num}: the key changes; the chant keeps the first one')
                    if time is not None and time.find('beats') is not None and time.find('beat-type') is not None:
                        time_signature = f"{time.findtext('beats') or ''}/{time.findtext('beat-type') or ''}".replace(' ', '')
                        if not re.fullmatch(r'[1-9]\d?/(1|2|4|8|16|32)', time_signature):
                            raise ValueError(f'bar {num}: a time signature of {time_signature!r}')
                        if meta['time'] is None:
                            meta['time'] = time_signature
                        elif time_signature != meta['time'] and part_index == 0:
                            meta['warnings'].append(f'bar {num}: the time changes to {time_signature}; the chant keeps {meta["time"]}')
                elif element.tag == 'barline':
                    style = (element.findtext('bar-style') or '').strip()
                    if style in ('light-light', 'light-heavy', 'heavy-heavy', 'heavy-light'):
                        at_bar = bar_index - 1 if element.get('location') == 'left' else bar_index
                        if at_bar >= 0:
                            bars[at_bar]['double'] = True
                elif element.tag == 'note':
                    if element.find('grace') is not None or element.find('cue') is not None:
                        continue
                    staff, voice = (element.findtext('staff') or '1').strip(), (element.findtext('voice') or '1').strip()
                    bar = by_staff.setdefault(staff, [])
                    while len(bar) <= bar_index:
                        bar.append({})
                    evs = bar[bar_index].setdefault(voice, [])
                    tie = any(tie_element.get('type') == 'start' for tie_element in element.findall('tie'))
                    if element.find('chord') is not None and evs:         # another note on the same stem
                        if element.find('pitch') is not None:
                            evs[-1].pitches.append(pitch_of(element.find('pitch'), num))
                            evs[-1].tie = evs[-1].tie or tie
                        continue
                    divs = number(element.findtext('duration') or '0', 'a note\'s length', num, 0, 10 ** 7)
                    if divs <= 0:
                        continue
                    pitches = [pitch_of(element.find('pitch'), num)] if element.find('pitch') is not None else []
                    if element.find('rest') is None and not pitches:      # an unpitched note (percussion)
                        continue
                    evs.append(Event(pitches, divs, per_quarter, tie, num))
        for staff in sorted(by_staff, key=lambda staff_id: int(staff_id) if staff_id.isdigit() else 0):
            staff_bars = by_staff[staff] + [{}] * (len(measures) - len(by_staff[staff]))
            staves.append((names.get(part.get('id'), ''), staff, staff_bars, part_index))
    return staves, all_bars, meta


def _sounding(evs):
    return [event for event in evs or [] if event.pitches]


def _mean(lines):
    pitches = [midi for evs in lines for event in evs or [] for _, midi in event.pitches]
    return sum(pitches) / len(pitches) if pitches else 0


def staff_voices(bars):
    """The voices that sing on a staff, in number order (at most two)."""
    voices = sorted({voice for bar in bars for voice, evs in bar.items() if _sounding(evs)}, key=lambda voice: int(voice) if voice.isdigit() else 0)
    if len(voices) > 2:
        raise ValueError(f'a staff with {len(voices)} voices; a staff holds two at most (soprano and alto, or tenor and bass)')
    return voices


def has_chords(bars):
    return any(len(event.pitches) > 1 for bar in bars for evs in bar.values() for event in evs)


def staff_lines(bars, split=False):
    """A staff's bars ({voice: [Event]}) -> its sung lines, highest first. Two voices make two lines; so do chords,
    when split (soprano and alto on one stem), a single note then being sung by both (unison). Otherwise a chord
    stays a chord, a voice divided for a moment."""
    voices = staff_voices(bars)
    if len(voices) <= 1 and not split:
        voice = voices[0] if voices else None
        return [[bar.get(voice, []) if voice else [] for bar in bars]]
    if len(voices) == 2:                                  # which voice sits higher, over the whole staff
        high, low = voices
        if _mean([bar_events.get(high) for bar_events in bars]) < _mean([bar_events.get(low) for bar_events in bars]):
            high, low = low, high
    else:
        high = low = voices[0] if voices else None
    upper, lower = [], []
    for bar in bars:
        upper_notes, lower_notes = _sounding(bar.get(high)), _sounding(bar.get(low))
        if high != low and upper_notes and lower_notes:                          # two voices in this bar (a chord in one: divided)
            upper.append(bar[high])
            lower.append(bar[low])
            continue
        evs = bar.get(high) if upper_notes else bar.get(low) if lower_notes else []
        upper_line, lower_line = [], []
        for event in evs or []:                               # chords split; a single note is sung by both (unison)
            if len(event.pitches) > 2:
                raise ValueError(f'bar {event.bar}: a chord of {len(event.pitches)} notes on one stem, where two voices share it')
            pitches = sorted(event.pitches, key=lambda pitch_pair: pitch_pair[1])
            upper_line.append(event.copy(pitches[-1]) if pitches else event)
            lower_line.append(event.copy(pitches[0]) if pitches else event)
        upper.append(upper_line)
        lower.append(lower_line)
    return [upper, lower]


def phrase_ends(n_measures, doubles):
    if doubles:
        return sorted(double for double in doubles if double < n_measures - 1) + [n_measures - 1]
    shape = {7: [3, 4], 14: [3, 4, 3, 4], 8: [4, 4], 16: [4, 4, 4, 4]}.get(n_measures)
    if not shape:
        return [n_measures - 1]
    ends, last = [], -1
    for shape_bar in shape:
        last += shape_bar
        ends.append(last)
    return ends


def drop_repeated_lengths(tokens):
    """['c4', 'b4', 'a2'] -> ['c4', 'b', 'a2']: a length is written only when it changes, as in the chant files."""
    out, last = [], None
    for token in tokens:
        match = NOTE.match(token)
        if match and match.group(2):
            if match.group(2) == last:
                token = match.group(1) + match.group(3)
            last = match.group(2)
        out.append(token)
    return out


def to_relative(absolute):
    """'aes'2 ees'4 …' (absolute) -> ("c''", 'as2 es4 …') for \\relative (tools/relative.py)."""
    import relative
    start, body = relative.to_relative(absolute)
    if start is None:
        raise ValueError('could not turn the notes into relative ones')
    return start, body.strip()


def voices_named(name):
    """The voices a staff's name gives, in order: 'Soprano' -> ['S_notes']; 'S. A.', 'Soprano/Alto', 'SA',
    'Tenors & Basses' -> two. [] for any other name (an instrument, 'Choir', 'Staff 1')."""
    words = [piece for piece in re.split(r'[^a-z]+', name.lower()) if piece and piece not in ('and', 'i', 'ii', 'solo', 'choir')]
    if len(words) == 1 and re.fullmatch(r'[satb]{2,4}', words[0]) and not any(words[0] in names for names in NAMES.values()):
        words = list(words[0])                            # 'SA', 'TB', 'SATB'
    out = []
    for word in words:
        var = next((var_name for var_name, names in NAMES.items() if word in names or word.rstrip('.') in names), None)
        if var is None:
            return []
        out.append(var)
    return out


def _by_name(staves, lines):
    """The four lines by their staves' names (Soprano, Alto… or 'S. A.' for two), if the names give each voice
    once, whatever else the score has (instruments, an organ part); else None."""
    found = {}
    for (name, *_), staff in zip(staves, lines):
        sung = [line for line in staff if any(_sounding(bar) for bar in line)]
        named = voices_named(name)
        if not named or not sung:
            continue
        if len(named) != len(sung) or any(var_name in found for var_name in named):
            return None
        found.update(zip(named, sung))
    return [found[var_name] for var_name, _ in LABELS] if len(found) == 4 else None


def to_parts(data, filename=''):
    """-> (parts as chantedit.parts gives them, {'composer', 'title', 'warnings'}) from a MusicXML file's bytes."""
    root = read(data, filename)
    staves, bars, meta = parse(root)
    warnings = meta['warnings']
    # how many lines each staff sings: its voices; a staff of chords becomes two only if four aren't found otherwise
    count = [len(staff_voices(staff_bar_list)) for _, _, staff_bar_list, _ in staves]
    split = [False] * len(staves)
    for i, (_, _, staff_bars, _) in enumerate(staves):
        if sum(count) >= 4:
            break
        if count[i] == 1 and has_chords(staff_bars):
            split[i], count[i] = True, 2
    lines = [staff_lines(staff_bar_list, split_staff) for (_, _, staff_bar_list, _), split_staff in zip(staves, split)]
    sung = [(i, sung_line) for i, staff_line_list in enumerate(lines) for sung_line in staff_line_list if any(_sounding(bar) for bar in sung_line)]
    four = _by_name(staves, lines)
    if four is not None:
        four = [(next(i for i, staff_line_list in enumerate(lines) if any(sung_line is x for x in staff_line_list)), sung_line) for sung_line in four]
        others = sorted({staves[i][0] or f'staff {staves[i][1]}' for i, sung_line in sung if not any(sung_line is x for _, x in four)})
        if others:
            warnings.append(f'took the voices by their names, leaving out {", ".join(others)}')
    else:
        if len(sung) < 4:
            raise ValueError(f'found {len(sung)} voice(s); a chant has four (soprano, alto, tenor, and bass)')
        if len(sung) > 4:
            left = sorted({staves[i][0] or f'staff {staves[i][1]}' for i, _ in sung[4:]})
            warnings.append(f'the score has {len(sung)} voices; took the first four, leaving out {", ".join(left)}')
        four = sung[:4]
        means = [_mean(sung_line) for _, sung_line in four]
        if means != sorted(means, reverse=True):
            warnings.append('the voices aren\'t in the order soprano, alto, tenor, bass (by pitch); check them in the editor')
    # each voice's bars, leaving out bars it doesn't sing in; such a bar between two ends a phrase (an exporter may
    # write a double bar so), as does a double barline
    kept = []
    for i, line in four:
        pbars = bars[staves[i][3]]
        keep, ends = [], set()
        for bar_index, evs in enumerate(line):
            if evs:
                keep.append(bar_index)
                if bar_index < len(pbars) and pbars[bar_index]['double']:
                    ends.add(len(keep) - 1)
            elif keep:                                    # a bar with nothing in it, not even a rest
                ends.add(len(keep) - 1)
        kept.append([line, keep, ends, pbars])
    counts = [len(bar_position) for _, bar_position, _, _ in kept]
    if not max(counts):
        raise ValueError('the score has no notes')
    if len(set(counts)) > 1:
        raise ValueError('the voices have different numbers of bars (' + ', '.join(
            f'{label.lower()} {n}' for (_, label), n in zip(LABELS, counts)) + ')')
    # bars every voice rests in: left out too, ending a phrase
    rests = [bar_position for bar_position in range(counts[0]) if not any(_sounding(line[keep[bar_position]]) for line, keep, _, _ in kept)]
    for item in kept:
        line, keep, end_marks, _ = item
        marks = set()
        for position in end_marks:
            marks.add(position - sum(rest_at <= position for rest_at in rests))
        for rest in rests:
            if rest > 0:
                marks.add(rest - 1 - sum(x < rest for x in rests))
        item[1] = [kept_bar for bar_position, kept_bar in enumerate(keep) if bar_position not in rests]
        item[2] = {mark for mark in marks if mark >= 0}
    n = len(kept[0][1])
    if not n:
        raise ValueError('the score has no notes')
    ends = set(phrase_ends(n, set().union(*(event for _, _, event, _ in kept))))
    time = meta['time'] or '2/4'
    beats, beat = (int(x) for x in time.split('/')) if re.fullmatch(r'\d+/\d+', time) else (2, 4)
    bar_len = F(beats, beat)
    voices = []
    for (var, label), (line, keep, _, pbars) in zip(LABELS, kept):
        tokens, short = [], []
        for position, bar_index in enumerate(keep):
            evs = line[bar_index]
            if sum((event.length for event in evs), F(0)) != bar_len:
                short.append(pbars[bar_index]['number'] if bar_index < len(pbars) else str(bar_index + 1))
            tokens += [event.text() for event in evs]
            tokens.append('\\bar "||"\n' if position in ends else '|')
        if short:
            which = ('bars ' if len(short) > 1 else 'bar ') + ', '.join(short)
            verb = "don't" if len(short) > 1 else "doesn't"
            warnings.append(f'{label}: {which} {verb} add up to {time}')
        start, body = to_relative(' '.join(drop_repeated_lengths(' '.join(tokens).split())))
        body = re.sub(r'\s*\\bar "\|\|"\s*', ' \\\\bar "||"\n', body).strip()
        voices.append({'var': var, 'label': label, 'start': start, 'body': body})
    fifths = meta['fifths'] or 0
    mode = 'minor' if meta['mode'] == 'minor' else 'major'
    if meta['mode'] not in ('major', 'minor', ''):
        warnings.append(f'the score is marked {meta["mode"]}; the chant says {mode}')
    tonic = (FIFTHS_MINOR if mode == 'minor' else FIFTHS_MAJOR)[max(-7, min(7, fifths)) + 7]
    creator = next((creator_element.text for creator_element in root.iter('creator') if creator_element.get('type') == 'composer' and creator_element.text), '') or ''
    title = root.findtext('work/work-title') or root.findtext('movement-title') or ''
    return ({'key': {'tonic': tonic, 'mode': mode}, 'time': time, 'credit': creator.strip(), 'voices': voices},
            {'composer': creator.strip(), 'title': title.strip(), 'warnings': warnings})


if __name__ == '__main__':
    import chantedit
    with open(sys.argv[1], 'rb') as file:
        parts, info = to_parts(file.read(), sys.argv[1])
    print(chantedit.apply(chantedit.template(info['composer']), parts))
    for warning in info['warnings']:
        print('warning:', warning, file=sys.stderr)
