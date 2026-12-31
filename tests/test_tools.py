"""Checks of the tools' logic, quick to run and needing no LilyPond:

    python -m unittest discover tests

Each test names the behavior it guards; most came from bugs found once, so they stay fixed.
"""
import datetime as dt, os, re, subprocess, sys, tempfile, unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import build, chantedit, emit, history, lectionary, paths, service   # noqa: E402

iso_date = dt.date.fromisoformat


class Calendar(unittest.TestCase):
    def test_days(self):
        for date, key in [('2026-11-29', 'advent1'), ('2026-12-24', 'christmas_eve'), ('2023-12-24', 'advent4'),
                          ('2027-02-10', 'ash_wednesday'), ('2027-03-27', 'easter_vigil'), ('2027-05-16', 'pentecost'),
                          ('2026-11-22', 'proper29'), ('2026-11-01', 'all_saints'), ('2028-08-06', 'transfiguration')]:
            self.assertEqual(lectionary.day_of(iso_date(date))[0], key, date)

    def test_years(self):
        self.assertEqual(lectionary.lect_year(iso_date('2026-11-29')), 'B')
        self.assertEqual(lectionary.lect_year(iso_date('2026-11-22')), 'A')
        self.assertEqual(lectionary.office_year(iso_date('2026-11-29')), 'I')

    def test_colors(self):
        self.assertEqual(lectionary.color(iso_date('2023-12-24')), lectionary.SEASON_COLORS['advent'])  # Advent 4, a Sunday
        self.assertEqual(lectionary.color(iso_date('2026-12-24')), 'white')                               # Christmas Eve
        self.assertEqual(lectionary.color(iso_date('2026-11-01')), 'white')                               # All Saints
        self.assertEqual(lectionary.color(iso_date('2027-03-26')), 'black')                               # Good Friday
        self.assertEqual(lectionary.color(iso_date('2027-06-27')), 'green')

    def test_christmas_eve_kept_on_advent_4(self):
        appointed = lectionary.appointed(iso_date('2028-12-24'), key='christmas_eve')
        self.assertEqual(appointed['label'], 'Christmas Eve')
        self.assertTrue(appointed['psalm'])

    def test_a_weekday_feast_not_observed_is_left_out(self):
        import browser
        from unittest import mock
        txt = os.path.join(tempfile.mkdtemp(), 'parish.txt')
        open(txt, 'w', encoding='utf-8').write('name: St. X\n')
        with mock.patch.dict(lectionary.PARISH, {'not observed': ''}):
            self.assertEqual(lectionary.set_observed('holy_name', False, txt), ['holy_name'])
            self.assertIn('not observed:  holy_name', open(txt, encoding='utf-8').read())
            self.assertEqual(lectionary.set_observed('presentation', False, txt), ['holy_name', 'presentation'])
            self.assertEqual(open(txt, encoding='utf-8').read().count('not observed:'), 1)
            cal = browser.calendar(weeks=60, today=iso_date('2026-12-15'))
            days = {day['date']: day for day in cal}
            self.assertNotIn('2027-01-01', days)                       # Holy Name on a Friday: gone
            self.assertNotIn('2027-02-02', days)                       # The Presentation on a Tuesday: gone
            self.assertIn('2028-01-02', days)                          # Sundays stay
            self.assertEqual(days['2027-01-06']['remove'], 'epiphany')  # Remove: a weekday feast every year
            self.assertEqual(days['2027-01-03']['remove'], '2027-01-03')  # a Sunday just that day
            self.assertEqual(lectionary.set_observed('2027-01-03', False, txt), ['holy_name', 'presentation', '2027-01-03'])
            cal = browser.calendar(weeks=60, today=iso_date('2026-12-15'))
            self.assertNotIn('2027-01-03', {day['date'] for day in cal})
            self.assertEqual(browser.NOT_OBSERVED['2027-01-03'], 'Second Sunday after Christmas (Jan 3, 2027)')
            self.assertIn('2028-01-02', {day['date'] for day in cal})
            self.assertEqual(lectionary.set_observed('2027-01-03', True, txt), ['holy_name', 'presentation'])
            self.assertEqual(lectionary.set_observed('holy_name', True, txt), ['presentation'])
            self.assertRaises(ValueError, lectionary.set_observed, '../x', False, txt)

    def test_parish_txt_keeps_colors(self):
        strip = lambda line: re.sub(r'#(?!(?:[0-9a-fA-F]{6}|[0-9a-fA-F]{3})\b).*', '', line).strip()
        self.assertEqual(strip('color_shades: white = #fff, gold = #fff2cc  # a note'),
                         'color_shades: white = #fff, gold = #fff2cc')


class Psalms(unittest.TestCase):
    def test_two_psalms_as_one(self):
        self.assertEqual([os.path.basename(path) for path, _ in build.resolve('42 and 43')], ['Psalm_042.txt', 'Psalm_043.txt'])

    def test_optional_verses(self):
        self.assertEqual(build.parse_verses('1-8,(9-11),12', optional=False), [1, 2, 3, 4, 5, 6, 7, 8, 12])
        self.assertEqual(build.parse_verses('1-3,21c'), [1, 2, 3, 21])

    def test_roman_part(self):
        self.assertTrue(build.resolve('89 Part I')[0][0].endswith('Psalm_089_Part_1.txt'))

    def plan(self, text):
        file = tempfile.NamedTemporaryFile('w', suffix='.txt', delete=False)
        file.write(text)
        file.close()
        try:
            return build.plan(build.parse_sunday(file.name))
        finally:
            os.unlink(file.name)

    def test_a_late_first_chant_is_refused(self):
        with self.assertRaises(SystemExit):
            self.plan('psalm: 23\nchant: Turle-2 from 3\n')

    def test_the_chant_before_carries_on(self):
        psalms = self.plan('psalm: 23\nchant: Turle-2\npsalm: 24\nchant: Goss-1 from 5\n')
        self.assertEqual([(section['chant'], section['verses'][0]['n']) for section in psalms[1]['sections']], [('Turle-2', 1), ('Goss-1', 5)])

    def test_this_sundays_pointing(self):
        psalms = self.plan('psalm: 23\nchant: Turle-2\nverse:   1  The | LORD is my | shepherd; *\n'
                       '              I shall | not be | in | want.\n')
        first_verse = psalms[0]['sections'][0]['verses'][0]
        self.assertEqual(first_verse['lines'][0]['text'], 'The | LORD is my | shepherd; *')
        self.assertEqual(first_verse['lines'][1]['half'], 2)
        import check_texts
        self.assertEqual(check_texts.verse_problems('Psalm_023.txt', first_verse), [])
        wrong = dict(first_verse, lines=[dict(first_verse['lines'][0], text='The | LORD is my | shepherd;'), first_verse['lines'][1]])
        self.assertTrue(check_texts.verse_problems('Psalm_023.txt', wrong))      # no *

    def test_divided_word_pointing(self):
        """magni- . -fy divides a word between two notes of a bar; magni - fy (a hyphen alone) is explained."""
        import pointed, check_texts
        good = pointed.parse('x\n1   My soul doth | magni- . -fy the | Lord, *\n'
                             '      and my spirit hath re- | -joiced in . God my | Savior.')['verses'][0]
        self.assertEqual(check_texts.verse_problems('Canticle_3.txt', good), [])
        bad = pointed.parse('x\n1   My soul doth | magni - fy the | Lord, *\n'
                            '      and my spirit hath rejoiced in God my Savior.')['verses'][0]
        self.assertTrue(any('magni- . -fy' in problem for problem in check_texts.verse_problems('Canticle_3.txt', bad)))

    def test_this_services_music(self):
        """music: lines change a chant's voices for one service (an empty one silent), never the chant's file."""
        file = tempfile.NamedTemporaryFile('w', suffix='.txt', delete=False)
        file.write('psalm: 23\nchant: Turle-2 down 2\nmusic:   A_notes silent\n'
                'music:   S_notes g\' a2 | d,4 e | f2 \\bar "||" g2 | a4 a | a d | d cis | \\bar "||" '
                'd2 | c4 bes | a2 \\bar "||" a2 | a4 g | f e | d2 | \\bar "||"\n')
        file.close()
        try:
            sunday = build.parse_sunday(file.name)
        finally:
            os.unlink(file.name)
        music = sunday['chant_music']['Turle-2']
        self.assertIsNone(music['A_notes'])
        self.assertEqual(music['S_notes'][0], "g'")
        before = paths.read(paths.chant_file('Turle-2'))
        chant = build.load_music('Turle-2 down 2', music)
        self.assertIn('\\transpose d c', chant['score'])
        self.assertEqual(paths.read(paths.chant_file('Turle-2')), before)           # the chant itself untouched
        text = chantedit.service_text(before, music)
        alto = re.search(r'A_notes = .*?\n}', text, re.S).group(0)
        self.assertNotRegex(alto.split('{', 1)[1], r'(?<![\\\w])[a-g]')               # silent: spacers only
        self.assertEqual(chantedit.check(text)[0], [])
        report = '\n'.join(build.checks(sunday, build.plan(sunday), {'Turle-2 down 2': chant}))
        self.assertIn('Turle-2: music changed for this service (alto silent, soprano)', report)
        with self.assertRaises(SystemExit):                                         # a music: line needs a chant
            self.plan('psalm: 23\nmusic: A_notes silent\n')

    def test_a_bar_too_long(self):
        text = paths.read(paths.chant_file('Turle-2'))
        chant_parts = chantedit.parts(text)
        chant_parts['voices'][0]['body'] = chant_parts['voices'][0]['body'].replace('a2', 'a1', 1)
        self.assertIn('Soprano: bar 1 is too long for 2/4', chantedit.check(chantedit.apply(text, chant_parts))[0])
        self.assertEqual(chantedit.spacers('a2 | <d fis>4 e~ | d?2 \\bar "||" r4 bes, |'), 's2 | s4 s | s2 \\bar "||" s4 s |')

    def test_chant_on_one_line(self):
        """A single or double chant is printed on one system (no line break at its bar lines); a quadruple may break."""
        chant = build.load_music('Macpherson-2')
        markup = build.chant_markup(chant, build.prefixed(chant, 'cha')[1])
        self.assertIn(build.ONE_LINE, markup)
        self.assertEqual(markup.count('\\layout'), 1)
        self.assertIn('\\layout { ' + build.ONE_LINE, build.one_line('\\score { { c1 } }'))
        self.assertNotIn(build.ONE_LINE, build.chant_markup(dict(chant, quad=True), build.prefixed(chant, 'cha')[1]))

    def test_no_verse_left_alone_on_a_page(self):
        """Chant, title, and the first two verses stay together, as do a psalm's last two verses and the Gloria."""
        file = tempfile.NamedTemporaryFile('w', suffix='.txt', delete=False)
        file.write('psalm: 80:1-7,16-18\nchant: Macpherson-2\nservice: evensong\n')
        file.close()
        try:
            sunday = build.parse_sunday(file.name)
        finally:
            os.unlink(file.name)
        sunday['gloria'] = True
        psalms = build.plan(sunday)
        chants = {'Macpherson-2': build.load_music('Macpherson-2')}
        ly = build.choir_ly(sunday, psalms, chants, {'Macpherson-2': 'cha'}, tempfile.gettempdir())
        body = ly[ly.index('\n\\markup', ly.index('% ====')) + 1:]
        kept = ['\\noPageBreak' in block for block in re.split(r'\n(?=\\markup)', body)]
        # blocks: chant, title, v1, v2, ..., v17, v18, Gloria 1, Gloria 2
        self.assertEqual(kept[:3], [True, True, True])       # chant, title, verse 1 held to what follows
        self.assertFalse(kept[3])                            # a break may come after verse 2
        self.assertEqual(kept[-5:], [False, True, True, True, False])   # v16 | v17 + v18 + Gloria
        self.assertEqual(len(kept), 2 + 10 + 2)
        ly = build.choir_ly(sunday, psalms, chants, {'Macpherson-2': 'cha'}, tempfile.gettempdir(), frozenset({(0, 16)}))
        self.assertIn('\\pageBreak', ly)
        self.assertNotIn('\\noPageBreak\n% chant reprinted', ly)

    def test_changes_out_of_order_are_refused(self):
        with self.assertRaises(SystemExit):
            self.plan('psalm: 23\nchant: Turle-2\nchant: Goss-1 from 4\nchant: Smart-1 from 2\n')


class Chants(unittest.TestCase):
    def test_aliases(self):
        self.assertEqual(paths.canonical('Turle-5'), 'Turle-2 down 2')
        self.assertEqual(paths.canonical('Turle-5 up 2'), 'Turle-2')
        self.assertEqual(paths.split_chant('Goss-6'), ('Goss-3', 4))

    def test_transposed_key(self):
        chant = build.load_music('Turle-2 down 2')
        self.assertEqual(chant['key'][2], 'C')
        self.assertIn('\\transpose d c', chant['score'])
        self.assertEqual(build.load_music('Attwood-1 up 1')['key'][2], 'A')

    def test_playback_notes(self):
        """Play's notes are midi numbers (middle C = 60), and a chant says where each phrase after the first starts."""
        import chantinfo
        info = chantinfo.info(os.path.join(ROOT, 'chants', 'Alcock-2.ly'))
        self.assertEqual(info['range'], ['D4', 'D5'])
        self.assertEqual(min(midi for midi, _, _ in info['voices']['S_notes']), 62)       # D4
        self.assertTrue(info['double'])
        self.assertEqual(len(info['phrases']), 3)
        self.assertEqual(info['phrases'][1], 3.5)                                    # the second half: after 7 bars of semibreves
        self.assertEqual(len(chantinfo.info(os.path.join(ROOT, 'chants', 'Alcock-7.ly'))['phrases']), 1)   # a single

    def test_print_only_marks(self):
        """Text, brackets, and cue-size heads beside sung ones are printed but not played or counted."""
        from chantparse import parse_voice
        notes, secs = parse_voice(
            "<g' \\tweak font-size #-3 e' \\tweak font-size -3 c'>2_\\markup \\italic \"Unison.\" | a4 e \\bar \"||\"\n"
            "\\set Score.repeatCommands = #'((volta \"for Gloria.\")) f2^\\markup { \\italic \"Harmony, ad lib.\" } |"
            " <\\parenthesize \\tweak font-size -3 e e,>2 \\set Score.repeatCommands = #'((volta #f)) \\bar \"||\"")
        flat = [n.label() if not isinstance(n, list) else [head.label() for head in n] for n in notes]
        self.assertEqual(flat, ["g'", 'a', 'e', 'f', 'e,'])
        self.assertEqual(secs, [2, 2])

    def test_quadruple(self):
        """A chant of eight phrases is a quadruple: four verses to the chant, which the editor's check accepts."""
        import chantinfo
        phrase = "c2 | d4 e | f2 \\bar \"||\"\n  g2 | a4 g | f4 e | d2 \\bar \"||\"\n"
        text = chantedit.template()
        chant_parts = chantedit.parts(text)
        for voice in chant_parts['voices']:
            voice['start'], voice['body'] = "c'", phrase * 4
        out = chantedit.apply(text, chant_parts)
        self.assertEqual(chantedit.check(out)[0], [])
        info = chantinfo.info(None, out)
        self.assertTrue(info['quad'] and info['double'])
        self.assertEqual(len(info['phrases']), 7)
        self.assertFalse(chantinfo.info(os.path.join(ROOT, 'chants', 'Alcock-2.ly'))['quad'])

    def test_tone_pitch(self):
        """A psalm tone's C line plays as middle C (midi 60)."""
        import browser, tones
        self.assertEqual(browser.tone_voices(tones.tone('VIIa'))['chant'][0][0], 60)   # h on a c3 clef: the C line

    def test_tone_flex(self):
        """Each tone's flex is the note the Liber usualis (1961, pp. 112-117) prints: a tone below the tenor, or a
        minor third where the tone below is a semitone (reference/psalm_tones_check.md)."""
        import tones
        liber = {'1D': 'g', '2': 'f', '3a': 'h', '4E': 'g', '4A': 'h', '5': 'f', '6': 'g', '6alt': 'g', '7a': 'h',
                 '8G': 'h', 'per': 'g'}
        for name, note in liber.items():
            self.assertEqual(tones.tone_flex(tones.tone(name)), note, name)

    def test_held_yahweh(self):
        self.assertIn('\\scs "A"', emit.word_markup('=YAHWEH'))
        self.assertIn('\\scs "S"', emit.word_markup("=GOD'S"))

    def test_junior_labels(self):
        import browser
        chants = [dict(id=i, composer=composer, key='Ab', mode='Major') for i, composer in (
            ('WoodwardG-1', 'Woodward, George'), ('WoodwardJr-1', 'Woodward, Jr., Richard'),
            ('Camidge-1', 'Camidge, Matthew'), ('CamidgeJr-1', 'Camidge, John Jr.'),
            ('CooperJr-1', 'Cooper, George (junior)'))]
        browser.label_chants(chants)
        self.assertEqual([composer['label'] for composer in chants], ['G. Woodward in A♭', 'R. Woodward Jr. in A♭',
                                                    'M. Camidge in A♭', 'J. Camidge Jr. in A♭', 'Cooper in A♭'])


class ChantEditing(unittest.TestCase):
    def test_parts_round_trip(self):
        text = paths.read(paths.chant_file('Turle-2'))
        chant_parts = chantedit.parts(text)
        self.assertEqual([voice['var'] for voice in chant_parts['voices']], ['S_notes', 'A_notes', 'T_notes', 'B_notes'])
        self.assertEqual(chantedit.parts(chantedit.apply(text, chant_parts)), chant_parts)

    def test_an_edit_lands(self):
        text = paths.read(paths.chant_file('Turle-2'))
        chant_parts = chantedit.parts(text)
        chant_parts['key'] = {'tonic': 'c', 'mode': 'minor'}
        chant_parts['voices'][0]['body'] = 'c2 | ' + chant_parts['voices'][0]['body']      # a bar too many in the soprano's first phrase
        out = chantedit.apply(text, chant_parts)
        self.assertIn('\\key c \\minor', out)
        self.assertTrue(chantedit.check(out)[0])            # said so

    def test_the_template_is_a_good_double_chant(self):
        problems, facts = chantedit.check(chantedit.template('A. N. Other (1900-1990)'))
        self.assertEqual(problems, [])
        self.assertTrue(facts['double'])

    def test_bad_input(self):
        text = chantedit.template()
        with self.assertRaises(ValueError):
            chantedit.apply(text, {'key': {'tonic': 'h', 'mode': 'major'}})
        with self.assertRaises(ValueError):
            chantedit.apply(text, {'voices': [{'var': 'S_notes', 'start': "c''", 'body': 'c2 { d'}]})


def musicxml(voices, closed=False, double_bars=True, fifths=1, chords=False):
    """A small partwise MusicXML score from {voice: [bars: [(step, alter, octave, quarters)]]}, as an editor exports it:
    four parts, or (closed) two staves with two voices each, or (chords) two staves of two-note chords."""
    closed = closed or chords
    def note(step, alter, octave, quarters, staff, voice, chord=False):
        return (f"<note>{'<chord/>' if chord else ''}<pitch><step>{step}</step>{f'<alter>{alter}</alter>' if alter else ''}"
                f"<octave>{octave}</octave></pitch><duration>{int(quarters * 2)}</duration><voice>{voice}</voice>"
                f"{f'<staff>{staff}</staff>' if closed else ''}</note>")
    names = list(voices)
    layout = [[(names[0], 1, 1), (names[1], 1, 2)], [(names[2], 2, 3), (names[3], 2, 4)]] if closed else \
             [[(n, 1, 1)] for n in names]
    n_bars = len(voices[names[0]])
    parts, plist = [], []
    for part_index, group in enumerate(layout):
        pid = f'P{part_index + 1}'
        plist.append(f'<score-part id="{pid}"><part-name>{group[0][0]}</part-name></score-part>')
        measures = []
        for bar_index in range(n_bars):
            body = ''
            if bar_index == 0:
                body += (f'<attributes><divisions>2</divisions><key><fifths>{fifths}</fifths><mode>major</mode></key>'
                         f'<time><beats>2</beats><beat-type>4</beat-type></time>{"<staves>2</staves>" if closed else ""}</attributes>')
            if chords:                             # the two voices of a staff on one stem: <note/><note><chord/>…
                (upper, staff, _), (lower, _, _) = group
                body += ''.join(note(*upper_note, staff, 1) + note(*lower_note, staff, 1, chord=True)
                                for upper_note, lower_note in zip(voices[upper][bar_index], voices[lower][bar_index]))
            else:
                for group_index, (name, staff, voice) in enumerate(group):
                    if group_index:
                        body += '<backup><duration>4</duration></backup>'
                    body += ''.join(note(*n, staff, voice) for n in voices[name][bar_index])
            if double_bars and bar_index in (2, n_bars - 1):
                body += '<barline location="right"><bar-style>light-light</bar-style></barline>'
            measures.append(f'<measure number="{bar_index + 1}">{body}</measure>')
        parts.append(f'<part id="{pid}">' + ''.join(measures) + '</part>')
    return ('<?xml version="1.0"?><score-partwise version="3.1"><identification>'
            '<creator type="composer">A. N. Other (1850-1920)</creator></identification>'
            f'<part-list>{"".join(plist)}</part-list>{"".join(parts)}</score-partwise>').encode()


H, Q = 2, 1      # a half note and a quarter, in quarters (short, so the phrase tables below stay readable)
SATB = {         # a single chant in G: 3 bars + 4 bars
    'Soprano': [[('B', 0, 4, H)], [('C', 0, 5, Q), ('B', 0, 4, Q)], [('A', 0, 4, H)],
                [('D', 0, 5, H)], [('C', 0, 5, Q), ('B', 0, 4, Q)], [('A', 0, 4, Q), ('F', 1, 4, Q)], [('G', 0, 4, H)]],
    'Alto': [[('G', 0, 4, H)], [('G', 0, 4, Q), ('G', 0, 4, Q)], [('F', 1, 4, H)],
             [('G', 0, 4, H)], [('E', 0, 4, Q), ('D', 0, 4, Q)], [('E', 0, 4, Q), ('D', 0, 4, Q)], [('D', 0, 4, H)]],
    'Tenor': [[('D', 0, 4, H)], [('E', 0, 4, Q), ('D', 0, 4, Q)], [('D', 0, 4, H)],
              [('B', 0, 3, H)], [('C', 0, 4, Q), ('G', 0, 3, Q)], [('C', 0, 4, Q), ('A', 0, 3, Q)], [('B', 0, 3, H)]],
    'Bass': [[('G', 0, 3, H)], [('C', 0, 3, Q), ('G', 0, 2, Q)], [('D', 0, 3, H)],
             [('G', 0, 2, H)], [('A', 0, 2, Q), ('B', 0, 2, Q)], [('C', 0, 3, Q), ('D', 0, 3, Q)], [('G', 0, 2, H)]],
}


class MusicXML(unittest.TestCase):
    def check_import(self, data):
        import musicxml
        parts, info = musicxml.to_parts(data, 'x.musicxml')
        self.assertEqual(info['composer'], 'A. N. Other (1850-1920)')
        self.assertEqual(parts['key'], {'tonic': 'g', 'mode': 'major'})
        self.assertEqual(parts['time'], '2/4')
        text = chantedit.apply(chantedit.template(info['composer']), parts)
        problems, facts = chantedit.check(text)
        self.assertEqual(problems, [])
        self.assertFalse(facts['double'])
        return parts

    def test_four_parts(self):
        parts = self.check_import(musicxml(SATB))
        sop = parts['voices'][0]
        self.assertEqual(sop['body'].split('\n')[0], 'b2 | c4 b | a2 \\bar "||"')
        self.assertIn('fis', sop['body'])

    def test_closed_score(self):
        self.assertEqual(self.check_import(musicxml(SATB, closed=True)), self.check_import(musicxml(SATB)))

    def test_chords_on_one_stem(self):
        self.assertEqual(self.check_import(musicxml(SATB, chords=True)), self.check_import(musicxml(SATB)))

    def test_phrases_without_double_bars(self):
        self.assertEqual(self.check_import(musicxml(SATB, double_bars=False)), self.check_import(musicxml(SATB)))

    def test_compressed_mxl(self):
        import io, zipfile
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, 'w') as archive:
            archive.writestr('META-INF/container.xml', '<container><rootfiles><rootfile full-path="score.xml"/></rootfiles></container>')
            archive.writestr('score.xml', musicxml(SATB))
        self.check_import(buf.getvalue())

    def test_too_few_voices(self):
        import musicxml as mx
        with self.assertRaises(ValueError):
            mx.to_parts(b'<score-partwise><part-list/></score-partwise>')
        with self.assertRaises(ValueError):
            mx.to_parts(b'<score-timewise/>')


def N(name, quarters, voice=1, staff=None, chord=False, tie=False, extra='', rest=False, hidden=False):
    """One MusicXML <note> ("fis4" names: step, alteration, octave as F#4): q in quarters, 2 divisions each."""
    if rest:
        pitch = '<rest/>'
    else:
        match = re.fullmatch(r'([A-G])(#|b)?(\d)', name)
        alter = {'#': 1, 'b': -1}.get(match.group(2), 0)
        pitch = f"<pitch><step>{match.group(1)}</step>{f'<alter>{alter}</alter>' if alter else ''}<octave>{match.group(3)}</octave></pitch>"
    hide = ' print-object="no"' if hidden else ''
    tied = '<tie type="start"/>' if tie else ''
    staff_tag = f'<staff>{staff}</staff>' if staff else ''
    return (f"<note{hide}>{extra}{'<chord/>' if chord else ''}{pitch}<duration>{int(quarters * 2)}</duration>"
            f"{tied}<voice>{voice}</voice>{staff_tag}</note>")


def BACK(quarters):
    return f'<backup><duration>{int(quarters * 2)}</duration></backup>'


def score(parts, fifths=1, mode='major', time=('2', '4'), staves=None):
    """parts: [(name, [measure contents])]: a partwise MusicXML score (bytes)."""
    plist, body = '', ''
    for i, (name, bars) in enumerate(parts):
        plist += f'<score-part id="P{i + 1}"><part-name>{name}</part-name></score-part>'
        attrs = (f'<attributes><divisions>2</divisions><key><fifths>{fifths}</fifths><mode>{mode}</mode></key>'
                 f'<time><beats>{time[0]}</beats><beat-type>{time[1]}</beat-type></time>'
                 f'{f"<staves>{staves}</staves>" if staves else ""}</attributes>')
        body += f'<part id="P{i + 1}">' + ''.join(
            f'<measure number="{index + 1}">{attrs if index == 0 else ""}{bar_xml}</measure>' for index, bar_xml in enumerate(bars)) + '</part>'
    return (f'<?xml version="1.0"?><score-partwise><part-list>{plist}</part-list>{body}</score-partwise>').encode()


DBL = '<barline location="right"><bar-style>light-light</bar-style></barline>'
# Turle-2's first phrase, as plain bars of absolute notes: soprano, alto, tenor, bass
PHRASE = {'S': [['A4:2'], ['D4:1', 'E4:1'], ['F4:2']], 'A': [['D4:2'], ['D4:1', 'C#4:1'], ['D4:2']],
          'T': [['F3:2'], ['A3:1', 'A3:1'], ['A3:2']], 'B': [['D3:2'], ['F3:1', 'A3:1'], ['D3:2']]}


def bar(notes, **options):
    return ''.join(N(*(n.split(':')[0], float(n.split(':')[1])), **options) for n in notes)


class MusicXMLScores(unittest.TestCase):
    """What real scores do, beyond the tidy layouts."""
    def imp(self, data):
        import musicxml
        return musicxml.to_parts(data)

    def notes(self, parts):
        """{voice: [(midi…, start, length)]} of the imported chant, by the chant files' own reader."""
        from chantparse import load_chant
        chant = load_chant(chantedit.apply(chantedit.template(), parts), is_text=True)
        return {voice[0]: [tuple(sorted(head.midi for head in (n if isinstance(n, list) else [n]))) + (n[0].start if isinstance(n, list) else n.start,)
                       for n in voice_notes] for voice, (voice_notes, _) in chant['voices'].items()}

    def four_parts(self, phrase=PHRASE, names=('Soprano', 'Alto', 'Tenor', 'Bass'), last=DBL):
        return score([(label, [bar(notes) + (last if i == 2 else '') for i, notes in enumerate(phrase[voice])])
                      for label, voice in zip(names, 'SATB')])

    def test_reference(self):
        parts, info = self.imp(self.four_parts())
        self.assertEqual(parts['voices'][0]['body'], 'a2 | d,4 e | f2 \\bar "||"')
        self.assertEqual(info['warnings'], [])

    def test_musescore_closed_score_with_unison(self):
        """One part, two staves; voices 1-2 on the upper staff and 5-6 on the lower (MuseScore's numbering);
        in the first bar the alto sings with the soprano (no voice 2), and in the second it has hidden rests."""
        phrase = PHRASE
        bars = [bar(phrase['S'][0], voice=1, staff=1) + BACK(2) + bar(phrase['T'][0], voice=5, staff=2) + BACK(2) + bar(phrase['B'][0], voice=6, staff=2),
              bar(phrase['S'][1], voice=1, staff=1) + BACK(2) + N('', 2, voice=2, staff=1, rest=True, hidden=True) + BACK(2)
              + bar(phrase['T'][1], voice=5, staff=2) + BACK(2) + bar(phrase['B'][1], voice=6, staff=2),
              bar(phrase['S'][2], voice=1, staff=1) + BACK(2) + bar(phrase['A'][2], voice=2, staff=1) + BACK(2)
              + bar(phrase['T'][2], voice=5, staff=2) + BACK(2) + bar(phrase['B'][2], voice=6, staff=2) + DBL]
        parts, _ = self.imp(score([('Choir', bars)], staves=2))
        got, ref = self.notes(parts), self.notes(self.imp(self.four_parts())[0])
        self.assertEqual(got['S'], ref['S'])
        self.assertEqual(got['A'][:3], got['S'][:3])            # unison where the alto had no notes of its own
        self.assertEqual(got['A'][3:], ref['A'][3:])
        self.assertEqual((got['T'], got['B']), (ref['T'], ref['B']))

    def test_the_higher_voice_is_the_upper_one(self):
        """Voice 1 isn't always the top one (Finale may put the alto there): the higher line is taken as the soprano."""
        phrase = PHRASE
        upper_bars = [bar(phrase['A'][index]) + BACK(2) + bar(phrase['S'][index], voice=2) for index in range(3)]
        lower_bars = [bar(phrase['T'][index]) + BACK(2) + bar(phrase['B'][index], voice=2) for index in range(3)]
        parts, _ = self.imp(score([('Upper', upper_bars), ('Lower', lower_bars)]))
        self.assertEqual(self.notes(parts), self.notes(self.imp(self.four_parts())[0]))

    def test_chords_and_voices_mixed_in_a_staff(self):
        phrase = PHRASE
        def chords(upper, lower):        # two voices on one stem, as chords
            return ''.join(N(upper_note.split(':')[0], float(upper_note.split(':')[1])) + N(lower_note.split(':')[0], float(lower_note.split(':')[1]), chord=True)
                           for upper_note, lower_note in zip(upper, lower))
        upper = [chords(phrase['S'][0], phrase['A'][0]), bar(phrase['S'][1]) + BACK(2) + bar(phrase['A'][1], voice=2), chords(phrase['S'][2], phrase['A'][2]) + DBL]
        lower = [chords(phrase['T'][index], phrase['B'][index]) for index in range(3)]
        parts, _ = self.imp(score([('Women', upper), ('Men', lower)]))
        self.assertEqual(self.notes(parts), self.notes(self.imp(self.four_parts())[0]))

    def test_a_divided_voice_stays_divided(self):
        phrase = dict(PHRASE, S=[['A4:2'], ['D4:1', 'E4:1'], ['F4:2']])
        data = self.four_parts(phrase).replace(b'<pitch><step>F</step><octave>4</octave></pitch><duration>4</duration><voice>1</voice></note>',
                                          b'<pitch><step>F</step><octave>4</octave></pitch><duration>4</duration><voice>1</voice></note>'
                                          b'<note><chord/><pitch><step>A</step><octave>4</octave></pitch><duration>4</duration><voice>1</voice></note>', 1)
        parts, _ = self.imp(data)
        self.assertIn("<a f>2", parts['voices'][0]['body'])     # top note first, as in the chant files

    def test_an_organ_part_is_left_out(self):
        organ = [bar(['D4:2']) + BACK(2) + bar(['A3:2'], voice=2)] * 3
        parts, info = self.imp(score([(n, [bar(notes) + (DBL if i == 2 else '') for i, notes in enumerate(PHRASE[voice])])
                                      for n, voice in zip(('S', 'A', 'T', 'B'), 'SATB')] + [('Organ', organ)]))
        self.assertTrue(any('leaving out Organ' in warning for warning in info['warnings']))
        self.assertEqual(self.notes(parts), self.notes(self.imp(self.four_parts())[0]))

    def test_parts_by_their_names(self):
        rev = score([(label, [bar(notes) + (DBL if i == 2 else '') for i, notes in enumerate(PHRASE[voice])])
                     for label, voice in (('Bass', 'B'), ('Tenor', 'T'), ('Alto', 'A'), ('Soprano', 'S'))])
        parts, info = self.imp(rev)
        self.assertEqual(self.notes(parts), self.notes(self.imp(self.four_parts())[0]))
        self.assertEqual(info['warnings'], [])

    def test_voices_by_name_among_instruments(self):
        flute = [bar(['D5:2'])] * 3
        named = score([('Flute', flute)] + [(n, [bar(notes) + (DBL if i == 2 else '') for i, notes in enumerate(PHRASE[voice])])
                                            for n, voice in zip(('Soprano', 'Alto', 'Tenor', 'Bass'), 'SATB')])
        parts, info = self.imp(named)
        self.assertEqual(self.notes(parts), self.notes(self.imp(self.four_parts())[0]))
        self.assertTrue(any('leaving out Flute' in warning for warning in info['warnings']), info['warnings'])
        phrase = PHRASE                                                  # two staves named for two voices each, organ first
        closed = score([('Organ', flute)] + [(label, [bar(phrase[upper][index]) + BACK(2) + bar(phrase[lower][index], voice=2) for index in range(3)])
                                            for label, upper, lower in (('S. A.', 'S', 'A'), ('Tenor/Bass', 'T', 'B'))])
        self.assertEqual(self.notes(self.imp(closed)[0]), self.notes(self.imp(self.four_parts())[0]))

    def test_a_voice_resting_a_bar(self):
        rest = score([(n, [bar(notes) if not (voice == 'A' and i == 1) else N('', 2, rest=True) for i, notes in enumerate(PHRASE[voice])])
                      for n, voice in zip(('S', 'A', 'T', 'B'), 'SATB')])
        alto = self.imp(rest)[0]['voices'][1]['body']
        self.assertEqual(alto, 'd2 | r | d \\bar "||"')
        silent = score([(n, [bar(notes) for notes in PHRASE[voice]] + [N('', 2, rest=True)] + [bar(notes) for notes in PHRASE[voice]])
                        for n, voice in zip(('S', 'A', 'T', 'B'), 'SATB')])            # all rest: a phrase's end
        body = self.imp(silent)[0]['voices'][0]['body']
        self.assertEqual([line.count('|') for line in body.split('\n')], [4, 4], body)

    def test_phrase_ends(self):
        two = {voice: notes + notes for voice, notes in PHRASE.items()}                          # 6 bars: two phrases of 3
        left = score([(n, [bar(notes) + ('<barline location="left"><bar-style>light-light</bar-style></barline>' if i == 3 else '')
                           for i, notes in enumerate(two[voice])]) for n, voice in zip(('S', 'A', 'T', 'B'), 'SATB')])
        empty = score([(n, [bar(notes) for notes in two[voice][:3]] + [''] + [bar(notes) for notes in two[voice][3:]]) for n, voice in zip(('S', 'A', 'T', 'B'), 'SATB')])
        for data in (left, empty):                                           # a barline on the left; an empty bar
            body = self.imp(data)[0]['voices'][0]['body']
            self.assertEqual([line.count('|') for line in body.split('\n')], [4, 4], body)     # 3 bars + the end, twice

    def test_ties_grace_notes_and_lengths(self):
        phrase = dict(PHRASE, S=[['A4:2'], ['D4:1', 'E4:1'], ['F4:2']])
        data = self.four_parts(phrase).replace(b'<note><pitch><step>A</step><octave>4</octave>',
                                          b'<note><grace/><pitch><step>B</step><octave>4</octave></pitch><voice>1</voice></note>'
                                          b'<note><pitch><step>A</step><octave>4</octave>', 1)
        data = data.replace(b'<note><pitch><step>D</step><octave>4</octave>',                   # and a cue note
                            b'<note><cue/><pitch><step>G</step><octave>5</octave></pitch><duration>4</duration><voice>1</voice></note>'
                            + BACK(2).encode() + b'<note><pitch><step>D</step><octave>4</octave>', 1)
        parts, info = self.imp(data)
        self.assertTrue(parts['voices'][0]['body'].startswith('a2 | d,4 e |'), parts['voices'][0]['body'])   # left out
        tied = score([(n, [bar(['A4:2'], tie=(voice == 'S')) if i == 0 else bar(notes) for i, notes in enumerate(PHRASE[voice])])
                      for n, voice in zip(('S', 'A', 'T', 'B'), 'SATB')])
        self.assertTrue(self.imp(tied)[0]['voices'][0]['body'].startswith('a2~ |'))
        short = score([(n, [bar(notes) if not (voice == 'A' and i == 1) else bar(['D4:1']) for i, notes in enumerate(PHRASE[voice])])
                       for n, voice in zip(('S', 'A', 'T', 'B'), 'SATB')])
        self.assertIn("Alto: bar 2 doesn't add up to 2/4", self.imp(short)[1]['warnings'])

    def test_what_a_chant_cant_have(self):
        import musicxml
        triplet = self.four_parts().replace(b'<duration>2</duration>', b'<duration>1</duration>', 1)    # odd lengths
        triplet = triplet.replace(b'<divisions>2</divisions>', b'<divisions>3</divisions>', 1)
        three = score([('Choir', [N('A4', 2) + N('F4', 2, chord=True) + N('D4', 2, chord=True)] * 3)])
        voices3 = score([('Choir', [N('A4', 2) + BACK(2) + N('F4', 2, voice=2) + BACK(2) + N('D4', 2, voice=3)] * 3)])
        for data, says in ((triplet, 'unusual length'), (three, 'chord of 3 notes'), (voices3, 'a staff with 3 voices'),
                           (score([('S', [bar(['A4:2'])] * 3)]), 'found 1 voice'), (b'', 'not a MusicXML'),
                           (b'<html><body>hi</body></html>', 'not a MusicXML score'), (b'PK\x03\x04junk', 'zip'),
                           (b'<score-timewise/>', 'timewise')):
            with self.assertRaises(ValueError) as raised:
                musicxml.to_parts(data)
            self.assertIn(says, str(raised.exception))

    def test_encodings_and_wrappers(self):
        import io, zipfile
        plain = self.four_parts()
        ref = self.imp(plain)[0]
        fancy = plain.replace(b'<?xml version="1.0"?>', b'<?xml version="1.0" encoding="UTF-16"?>\n<!DOCTYPE score-partwise PUBLIC '
                              b'"-//Recordare//DTD MusicXML 4.0 Partwise//EN" "http://www.musicxml.org/dtds/partwise.dtd">')
        fancy = fancy.replace(b'<score-partwise>', b'<score-partwise xmlns="http://www.musicxml.org/ns" version="4.0">')
        self.assertEqual(self.imp(fancy.decode().encode('utf-16'))[0], ref)
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, 'w') as archive:                                 # an .mxl without its container file
            archive.writestr('score.musicxml', plain)
        self.assertEqual(self.imp(buf.getvalue())[0], ref)

    def test_a_zip_bomb_is_refused(self):
        import io, zipfile, musicxml
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, 'w', zipfile.ZIP_DEFLATED) as archive:      # 1 MB that would expand to 1 GB
            with archive.open('score.xml', 'w') as file:
                for _ in range(256):
                    file.write(b'\0' * (4 << 20))
        with self.assertRaises(ValueError) as raised:
            musicxml.to_parts(buf.getvalue())
        self.assertIn('over 20 MB', str(raised.exception))

    def test_xml_attacks_are_refused(self):
        import musicxml
        laughs = (b'<?xml version="1.0"?><!DOCTYPE l [<!ENTITY a "aaaaaaaaaa">' + b''.join(
            b'<!ENTITY %c "%s">' % (98 + i, (b'&%c;' % (97 + i)) * 10) for i in range(8)) +
            b']><score-partwise><work><work-title>&i;</work-title></work></score-partwise>')
        local_file = (b'<?xml version="1.0"?><!DOCTYPE s [<!ENTITY x SYSTEM "file:///etc/passwd">]>'
                      b'<score-partwise><work><work-title>&x;</work-title></work></score-partwise>')
        for data in (laughs, local_file):                                # nothing expanded, nothing read
            with self.assertRaises(ValueError):
                musicxml.to_parts(data)

    def test_key_and_time(self):
        parts, info = self.imp(score([(n, [bar(notes) for notes in PHRASE[voice]]) for n, voice in zip(('S', 'A', 'T', 'B'), 'SATB')],
                                     fifths=-1, mode='minor'))
        self.assertEqual(parts['key'], {'tonic': 'd', 'mode': 'minor'})
        changed = score([(n, [bar(notes) if i != 1 else '<attributes><key><fifths>2</fifths></key><time><beats>3</beats>'
                              '<beat-type>4</beat-type></time></attributes>' + bar(notes) for i, notes in enumerate(PHRASE[voice])])
                         for n, voice in zip(('S', 'A', 'T', 'B'), 'SATB')])
        warnings = self.imp(changed)[1]['warnings']
        self.assertTrue(any('key changes' in x for x in warnings) and any('time changes' in x for x in warnings), warnings)


class Service(unittest.TestCase):
    def test_service_music_with_a_space(self):
        self.assertEqual(service.hymn('S 278')['number'], 'S278')
        self.assertEqual(service.hymn('LEVAS 114')['book'], 'LEVAS')
        self.assertIsNone(service.hymn('Sanctus - William Byrd'))

    def test_anthems_by_composer(self):
        lib = [{'title': 'Ave verum corpus', 'composer': 'W. A. Mozart (1756-1791)', 'file': 'ave-mozart'}]
        self.assertIsNone(service.find_anthem('Ave verum corpus - William Byrd', lib))
        self.assertEqual(service.find_anthem('Ave verum corpus - W. A. Mozart', lib)['file'], 'ave-mozart')

    def _sunday(self, text):
        file = tempfile.NamedTemporaryFile('w', suffix='.txt', delete=False)
        file.write(text)
        file.close()
        try:
            return build.parse_sunday(file.name)
        finally:
            os.unlink(file.name)

    def test_a_sunday_without_music(self):
        """no music: yes marks the whole Sunday N/A: no choir, and no service lines, even ones left in the file."""
        sunday = self._sunday('date: 2027-07-18\npsalm: 23\nno music: yes\nopening: 390\n')
        self.assertTrue(sunday['no_music'])
        self.assertFalse(sunday['choir'])
        self.assertEqual(service.music(sunday), [])
        self.assertFalse(self._sunday('date: 2027-07-18\npsalm: 23\n')['no_music'])

    def test_not_applicable_in_one_field(self):
        """N/A in one field is not a piece: it is kept for the schedule but never counts as repertoire."""
        sunday = self._sunday('date: 2027-07-18\nagnus dei: N/A\nopening: 390\n')
        self.assertIn(('agnus dei', 'N/A'), service.music(sunday))
        for typed in ('N/A', 'n/a', ' NA ', 'N/A.'):
            self.assertTrue(service.not_applicable(typed), typed)
            self.assertTrue(service.placeholder(typed), typed)
        self.assertFalse(service.not_applicable('Nativity - Smith'))

    def test_imported_dates_all_na_are_without_music(self):
        rows = [{'item': 'N/A'}, {'item': 'n/a'}]
        self.assertTrue(service.all_not_applicable(rows))
        self.assertFalse(service.all_not_applicable(rows + [{'item': '390 (EH1982)'}]))
        self.assertFalse(service.all_not_applicable([]))



class Library(unittest.TestCase):
    """The music library (tools/library.py): no particular folders, no catalog needed."""
    def setUp(self):
        import library
        self.L, self.d = library, tempfile.mkdtemp()
        self.rows = lambda *rows: [{column: '' for column in library.COLUMNS} | x for x in rows]

    def tearDown(self):
        subprocess.run(['rm', '-rf', self.d])

    def test_names_of_pdfs(self):
        parse = self.L.parse_name
        self.assertEqual(parse('Fauré-Op_048-Requiem.pdf'), {'Composer': 'Fauré', 'Title': 'Requiem', 'Catalog no.': 'Op. 48'})
        self.assertEqual(parse('Monteverdi-SV_259-Beatus_vir.pdf')['Catalog no.'], 'SV 259')
        self.assertEqual(parse('a scan.pdf'), {'Composer': '', 'Title': 'a scan', 'Catalog no.': ''})   # no pattern: title only
        self.assertEqual(parse('Requiem (Faure).pdf', '{title} ({composer})')['Composer'], 'Faure')
        self.assertEqual(parse('Gruber-Silent_Night-arr_Paulus.pdf'), {'Composer': 'Gruber, arr. Paulus', 'Title': 'Silent Night', 'Catalog no.': ''})
        rows = self.rows({'Title': 'Silent Night', 'Composer': 'Stephen Paulus (1949-2014)'}, {'Title': 'Silent Night', 'Composer': 'Clarkson'},
                         {'Title': 'Adagio for Strings', 'Composer': 'Samuel Barber (arr. Nigel Potts)'})
        for name in ('Gruber-Silent_Night-arr_Paulus.pdf', 'Gruber-Silent_Night-arr_Clarkson.pdf', 'Barber-Adagio_for_Strings-arr_Potts.pdf'):
            open(os.path.join(self.d, name), 'wb').write(b'%PDF')
        self.assertEqual(sorted(self.L.pdfs(rows, {'score folders': self.d}).values()),     # the arranger's Silent Night
                         ['Barber-Adagio_for_Strings-arr_Potts.pdf', 'Gruber-Silent_Night-arr_Clarkson.pdf', 'Gruber-Silent_Night-arr_Paulus.pdf'])
        self.assertEqual(self.L.pdfs(rows, {'score folders': self.d})['Silent Night - Stephen Paulus (1949-2014)'], 'Gruber-Silent_Night-arr_Paulus.pdf')

    def test_same_title_other_composer(self):
        rows = self.rows({'Title': 'Ave verum corpus', 'Composer': 'William Byrd'})
        self.assertIsNone(self.L.find(rows, 'Ave verum corpus - W. A. Mozart (1756-1791)'))
        self.assertIs(self.L.find(rows, 'Ave verum corpus - Byrd'), rows[0])
        rows, saved, new = self.L.add({'Title': 'Ave verum corpus', 'Composer': 'Byrd', 'Copies': '24'}, rows)
        self.assertFalse(new)
        self.assertEqual((len(rows), saved['Copies'], saved['Composer']), (1, '24', 'William Byrd'))   # filled in, not doubled
        for bad in ({'Title': ''}, {'Title': 'X', 'Season': 'summer'}, {'Title': 'X', 'Format': 'Vinyl'}):
            with self.assertRaises(ValueError):
                self.L.add(bad, rows)

    def test_from_what_was_sung(self):
        rep = {'anthem': [['Hodie - Sweelinck', ['2024-12-24', '2025-12-25']],
                          ['O taste and see - Ralph Vaughan Williams (1872-1958)', ['2025-03-02', '2025-07-13', '2025-10-05']],
                          ['390', ['2025-01-05']], ['???', ['2025-02-02']], ['TBD', ['2025-02-09']]]}
        rows, n = self.L.from_record([], rep)
        self.assertEqual(n, 2)                                  # a hymn number isn't a piece, nor '???'
        self.assertEqual(rows[0]['Season'], 'christmas')
        self.assertEqual((rows[1]['Season'], rows[1]['Years']), ('', '1872-1958'))   # all year round: any time
        self.assertEqual(self.L.from_record(rows, rep)[1], 0)

    def test_organ_music(self):
        rep = {'anthem': [['Hodie - Sweelinck', ['2024-12-24']]],
               'organ': [['Fugue in A minor, BWV 543/2 - J. S. Bach (1685-1750)', ['2025-03-02', '2025-07-13']], ['???', ['2025-02-02']]]}
        rows, n = self.L.from_record([], rep)
        self.assertEqual((n, [r['Voicing'] for r in rows]), (2, ['', 'organ']))     # organ pieces done before: organ
        os.makedirs(os.path.join(self.d, 'Sacred')), os.makedirs(os.path.join(self.d, 'Organ'))
        for name in ('Sacred/Byrd-Vigilate.pdf', 'Organ/Bach-BWV_0543-Prelude_and_Fugue_in_A_minor.pdf', 'Organ/Brahms-Op_122-Elf_Chorvorspiele.pdf'):
            open(os.path.join(self.d, name), 'wb').write(b'%PDF')
        config = {'score folders': self.d + '/Sacred', 'organ folders': self.d + '/Organ'}
        self.assertEqual(len(self.L.score_folders(config)), 2)
        new = {x['File']: x['Voicing'] for x in self.L.scan(rows, config)['new']}
        self.assertEqual(new, {'Byrd-Vigilate.pdf': '', 'Bach-BWV_0543-Prelude_and_Fugue_in_A_minor.pdf': 'organ',
                               'Brahms-Op_122-Elf_Chorvorspiele.pdf': 'organ'})
        rows += self.rows({'Title': 'Schmücke dich, o liebe Seele, Op. 122, No. 5', 'Composer': 'Johannes Brahms'},
                          {'Title': 'Prelude in E minor, BWV 555/1', 'Composer': 'J. S. Bach'})          # no PDF of 555
        got = self.L.pdfs(rows, config)                       # a piece finds the PDF of the work (or book) it's from
        self.assertEqual(got.get('Fugue in A minor, BWV 543/2 - J. S. Bach (1685-1750)'), 'Bach-BWV_0543-Prelude_and_Fugue_in_A_minor.pdf')
        self.assertEqual(got.get('Schmücke dich, o liebe Seele, Op. 122, No. 5 - Johannes Brahms'), 'Brahms-Op_122-Elf_Chorvorspiele.pdf')
        self.assertNotIn('Prelude in E minor, BWV 555/1 - J. S. Bach', got)
        row = self.L.clean({'Title': 'Fugue in G minor', 'Composer': 'Bach', 'Voicing': 'organ'})        # added in the planner
        self.assertEqual(self.L.place_pdf(row, b'%PDF', config), 'Bach-Fugue_in_G_minor.pdf')
        self.assertTrue(os.path.exists(os.path.join(self.d, 'Organ', 'Bach-Fugue_in_G_minor.pdf')))
        row = self.L.clean({'Title': 'Ave verum', 'Composer': 'Byrd', 'Voicing': 'SATB, organ'})
        self.L.place_pdf(row, b'%PDF', config)
        self.assertTrue(os.path.exists(os.path.join(self.d, 'Sacred', 'Byrd-Ave_verum.pdf')))

    def test_a_plugin_adds_to_the_library(self):
        from unittest import mock
        import plugins, types
        lib = os.path.join(self.d, 'Library'); os.makedirs(lib)
        for name in ('Bach-BWV_0645-Wachet_auf.pdf', 'New-Piece.pdf'):
            open(os.path.join(lib, name), 'wb').write(b'%PDF')
        def library(rows):                               # a music library kept some other way
            for row in rows:
                row['Season'] = 'holy_week'
            return rows + self.rows({'Title': 'Wachet auf', 'Composer': 'Bach', 'File': 'Bach-BWV_0645-Wachet_auf.pdf', 'Voicing': 'organ', 'From': 'tags'})
        mine = types.SimpleNamespace(library=library, library_files=lambda: ['Library/Bach-BWV_0645-Wachet_auf.pdf'])
        broken = types.SimpleNamespace(library=lambda rows: 1 / 0)
        rows = self.rows({'Title': 'Ave verum corpus', 'Composer': 'Byrd', 'Season': 'lent'})
        with mock.patch.object(plugins, 'modules', return_value={'mine': mine, 'broken': broken}):
            got = self.L.shown(rows)
            self.assertEqual([(row['Title'], row['Season']) for row in got], [('Ave verum corpus', 'holy_week'), ('Wachet auf', '')])
            self.assertEqual(rows[0]['Season'], 'lent')                   # the catalog itself is left alone
            self.assertEqual([x['File'] for x in self.L.scan(rows, {'score folders': lib})['new']], ['New-Piece.pdf'])
        with mock.patch.object(plugins, 'modules', return_value={}):
            self.assertEqual(self.L.shown(rows), rows)

    def test_not_music(self):
        from unittest import mock
        import lectionary, service
        with mock.patch.dict(lectionary.PARISH, {'not music': 'SNOW DAY, no service'}):
            self.assertTrue(all(service.placeholder(x) for x in ('???', 'TBD', 'Snow day', 'SNOW DAY', 'No service.')))
            self.assertFalse(service.placeholder('Snow - Elgar'))
            rep = {'organ': [['SNOW DAY', ['2025-02-09']], ['Toccata - Widor', ['2025-03-02']]]}
            rows, n = self.L.from_record([], rep)
            self.assertEqual([row['Title'] for row in rows], ['Toccata'])
        with mock.patch.dict(lectionary.PARISH, {'not music': ''}):
            self.assertFalse(service.placeholder('SNOW DAY'))       # only where the parish says so

    def test_dates_with_a_dash(self):
        self.assertEqual(self.L.split_piece('Song for Athene - John Tavener (1944 - 2013)'),
                         ('Song for Athene', 'John Tavener', '1944-2013'))
        self.assertEqual(self.L.split_piece('Hodie - Sweelinck'), ('Hodie', 'Sweelinck', ''))
        self.assertEqual(self.L.split_piece('Anthem (1990)'), ('Anthem (1990)', '', ''))

    def test_pdfs_found_for_pieces(self):
        os.makedirs(os.path.join(self.d, 'Advent'))
        for name in ('Advent/Tallis-Audivi_vocem.pdf', 'Thomson_R-My_Shepherd_Will_Supply_My_Need.pdf', 'Byrd-Ave_verum.pdf'):
            open(os.path.join(self.d, name), 'wb').write(b'%PDF')
        rows = self.rows({'Title': 'Audivi vocem de caelo', 'Composer': 'Thomas Tallis', 'Years': 'c. 1505-1585'},
                         {'Title': 'My Shepherd will supply my need', 'Composer': 'Virgil Thomson'},
                         {'Title': 'Ave verum corpus', 'Composer': 'W. A. Mozart'},          # Byrd's isn't Mozart's
                         {'Title': 'Hodie', 'File': 'Hodie.pdf'})                             # not on this computer
        got = self.L.pdfs(rows, {'score folders': self.d})
        self.assertEqual(got, {'Audivi vocem de caelo - Thomas Tallis (c. 1505-1585)': 'Advent/Tallis-Audivi_vocem.pdf',
                               'My Shepherd will supply my need - Virgil Thomson': 'Thomson_R-My_Shepherd_Will_Supply_My_Need.pdf'})
        self.assertEqual(self.L.pdfs(rows, {}), {})

    def test_any_folders(self):
        for name in ('Lent/Farrant-Hide_not_thou_thy_face.pdf', 'Byrd-Vigilate.pdf', 'Hymns/x.pdf', 'General/Tallis-If_ye_love_me.pdf'):
            os.makedirs(os.path.dirname(os.path.join(self.d, name)), exist_ok=True)
            open(os.path.join(self.d, name), 'wb').write(b'%PDF-1.4')
        config = {'score folders': self.d, 'skip folders': 'Hymns', 'folder seasons': 'Lent = lent, General = any'}
        rows = self.rows({'Title': 'If ye love me', 'Composer': 'Tallis', 'File': 'Tallis-If_ye_love_me.pdf'},
                         {'Title': 'Gone', 'File': 'Gone.pdf'})
        result = self.L.scan(rows, config)
        self.assertEqual(sorted(x['File'] for x in result['new']), ['Byrd-Vigilate.pdf', 'Lent/Farrant-Hide_not_thou_thy_face.pdf'])
        self.assertEqual([x['Season'] for x in result['new'] if x['Composer'] == 'Farrant'], ['lent'])
        self.assertEqual(result['moved'], [['Tallis-If_ye_love_me.pdf', 'General/Tallis-If_ye_love_me.pdf']])
        self.assertEqual(result['missing'], ['Gone.pdf'])
        rows.append(self.rows({'Title': 'Vigilate', 'Composer': 'William Byrd', 'Format': 'Octavo'})[0])
        self.assertEqual([x.get('Matches') for x in self.L.scan(rows, config)['new'] if x['Title'] == 'Vigilate'],
                         ['Vigilate - William Byrd'])                    # the octavos' piece gets its PDF
        self.assertIsNone(self.L.score_path('../' + os.path.basename(self.d) + '/Byrd-Vigilate.pdf', {'score folders': self.d + '/Lent'}))
        self.assertTrue(self.L.score_path('Byrd-Vigilate.pdf', config))
        open(os.path.join(self.d, 'run.bat'), 'w').write('echo')          # Open score opens PDFs, nothing else
        self.assertIsNone(self.L.score_path('run.bat', config))
        self.assertEqual(self.L.scan(rows, {})['new'], [])                 # no score folders: nothing to look at
        other = {'score folders': '/no/such/computer; ' + self.d}               # each computer uses the folder it has
        self.assertEqual(self.L.score_folders(other), [self.d])
        from unittest import mock
        with mock.patch.object(self.L, 'settings', return_value={'score folders': '/no/such/computer'}), \
                mock.patch.object(self.L, 'read', return_value=[]):
            self.assertEqual(self.L.page_data()['unfound'], ['/no/such/computer'])   # the page says which folder it looked for
        with mock.patch.object(self.L, 'settings', return_value=other), mock.patch.object(self.L, 'read', return_value=[]):
            self.assertEqual(self.L.page_data()['unfound'], [])
        import serve                                                    # a page built elsewhere hears from this computer
        with mock.patch.object(self.L, 'settings', return_value=other), mock.patch.object(serve.paths, 'PARISH', self.d), \
                mock.patch.object(self.L, 'read', return_value=[]):
            self.assertEqual(serve.get_ping({})['library'], {'folders': True, 'pdfs': {}, 'unfound': []})

    def test_adding_a_pdf(self):
        os.makedirs(os.path.join(self.d, 'Easter'))
        config = {'score folders': self.d, 'folder seasons': 'Easter = easter', 'file new pdfs': '{season}/{composer}-{catalog}-{title}.pdf'}
        cleaned = self.L.clean({'Title': 'Rise up my love', 'Composer': 'Healey Willan', 'Season': 'easter'})
        self.assertEqual(self.L.place_pdf(cleaned, b'%PDF-1.4', config), 'Easter/Healey_Willan-Rise_up_my_love.pdf')
        cleaned = self.L.clean({'Title': 'Vigilate', 'Composer': 'Byrd', 'Season': 'advent'})   # no Advent folder: the top
        self.assertEqual(self.L.place_pdf(cleaned, b'%PDF-1.4', config), 'Byrd-Vigilate.pdf')
        for data, row in ((b'not a pdf', cleaned), (b'%PDF', cleaned)):                # not a PDF; one already there
            with self.assertRaises(ValueError):
                self.L.place_pdf(row, data, config)
        self.assertNotIn('/', self.L.place_pdf(self.L.clean({'Title': '../../x', 'Composer': 'a/b'}), b'%PDF', config))

    def test_a_pdf_for_a_piece_already_in_the_library(self):
        """Add its PDF, under a piece added (or done here) before without one: the row gets its File."""
        from unittest import mock
        import serve, base64
        rows = self.rows({'Title': 'Vigilate', 'Composer': 'William Byrd', 'Years': '1543-1623', 'Season': 'advent'})
        config, saved = {'score folders': self.d, 'file new pdfs': '{composer}-{catalog}-{title}.pdf'}, []
        with mock.patch.object(self.L, 'settings', return_value=config), mock.patch.object(self.L, 'read', return_value=rows), \
                mock.patch.object(serve, '_save_library', lambda rows, moves: saved.append(moves)):
            j = serve.api_library_add({'row': {'Title': 'Vigilate', 'Composer': 'William Byrd', 'Years': '1543-1623'},
                                       'pdf': base64.b64encode(b'%PDF-1.4').decode()})
            self.assertEqual((j['new'], j['row']['File'], j['row']['Season']), (False, 'William_Byrd-Vigilate.pdf', 'advent'))
            self.assertEqual(len(rows), 1)
            self.assertTrue(os.path.exists(os.path.join(self.d, 'William_Byrd-Vigilate.pdf')))
            with self.assertRaises(ValueError):                         # it has one now
                serve.api_library_add({'row': {'Title': 'Vigilate', 'Composer': 'Byrd'}, 'pdf': base64.b64encode(b'%PDF').decode()})

    def test_a_choir_piece_played_on_the_organ(self):
        self.assertTrue(self.L.is_organ({'Voicing': 'SATB', 'Used as': 'organ'}))
        self.assertFalse(self.L.is_organ({'Voicing': 'organ', 'Used as': 'both'}))   # not organ alone: the choir's too
        self.assertFalse(self.L.is_organ({'Voicing': 'SATB, organ'}))
        with self.assertRaises(ValueError):
            self.L.clean({'Title': 'x', 'Used as': 'harp'})

    def test_organ_or_choir_decided_once(self):
        """The planner's list and where an added PDF is filed once disagreed for a piece with no Voicing: the page
        guessed organ from the title (Voluntary, BWV 5xx), the filing didn't. Both now use library.used_for."""
        self.assertTrue(self.L.is_organ({'Title': 'Voluntary IV, Adagio'}))
        self.assertTrue(self.L.is_organ({'Title': 'Erbarme dich mein, o Herre Gott, BWV 721'}))
        self.assertFalse(self.L.is_organ({'Title': 'Prelude for choir, SATB'}))
        self.assertFalse(self.L.is_organ({'Title': 'Voluntary', 'Voicing': 'SATB'}))     # the voicing wins over the title
        self.assertFalse(self.L.is_organ({'Voicing': 'organ', 'Used as': 'choir'}))     # and Used as over both
        rows = self.L.rows_for_page([{'Title': 'Toccata', 'Composer': 'Widor'}, {'Title': 'Ave verum', 'Used as': 'both'}])
        self.assertEqual([row['_for'] for row in rows], ['organ', 'both'])

    def test_canticles_and_responses_go_to_their_slots(self):
        """The Magnificat and Nunc dimittis slots once suggested no library settings (issue 61): a setting is known by
        its title or Used as, and a setting of both is named for each canticle in its own slot."""
        lib = self.L
        cases = {
            'Magnificat and Nunc dimittis in B flat': {'magnificat': 'Magnificat in B flat', 'nunc dimittis': 'Nunc dimittis in B flat'},
            'Magnificat and Nunc dimittis Collegium Regale': {'magnificat': 'Magnificat (Collegium Regale)',
                                                              'nunc dimittis': 'Nunc dimittis (Collegium Regale)'},
            'Magnificat Nunc dimittis Great Service': {'magnificat': 'Magnificat (Great Service)', 'nunc dimittis': 'Nunc dimittis (Great Service)'},
            'Magnificat and Nunc Dimittis': {'magnificat': 'Magnificat', 'nunc dimittis': 'Nunc dimittis'},
            'Evening Service in G': {'magnificat': 'Magnificat (Evening Service in G)', 'nunc dimittis': 'Nunc dimittis (Evening Service in G)'},
            'Magnificat Second Evening Service': {'magnificat': 'Magnificat Second Evening Service'},
            'Nunc dimittis in D major': {'nunc dimittis': 'Nunc dimittis in D major'},
            'Meine Seele erhebt den Herren': {'magnificat': 'Meine Seele erhebt den Herren'},
            'Canticum Simeonis II': {'nunc dimittis': 'Canticum Simeonis II'},
            'Preces Responses': {'preces': 'Preces Responses'},
            'Queens Responses': {'preces': 'Queens Responses'},
            'Ave verum corpus': {},
        }
        for title, slots in cases.items():
            self.assertEqual(lib.slot_titles({'Title': title, 'Voicing': 'SATB'}), slots, title)
        self.assertEqual(lib.used_for({'Title': 'Magnificat VI. Toni, 1. Versus', 'Voicing': 'organ'}), 'organ')   # organ versets
        self.assertEqual(lib.used_for({'Title': 'Magnificat in D major', 'Used as': 'choir'}), 'choir')            # Used as wins
        self.assertEqual(lib.slot_titles({'Title': 'Short Service', 'Used as': 'canticle'}),
                         {'magnificat': 'Magnificat (Short Service)', 'nunc dimittis': 'Nunc dimittis (Short Service)'})
        self.assertEqual(lib.clean({'Title': 'x', 'Used as': 'Canticle'})['Used as'], 'canticle')
        rows = lib.rows_for_page([{'Title': 'Magnificat in G', 'Composer': 'Wood'}, {'Title': 'Vigilate', 'Composer': 'Byrd'}])
        self.assertEqual([(row['_for'], row.get('_slots')) for row in rows], [('canticle', {'magnificat': 'Magnificat in G'}), ('choir', None)])
        self.assertIn('slots', lib.page_data())

    def test_a_pdf_isnt_left_behind_when_the_catalog_cant_be_written(self):
        from unittest import mock
        import serve, base64
        config = {'score folders': self.d, 'file new pdfs': '{composer}-{title}.pdf'}
        def fail(rows, message):
            raise OSError('disk full')
        with mock.patch.object(self.L, 'settings', return_value=config), mock.patch.object(self.L, 'read', return_value=[]), \
                mock.patch.object(serve, '_save_library', fail):
            with self.assertRaises(OSError):
                serve.api_library_add({'row': {'Title': 'Vigilate', 'Composer': 'Byrd'}, 'pdf': base64.b64encode(b'%PDF').decode()})
        self.assertEqual([name for name in os.listdir(self.d) if name.endswith('.pdf')], [])

    def test_library_writes_take_turns(self):
        """Two saves at once could each read the catalog before the other wrote it, and one would be lost."""
        import serve, threading, time
        inside, most = [0], [0]
        def slow(data):
            inside[0] += 1
            most[0] = max(most[0], inside[0])
            time.sleep(0.05)
            inside[0] -= 1
        locked = serve._one_at_a_time(slow)
        threads = [threading.Thread(target=locked, args=({},)) for _ in range(4)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        self.assertEqual(most[0], 1)
        self.assertIs(serve.ROUTES['/api/library/save'].__doc__, serve.api_library_save.__doc__)

    def test_two_pieces_in_one_cell_of_the_record(self):
        """'; ' inside brackets ('(192; EH1982)') doesn't part two pieces: it once put '; EH1982)' in Bach's name."""
        import service
        self.assertEqual(service.outside_brackets('O Jesu Christ, BWV 118 - J. S. Bach (1685-1750); Communion anthem: This joyful Eastertide (192; EH1982)'),
                         ['O Jesu Christ, BWV 118 - J. S. Bach (1685-1750)', 'Communion anthem: This joyful Eastertide (192; EH1982)'])
        self.assertEqual(service.outside_brackets('A; B'), ['A', 'B'])

    def test_add_and_edit_by_id(self):
        """One form adds a piece (it gets an ID) and changes it (every field as sent); what a slot called it is
        linked to it, so the record finds it under that name."""
        from unittest import mock
        import serve
        cat, saved = os.path.join(self.d, 'catalog.csv'), []
        with mock.patch.object(self.L, 'catalog_file', return_value=cat), mock.patch.object(self.L, 'settings', return_value={}), \
                mock.patch.object(self.L, 'plugin_save', return_value=None), mock.patch.object(self.L, 'shown', side_effect=lambda rows: rows), \
                mock.patch.object(serve, 'rebuild_later', lambda *args: None):
            j = serve.api_library_save({'row': {'Title': 'Wachet auf, ruft uns die Stimme a 2', 'Composer': 'Michael Praetorius',
                                                'Season': 'pentecost', 'Voicing': 'organ'}, 'record': 'Wachet auf - Praetorius'})
            self.assertEqual((j['new'], j['row']['ID']), (True, 'L0001'))
            self.assertEqual(j['links'], {'Wachet auf - Praetorius': 'L0001'})
            j = serve.api_library_save({'row': dict(j['row'], Season='advent', Voicing='ST', **{'Used as': 'both'})})
            self.assertEqual((j['new'], j['row']['Season'], j['row']['Voicing'], j['row']['Used as']), (False, 'advent', 'ST', 'both'))
            rows = self.L.read(cat)
            self.assertEqual(len(rows), 1)
            self.assertIs(self.L.find(rows, 'Wachet auf - Praetorius', self.L.links()), self.L.find(rows, 'Wachet auf, ruft uns die Stimme a 2'))
            j = serve.api_library_save({'row': dict(j['row'], Occasion='')})              # a field emptied stays empty
            j = serve.api_library_save({'row': {'Title': 'Ave verum corpus', 'Composer': 'Byrd'}})
            self.assertEqual(j['row']['ID'], 'L0002')

    def test_a_plugin_keeps_the_piece(self):
        """library_save: the plugin keeps a new piece and its PDF in its own catalog; this one keeps the rest,
        under the plugin's ID (a piece of ours given a PDF there takes its ID, and its links follow)."""
        from unittest import mock
        import serve, base64
        cat = os.path.join(self.d, 'catalog.csv')
        self.L.write(self.rows({'Title': 'Vigilate', 'Composer': 'Byrd', 'Copies': '20'}), cat)
        self.L.write_links({'Vigilate - Byrd (1543-1623)': 'L0001'}, os.path.join(self.d, 'links.csv'))
        got = []
        def keep(row, pdf):
            got.append((row['ID'], pdf))
            return dict(row, ID='P0567', File='Library/Byrd-Vigilate.pdf', Format='PDF'), ['check: all fine']
        with mock.patch.object(self.L, 'catalog_file', return_value=cat), mock.patch.object(self.L, 'settings', return_value={}), \
                mock.patch.object(self.L, 'plugin_save', side_effect=keep), mock.patch.object(self.L, 'shown', side_effect=lambda rows: rows), \
                mock.patch.object(serve, 'rebuild_later', lambda *args: None):
            j = serve.api_library_save({'row': dict(self.L.read(cat)[0]), 'pdf': base64.b64encode(b'%PDF').decode()})
        self.assertEqual(got, [('L0001', b'%PDF')])
        self.assertEqual((j['row']['ID'], j['row']['File'], j['row']['Copies'], j['said']), ('P0567', 'Library/Byrd-Vigilate.pdf', '20', ['check: all fine']))
        self.assertEqual([kept_row['ID'] for kept_row in self.L.read(cat)], ['P0567'])
        self.assertEqual(self.L.links(os.path.join(self.d, 'links.csv')), {'Vigilate - Byrd (1543-1623)': 'P0567'})

    def test_settings_and_round_trip(self):
        import library
        open(os.path.join(self.d, 'library.txt'), 'w').write('# a comment\nscore folders: C:\\Music\\Sacred; D:/More   # two\n')
        self.assertEqual(library._settings_file(os.path.join(self.d, 'library.txt'), {})['score folders'], 'C:\\Music\\Sacred; D:/More')
        path = os.path.join(self.d, 'catalog.csv')
        rows = self.rows({'Title': 'Requiem', 'Composer': 'Fauré', 'Format': 'PDF', 'Mine': 'kept'})
        library.write(rows, path)
        back = library.read(path)
        self.assertEqual((back[0]['Composer'], back[0]['Mine']), ('Fauré', 'kept'))   # accents, and columns of your own
        library.write(back, path)
        self.assertEqual(len(os.listdir(os.path.join(self.d, 'backups'))), 1)          # not in git: a copy is kept



class Keystore(unittest.TestCase):
    def test_a_secret_under_the_old_name_is_moved(self):
        import keystore
        folder = tempfile.mkdtemp()
        saved = keystore.DIR, keystore.OLD_DIR, keystore._keyring
        keystore.DIR, keystore.OLD_DIR, keystore._keyring = os.path.join(folder, 'new'), os.path.join(folder, 'old'), lambda: None
        try:
            os.makedirs(keystore.OLD_DIR)
            open(os.path.join(keystore.OLD_DIR, 'gmail.json'), 'w').write('{"music@example.org": "app password"}')
            self.assertEqual(keystore.get('precentor-gmail', 'music@example.org'), 'app password')
            self.assertTrue(os.path.exists(os.path.join(keystore.DIR, 'gmail.json')))        # now kept under the new name
            self.assertIsNone(keystore.get('precentor-gmail', 'someone@else.org'))
            keystore.forget('precentor-gmail', 'music@example.org')
            self.assertIsNone(keystore.get('precentor-gmail', 'music@example.org'))  # forgotten, not brought back
        finally:
            keystore.DIR, keystore.OLD_DIR, keystore._keyring = saved
            subprocess.run(['rm', '-rf', folder])

class Setup(unittest.TestCase):
    def test_settings(self):
        import setup
        text = setup.settings_text(paths.read(os.path.join(setup.TEMPLATE, 'parish.txt')), "St. Mary's, Anytown", '1',
                                'st_mary_the_virgin', 'leave out')
        self.assertIn("name:          St. Mary's, Anytown", text)
        self.assertRegex(text, r'(?m)^track:\s+1$')
        self.assertRegex(text, r"(?m)^patronal:\s+08-15 st_mary_the_virgin Saint Mary the Virgin$")
        self.assertRegex(text, r'(?m)^optional_verses: leave out$')
        self.assertIn('# season_colors:', text)                       # the template's comments are kept
        for bad in (('', '2', ''), ('X', '3', ''), ('X', '2', 'st_nobody')):
            with self.assertRaises(ValueError):
                setup.settings_text(text, *bad)

    def test_every_feast_has_its_psalm(self):
        import csv, setup
        with open(os.path.join(ROOT, 'reference', 'rcl_psalms.csv'), encoding='utf-8') as file:
            keys = {row['day'] for row in csv.DictReader(file)}
        self.assertEqual([key for _, key, _ in setup.FEASTS if key not in keys], [])

    def test_the_folder(self):
        import setup
        folder = os.path.join(tempfile.mkdtemp(), 'parish')
        try:
            setup.make_parish('St. Test', target=folder)
            self.assertTrue(os.path.isdir(os.path.join(folder, '.git')))
            self.assertEqual([name for name in os.listdir(os.path.join(folder, 'sundays')) if name.endswith('.txt')], [])
            with self.assertRaises(ValueError):
                setup.make_parish('St. Test', target=folder)            # never over an existing folder
        finally:
            subprocess.run(['rm', '-rf', os.path.dirname(folder)])


class Page(unittest.TestCase):
    def test_tab_icon_has_no_bare_hash(self):
        # a bare # in a data: address starts the fragment, so the browser got the SVG only up to its first color
        # and showed no icon in the tab
        import browser, urllib.parse
        href = browser.icon_href()
        self.assertTrue(href.startswith('data:image/svg+xml,'))
        self.assertNotIn('#', href)
        svg = urllib.parse.unquote(href.split(',', 1)[1])
        self.assertIn('fill:#8a2b2b', svg)
        self.assertTrue(svg.startswith('<svg') and svg.endswith('</svg>'))
        self.assertIn(f'href="{href}"', browser.page_html())


class Server(unittest.TestCase):
    def test_lilypond_found_where_it_was_unzipped(self):
        import build
        from unittest import mock
        home = tempfile.mkdtemp()
        for version in ('2.24.4', '2.26.0'):
            os.makedirs(os.path.join(home, 'Downloads', f'lilypond-{version}', 'bin'))
            open(os.path.join(home, 'Downloads', f'lilypond-{version}', 'bin', 'lilypond.exe'), 'w').close()
        with mock.patch.dict(os.environ, {'HOME': home, 'USERPROFILE': home}):
            self.assertEqual(build.installed_lilyponds()[0],
                             os.path.join(home, 'Downloads', 'lilypond-2.26.0', 'bin', 'lilypond.exe'))   # the newest

    def test_the_emailed_pictures_are_cut_to_the_ink(self):
        import build
        from PIL import Image
        image = Image.new('RGB', (400, 100), 'white')
        image.paste((0, 0, 0), (150, 20, 380, 80))                          # text set in from the left, as LilyPond leaves it
        self.assertEqual(build.trim(image).size, (230, 60))
        self.assertEqual(build.trim(Image.new('RGB', (10, 10), 'white')).size, (10, 10))

    def test_a_sync_that_brings_new_tools_restarts_the_launcher(self):
        import browser, serve
        from unittest import mock
        with mock.patch.dict(serve.SERVING, {'code': browser.page_signature()}):
            self.assertFalse(serve.code_changed())
        with mock.patch.dict(serve.SERVING, {'code': 'older'}):
            self.assertTrue(serve.code_changed())
        with mock.patch.dict(serve.SERVING, {}, clear=True):
            self.assertFalse(serve.code_changed())                       # not started by main(): nothing to compare

    def test_the_page_is_never_served_from_an_old_copy(self):
        """After a rebuild the browser must fetch data.js again (an old one played chants without their breaths)."""
        import http.server, threading, urllib.request, serve
        style = os.path.join(ROOT, 'style', 'psalm-style.ily')
        httpd = http.server.ThreadingHTTPServer(('127.0.0.1', 0), serve.Handler)
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        try:
            with urllib.request.urlopen(f'http://127.0.0.1:{httpd.server_port}/style/psalm-style.ily') as response:
                self.assertEqual(response.headers['Cache-Control'], 'no-cache')
                self.assertTrue(os.path.exists(style))
        finally:
            httpd.shutdown(); httpd.server_close()

    def test_a_restart_is_a_fresh_process_not_one_inside_the_old(self):
        import serve
        from unittest import mock
        runs = []

        class Child:
            def __init__(self, args):
                runs.append(args)
            def wait(self):
                return serve.RESTART if len(runs) == 1 else 0
            terminate = lambda self: None

        with mock.patch.object(serve.subprocess, 'Popen', Child), mock.patch.object(serve, 'install_packages') as pip, \
                mock.patch.object(sys, 'argv', ['serve.py']), mock.patch('signal.signal'):
            self.assertEqual(serve.supervise(), 0)
        self.assertEqual(len(runs), 2)                                       # the first asked to start again; it did
        self.assertNotIn('--no-open', runs[0])
        self.assertIn('--no-open', runs[1])                                  # the page is open already
        self.assertEqual(pip.call_count, 1)                                  # an update may need new packages

    def test_a_tool_can_print_a_check_mark_on_windows(self):
        import serve, tempfile
        from unittest import mock
        folder = tempfile.mkdtemp()
        open(os.path.join(folder, 'tick.py'), 'w', encoding='utf-8').write("print('\u2713 fine')\n")
        # Windows runs a tool's piped output in its code page (cp1252), which has no check mark
        with mock.patch.object(serve, 'TOOLS', folder), mock.patch.dict(os.environ, {'PYTHONIOENCODING': 'cp1252'}):
            self.assertEqual(serve.run(['tick.py']), (0, '\u2713 fine'))

    def test_a_long_startup_step_shows_its_lines_as_they_come(self):
        # a first build (no parish/ with its pictures) draws every chant for minutes; silent, it looked stuck
        import io, serve, tempfile
        from contextlib import redirect_stdout
        from unittest import mock
        folder = tempfile.mkdtemp()
        open(os.path.join(folder, 'steps.py'), 'w', encoding='utf-8').write(
            "import sys\nprint('  20 of 40')\nsys.stderr.write('could not draw X\\n')\nprint('\u2713 done')\nsys.exit(2)\n")
        shown = io.StringIO()
        with mock.patch.object(serve, 'TOOLS', folder), redirect_stdout(shown):
            code, out = serve.run(['steps.py'], show=True)
        self.assertEqual(code, 2)
        self.assertEqual(out, '20 of 40\ncould not draw X\n\u2713 done')     # still returned, as without show
        self.assertIn('20 of 40', shown.getvalue())
        self.assertIn('could not draw X', shown.getvalue())

    def test_only_missing_or_older_chant_pictures_are_drawn(self):
        import browser
        folder = tempfile.mkdtemp()
        saved = browser.SITE
        try:
            browser.SITE = folder
            os.makedirs(os.path.join(folder, 'notation'))
            name = paths.catalog()[0]['Chant']
            self.assertTrue(browser.needs_drawing(name))                         # no picture yet
            img = os.path.join(folder, 'notation', name + '.png')
            open(img, 'w').close()
            self.assertFalse(browser.needs_drawing(name))                        # newer than its chant file
            self.assertTrue(browser.needs_drawing(name, redraw=True))
            os.utime(img, (0, 0))
            self.assertTrue(browser.needs_drawing(name))                         # older than its chant file
            self.assertFalse(browser.needs_drawing('No-such-chant-9'))
        finally:
            browser.SITE = saved
            subprocess.run(['rm', '-rf', folder])

    def test_file_names(self):
        import serve
        self.assertEqual(serve.safe_name('2026-12-24-midnight'), '2026-12-24-midnight')
        for bad in ('../../etc/passwd', '/tmp/x', '.hidden', '-rf', None, 5, ''):
            with self.assertRaises(ValueError):
                serve.safe_name(bad)

    def test_a_page_built_by_other_code_is_rebuilt(self):
        import browser, serve
        folder = tempfile.mkdtemp()
        saved = paths.SITE
        try:
            paths.SITE = folder
            self.assertFalse(serve.page_out_of_date())                   # nothing built yet: built anyway
            open(os.path.join(folder, 'data.js'), 'w').write('window.PRECENTOR = {"pageSignature":"0000"};\n')
            self.assertTrue(serve.page_out_of_date())
            open(os.path.join(folder, 'data.js'), 'w').write(f'window.PRECENTOR = {{"pageSignature":"{browser.page_signature()}"}};\n')
            self.assertFalse(serve.page_out_of_date())
        finally:
            paths.SITE = saved
            subprocess.run(['rm', '-rf', folder])


class ImportedRecord(unittest.TestCase):
    def test_every_acp_number_of_a_chant(self):
        """'ACP 005, 107, 181' once gave only ACP 5, so a record of ACP 181 went to whichever chant had it first."""
        import browser
        acp = browser.acp_numbers()
        self.assertEqual(acp[5], ('Battishill-1', '3'))
        self.assertEqual(acp[181], ('Battishill-1', '80'))
        self.assertEqual(acp[182], ('Davies-2', '80'))
        self.assertEqual(acp[132], ('Elgar-1', '59'))
        rows = [{'Chant': 'X-1', 'Source': 'ACP 008, 081, 193', 'ACP Psalm': '4, 37-1, 37-2, 85'},
                {'Chant': 'Y-1', 'Source': 'ACP 184, 216', 'ACP Psalm': '81'}]
        real = paths.catalog
        paths.catalog = lambda: rows
        try:
            acp = browser.acp_numbers()
        finally:
            paths.catalog = real
        self.assertEqual((acp[81], acp[193]), (('X-1', '37-1'), ('X-1', '85')))     # a psalm's parts count once
        self.assertEqual(acp[184], ('Y-1', '81'))
        self.assertNotIn(216, acp)                                                # not paired up: not guessed


class ImportEndpoint(unittest.TestCase):
    def test_answers(self):
        import base64, serve, musicxml
        b64 = lambda data: base64.b64encode(data).decode()
        j = serve.api_chant_import({'filename': 'c.musicxml', 'file': b64(musicxml_score := musicxml_bytes())})
        self.assertTrue(j['ok'])
        self.assertEqual([voice['var'] for voice in j['parts']['voices']], ['S_notes', 'A_notes', 'T_notes', 'B_notes'])
        self.assertEqual(j['warnings'], [])
        j = serve.api_chant_import({'filename': '../../etc/x.musicxml', 'file': b64(b'<html/>')})
        self.assertFalse(j['ok'])
        self.assertTrue(j['error'].startswith('x.musicxml: '), j['error'])          # the name only, never a path
        for bad in ({'file': 5}, {'file': 'not base64!'}, {}):
            with self.assertRaises(ValueError):
                serve.api_chant_import(bad)
        real = musicxml.to_parts
        musicxml.to_parts = lambda *args: {}['a fault in the importer']
        try:
            j = serve.api_chant_import({'filename': 'c.musicxml', 'file': b64(musicxml_score)})
        finally:
            musicxml.to_parts = real
        self.assertFalse(j['ok'])
        self.assertIn('the importer failed (KeyError', j['error'])


def musicxml_bytes():
    return musicxml(SATB)


class History(unittest.TestCase):
    """Record, undo, undo the undo: in a throwaway git repository standing in for the parish folder."""
    def setUp(self):
        self.d = tempfile.mkdtemp()
        subprocess.run(['git', 'init', '-q'], cwd=self.d, check=True)
        for key, value in (('user.name', 'T'), ('user.email', 't@t')):
            subprocess.run(['git', 'config', key, value], cwd=self.d, check=True)
        self.saved = paths.PARISH, paths.CORE
        paths.PARISH, paths.CORE = self.d, self.d

    def tearDown(self):
        paths.PARISH, paths.CORE = self.saved
        subprocess.run(['rm', '-rf', self.d])

    def write(self, name, text):
        path = os.path.join(self.d, name)
        open(path, 'w').write(text)
        return path

    def test_undo_and_redo(self):
        path = self.write('a.txt', 'one\n')
        history.record([path], 'New service: a')
        self.write('a.txt', 'two\n')
        history.record([path], 'Service: a')
        last = history.changes()[0]
        self.assertEqual(last['message'], 'Service: a')
        self.assertTrue(history.undo('parish', last['sha'])[0])
        self.assertEqual(paths.read(path), 'one\n')
        self.assertEqual(history.changes()[0]['message'], 'Undid: Service: a')
        self.assertFalse(history.undo('parish', last['sha'])[0])            # already undone
        self.assertTrue(history.undo('parish', history.changes()[0]['sha'])[0])
        self.assertEqual(paths.read(path), 'two\n')
        self.assertEqual(history.changes()[0]['message'], 'Redid: Service: a')

    def test_changes_from_before_the_rename_can_be_undone(self):
        path = self.write('a.txt', 'one\n')
        history.record([path], 'New service: a')
        self.write('a.txt', 'two\n')
        subprocess.run(['git', 'commit', '-q', '-am', 'Service: a', '-m', 'Recorded by the chant browser.'], cwd=self.d, check=True)
        last = history.changes()[0]
        self.assertEqual(last['message'], 'Service: a')
        self.assertTrue(history.undo('parish', last['sha'])[0])
        self.assertEqual(paths.read(path), 'one\n')

    def test_a_sync_reports_its_progress(self):
        """Each step of a sync moves the bar on (save, ask GitHub, bring in, send), ending at the last."""
        remote = tempfile.mkdtemp()
        subprocess.run(['git', 'init', '-q', '--bare', remote], check=True)
        path = self.write('a.txt', 'one\n')
        history.record([path], 'New service: a')
        for args in (['remote', 'add', 'origin', remote], ['push', '-q', '-u', 'origin', 'HEAD']):
            subprocess.run(['git'] + args, cwd=self.d, check=True, capture_output=True)
        self.write('a.txt', 'two\n')
        seen = []
        real = history.step
        history.step = lambda what: (real(what), seen.append((history.PROGRESS['done'], what)))
        history.PROGRESS.update(done=0, total=history.SYNC_STEPS * len(history.repos()))
        try:
            ok, log = history.sync('by hand')
        finally:
            history.step = real
            subprocess.run(['rm', '-rf', remote])
        self.assertTrue(ok, log)
        self.assertEqual([done for done, _ in seen], list(range(1, len(seen) + 1)))       # one step at a time
        self.assertEqual(len(seen), history.PROGRESS['total'])                        # all of them
        self.assertIn('sending yours to GitHub', seen[-1][1])

    def test_a_sync_sends_nothing_from_the_tools_folder_but_what_precentor_saved(self):
        """The precentor folder (a public repository) beside a parish folder: Sync brings updates in, never commits
        what lies about in it, and sends only commits Precentor made there."""
        remote, core = tempfile.mkdtemp(), tempfile.mkdtemp()
        try:
            subprocess.run(['git', 'init', '-q', '--bare', remote], check=True)
            subprocess.run(['git', 'clone', '-q', remote, core], check=True, capture_output=True)
            for key, value in (('user.name', 'T'), ('user.email', 't@t')):
                subprocess.run(['git', 'config', key, value], cwd=core, check=True)
            open(os.path.join(core, 'tool.py'), 'w').write('x = 1\n')
            subprocess.run(['git', 'add', '-A'], cwd=core, check=True)
            subprocess.run(['git', 'commit', '-q', '-m', 'tools'], cwd=core, check=True)
            subprocess.run(['git', 'push', '-q', '-u', 'origin', 'HEAD'], cwd=core, check=True, capture_output=True)
            paths.CORE = core
            open(os.path.join(core, 'scratch.txt'), 'w').write('private notes\n')     # left there by hand
            self.assertEqual([change['files'] for change in history.pending() if change['repo'] == 'precentor'], [[]])
            ok, log = history.sync('by hand')
            self.assertTrue(ok, log)
            pushed = lambda: subprocess.run(['git', 'ls-tree', '-r', '--name-only', 'HEAD'], cwd=remote,
                                            capture_output=True, text=True).stdout.split()
            self.assertEqual(pushed(), ['tool.py'])                              # the scratch file stayed here
            chant = os.path.join(core, 'chant.ly')
            open(chant, 'w').write('% a public-domain chant\n')
            history.record([chant], 'New chant: X-1')                             # saved in Precentor: sent
            self.assertEqual(history.sync('by hand')[0], True)
            self.assertEqual(pushed(), ['chant.ly', 'tool.py'])
            open(os.path.join(core, 'tool.py'), 'w').write('x = 2\n')
            subprocess.run(['git', 'commit', '-q', '-am', 'my own edit'], cwd=core, check=True)   # by hand: kept here
            ok, log = history.sync('by hand')
            self.assertTrue(ok, log)
            self.assertIn('kept here', log)
            self.assertEqual(subprocess.run(['git', 'show', 'HEAD:tool.py'], cwd=remote, capture_output=True,
                                            text=True).stdout, 'x = 1\n')
        finally:
            subprocess.run(['rm', '-rf', remote, core])

    def test_a_chant_saved_in_precentor_is_sent_after_bringing_in_an_update(self):
        """A chant saved in Precentor while GitHub had new tools: bringing them in makes a merge commit, which once
        kept the chant here for good (the merge's message has no Precentor mark)."""
        remote, core, other = tempfile.mkdtemp(), tempfile.mkdtemp(), tempfile.mkdtemp()
        try:
            subprocess.run(['git', 'init', '-q', '--bare', remote], check=True)
            for folder in (core, other):
                subprocess.run(['git', 'clone', '-q', remote, folder], check=True, capture_output=True)
                for key, value in (('user.name', 'T'), ('user.email', 't@t')):
                    subprocess.run(['git', 'config', key, value], cwd=folder, check=True)
            open(os.path.join(core, 'tool.py'), 'w').write('x = 1\n')
            subprocess.run(['git', 'add', '-A'], cwd=core, check=True)
            subprocess.run(['git', 'commit', '-q', '-m', 'tools'], cwd=core, check=True)
            subprocess.run(['git', 'push', '-q', '-u', 'origin', 'HEAD'], cwd=core, check=True, capture_output=True)
            subprocess.run(['git', 'pull', '-q', 'origin', 'HEAD'], cwd=other, check=True, capture_output=True)
            open(os.path.join(other, 'new_tool.py'), 'w').write('y = 1\n')          # an update to the tools on GitHub
            subprocess.run(['git', 'add', '-A'], cwd=other, check=True)
            subprocess.run(['git', 'commit', '-q', '-m', 'an update'], cwd=other, check=True)
            subprocess.run(['git', 'push', '-q', 'origin', 'HEAD'], cwd=other, check=True, capture_output=True)
            paths.CORE = core
            chant = os.path.join(core, 'chant.ly')
            open(chant, 'w').write('% a public-domain chant\n')
            history.record([chant], 'New chant: X-1')
            ok, log = history.sync('by hand')
            self.assertTrue(ok, log)
            pushed = subprocess.run(['git', 'ls-tree', '-r', '--name-only', 'HEAD'], cwd=remote,
                                    capture_output=True, text=True).stdout.split()
            self.assertEqual(pushed, ['chant.ly', 'new_tool.py', 'tool.py'], log)
        finally:
            subprocess.run(['rm', '-rf', remote, core, other])

    def test_only_a_change_id_reaches_git(self):
        self.assertEqual(history.undo('parish', '--output=/tmp/x'), (False, 'no such change'))
        self.assertEqual(history.undo('parish', 'HEAD~2..HEAD'), (False, 'no such change'))

    def test_an_undo_commits_only_its_own_files(self):
        path = self.write('a.txt', 'one\n')
        history.record([path], 'New service: a')
        sha = history.changes()[0]['sha']
        staged = self.write('b.txt', 'staged by hand\n')
        subprocess.run(['git', 'add', staged], cwd=self.d, check=True)
        history.undo('parish', sha)
        shown = subprocess.run(['git', 'show', '--name-only', '--format=', 'HEAD'], cwd=self.d,
                               capture_output=True, text=True).stdout.split()
        self.assertEqual(shown, ['a.txt'])


class PsalmHistory(unittest.TestCase):
    """A Sunday's own file speaks for its date: the old record and the imported schedule only fill in the rest."""
    def setUp(self):
        self.d = tempfile.mkdtemp()
        for sub in ('sundays', 'legacy', 'schedule'):
            os.makedirs(os.path.join(self.d, sub))

    def tearDown(self):
        import shutil
        shutil.rmtree(self.d)

    def write(self, rel, text):
        with open(os.path.join(self.d, rel), 'w', encoding='utf-8') as file:
            file.write(text)

    def test_file_wins_over_legacy_and_unsung_file_over_schedule(self):
        import browser
        from unittest import mock
        self.write('sundays/2026-11-01.txt', 'date: 2026-11-01\npsalm: 34:1-10,22\nchant: ElveyG-2\nsung: yes\n')
        self.write('sundays/2026-11-08.txt', 'date: 2026-11-08\npsalm: 70\nchant: Farrant-1\n')   # not marked sung
        self.write('legacy/history.csv', 'date,text,verses,chant,note\n2026-10-31,Psalm_147,13-21,Bairstow-1,\n'
                                         '2026-11-01,Psalm_034,1-11,ElveyG-2,\n')
        self.write('schedule/schedule.csv', 'date,service,organist,slot,item\n2026-11-08,Pentecost 24,AYC,Psalm,70 ()\n')
        with mock.patch.object(paths, 'SUNDAYS', os.path.join(self.d, 'sundays')), \
                mock.patch.object(paths, 'LEGACY_HISTORY', os.path.join(self.d, 'legacy', 'history.csv')), \
                mock.patch.object(paths, 'HOME', self.d), \
                mock.patch.object(browser.dt, 'date', mock.Mock(today=lambda: iso_date('2026-11-09'))):
            rows = browser.history()
        self.assertEqual([(row['date'], row['verses'], row['source']) for row in rows],
                         [('2026-10-31', '13-21', 'legacy'), ('2026-11-01', '1-10, 22', 'new')])

    def test_verse_span(self):
        import browser
        self.assertEqual(browser.verse_span([1, 2, 3, 22]), '1-3, 22')
        self.assertEqual(browser.verse_span([5]), '5')


class Summary(unittest.TestCase):
    def test_planned_services_as_text(self):
        """The planner's summary: services from a date on, psalm and chant, hymn titles, and a note."""
        import summary
        folder = tempfile.mkdtemp()
        files = {'2026-12-06.txt': 'date: 2026-12-06\npsalm: 85\nchant: Cross-2\nopening: 76\n',
                 '2026-12-20.txt': 'date: 2026-12-20\npsalm: 23\nchant: Turle-2\norganist: AYC\n'
                                   'opening: 390 Praise to the Lord\nanthem: Song for Athene | Tavener\nnote: Lessons and carols after\n',
                 '2026-12-24-midnight.txt': 'date: 2026-12-24\npsalm: 96\nclosing: 100\n'}
        for n, text in files.items():
            open(os.path.join(folder, n), 'w', encoding='utf-8').write(text)
        old = paths.SUNDAYS, service.schedule
        paths.SUNDAYS, service.schedule = folder, lambda: []
        try:
            text = summary.summary('2026-12-13', today='2026-12-15')
            everything = summary.summary(everything=True, today='2026-12-15')
        finally:
            paths.SUNDAYS, service.schedule = old
            service.all_services(refresh=True)
        self.assertNotIn('December 6', text)
        self.assertIn('December 6', everything)
        self.assertIn('Sunday, December 20, 2026 · Advent 4, Year B', text)
        self.assertIn('Thursday, December 24, 2026 (midnight)', text)
        self.assertRegex(text, r'Psalm: +Psalm 23 \(Turle-2\)')
        self.assertRegex(text, r'Organist: +AYC')
        self.assertRegex(text, r'390\. Praise to the Lord')
        self.assertIn('Song for Athene — Tavener', text)
        self.assertRegex(text, r'Note: +Lessons and carols after')


if __name__ == '__main__':
    unittest.main()
