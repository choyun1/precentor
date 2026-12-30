"""Editing a chant from Precentor: its notes, voice by voice, its key and time, its credit line,
and its facts in the catalog. The launcher (serve.py) calls these; nothing here runs on its own.

A chant file keeps its layout (the score block, staff setup, and anything unusual); only the parts the
editor shows are replaced: the \\key and \\time in `global`, the composer credit in the \\header, and the
body (and starting pitch) of each `X_notes = \\relative p { … }` voice.
"""
import csv, hashlib, os, re, shutil, sys, tempfile

TOOLS = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, TOOLS)
import paths   # noqa: E402

VOICE_RE = re.compile(r'^(?P<var>\w+_notes)\s*=\s*\\relative\s+(?P<start>\S+)\s*\{', re.M)
KEY_RE = re.compile(r'\\key\s+(?P<tonic>[a-g](?:is|es|s)?)\s*\\(?P<mode>\w+)')
TIME_RE = re.compile(r'\\time\s+(?P<time>\d+/\d+)')
CREDIT_RE = re.compile(r'(composer\s*=\s*\\markup\s*\{[^}]*?\\italic\s*)"(?P<credit>[^"]*)"')
LABELS = {'S_notes': 'Soprano', 'A_notes': 'Alto', 'T_notes': 'Tenor', 'B_notes': 'Bass',
          'Unison_notes': 'Unison', 'descant_notes': 'Descant'}
PREVIEWS = os.path.join(tempfile.gettempdir(), 'precentor-previews')     # pictures of chants being edited


def _body_end(text, open_brace):
    depth = 0
    for j in range(open_brace, len(text)):
        depth += {'{': 1, '}': -1}.get(text[j], 0)
        if depth == 0:
            return j
    raise ValueError('a { without its }')


def template(credit=''):
    """A new double chant, in the layout of the others: four voices of placeholder notes to replace."""
    return TEMPLATE.replace('@CREDIT@', credit.replace('"', "'"))


def parts(text):
    """What the editor shows: {key: {tonic, mode}, time, credit, voices: [{var, label, start, body}]}."""
    key, time, credit = KEY_RE.search(text), TIME_RE.search(text), CREDIT_RE.search(text)
    voices = []
    for match in VOICE_RE.finditer(text):
        end = _body_end(text, match.end() - 1)
        body = text[match.end():end]
        lines = [line.rstrip() for line in body.strip('\n').split('\n')]
        indent = min((len(line) - len(line.lstrip()) for line in lines if line.strip()), default=0)
        voices.append({'var': match.group('var'), 'label': LABELS.get(match.group('var'), match.group('var')),
                       'start': match.group('start'), 'body': '\n'.join(line[indent:] for line in lines)})
    return {'key': {'tonic': key.group('tonic'), 'mode': key.group('mode')} if key else None,
            'time': time.group('time') if time else '', 'credit': credit.group('credit') if credit else '', 'voices': voices}


def apply(text, new):
    """text with the editor's parts put in (new: as parts() gives them)."""
    if new.get('key') and KEY_RE.search(text):
        tonic, mode = new['key']['tonic'], new['key']['mode']
        if not re.fullmatch(r'[a-g](?:is|es|s)?', tonic) or mode not in ('major', 'minor', 'dorian', 'mixolydian',
                                                                          'phrygian', 'lydian', 'aeolian', 'ionian'):
            raise ValueError('a key like aes major, fis minor')
        text = KEY_RE.sub(lambda match: f'\\key {tonic} \\{mode}', text, count=1)
    if new.get('time') and TIME_RE.search(text):
        if not re.fullmatch(r'\d+/\d+', new['time']):
            raise ValueError('a time signature like 2/4')
        text = TIME_RE.sub(lambda match: f"\\time {new['time']}", text, count=1)
    if 'credit' in new and CREDIT_RE.search(text):
        credit = ' '.join(str(new['credit']).split()).replace('"', "'").replace('\\', '')
        text = CREDIT_RE.sub(lambda match: match.group(1) + f'"{credit}"', text, count=1)
    for voice in new.get('voices', []):
        match = next((match for match in VOICE_RE.finditer(text) if match.group('var') == voice['var']), None)
        if not match:
            continue
        if not re.fullmatch(r"[a-g](?:is|es|s)?[',]*", voice.get('start', match.group('start'))):
            raise ValueError(f"{voice['var']}: the starting note is a pitch, like g' or c")
        if voice['body'].count('{') != voice['body'].count('}'):
            raise ValueError(f"{LABELS.get(voice['var'], voice['var'])}: a {{ without its }} (or the other way round)")
        end = _body_end(text, match.end() - 1)
        if not voice['body'].strip():                     # a voice left empty: silent, its bars kept (spacers)
            voice = dict(voice, body=spacers(text[match.end():end - 1]))
        body = '\n'.join('  ' + line if line.strip() else '' for line in voice['body'].strip('\n').split('\n'))
        head = f"{voice['var']} = \\relative {voice.get('start', match.group('start'))} {{"
        text = text[:match.start()] + head + '\n' + body + '\n' + text[end:]
    return text


SOUNDING = re.compile(r"(?<![\\\w])(?:<[^>]*>|[a-g](?:isis|eses|is|es|s)?[',]*|r)(?=[\d.~?!\s|\\]|$)")


def spacers(body):
    """A voice's notes made silent, their lengths and bars kept: 'a2 | <d fis>4 e~ |' -> 's2 | s4 s |'."""
    return re.sub(r'[~?!]', '', SOUNDING.sub('s', body)).strip('\n')


def service_text(text, music):
    """A chant file as one service has it: music is {var: (start, body)} for the voices changed for that service,
    or {var: None} for a voice that doesn't sing there."""
    chant_parts = parts(text)
    for voice in chant_parts['voices']:
        if voice['var'] in music:
            got = music[voice['var']]
            voice['start'], voice['body'] = (voice['start'], '') if got is None else got
    return apply(text, chant_parts)


def check(text):
    """(problems, facts): the voices must agree phrase by phrase; a chant is single (2 phrases), double (4) or quadruple (8)."""
    import chantinfo
    from chantparse import load_chant
    problems = []
    try:
        chant = load_chant(text, is_text=True)
        facts = chantinfo.info(None, text)
    except Exception as error:
        return [f'cannot read the notes: {error}'], None
    secs = {voice: shape for voice, (_, shape) in chant['voices'].items() if voice in LABELS and not voice.startswith('descant')}   # not a pedal
    if not secs:
        problems.append('no voices (S_notes = \\relative … { … })')
    shapes = {voice: shape for voice, shape in secs.items()}
    first = next(iter(shapes.values()), [])
    for voice, shape in shapes.items():
        if shape != first:
            problems.append(f"{LABELS.get(voice, voice)} has {len(shape)} phrases of {', '.join(map(str, shape))} bars; "
                            f"{LABELS.get(next(iter(shapes)), '')} has {len(first)} of {', '.join(map(str, first))}")
    if first and len(first) not in (2, 4, 8):
        problems.append(f'{len(first)} phrases: a single chant has 2 (|| between them), a double 4, a quadruple 8')
    time = re.search(r'\\time\s+(\d+)/(\d+)', text)
    if time and int(time.group(2)):                   # each bar as long as the time signature says
        from fractions import Fraction
        whole = Fraction(int(time.group(1)), int(time.group(2)))
        for voice, (notes, _) in chant['voices'].items():
            bars = {}
            for n in notes:
                head = n[0] if isinstance(n, list) else n
                bars[head.bar] = bars.get(head.bar, 0) + Fraction(head.dur)
            off = [(bar, x) for bar, x in sorted(bars.items()) if x != whole]
            if off:
                bar, x = off[0]
                more = f' (and {len(off) - 1} more)' if len(off) > 1 else ''
                problems.append(f"{LABELS.get(voice, voice)}: bar {bar + 1} is {'too long' if x > whole else 'too short'} "
                                f"for {time.group(1)}/{time.group(2)}{more}")
    return problems, facts


def render(text, shift=0):
    """A picture of the chant as written (or transposed): -> (file name in PREVIEWS, error)."""
    import build, browser
    os.makedirs(PREVIEWS, exist_ok=True)
    name = hashlib.sha1(f'{shift}\n{text}'.encode()).hexdigest()[:16] + '.png'
    out = os.path.join(PREVIEWS, name)
    if os.path.exists(out):
        return name, None
    try:
        chant = build.read_chant('preview', text)
        chant['name'] = 'preview'
        if shift:
            build.transpose(chant, shift)
    except (SystemExit, ValueError) as error:
        return None, str(error)
    ok = browser.draw(build.lilypond_exe(), 'preview', out, chant)
    olds = sorted((os.path.join(PREVIEWS, old) for old in os.listdir(PREVIEWS)), key=os.path.getmtime)
    for old in olds[:-60]:                          # keep the last few dozen
        os.remove(old)
    return (name, None) if ok else (None, 'LilyPond could not draw it: look for a typing slip in the notes')


def catalog_path(name, private=None):
    """The catalog.csv beside the chant's file (for a new one: the parish's if private, else the public one)."""
    existing = paths.chant_file(name)
    if existing:
        return os.path.join(os.path.dirname(existing), 'catalog.csv')
    folder = paths.CHANT_DIRS[-1] if private and len(paths.CHANT_DIRS) > 1 else paths.CHANT_DIRS[0]
    return os.path.join(folder, 'catalog.csv')


def save_details(name, fields, private=None):
    """Write a chant's row in its catalog (made if new). -> the catalog's path."""
    path = catalog_path(name, private)
    rows = []
    if os.path.exists(path):
        with open(path, encoding='utf-8', newline='') as file:
            rows = list(csv.DictReader(file))
    row = next((candidate for candidate in rows if candidate['Chant'] == name), None)
    if row is None:
        row = {column: '' for column in paths.CATALOG_COLUMNS}
        row['Chant'] = name
        rows.append(row)
    for column in paths.CATALOG_COLUMNS[1:]:
        if column in fields:
            row[column] = ' '.join(str(fields[column] or '').split())
    rows.sort(key=lambda row: [(int(part) if part.isdigit() else part.lower()) for part in re.split(r'(\d+)', row['Chant'])])
    with open(path, 'w', encoding='utf-8', newline='') as file:
        writer = csv.DictWriter(file, paths.CATALOG_COLUMNS, extrasaction='ignore')
        writer.writeheader()
        writer.writerows(rows)
    return path


def save_music(name, text, private=None):
    """Write a chant's file (a new one goes beside its catalog). -> its path."""
    problems, _ = check(text)
    path = paths.chant_file(name) or os.path.join(os.path.dirname(catalog_path(name, private)), name + '.ly')
    tmp = path + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as file:
        file.write(text)
    shutil.move(tmp, path)
    return path, problems


TEMPLATE = r'''\version "2.24.1"

\header{
  composer = \markup{\hspace #-33 \italic "@CREDIT@"}
  tagline=#f
}

global = {
  \key c \major
  \time 2/4
}


S_notes = \relative c'' {
  c2 | c4 c | c2 \bar "||"
  c2 | c4 c | c4 c | c2 \bar "||"
  c2 | c4 c | c2 \bar "||"
  c2 | c4 c | c4 c | c2 \bar "||"
}

A_notes = \relative c' {
  e2 | e4 e | e2 \bar "||"
  e2 | e4 e | e4 e | e2 \bar "||"
  e2 | e4 e | e2 \bar "||"
  e2 | e4 e | e4 e | e2 \bar "||"
}

T_notes = \relative c' {
  g2 | g4 g | g2 \bar "||"
  g2 | g4 g | g4 g | g2 \bar "||"
  g2 | g4 g | g2 \bar "||"
  g2 | g4 g | g4 g | g2 \bar "||"
}

B_notes = \relative c {
  c2 | c4 c | c2 \bar "||"
  c2 | c4 c | c4 c | c2 \bar "||"
  c2 | c4 c | c2 \bar "||"
  c2 | c4 c | c4 c | c2 \bar "||"
}

% Use markup to center the chant on the page
\markup {
  \fill-line {
    \score {  % centered
      <<
        \new ChoirStaff <<
          \new Staff <<
            \global
            \clef "treble"
            \new Voice = "Soprano" <<
              \voiceOne \S_notes
            >>
            \new Voice = "Alto" <<
              \voiceTwo \A_notes
            >>
          >>
          \new Staff <<
            \global
            \clef "bass"
            \new Voice = "Tenor" <<
              \voiceOne \T_notes
            >>
            \new Voice = "Bass" <<
              \voiceTwo \B_notes
            >>
          >>
        >>
      >>

      \layout {
        \context {
          \Staff
          \remove "Time_signature_engraver"
        }
      }
    }  % End score
  }
}  % End markup
'''
