"""Plain-text pointed psalm format: parse, write, and convert from an older LilyPond layout.

Format
------
    Psalm 19 | Caeli enarrant
    % comment lines start with %

    1   The heavens declare the | glory . of | God, *
          and the | firma- . -ment | shows his | handiwork.

    6   It goes forth from the uttermost edge of the heavens
        and runs about to the | end of . it a- | -gain; *
          nothing is | hidden . from its | burning | heat.

    14  Let the words of my mouth and the meditation of my
        + heart be ac- | -ceptable . in your | sight, *
          O LORD, my | strength and | my re- | -deemer.

    †21 He has not done so to | any . other | nations; *

Symbols:  |  bar line        .  split (next note of the bar)     *  mediant
          re- | -vives   a word divided by the pointing (printed re'vives)
          loving- | kindness   a word that really has a hyphen (printed loving-'kindness)
          =word  held syllable (sung to both notes of a bar)        —  empty bar
          †  before a verse number: repeat the second half of the chant
          +  at the start of a line: wrapped continuation of the previous line
Lines up to and including the one with * are the first half; the rest are the second half.
Indentation is only for reading. LORD / GOD / YAHWEH are set in small caps automatically.
"""
import re

SMALLCAPS = ('LORD', 'GOD', 'YAHWEH')


# ---------------------------------------------------------------- parsing .txt
def load(path):
    """parse() of a text file."""
    with open(path, encoding='utf-8') as file:
        return parse(file.read())


def parse(text):
    """-> dict(title, latin, comments, verses=[dict(n, dagger, lines=[dict(text, half, wrap)])])"""
    title = latin = None
    comments, verses, cur = [], [], None
    for raw in text.splitlines():
        line = raw.rstrip()
        if not line.strip():
            continue
        if line.lstrip().startswith('%'):
            comments.append(line.lstrip()[1:].strip())
            continue
        if title is None:
            title_part, _, latin_part = line.partition('|')
            title, latin = title_part.strip(), latin_part.strip() or None
            continue
        match = re.match(r'^\s*(†)?\s*(\d+)\s+(.*)$', line)
        if match and (cur is None or not line.startswith(' ')):
            cur = {'n': int(match.group(2)), 'dagger': bool(match.group(1)), 'lines': [], 'seen_star': False}
            verses.append(cur)
            body = match.group(3)
        else:
            if cur is None:
                raise ValueError(f'text before first verse: {line!r}')
            body = line.strip()
        wrap = body.startswith('+ ')
        if wrap:
            body = body[2:]
        half = 2 if cur['seen_star'] else 1
        cur['lines'].append({'text': body.strip(), 'half': half, 'wrap': wrap})
        if re.search(r'(^|\s)\*(\s|$)', body):
            cur['seen_star'] = True
    for verse in verses:
        verse.pop('seen_star')
    return {'title': title, 'latin': latin, 'comments': comments, 'verses': verses}


def write(doc):
    out = [doc['title'] + (f" | {doc['latin']}" if doc.get('latin') else '')]
    out += ['% ' + comment for comment in doc.get('comments', [])]
    for verse in doc['verses']:
        out.append('')
        num = ('†' if verse['dagger'] else '') + str(verse['n'])
        for i, line in enumerate(verse['lines']):
            text = ('+ ' if line['wrap'] else '') + line['text']
            if i == 0:
                out.append(f'{num:<4}{text}' if len(num) < 4 else f'{num} {text}')
            else:
                out.append(('    ' if line['half'] == 1 else '      ') + text)
    return '\n'.join(out) + '\n'


# ------------------------------------------------- converting older .ly files
MACRO = {'LORD': 'LORD', 'LCOM': 'LORD,', 'LDOT': 'LORD.', 'LEXC': 'LORD!', 'LQUE': 'LORD?',
         'LSMC': 'LORD;', 'LCLN': 'LORD:', 'LRDS': "LORD'S", 'LQUO': "LORD's",
         'LDOTQUO': 'LORD."', 'LDTQ': 'LORD."', 'GCM': 'GOD,'}


def _brace_end(text, i):
    depth = 0
    for j in range(i, len(text)):
        if text[j] == '{':
            depth += 1
        elif text[j] == '}':
            depth -= 1
            if depth == 0:
                return j
    return len(text)


def _columns(src):
    out, started = [], False
    for match in re.finditer(r'\\markup\s*\{\s*(?:\\override\s+#\([^)]*\)\s*)?\\column\s*\{', src):
        body = src[match.end():_brace_end(src, match.end() - 1)]
        if '\\fontsize #4' in body:
            started = True
        if started:
            out.append(body)
    return '\n'.join(out)


def _lines(body):
    for match in re.finditer(r'\\line\s*\{', body):
        yield body[match.end():_brace_end(body, match.end() - 1)]


def _ly_to_plain(text):
    """One \\line body (after the layout prefix) -> plain pointed text."""
    text = re.sub(r'\{\\small\s+([^}]*)\}', r'\1', text)
    text = re.sub(r'\\bold\s*\{\\(L[A-Z]+|GCM)\}', lambda match: '=\\' + match.group(1), text)
    text = re.sub(r'\\bold\s*\{([^{}]*)\}', lambda match: '=' + match.group(1).strip().replace(' ', ' ='), text)
    text = re.sub(r'\\bold\s+', '=', text)
    text = re.sub(r'\\concat\s*\{([^{}]*)\}', lambda match: re.sub(r'\\hspace\s*#-?[\d.]+', '', match.group(1)).replace(' ', '\u0000'), text)  # glue
    text = re.sub(r'\\hspace\s*#-?[\d.]+', ' ', text)
    text = re.sub(r'\\(L[A-Z]+|GCM)\b', lambda match: MACRO[match.group(1)], text)
    text = text.replace('\\dot', ' . ')
    text = text.replace("''", '"')
    text = text.replace('\u0000', '')
    text = re.sub(r'\s+', ' ', text).strip()
    text = re.sub(r'\s+([,;:!?])', r'\1', text)           # "LORD ," (kerned in the source) -> "LORD,"
    text = re.sub(r'([^\s*])\*(?=\s|$)', r'\1 *', text)       # "LORD,*" -> "LORD, *"
    text = re.sub(r'(\S)\|', r'\1 |', text)
    text = re.sub(r'\|(\S)', r'| \1', text)
    # lone quote marks (left by hand-kerning in the source) attach to their word
    toks = text.split(' ')
    out = []
    for i, token in enumerate(toks):
        if token == '"':
            nxt = toks[i + 1] if i + 1 < len(toks) else None
            prev = out[-1] if out else None
            if nxt is None or nxt == '|' or (prev and prev not in ('|', '.') and re.search(r'[.,;:!?]$', prev)):
                if prev and prev != '|':
                    out[-1] = prev + '"'
                    continue
            toks[i + 1] = '"' + nxt if nxt else nxt
            continue
        out.append(token)
    return ' '.join(out)


def from_ly(src):
    body = _columns(src)
    title = latin = None
    verses, cur, star = [], None, False
    for line in _lines(body):
        if '\\fontsize #4' in line:
            number_text = re.search(r'\\fontsize #4\s*\{([^}]*)\}', line)
            italic = re.search(r'\\italic\s*\{([^}]*)\}', line)
            title, latin = number_text.group(1).strip(), (italic.group(1).strip() if italic else None)
            continue
        if re.search(r'\\italic\s*"', line) and '|' not in line:     # composer credit line in Sunday files
            continue
        match = re.match(r'^\s*\\tab\s*(\\cross\s*)?(?:\\hspace\s*#(-?[\d.]+)\s*)?(\d+)\s+\\hspace\s*#[\d.]+\s*(.*)$', line, re.S)
        if match:
            cur = {'n': int(match.group(3)), 'dagger': bool(match.group(1)), 'lines': []}
            verses.append(cur)
            star = False
            rest, indent = match.group(4), None
        else:
            continuation = re.match(r'^\s*\\tab\s*(?:\\hspace\s*#(-?[\d.]+))?\s*(.*)$', line, re.S)
            if not continuation or cur is None:
                continue
            indent = float(continuation.group(1)) if continuation.group(1) else 0
            rest = continuation.group(2)
        text = _ly_to_plain(rest)
        if not text:
            continue
        wrap = indent is not None and indent >= 10
        cur['lines'].append({'text': text, 'half': 2 if star else 1, 'wrap': wrap})
        if re.search(r'(^|\s)\*(\s|$)', text):
            star = True
    comments = []
    if 'UNPOINTED DRAFT' in src:
        comments.append('unpointed draft: text of the 1979 BCP, pointing still to be added')
    return {'title': title, 'latin': latin, 'comments': comments, 'verses': verses}


# --------------------------------------------- plain text -> pointing tokens
def tokens(text):
    """Split a plain line into tokens: words, '|', '.', '*'."""
    return re.findall(r'\||(?<!\S)\.(?!\S)|(?<!\S)\*(?!\S)|\S+', text)
