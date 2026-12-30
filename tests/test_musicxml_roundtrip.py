"""The MusicXML import against an independent reader and writer (music21), on real music:

    pip install music21 && python -m unittest tests.test_musicxml_roundtrip      (skipped without music21)

- every chant here, written out by music21 as MusicXML in three layouts (four parts; two staves of two voices;
  two staves of chords, where the voices move together), comes back through the importer note for note, with
  its phrases;
- Bach's four-part chorales (music21's corpus, MusicXML from several programs) come in note for note as
  music21 reads them, or are refused with a message (never a crash).
"""
import os, sys, tempfile, unittest
from fractions import Fraction as F

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import chantedit, musicxml, paths   # noqa: E402
from chantparse import load_chant   # noqa: E402

try:
    import music21
    from music21 import bar, chord, duration, key, layout, metadata, meter, note, pitch, stream
except ImportError:
    music21 = None

SATB = ('S_notes', 'A_notes', 'T_notes', 'B_notes')
STEPS = {'c': 0, 'd': 2, 'e': 4, 'f': 5, 'g': 7, 'a': 9, 'b': 11}


def facts(text):
    """{voice: ([(midi, start, length)], phrases)} of a chant file, by the chant files' own reader."""
    chant = load_chant(text, is_text=True)
    return {voice: ([(head.midi, F(head.start), F(head.dur)) for n in notes for head in (n if isinstance(n, list) else [n])], list(sec))
            for voice, (notes, sec) in chant['voices'].items() if voice in SATB}


def m21pitch(head):
    for octave in range(9):
        alter = head.midi - (12 * (octave + 1) + STEPS[head.name[0]])
        if -2 <= alter <= 2:
            m21 = pitch.Pitch(head.name[0].upper() + str(octave))
            m21.accidental = pitch.Accidental(alter) if alter else None
            return m21


def events(notes):
    return [(F(n[0].start if isinstance(n, list) else n.start), F(n[0].dur if isinstance(n, list) else n.dur),
             [m21pitch(head) for head in (n if isinstance(n, list) else [n])]) for n in notes]


def gaps(notes):
    """Does the voice fall silent anywhere (a rest, or cue-size notes only)?"""
    evs = events(notes)
    return evs[0][0] > 0 or any(next_event[0] > event[0] + event[1] for event, next_event in zip(evs, evs[1:]))


def line(evs, time_sig, key_sig, phrases, cls=None):
    part = (cls or stream.Part)()
    part.append(key_sig)
    part.append(meter.TimeSignature(time_sig))
    offset = F(0)
    for start, length, pitches in evs:
        if start > offset:                                  # a silent stretch (a rest, or cue-size notes only)
            rest = note.Rest()
            rest.duration = duration.Duration(float((start - offset) * 4))
            part.append(rest)
        element = chord.Chord(pitches) if len(pitches) > 1 else note.Note(pitches[0])
        element.duration = duration.Duration(float(length * 4))
        part.append(element)
        offset = start + length
    measured = part.makeMeasures()
    measured.makeTies(inPlace=True)
    measures, offset = list(measured.getElementsByClass(stream.Measure)), 0
    for phrase_bars in phrases:
        offset += phrase_bars
        if offset <= len(measures):
            measures[offset - 1].rightBarline = bar.Barline('double' if offset < len(measures) else 'final')
    return measured


def write(chant, time_sig, how):
    """The chant c (as load_chant reads it) as MusicXML bytes, laid out how; None if it can't be laid out so."""
    tonic, mode = chant['key']
    key_sig = key.Key(tonic[0].upper() + {'is': '#', 'es': '-', 's': '-'}.get(tonic[1:], ''), mode)
    voices = {v: chant['voices'][v] for v in SATB}
    score = stream.Score()
    score.metadata = metadata.Metadata()
    score.metadata.composer = 'A. N. Other (1800-1900)'
    if how == 'parts':
        for voice, name in zip(SATB, ('Soprano', 'Alto', 'Tenor', 'Bass')):
            part = line(events(voices[voice][0]), time_sig, key_sig, voices[voice][1])
            part.partName = name
            score.insert(0, part)
    else:
        staves = []
        for upper, lower in (('S_notes', 'A_notes'), ('T_notes', 'B_notes')):
            if how == 'closed':
                if any(gaps(voices[x][0]) for x in (upper, lower)):
                    return None                      # a voice resting in a closed staff reads as singing the other's notes
                staff = stream.PartStaff()
                upper_part, lower_part = line(events(voices[upper][0]), time_sig, key_sig, voices[upper][1]), line(events(voices[lower][0]), time_sig, key_sig, voices[lower][1])
                for upper_measure, lower_measure in zip(upper_part.getElementsByClass(stream.Measure), lower_part.getElementsByClass(stream.Measure)):
                    measure = stream.Measure(number=upper_measure.number)
                    for element in upper_measure.getElementsByClass(['KeySignature', 'TimeSignature', 'Clef']):
                        measure.insert(element.offset, element)
                    upper_voice, lower_voice = stream.Voice(id='1'), stream.Voice(id='2')
                    for element in upper_measure.notesAndRests:
                        upper_voice.insert(element.offset, element)
                    for element in lower_measure.notesAndRests:
                        lower_voice.insert(element.offset, element)
                    measure.insert(0, upper_voice)
                    measure.insert(0, lower_voice)
                    measure.rightBarline = upper_measure.rightBarline
                    staff.append(measure)
            else:                                    # chords: only where the two voices move together, undivided
                upper_events, lower_events = events(voices[upper][0]), events(voices[lower][0])
                if [event[:2] for event in upper_events] != [event[:2] for event in lower_events] or any(len(event[2]) > 1 for event in upper_events + lower_events):
                    return None
                if any(a[2][0].midi < b[2][0].midi for a, b in zip(upper_events, lower_events)):
                    return None                      # crossed voices can't be told apart on one stem
                staff = line([(start, d, upper_pitches + lower_pitches) for (start, d, upper_pitches), (_, _, lower_pitches) in zip(upper_events, lower_events)], time_sig, key_sig, voices[upper][1], stream.PartStaff)
            staves.append(staff)
            score.insert(0, staff)
        score.insert(0, layout.StaffGroup(staves, symbol='brace'))
    with tempfile.TemporaryDirectory() as folder:
        return open(score.write('musicxml', fp=os.path.join(folder, 'c.musicxml')), 'rb').read()


@unittest.skipIf(music21 is None, 'needs music21 (pip install music21)')
class RoundTrip(unittest.TestCase):
    def test_every_chant(self):
        done = 0
        for row in paths.catalog():
            path = paths.chant_file(row['Chant'])
            text = path and paths.read(path)
            chant = path and load_chant(path)
            if not path or not all(voice in chant['voices'] for voice in SATB):
                continue
            time_sig, want = chantedit.parts(text)['time'], facts(text)
            for how in ('parts', 'closed', 'chords'):
                data = write(chant, time_sig, how)
                if data is None:
                    continue
                with self.subTest(chant=row['Chant'], layout=how):
                    parts, info = musicxml.to_parts(data)
                    self.assertEqual(facts(chantedit.apply(chantedit.template(), parts)), want)
                    self.assertEqual(info['warnings'], [])
                    tonic, mode = chant['key']
                    self.assertEqual(parts['key']['mode'], mode)
                done += 1
        self.assertGreater(done, 150)

    def test_bach_chorales(self):
        from music21 import converter, corpus
        files = [p for p in corpus.getComposer('bach') if str(p).endswith('.mxl')][::6]     # a sample, for speed
        same = 0
        for path in files:
            with open(path, 'rb') as file:
                data = file.read()
            with self.subTest(chorale=os.path.basename(str(path))):
                try:
                    parts, info = musicxml.to_parts(data, str(path))
                except ValueError:
                    continue                                       # refused, with a message: fine
                got = facts(chantedit.apply(chantedit.template(), parts))
                score = converter.parse(path)
                named = {}
                for prt in score.parts:
                    voice = musicxml.voices_named(prt.partName or '')
                    if len(voice) == 1:
                        named.setdefault(voice[0], prt)
                if len(named) < 4:
                    continue                                       # five voices and the like: not a chant
                for voice in SATB:
                    ref = [(n.pitches[-1].midi if isinstance(n, chord.Chord) else n.pitch.midi,
                            F(n.duration.quarterLength).limit_denominator(64) / 4)
                           for n in named[voice].flatten().notes if not n.duration.isGrace]
                    ours_top = []                                  # a chord: compare its top note
                    i = 0
                    while i < len(got[voice][0]):
                        midi, start, length = got[voice][0][i]
                        group = [x for x in got[voice][0][i:] if x[1] == start]
                        ours_top.append((max(x[0] for x in group), length))
                        i += len(group)
                    self.assertEqual(ours_top, ref, voice)
                same += 1
        self.assertGreater(same, len(files) * 0.9)


if __name__ == '__main__':
    unittest.main()
