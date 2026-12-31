#!/usr/bin/env python3
"""Build a Sunday's psalm: the choir PDF and the numbered images for the parish administrator.

    python tools/build.py parish/sundays/2024-03-03.txt     # PDF + images
    python tools/build.py parish/sundays/2024-03-03.txt --pdf-only
    python tools/build.py parish/sundays/2024-03-03.txt --check     # only run the checks

A Sunday file looks like this (one item per line; # starts a comment):

    date:    2024-03-03
    service: Eucharist                # Eucharist (default) | Office | Evensong
    psalm:   19                       # or 19:1-6, 72:1-7,18-19, 89 Part 1, 89:20-37, 119 Aleph, Canticle 16
    chant:   Wesley-2                 # the chant the psalm starts with
    chant:   Smart-1 from 7           # change chant at verse 7
    chant:   Wesley-2 from 13
    chant:   Turle-2 down 2           # transposed: up or down so many semitones (here D minor to C minor)
    verse:   7  And let them | know that this | is your | hand, *       # this Sunday's pointing of a verse,
                that | you, O | Lord, have | done it.                  # the text's own left as it is
    tone:    VIIa                     # instead of chant: a Gregorian psalm tone (Liber Usualis), e.g. VIIa, 1D2, 8G, per
    gloria:  no                       # default: yes for Office/Evensong, no otherwise
    reprint: yes                      # reprint the chant at the top of a page (default yes)
    choir:   no                       # no choir this week: the psalm is said, so nothing to build
    no music: yes                     # no music at all this Sunday (N/A): no choir, no organist, nothing to build
    sung:    yes                      # confirmed as sung: only then does it count in the history

Several psalm: lines may follow one another; chant: lines belong to the psalm above them, and a
psalm with no chant: line of its own continues with the previous chant.

Outputs go to output/<file name>/: psalm_<file name>.pdf, .ly (editable), admin/NN_*.jpg.
Two services on one day: name the files e.g. 2026-12-24-early.txt and 2026-12-24-midnight.txt.
"""
import argparse, os, re, shutil, subprocess, sys, tempfile

TOOLS = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(TOOLS)
sys.path.insert(0, TOOLS)
import pointed, emit, tones, paths, pitch                   # noqa: E402

PINNED_LILYPOND = '2.26.0'
LY_VERSION = '2.24.0'          # syntax level of the generated files; compiles on 2.24 and later
STYLE = os.path.join(ROOT, 'style', 'psalm-style.ily')


# ================================================================== input
def parse_sunday(path):
    import service
    sunday = {'date': None, 'service': 'Eucharist', 'gloria': None, 'reprint': True, 'sung': False, 'choir': True,
         'no_music': False, 'items': [], 'music': [], 'chant_music': {}}
    verse = None                                   # a verse: line, collecting its indented lines
    for raw in paths.read(path).splitlines():
        line = raw.split('#', 1)[0].strip()
        if not line:
            continue
        if verse is not None and raw[:1] in ' \t':
            verse.append(line)
            continue
        if verse is not None:
            _pointing(sunday, verse, path)
            verse = None
        key, _, val = line.partition(':')
        key, val = key.strip().lower(), val.strip()
        if key == 'date':
            sunday['date'] = val
        elif key == 'service':
            sunday['service'] = val
        elif key == 'gloria':
            sunday['gloria'] = val.lower() in ('yes', 'y', 'true', 'on')
        elif key == 'reprint':
            sunday['reprint'] = val.lower() in ('yes', 'y', 'true', 'on')
        elif key == 'sung':
            sunday['sung'] = val.lower() in ('yes', 'y', 'true', 'on')
        elif key == 'choir':
            sunday['choir'] = val.lower() not in ('no', 'n', 'false', 'off', 'none')
        elif key == 'no music':
            sunday['no_music'] = val.lower() in ('yes', 'y', 'true', 'on')
        elif key == 'psalm':
            sunday['items'].append({'spec': val, 'chants': []})
        elif key == 'intonation':
            # a psalm tone's intonation on every verse ("every verse") or on the first only ("first verse", the usual)
            if not sunday['items']:
                raise SystemExit(f'{path}: an intonation: line must come after a psalm: line')
            sunday['items'][-1]['intonation'] = 'every' if val.lower().startswith(('every', 'all', 'yes')) else 'first'
        elif key == 'optional':
            # the psalm above: sing its optional (bracketed) verses or not, whatever parish.txt says
            if not sunday['items']:
                raise SystemExit(f'{path}: an optional: line must come after a psalm: line')
            sunday['items'][-1]['optional'] = val.lower() in ('yes', 'y', 'true', 'on', 'sing', 'include')
        elif key in ('dagger', 'daggers'):
            # this Sunday's second-half repeats for the psalm above, replacing the ones marked in the text
            if not sunday['items']:
                raise SystemExit(f'{path}: a {key}: line must come after a psalm: line')
            value = val.lower().strip()
            try:
                sunday['items'][-1]['daggers'] = set() if value in ('none', 'no', '-', '') else \
                    {int(x) for x in re.split(r'[\s,]+', value.replace('†', '').replace('v.', '')) if x}
            except ValueError:
                raise SystemExit(f'{path}: cannot read {key} line {val!r} (verse numbers, e.g. "daggers: 7, 15", or "none")')
        elif key == 'verse':
            if not sunday['items']:
                raise SystemExit(f'{path}: a verse: line must come after a psalm: line')
            verse = [val]
        elif key in ('chant', 'tone'):
            if not sunday['items']:
                raise SystemExit(f'{path}: a {key}: line must come after a psalm: line')
            match = re.match(r'^(.+?)(?:\s+from\s+(\d+))?$', val)
            if not match or re.match(r'^from\s+\d+$', val):
                raise SystemExit(f'{path}: cannot read {key} line {val!r}')
            name = match.group(1).strip()
            if key == 'tone':
                name = 'tone:' + name.replace(' ', '')
            else:
                name = paths.canonical(name)            # 'Turle-5' (a copy of Turle-2) -> 'Turle-2 down 2'
            sunday['items'][-1]['chants'].append((name, int(match.group(2)) if match.group(2) else None))
        elif key == 'music':
            # a voice of the chant above as this service has it: "music: A_notes c' d2 | …", or "music: T_notes silent"
            chants = sunday['items'][-1]['chants'] if sunday['items'] else []
            if not chants or is_tone(chants[-1][0]):
                raise SystemExit(f'{path}: a music: line must come after a chant: line')
            music_match = re.match(r"^([STAB]_notes|Unison_notes|Descant_notes)\s+(silent|[a-g](?:is|es|s)?[',]*\s+(.+))$", val)
            if not music_match:
                raise SystemExit(f'{path}: cannot read the music: line {val!r} (a voice, its first pitch, its notes; '
                                 'or a voice and "silent")')
            base = paths.split_chant(chants[-1][0])[0]
            got = None if music_match.group(2) == 'silent' else (music_match.group(2).split()[0], music_match.group(3).replace('\\bar "||" ', '\\bar "||"\n'))
            sunday['chant_music'].setdefault(base, {})[music_match.group(1)] = got
        elif key in service.KEYS:
            sunday['music'].append((key, val))         # the rest of the service
        else:
            raise SystemExit(f'{path}: unknown line {line!r}')
    if verse is not None:
        _pointing(sunday, verse, path)
    if sunday['no_music']:
        sunday['choir'] = False                     # with no music the psalm, if there is one, is said
    if sunday['gloria'] is None:
        sunday['gloria'] = sunday['service'].lower() in ('office', 'evensong', 'morning prayer', 'evening prayer')
    if not sunday['date']:
        stem = os.path.splitext(os.path.basename(path))[0]
        sunday['date'] = stem if re.match(r'^\d{4}-\d\d-\d\d', stem) else ''     # a psalm on its own may have no date
    return sunday


def _pointing(sunday, lines, path):
    """A verse: line and the indented lines after it -> this Sunday's pointing of that verse, for the psalm above."""
    try:
        verses = pointed.parse('x\n' + '\n'.join([lines[0]] + ['    ' + line for line in lines[1:]]))['verses']
    except ValueError as error:
        raise SystemExit(f'{path}: cannot read the verse: line {lines[0]!r} ({error})')
    if len(verses) != 1:
        raise SystemExit(f'{path}: a verse: line holds one verse, its number first: {lines[0]!r}')
    sunday['items'][-1].setdefault('pointing', {})[verses[0]['n']] = verses[0]


def verse_list(numbers):
    """[1,2,3,7,8] -> '1–3, 7–8'"""
    out, i = [], 0
    while i < len(numbers):
        j = i
        while j + 1 < len(numbers) and numbers[j + 1] == numbers[j] + 1:
            j += 1
        out.append(str(numbers[i]) if i == j else f'{numbers[i]}–{numbers[j]}')
        i = j + 1
    return ', '.join(out)


def optional_default():
    """parish.txt "optional_verses: leave out" (or "sing"): what to do with verses the lectionary prints in brackets."""
    import lectionary
    return not lectionary.PARISH.get('optional_verses', 'sing').strip().lower().startswith(('leave', 'omit', 'no', 'skip'))


def parse_verses(txt, optional=True):
    """'1-7,18-19' / '1-8,(19-22)' / '1-12,21c' -> sorted verse numbers. Verses in brackets are optional:
    left out when optional is False."""
    out = set()
    for part in re.split(r'\s*,\s*', txt.strip()):
        if not optional and part.strip().startswith('(') and part.strip().endswith(')'):
            continue
        part = part.strip('() ')
        match = re.match(r'^(\d+)[a-d]?(?:\s*-\s*(\d+)[a-d]?)?$', part)
        if not match:
            raise SystemExit(f'cannot read verses {txt!r}')
        low = int(match.group(1)); high = int(match.group(2) or low)
        out.update(range(low, high + 1))
    return sorted(out)


def optional_verses(spec):
    """The verses a psalm line marks as optional: '34:1-8,(19-22)' -> [19, 20, 21, 22]."""
    match = re.match(r'^.*?:\s*([\d,\-()a-d\s]+)$', spec.strip())
    if not match:
        return []
    return sorted(set(parse_verses(match.group(1))) - set(parse_verses(match.group(1), optional=False)))


def resolve(spec, optional=True):
    """A psalm line -> list of (path, verse numbers or None for all).

    '19'  '19:1-6'  '72:1-7,18-19'  '34:1-8,(19-22)'  '147:1-12,21c'  '89 Part 1'  '89:20-37'
    '119 Aleph'  '119:9-16'  'Canticle 16'.  A psalm printed in parts or sections needs either
    the part's name or verse numbers; verses are then taken from whichever files hold them.
    Two psalms sung as one, as the lectionary prints them: '42 and 43'."""
    spec = spec.strip()
    if re.search(r'\s+and\s+', spec, re.I):
        return [seg for part in re.split(r'\s+and\s+', spec, flags=re.I) for seg in resolve(part, optional)]
    match = re.match(r'^(.*?)(?:\s*:\s*([\d,\-()a-d\s]+))?$', spec)
    name, vtxt = match.group(1).strip(), match.group(2)
    verses = parse_verses(vtxt, optional) if vtxt else None
    if re.match(r'^(?i:canticle)\s+\d+$', name):
        files = ['Canticle_%d' % int(name.split()[1])]
    else:
        name_match = re.match(r'^(?:(?i:psalm)\s+)?(\d+)(?:\s*:?\s*(?i:part)\s+(\w+)|\s+([A-Za-z]+))?$', name)
        if not name_match:
            raise SystemExit(f'cannot read psalm {spec!r}')
        n, part, sec = name_match.groups()
        base = 'Psalm_%03d' % int(n)
        if part:
            roman = {'I': '1', 'II': '2', 'III': '3', 'IV': '4'}             # 89 Part I is 89 Part 1
            files = [base + '_Part_' + roman.get(part.upper(), part.upper())]
        elif sec:
            files = [base + '_V_' + sec.capitalize()]
        elif paths.text_file(base):
            files = [base]
        else:
            files = [n for n in paths.text_names() if n.startswith(base + '_')]
            if not files:
                raise SystemExit(f'no text file for {spec!r}')
            if verses is None:
                kinds = [file_name.split('_', 2)[2] for file_name in files]                 # Part_1, Part_2 / V_Aleph, V_Beth…
                names = [kind.replace('V_', '').replace('_', ' ') for kind in kinds]
                example = f'{int(n)} {names[0]}' if kinds[0].startswith('V_') else f'{int(n)} Part 1'
                raise SystemExit(f'Psalm {int(n)} is printed in parts ({", ".join(names)}): '
                                 f'give the part or the verses, e.g. "{example}" or "{int(n)}:1-8"')
    out = []
    for file in files:
        path = paths.text_file(file) or os.path.join(paths.TEXT_DIRS[0], file + '.txt')
        if not os.path.exists(path):
            raise SystemExit(f'no text file texts/{file}.txt for {spec!r}' +
                             (' (the canticles are numbered 1-21, as in the BCP)' if file.startswith('Canticle') else ''))
        if verses is None:
            out.append((path, None))
            continue
        nums = {verse['n'] for verse in pointed.load(path)['verses']}
        take = [verse for verse in verses if verse in nums]
        if take:
            out.append((path, take))
    if verses is not None:
        found = {verse for _, verse_list in out for verse in verse_list}
        missing = [verse for verse in verses if verse not in found]
        if missing:
            raise SystemExit(f'{spec!r}: no verse {", ".join(map(str, missing))} in the text files')
    order = lambda pair: min(pair[1]) if pair[1] else 0
    return sorted(out, key=order)


def text_file(spec):
    """Backward-compatible: the first file a psalm line refers to."""
    return resolve(spec)[0][0], None, None


# ================================================================== chants
def chant_path(name):
    path = paths.chant_file(name)
    if not path:
        raise SystemExit(f'no chant file {name}.ly (looked in chants/ and parish/chants/)')
    return path


def _brace_block(text, start):
    depth = 0
    for j in range(start, len(text)):
        if text[j] == '{':
            depth += 1
        elif text[j] == '}':
            depth -= 1
            if depth == 0:
                return j + 1
    raise ValueError('unbalanced braces')


def read_chant(name, src=None):
    """A chant's file, taken apart for the PDF (src: the file's text, when it isn't saved yet)."""
    src = src if src is not None else paths.read(chant_path(name))
    info = {'name': name}
    header = re.search(r'\\header\s*\{', src)
    credit = []
    if header:
        hdr = src[header.start():_brace_block(src, header.end() - 1)]
        credit = re.findall(r'\\italic\s*"([^"]*)"', hdr)
        src = src[:header.start()] + src[header.start() + len(hdr):]
    info['credit'] = credit
    src = re.sub(r'\\version\s*"[^"]*"', '', src)
    for paper in list(re.finditer(r'\\paper\s*\{', src))[::-1]:
        src = src[:paper.start()] + src[_brace_block(src, paper.end() - 1):]
    blocks = []
    for markup in re.finditer(r'^\\markup\s*\{', src, re.M):
        blocks.append((markup.start(), _brace_block(src, markup.end() - 1)))
    main = [block for block in blocks if re.search(r'\\score\s*\{', src[block[0]:block[1]])]
    if not main:
        raise SystemExit(f'chants/{name}.ly: no \\markup block holding the score')
    block_start, block_end = main[0]
    defs = src[:block_start]
    for start, end in sorted((blk for blk in blocks if blk[0] < block_start), reverse=True):
        defs = defs[:start] + defs[end:]
    info['defs'] = defs.strip()
    info['score'] = src[block_start:block_end].strip()
    # small print before or after the score ("DESCANT", "Pedal held throughout") travels with it
    info['before'] = [src[x:y].strip() for x, y in blocks if x < block_start]
    info['after'] = [src[x:y].strip() for x, y in blocks if x > block_start]
    key_match = re.search(r'\\key\s+([a-g])((?:is|es|s)*)\s*\\(major|minor)', src)
    if key_match:
        info['tonic'] = key_match.group(1) + key_match.group(2)
        pitch_class = pitch.semitones(key_match.group(1) + key_match.group(2))
        info['key'] = (pitch_class % 12, key_match.group(3), key_match.group(1).upper() + key_match.group(2).replace('is', '♯').replace('es', '♭').replace('s', '♭'))
    soprano = re.search(r'S_notes\s*=.*?\{(.*?)\n\}', src, re.S) or re.search(r'Unison_notes\s*=.*?\{(.*?)\n\}', src, re.S)
    phrases = soprano.group(1).count('\\bar "||"') if soprano else 0
    info['double'] = phrases >= 4      # a double or a quadruple
    info['quad'] = phrases >= 8
    return info


def is_tone(name):
    return name.startswith('tone:')


def load_music(name, music=None):
    """A chant file (perhaps transposed: 'Turle-2 down 2'), or a psalm tone given as tone:VIIa. music: the voices
    one service changes ({var: (start, notes) or None for silent}, from its music: lines)."""
    if is_tone(name):
        tone = tones.tone(name[5:])
        return {'name': name, 'tone': tone, 'double': False, 'credit': [tone['label']], 'key': None}
    base, shift = paths.split_chant(name)
    if music:
        import chantedit
        try:
            info = read_chant(base, chantedit.service_text(paths.read(chant_path(base)), music))
        except ValueError as error:
            raise SystemExit(f'{base}: the music changed for this service: {error}')
    else:
        info = read_chant(base)
    if shift:
        transpose(info, shift)
    catalog_key(info, base, shift)
    info['name'] = name
    return info


def catalog_key(info, base, shift):
    """The key the catalog gives (Key, Mode: it may say G Mixolydian where the file's signature says C major) wins
    for what the checks report, moved by the transposition; the file's own key still drives the \\transpose."""
    row = next((candidate for candidate in paths.catalog() if candidate['Chant'] == base), None)
    match = re.match(r'^([A-G])([#b♯♭]?)$', (row or {}).get('Key', '').strip())
    if not match or not row.get('Mode', '').strip():
        return
    mode = row['Mode'].strip().lower()
    mode = {'mix': 'mixolydian', 'dor': 'dorian', 'phr': 'phrygian', 'lyd': 'lydian', 'aeo': 'aeolian'}.get(mode[:3], mode)
    pitch_class = (pitch.catalog_semitones(match.group(1), match.group(2)) + shift) % 12
    spelled = SPELL['minor' if mode in ('minor', 'aeolian', 'dorian', 'phrygian') else 'major'][pitch_class]
    info['key'] = (pitch_class, mode, spelled[0].upper() + spelled[1:].replace('is', '♯').replace('es', '♭'))


# the usual spelling of each key's tonic, by semitone above C (Dutch names, as LilyPond writes them)
SPELL = {'major': ['c', 'des', 'd', 'ees', 'e', 'f', 'fis', 'g', 'aes', 'a', 'bes', 'b'],
         'minor': ['c', 'cis', 'd', 'ees', 'e', 'f', 'fis', 'g', 'gis', 'a', 'bes', 'b']}


def transpose(info, shift):
    """Move a chant up (+) or down (-) so many semitones: the score is wrapped in \\transpose, from its tonic
    to the new key's tonic spelled the usual way (D minor down 2 is C minor, not B♯ minor)."""
    if 'tonic' not in info or 'key' not in info:
        raise SystemExit(f"chant {info['name']}: no \\key in its file, so it can't be transposed")
    src = info['tonic']
    mode = info['key'][1]
    want = pitch.midi(src) + shift
    target = SPELL[mode][want % 12]
    octave = (want - pitch.midi(target)) // 12
    target += ("'" * octave) if octave > 0 else ("," * -octave)
    info['score'] = re.sub(r'\\score\s*\{', lambda match: match.group(0) + f' \\transpose {src} {target}', info['score'], count=1)
    letter = target.rstrip("',")
    info['key'] = (want % 12, mode, letter[0].upper() + letter[1:].replace('is', '♯').replace('es', '♭'))
    info['shift'] = shift


def prefixed(info, tag):
    """Chant definitions and score with every variable renamed so several chants can share one file."""
    names = re.findall(r'^([A-Za-z_]+)\s*=', info['defs'], re.M)
    defs, score = info['defs'], info['score']
    for n in sorted(set(names), key=len, reverse=True):
        new = tag + n.replace('_', '')
        defs = re.sub(r'^%s(\s*=)' % n, new + r'\1', defs, flags=re.M)
        defs = re.sub(r'\\%s\b' % n, '\\\\' + new, defs)
        score = re.sub(r'\\%s\b' % n, '\\\\' + new, score)
    return defs, score


def key_relation(first, second):
    if not first or not second:
        return 'key unknown'
    (first_pitch, first_mode, _), (second_pitch, second_mode, _) = first, second
    interval = (second_pitch - first_pitch) % 12
    if interval == 0 and first_mode == second_mode:
        return 'same key'
    if interval == 0:
        return 'parallel %s' % second_mode
    if (first_mode, second_mode, interval) in (('minor', 'major', 3), ('major', 'minor', 9)):
        return 'relative %s' % second_mode
    if interval == 7:
        return 'up a fifth (dominant)'
    if interval == 5:
        return 'up a fourth (subdominant)'
    names = {1: 'up a semitone', 2: 'up a tone', 3: 'up a minor third', 4: 'up a major third',
             6: 'up a tritone', 8: 'down a major third', 9: 'down a minor third', 10: 'down a tone', 11: 'down a semitone'}
    return names.get(interval, '%d semitones up' % interval) + ('' if first_mode == second_mode else f', {first_mode} to {second_mode}')


def key_name(key):
    return '%s %s' % (key[2], key[1]) if key else '?'


# ================================================================== plan
def intone_every(item):
    """Is a psalm tone's intonation sung on every verse? Only when the Sunday file says so: verse 1 otherwise."""
    return item.get('intonation') == 'every'


def plan(sunday):
    """-> list of psalms (one per text file), each dict(id, doc, spec, sections=[dict(chant, verses=[...])])"""
    psalms, current = [], None
    for item in sunday['items']:
        segs = []
        for path, take in resolve(item['spec'], item.get('optional', optional_default())):
            doc = pointed.load(path)
            verses = [verse for verse in doc['verses'] if take is None or verse['n'] in take]
            if item.get('pointing'):                      # this Sunday's pointing of some verses
                verses = [item['pointing'].get(verse['n'], verse) for verse in verses]
            if 'daggers' in item:                        # this Sunday's own † placement
                verses = [dict(verse, dagger=verse['n'] in item['daggers']) for verse in verses]
            segs.append((path, doc, verses))
        allv = [verse for _, _, segment_verses in segs for verse in segment_verses]
        if not allv:
            raise SystemExit(f'no verses {item["spec"]}')
        changes = item['chants'] or [(current, None)]
        if changes[0][0] is None:
            raise SystemExit(f'psalm {item["spec"]}: no chant given')
        starts = []
        for i, (name, frm) in enumerate(changes):
            if i == 0 and frm is not None and frm > allv[0]['n']:      # the verses before carry on the chant before
                if current is None:
                    raise SystemExit(f'psalm {item["spec"]}: chant {name} starts at verse {frm}: '
                                     f'give a chant for the verses before it')
                starts.append((allv[0]['n'], current))
            frm = allv[0]['n'] if (frm is None and i == 0) else frm
            if frm is None:
                raise SystemExit(f'chant {name}: say "from <verse>" for every chant after the first')
            starts.append((frm, name))
        if any(after[0] <= here[0] for here, after in zip(starts, starts[1:])):
            raise SystemExit(f'psalm {item["spec"]}: each "from" verse must come after the one before '
                             f'({", ".join(str(start) for start, _ in starts)})')
        for path, doc, verses in segs:
            sections = []
            for i, (frm, name) in enumerate(starts):
                stop = starts[i + 1][0] if i + 1 < len(starts) else 10 ** 6
                # a section that started in an earlier file carries on into this one
                section_verses = [verse for verse in verses if frm <= verse['n'] < stop]
                if section_verses:
                    sections.append({'chant': name, 'verses': section_verses})
            psalms.append({'id': os.path.basename(path)[:-4], 'doc': doc, 'spec': item['spec'], 'sections': sections,
                           'every': intone_every(item)})
        current = starts[-1][1]
    # a text whose file says "% no Gloria Patri" (the Te Deum, the Benedicite…) ends without it
    if psalms and any(comment.lower().startswith('no gloria patri') for comment in psalms[-1]['doc'].get('comments', [])):
        sunday['gloria'] = False
    return psalms


GLORIA = paths.text_file('Gloria') or os.path.join(ROOT, 'texts', 'Gloria.txt')


def checks(sunday, psalms, chants):
    """Human-readable report: chant halves, daggers, key changes."""
    out, prev = [], None
    for item in sunday['items']:
        opt = optional_verses(item['spec'])
        if opt:
            sing = item.get('optional', optional_default())
            out.append(f"Psalm {item['spec']}: optional vv. {verse_list(opt)} " +
                       ('sung' if sing else 'left out') + f" (optional: {'no' if sing else 'yes'} under the psalm to change)")
    import chantedit
    names = {'S_notes': 'soprano', 'A_notes': 'alto', 'T_notes': 'tenor', 'B_notes': 'bass', 'Unison_notes': 'unison',
             'Descant_notes': 'descant'}
    for base, music in sunday['chant_music'].items():   # a chant's music as this service has it
        what = ', '.join(names.get(pointing, pointing) + (' silent' if got is None else '') for pointing, got in music.items())
        out.append(f'{base}: music changed for this service ({what}); the chant itself is unchanged')
        for problem in chantedit.check(chantedit.service_text(paths.read(chant_path(base)), music))[0]:
            out.append(f'  ! {base} as changed: {problem}')
    import check_texts
    for psalm in psalms:                              # this Sunday's own pointing: still one * and the BCP's words?
        item = next((i for i in sunday['items'] if i['spec'] == psalm['spec']), {})
        mine = {n: pointing for n, pointing in (item.get('pointing') or {}).items() if any(x['n'] == n for x in psalm['doc']['verses'])}
        for n, verse in sorted(mine.items()):
            probs = check_texts.verse_problems(psalm['id'] + '.txt', verse)
            out.append(f"{psalm['doc']['title']} v. {n}: this Sunday's pointing" + (' ⚠ ' + '; '.join(probs) if probs else ''))
    for psalm in psalms:
        for sec in psalm['sections']:
            chant = chants[sec['chant']]
            verses = sec['verses']
            rng = ('vv. ' if len(verses) > 1 else 'v. ') + verse_list([pointing['n'] for pointing in verses])
            if chant.get('tone'):
                out.append(f"{psalm['doc']['title']} {rng}: {chant['tone']['label']} (plainchant)")
                prev = sec['chant']
                continue
            kind = 'quadruple' if chant.get('quad') else 'double' if chant['double'] else 'single'
            line = f"{psalm['doc']['title']} {rng}: {sec['chant']} ({key_name(chant.get('key'))}, {kind})"
            if prev is not None and prev != sec['chant'] and not is_tone(prev):
                line += f" — from {prev}: {key_relation(chants[prev].get('key'), chant.get('key'))}"
            out.append(line)
            if chant.get('quad'):              # four verses to the chant; a psalm may end partway (the book says where)
                if any(pointing['dagger'] for pointing in verses):
                    out.append('   ⚠ † verses in a quadruple chant section (they will be sung as ordinary verses)')
                left = len(verses) % 4
                out.append(f'   ✓ verses fit the quadruple chant' if not left else
                           f'   ⚠ ends after verse {left} of the quadruple chant ({len(verses)} verses)')
            elif chant['double']:
                half, problems = 1, []
                for verse in verses:
                    if verse['dagger']:
                        if half != 1:
                            problems.append(f"† at v. {verse['n']} falls on the second half")
                        continue          # † verse repeats the second half; the next verse starts the chant again
                    half = 2 if half == 1 else 1
                if half != 1:
                    problems.append('ends in the middle of the chant (odd number of verses)')
                out += ['   ⚠ ' + warning for warning in problems] or ['   ✓ verses fit the double chant']
            else:
                if any(pointing['dagger'] for pointing in verses):
                    out.append('   ⚠ † verses in a single chant section (they will be sung as ordinary verses)')
            prev = sec['chant']
    out.append('Gloria Patri: ' + ('yes' if sunday['gloria'] else 'no') + f" (service: {sunday['service']})")
    return out


# ================================================================== LilyPond
def installed_lilyponds():
    """LilyPond where it's usually unpacked or installed, when it isn't on the PATH (Windows and macOS have no
    installer that puts it there)."""
    import glob
    home = os.path.expanduser('~')
    pats = [os.path.join(folder, 'lilypond*', 'bin', 'lilypond.exe') for folder in
            (os.environ.get('ProgramFiles', r'C:\Program Files'), os.environ.get('ProgramFiles(x86)', r'C:\Program Files (x86)'),
             os.environ.get('LOCALAPPDATA', ''), home, os.path.join(home, 'Downloads'), os.path.join(home, 'Documents'), 'C:\\')
            if folder] + ['/Applications/LilyPond.app/Contents/Resources/bin/lilypond', '/Applications/lilypond*/bin/lilypond',
                     os.path.join(home, 'lilypond*', 'bin', 'lilypond'), '/opt/homebrew/bin/lilypond', '/usr/local/bin/lilypond']
    found = [path for pat in pats for path in glob.glob(pat) if os.path.isfile(path)]
    return sorted(found, reverse=True)                  # lilypond-2.26.0 before lilypond-2.24.4


def lilypond_exe():
    for cand in (os.environ.get('LILYPOND'), shutil.which('lilypond'), *installed_lilyponds()):
        if cand:
            return cand
    try:
        import lilypond            # pip package "lilypond"
        return str(lilypond.executable())
    except Exception:
        raise SystemExit('LilyPond not found. Install it from https://lilypond.org/download.html (on Windows, unzip it '
                         'into Program Files, your home folder, or Downloads, where Precentor looks for it), or set '
                         'LILYPOND to the program\'s path, or run: python -m pip install lilypond')


def lilypond_version(exe):
    out = subprocess.run([exe, '--version'], capture_output=True, text=True).stdout
    match = re.search(r'LilyPond (\d+\.\d+\.\d+)', out)
    return match.group(1) if match else '?'


def run_lilypond(exe, ly, outbase, *opts):
    result = subprocess.run([exe, '-dno-point-and-click', *opts, '-o', outbase, ly], capture_output=True, text=True)
    if result.returncode != 0:
        sys.stderr.write(result.stderr)
        raise SystemExit(f'LilyPond failed on {ly}')
    warn = [line for line in result.stderr.splitlines() if 'warning' in line.lower()]
    for warning in warn:
        print('  LilyPond: ' + warning)


def header(outdir, paper_extra=''):
    # LilyPond finds an include from where the file really is, so the path runs between the real folders: through a
    # parish/ that is a link to the parish's clone elsewhere, a path counted from parish/output/... would miss
    inc = os.path.relpath(os.path.realpath(STYLE), os.path.realpath(outdir)).replace(os.sep, '/')
    return [f'\\version "{LY_VERSION}"', f'\\include "{inc}"', '',
            '\\paper {', '  top-margin = 0.5\\in', '  bottom-margin = 0.5\\in',
            '  print-page-number = ##f', paper_extra, '}', '\\header { tagline = ##f }', '']


ONE_LINE = '\\context { \\Score \\override NonMusicalPaperColumn.line-break-permission = ##f }'


def one_line(score):
    """A chant's score kept on one system: no line break at any bar line, so a single or double chant is
    squeezed to fit the page width rather than spilling onto a second line (a \\break in the file still wins)."""
    match = re.search(r'\\score\s*\{', score)
    if not match:
        return score
    end = _brace_block(score, match.end() - 1)
    layout = re.compile(r'\\layout\s*\{').search(score, match.end(), end)
    if layout:
        return score[:layout.end()] + '\n' + ONE_LINE + score[layout.end():]
    close = end - 1                       # the score's own closing brace
    return score[:close] + '\\layout { ' + ONE_LINE + ' }\n' + score[close:]


def chant_markup(chant, score):
    """Composer credit (right-aligned) and the chant, as one block so they never part at a page break."""
    if not chant.get('quad'):              # a quadruple chant may take two lines (its file says where with \break)
        score = one_line(score)
    inner = re.sub(r'^\\markup\s*\{', '', score.strip())
    inner = inner[:inner.rstrip().rfind('}')]
    credit = ''
    if chant['credit']:
        parts = ' \\hspace #3 '.join('\\italic %s' % emit.lystr(credit_line) for credit_line in chant['credit'])
        credit = '\\fill-line { \\null \\line { %s } }\n' % parts
    def body(markup):
        text = re.sub(r'^\\markup\s*\{', '', markup.strip())
        return text[:text.rstrip().rfind('}')].strip()
    before = ''.join(body(markup) + '\n' for markup in chant.get('before', []))
    after = ''.join('\n' + body(markup) for markup in chant.get('after', []))
    return '\\markup \\column {\n' + credit + before + inner.strip() + after + '\n}'


def music_markup(chant, tag):
    """The block printed above a section: a chant (with its credit) or a psalm tone."""
    if chant.get('tone'):
        tone = chant['tone']
        score = tones.score_ly(tones.formula_score(tone), clef=tone['clef'])
        return ('\\markup \\column {\n\\fill-line { \\null \\line { \\italic %s } }\n'
                '\\fill-line { %s }\n}' % (emit.lystr(tone['label']), score))
    return chant_markup(chant, prefixed(chant, tag)[1])


def tone_verse_notated(pointed, tone):
    """First verse of a tone section, every syllable under its note."""
    music, lyr = tones.verse_score(pointed, tone)
    score = tones.score_ly(music, lyr, stanza=f"{pointed['n']}.", clef=tone['clef']).replace('indent = 0', 'indent = 0 ragged-right = ##t')
    return '\\markup \\column {\n%s\n}' % score


def gloria_verses():
    """Gloria Patri verses, unnumbered (sung to the whole chant, single or double)."""
    if not os.path.exists(GLORIA):
        return []
    doc = pointed.load(GLORIA)
    return [dict(verse, n='', dagger=False) for verse in doc['verses']]


KEEP = '\\noPageBreak'


def choir_ly(sunday, psalms, chants, tags, outdir, reprints=frozenset()):
    """reprints: set of (psalm index, verse number) before which the current chant is printed again.
    No page break comes between a chant, the title, and the first two verses under it, nor before a psalm's last
    verse (or the Gloria Patri after it), so no verse is left alone at the foot or the top of a page."""
    lines = header(outdir)
    for name, tag in tags.items():
        lines += ['% ---- chant ' + name, prefixed(chants[name], tag)[0], '']
    prev = (None, None)
    last = None
    for psalm_index, psalm in enumerate(psalms):
        final = psalm['sections'][-1]['verses'][-1]
        for section_index, sec in enumerate(psalm['sections']):
            chant = chants[sec['chant']]
            head = music_markup(chant, tags.get(sec['chant']))
            lines.append(f'% ==== {psalm["doc"]["title"]}: {sec["chant"]} from verse {sec["verses"][0]["n"]}')
            # the same chant carrying on into the next section of one psalm line (119:1-16) is not printed again
            cont = section_index == 0 and prev == (psalm['spec'], sec['chant'])
            if not cont:
                lines += [head, KEEP]
            prev = (psalm['spec'], sec['chant'])
            last = chant
            if section_index == 0:
                lines += [emit.title_markup(psalm['doc']), KEEP]
            for verse_index, verse in enumerate(sec['verses']):
                if verse_index > 0 and (psalm_index, verse['n']) in reprints:
                    if lines[-1] == KEEP:
                        lines.pop()
                    lines += ['% chant reprinted at the top of the page', '\\pageBreak', head, KEEP]
                if chant.get('tone'):
                    pointed = tones.point_verse(verse, chant['tone'], first=(verse_index == 0 and not cont) or psalm['every'])
                    lines.append(tones.verse_markup(pointed))          # every verse pointed in words; the tone is printed above
                else:
                    lines.append(emit.verse_markup(verse))
                nxt = sec['verses'][verse_index + 1] if verse_index + 1 < len(sec['verses']) else None
                if nxt is None and section_index + 1 < len(psalm['sections']):
                    nxt = psalm['sections'][section_index + 1]['verses'][0]
                if nxt is not None and (verse_index == 0 or nxt is final):   # the first verse goes with the next, the last with the one before
                    lines.append(KEEP)
    if sunday['gloria']:
        if psalms and lines[-1] != KEEP:
            lines.append(KEEP)                             # kept with the psalm's last verse
        lines.append('% ==== Gloria Patri')
        for gloria_index, verse in enumerate(gloria_verses()):
            if gloria_index:
                lines.append(KEEP)
            lines.append(tones.verse_markup(tones.point_verse(verse, last['tone'])) if last and last.get('tone') else emit.verse_markup(verse))
    return '\n'.join(lines) + '\n'


def page_texts(pdf):
    """The text of each page (poppler's pdftotext if installed, otherwise the pypdf package)."""
    if shutil.which('pdftotext'):
        out = subprocess.run(['pdftotext', '-layout', pdf, '-'], capture_output=True, text=True).stdout
        return out.split('\f')
    try:
        import logging, pypdf
        logging.getLogger('pypdf').setLevel(logging.ERROR)     # (its notes on LilyPond's fonts are no concern of ours)
        return [page.extract_text() or '' for page in pypdf.PdfReader(pdf).pages]
    except ImportError:
        print('  note: install pypdf (pip install pypdf) to have chants reprinted at the top of a page')
        return []


def find_reprints(pdf, psalms):
    """(psalm, verse) for each verse that opens a page while its chant is on an earlier page. A page's top verse
    belongs to the psalm whose title came last before it (two psalms may share verse numbers)."""
    need, index = set(), -1
    norm = lambda text: re.sub(r'\s+', ' ', text)
    for pno, page in enumerate(page_texts(pdf)):
        lines = [line.strip() for line in page.splitlines() if line.strip() and not line.strip().startswith('/')]
        top = lines[0] if lines else ''
        match = re.match(r'^†?\s*(\d+)\s*[A-Z\u201c\u2018"\'\u2014]', top)
        if pno and match and index >= 0:
            n = int(match.group(1))
            if any(verse['n'] == n for sec in psalms[index]['sections'] for verse in sec['verses'][1:]):
                need.add((index, n))
        text = norm(page)
        pos = 0
        while index + 1 < len(psalms):                    # the titles on this page, in order
            i = text.find(norm(psalms[index + 1]['doc']['title']), pos)
            if i < 0:
                break
            index, pos = index + 1, i + 1
    return need


def build_pdf(exe, sunday, psalms, chants, tags, outdir, base):
    ly = os.path.join(outdir, base + '.ly')
    reprints = set()
    for _ in range(12):
        open(ly, 'w', encoding='utf-8').write(choir_ly(sunday, psalms, chants, tags, outdir, frozenset(reprints)))
        run_lilypond(exe, ly, os.path.join(outdir, base))
        if not sunday['reprint']:
            break
        more = find_reprints(os.path.join(outdir, base + '.pdf'), psalms) - reprints
        if not more:
            break
        reprints.add(min(more))           # one at a time: each moves the pages after it
    return ly, sorted(reprints)


def trim(image):
    """The picture cut to what's printed on it (LilyPond's crop keeps blank margins, such as the text's indent)."""
    from PIL import ImageChops
    box = ImageChops.invert(image.convert('L')).point(lambda level: 255 if level > 24 else 0).getbbox()
    return image.crop(box) if box else image


def build_images(exe, sunday, psalms, chants, tags, outdir, dpi=400):
    from PIL import Image
    adir = os.path.join(outdir, 'admin')
    if os.path.isdir(adir):
        shutil.rmtree(adir)
    os.makedirs(adir)
    tmp = tempfile.mkdtemp(dir=outdir, prefix='.img_')
    made, count = [], 0
    prev = (None, None)
    for psalm_index, psalm in enumerate(psalms):
        for section_index, sec in enumerate(psalm['sections']):
            chant = chants[sec['chant']]
            cont = section_index == 0 and prev == (psalm['spec'], sec['chant'])      # as in the PDF: the same tone carrying on
            prev = (psalm['spec'], sec['chant'])
            verses = sec['verses']
            tagged = list(verses)
            if sunday['gloria'] and psalm_index == len(psalms) - 1 and section_index == len(psalm['sections']) - 1:
                tagged += gloria_verses()
            title = emit.title_line(psalm['doc']) if section_index == 0 else None
            if chant.get('tone'):
                jobs = [('tone_' + chant['tone']['label'].replace('Tone ', '').replace(' ', ''), [music_markup(chant, None)])]
                pvs = [tones.point_verse(verse, chant['tone'], first=(verse_index == 0 and not cont) or (psalm['every'] and verse['n'] != ''))
                       for verse_index, verse in enumerate(tagged)]
                body = [tones.single_block(title, pvs)]
            else:
                defs, score = prefixed(chant, 'ch')
                jobs = [('chant_' + sec['chant'], [defs, chant_markup(chant, score)])]
                body = [emit.single_block(title, tagged)]
            rng = 'v%d-%d' % (verses[0]['n'], verses[-1]['n']) if len(verses) > 1 else 'v%d' % verses[0]['n']
            label = psalm['doc']['title'].replace('Psalm ', 'ps').replace(': Part ', 'p').replace(' ', '')
            jobs.append((f'text_{label}_{rng}', body))
            for name, blocks in jobs:
                count += 1
                stem = '%02d_%s' % (count, re.sub(r'[^A-Za-z0-9_-]', '', name))      # no dots: LilyPond trims them
                ly = os.path.join(tmp, stem + '.ly')
                open(ly, 'w', encoding='utf-8').write('\n'.join(header(tmp, '  page-breaking = #ly:one-page-breaking') + blocks) + '\n')
                run_lilypond(exe, ly, os.path.join(tmp, stem), '-dcrop', '-dresolution=%d' % dpi, '--png')
                png = os.path.join(tmp, stem + '.cropped.png')
                image = Image.open(png)
                if image.mode in ('RGBA', 'LA', 'P'):
                    image = image.convert('RGBA')
                    background = Image.new('RGB', image.size, 'white')
                    background.paste(image, mask=image.split()[-1])
                    image = background
                else:
                    image = image.convert('RGB')
                image = trim(image)                                     # -dcrop keeps the page's indent: cut to the ink
                pad = dpi // 20                                   # a little white border
                out = Image.new('RGB', (image.width + 2 * pad, image.height + 2 * pad), 'white')
                out.paste(image, (pad, pad))
                jpg = os.path.join(adir, stem + '.jpg')
                out.save(jpg, quality=95, dpi=(dpi, dpi))
                made.append(jpg)
    shutil.rmtree(tmp)
    return made


# ================================================================== main
def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('sunday')
    parser.add_argument('--pdf-only', action='store_true')
    parser.add_argument('--check', action='store_true', help='only print the checks')
    parser.add_argument('--out', help='output folder (default output/<date>)')
    args = parser.parse_args()

    sunday = parse_sunday(args.sunday)
    if sunday['no_music']:
        print('No music this Sunday (no music: yes), so there is nothing to build.')
        return
    if not sunday['choir']:
        print('No choir this week (choir: no): the psalm is said, so there is nothing to build.')
        return
    if not sunday['items']:
        raise SystemExit(f'{args.sunday}: no psalm: line, so there is nothing to build')
    psalms = plan(sunday)
    names = []
    for psalm in psalms:
        for sec in psalm['sections']:
            if sec['chant'] not in names:
                names.append(sec['chant'])
    chants = {n: load_music(n, sunday['chant_music'].get(paths.split_chant(n)[0]) if not is_tone(n) else None) for n in names}
    real = [n for n in names if not is_tone(n)]
    tags = {n: 'ch' + 'abcdefghijklmnopqrstuvwxyz'[i] for i, n in enumerate(real)}

    print('\n'.join(checks(sunday, psalms, chants)))
    if args.check:
        return

    exe = lilypond_exe()
    ver = lilypond_version(exe)
    if ver != PINNED_LILYPOND:
        print(f'  note: LilyPond {ver} (the style is tuned for {PINNED_LILYPOND}; spacing may differ slightly)')

    name = os.path.splitext(os.path.basename(args.sunday))[0]      # e.g. 2026-12-24 or 2026-12-24-midnight
    outdir = os.path.abspath(args.out or os.path.join(paths.OUTPUT, name))
    os.makedirs(outdir, exist_ok=True)
    base = 'psalm_' + name
    ly, rep = build_pdf(exe, sunday, psalms, chants, tags, outdir, base)
    if rep:
        print('  chant reprinted at the top of the page before verse ' + ', '.join(str(n) for _, n in rep))
    print('PDF:    ' + os.path.relpath(os.path.join(outdir, base + '.pdf'), os.getcwd()))
    if not args.pdf_only:
        imgs = build_images(exe, sunday, psalms, chants, tags, outdir)
        print('Images: ' + ', '.join(os.path.basename(i) for i in imgs))


if __name__ == '__main__':
    main()
