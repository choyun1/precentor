"""tools/relative.py: LilyPond's relative octave rule, both ways.

The first tests are worked by hand from the rule in LilyPond's Notation Reference ("Relative octave entry").
The cross-checks run python-ly (GPL) as an outside reference only, over every chant file and a set of random
phrases; they are skipped where python-ly isn't installed. CI installs it for them.
"""
import glob, os, random, re, sys, unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import relative   # noqa: E402

try:
    import ly.document, ly.pitch.rel2abs, ly.pitch.abs2rel
except ImportError:
    ly = None


class ByTheRule(unittest.TestCase):
    def test_within_a_fourth(self):
        # from c', f is a fourth up and g a fourth down; b is a second down, so b (below middle C)
        self.assertEqual(relative.to_absolute(r"x = \relative c' { c f c g' b, }"), "x = { c' f' c' g' b }")

    def test_accidentals_dont_count(self):
        # f to b and f to bes are both a fourth up, whatever the tritone
        self.assertEqual(relative.to_absolute(r"x = \relative c' { f b f bes }"), "x = { f' b' f' bes' }")

    def test_chord_and_rests(self):
        # in a chord each note follows the one before; after it, the chord's first note; rests change nothing
        self.assertEqual(relative.to_absolute(r"x = \relative c' { <c e g>2 r4 e }"), "x = { <c' e' g'>2 r4 e' }")

    def test_octave_check_key_markup(self):
        # d=, is put below c by its octave check; the a of \key is not a note (from d, it would pull e down an
        # octave); the words in \markup are not notes
        text = "x = \\relative c'' { c d=, \\key a \\major e \\markup { a b } f }"
        self.assertEqual(relative.to_absolute(text), "x = { c'' d, \\key a \\major e, \\markup { a b } f, }")

    def test_spellings(self):
        self.assertEqual(relative.to_absolute(r"x = \relative c' { aes ees }"), "x = { as es }")  # a is a third below c'

    def test_back_to_relative(self):
        self.assertEqual(relative.to_relative("aes'2 ees'4 c''4"), ("c''", "as2 es4 c'4"))
        self.assertEqual(relative.to_relative("f4 g4"), ("c", "f4 g4"))
        self.assertEqual(relative.to_relative("<c' e' g'>2 c''4"), ("c'", "<c e g>2 c'4"))


@unittest.skipIf(ly is None, 'python-ly is not installed (it is only an outside reference)')
class AgainstPythonLy(unittest.TestCase):
    @staticmethod
    def ly_absolute(text):
        doc = ly.document.Document(text)
        ly.pitch.rel2abs.rel2abs(ly.document.Cursor(doc))
        return doc.plaintext()

    @staticmethod
    def ly_relative(absolute):
        doc = ly.document.Document('{ ' + absolute + ' }')
        ly.pitch.abs2rel.abs2rel(ly.document.Cursor(doc))
        match = re.match(r"^\\relative\s+(\S+)\s*\{(.*)\}\s*$", doc.plaintext().strip(), re.S)
        return match.group(1), match.group(2).strip()

    def test_every_chant_file(self):
        files = glob.glob(os.path.join(ROOT, 'chants', '*.ly')) + glob.glob(os.path.join(ROOT, 'parish', 'chants', '*.ly'))
        self.assertTrue(files)
        for path in files:
            with open(path, encoding='utf-8') as file:
                text = file.read()
            with self.subTest(path=os.path.basename(path)):
                absolute = relative.to_absolute(text)
                self.assertEqual(absolute, self.ly_absolute(text))
                for body in re.findall(r'_notes = \{(.*?)\n\}', absolute, re.S):
                    start, music = relative.to_relative(body)
                    self.assertEqual((start, music.strip()), self.ly_relative(body))

    def test_random_phrases(self):
        rng = random.Random(1909)
        names = sorted(relative.NAMES)
        for _ in range(500):
            items = []
            for _ in range(rng.randint(1, 12)):
                note = lambda: rng.choice(names) + rng.choice(['', "'", "''", ',', "'''"]) + rng.choice(['', '', '!', '?'])
                pick = rng.random()
                if pick < 0.15:
                    items.append('<' + ' '.join(note() for _ in range(rng.randint(2, 4))) + '>' + rng.choice(['2', '4.']))
                elif pick < 0.25:
                    items.append(rng.choice(['r4', 's2', '|', r'\bar "||"', '~']))
                else:
                    items.append(note() + rng.choice(['', '4', '8', '2.']))
            phrase = ' '.join(items)
            start = rng.choice(['c', "c'", "c''", 'g', "a'", 'f,'])
            with self.subTest(phrase=phrase, start=start):
                text = 'x = \\relative ' + start + ' { ' + phrase + ' }'
                self.assertEqual(relative.to_absolute(text), self.ly_absolute(text))
                if any(relative._is_note(word) for word in re.findall(r"[a-z]+[',]*", phrase)):
                    absolute = relative.to_absolute(text)[len('x = { '):-len(' }')]
                    start2, music = relative.to_relative(absolute)
                    self.assertEqual((start2, music.strip()), self.ly_relative(absolute))


if __name__ == '__main__':
    unittest.main()
