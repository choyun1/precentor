"""Plain pointed text (.txt) -> LilyPond markup in ACP style.

The output uses the markup commands defined in style/psalm-style.ily:
  \\acpbar  \\acpbarin  \\grp  \\held  \\scs  \\vstart  \\ind  \\emptybar
"""
import re
import pyphen
try:
    import pronouncing
except ImportError:          # syllable counts fall back to hyphenation only
    pronouncing = None

from pointed import tokens, SMALLCAPS

HYPHENATOR = pyphen.Pyphen(lang='en_US')
VOWEL = 'aeiouyAEIOUY'


# ------------------------------------------------------------ syllable count
def syllables(words):
    n = 0
    for word in words:
        for part in re.findall(r"[A-Za-z']+", word):
            core = re.sub(r"'s$|'S$|'$", '', part)
            if not core:
                continue
            if core.upper() in SMALLCAPS:
                n += 1 if core.upper() != 'YAHWEH' else 2
                continue
            phones = pronouncing.phones_for_word(core.lower()) if pronouncing else []
            n += pronouncing.syllable_count(phones[0]) if phones else len(HYPHENATOR.inserted(core.lower()).split('-'))
    return n


# -------------------------------------------------------------- word markup
def lystr(text):
    return '"' + text.replace('\\', '\\\\').replace('"', '\\"') + '"'


def curly(word):
    """Straight quotes -> typographic quotes, judged by position in the word."""
    word = re.sub(r'^"', '“', word)
    word = re.sub(r"^'(?=[A-Za-z=])", '‘', word)
    word = re.sub(r'(?<=“)\'(?=[A-Za-z=])', '‘', word)
    word = word.replace("'\"", '’ ”')     # nested close: ’ ”
    word = word.replace('"', '”')
    word = word.replace("'", '’')
    return word


def _text(text):
    """A run of plain text with LORD / GOD / YAHWEH set in small caps -> list of markup pieces."""
    out = []
    pat = re.compile(r"\b(%s)(?=\b|['’])" % '|'.join(SMALLCAPS))
    pos = 0
    for match in pat.finditer(text):
        if match.start() > pos:
            out.append(lystr(text[pos:match.start()]))
        word = match.group(1)
        out.append(lystr(word[0]))
        out.append('\\scs ' + lystr(word[1:]))
        pos = match.end()
        # an 'S after a small-caps word is small caps too (LORD'S); 's stays lower case
        possessive = re.match("([’'])S\\b", text[pos:])
        if possessive:
            out.append(lystr('’'))
            out.append('\\scs ' + lystr('S'))
            pos += 2
    if pos < len(text):
        out.append(lystr(text[pos:]))
    return out


def _rest_after_caps(rest):
    """What follows a held small-caps word: GOD'S keeps its 'S in small caps (as _text does), the rest as text."""
    possessive = re.match("([’'])S\\b", rest)
    return ([lystr('’'), '\\scs ' + lystr('S')] + _text(rest[2:])) if possessive else _text(rest)


def _cat(pieces):
    pieces = [piece for piece in pieces if piece not in ('""',)]
    if len(pieces) == 1:
        return pieces[0]
    return '\\concat { ' + ' '.join(pieces) + ' }'


def word_markup(word_text):
    """One pointed-text word -> markup (held mark, small caps, quotes)."""
    if word_text == '—' or word_text == '—':
        return '\\emptybar'
    word_text = curly(word_text)
    match = re.match(r'^([“‘]*)=(.*)$', word_text)
    if not match:
        return _cat(_text(word_text))
    lead, word = match.groups()
    vowel = re.match(r'^((?:[yY](?=[aeiouAEIOU]))?[^%s]*)([%s])(.*)$' % (VOWEL, VOWEL), word)    # YAHWEH: the A
    if not vowel:
        return _cat(_text(lead + word))
    pre, vow, post = vowel.groups()
    caps = re.match(r'^(%s)' % '|'.join(SMALLCAPS), word)
    if caps:      # held small-caps word: mark goes over the small-cap vowel
        cap = caps.group(1)
        return '\\held %s %s %s' % (
            _cat([lystr(lead + cap[0])] + (['\\scs ' + lystr(cap[1:cap.index(vow, 1)])] if cap.index(vow, 1) > 1 else [])),
            '\\scs ' + lystr(vow),
            _cat(['\\scs ' + lystr(cap[cap.index(vow, 1) + 1:])] + _rest_after_caps(word[len(cap):])))
    return '\\held %s %s %s' % (_cat([lystr(lead)] + _text(pre)) if (lead or pre) else '""',
                                lystr(vow), _cat(_text(post)) if post else '""')


# -------------------------------------------------------------- line markup
def line_markup(text):
    """Pointed text of one printed line -> the body of a \\line { } (without indentation)."""
    toks = tokens(text)
    segs, cur = [], []
    for token in toks:
        if token == '|':
            segs.append(cur)
            cur = []
        else:
            cur.append(token)
    segs.append(cur)

    items = []          # dict(words, grp, bar)
    for segment_index, seg in enumerate(segs):
        groups, group = [], []
        for token in seg:
            if token == '.':
                groups.append(group)
                group = []
            else:
                group.append(token)
        groups.append(group)
        split_bar = len(groups) > 1
        first = True
        for group in groups:
            if not group:
                continue
            if split_bar and segment_index > 0 and syllables(group) >= 2:
                items.append({'words': group, 'grp': True, 'bar': first})
            else:
                for index, word in enumerate(group):
                    items.append({'words': [word], 'grp': False, 'bar': segment_index > 0 and first and index == 0})
            first = False

    out = []            # dict(mk, tail)
    for item in items:
        words = list(item['words'])
        prev_tail = out[-1]['tail'] if out else ''
        glue = prev_tail.endswith('-') and words[0].lstrip('=').startswith('-')     # split word: re- | -vives
        keep_hyphen = prev_tail.endswith('-') and not glue                        # hyphenated: loving- | kindness
        if glue:
            words[0] = re.sub(r'^(=?)-', r'\1', words[0])
        tail = words[-1]
        mks = [word_markup(word) for word in words]
        markup = ('\\grp \\line { ' + ' '.join(mks) + ' }') if item['grp'] else ' '.join(mks)
        if glue or keep_hyphen:
            prev = out[-1]
            if glue:
                prev['mk'] = _strip_hyphen(prev['mk'])
            bar = '\\acpbarin ' if item['bar'] else ''
            prev['mk'] = '\\concat { ' + prev['mk'] + ' ' + bar + markup + ' }'
            prev['tail'] = tail
        else:
            if item['bar']:
                markup = '\\concat { \\acpbar ' + markup + ' }'
            out.append({'mk': markup, 'tail': tail})
    return ' '.join(entry['mk'] for entry in out)


def _strip_hyphen(markup):
    """Remove the trailing hyphen of a split word from its markup."""
    i = markup.rfind('-"')
    if i < 0:
        return markup
    return markup[:i] + markup[i + 1:]


# --------------------------------------------------------------- whole psalm
def verse_lines(verse):
    lines = []
    for i, line in enumerate(verse['lines']):
        body = line_markup(line['text'])
        if i == 0:
            lead = '\\vstart %s ##%s' % (lystr(str(verse['n'])), 't' if verse['dagger'] else 'f')
        elif line['wrap']:
            lead = "\\ind #'wrap"
        elif line['half'] == 1:
            lead = "\\ind #'flex"
        else:
            lead = "\\ind #'second"
        lines.append('  \\line { %s %s }' % (lead, body))
    return lines


def verse_markup(verse):
    """One verse as its own block (page breaks fall between verses)."""
    return '\\markup \\psalmtext {\n' + '\n'.join(verse_lines(verse)) + '\n}'


def single_block(blocks_title, verses):
    """Title (optional) and verses in one markup: used for images, which must not be split."""
    rows = []
    for i, verse in enumerate(verses):
        if i:
            rows.append('  \\versegap')
        rows += verse_lines(verse)
    text = '\\psalmtext {\n' + '\n'.join(rows) + '\n}'
    if not blocks_title:
        return '\\markup ' + text
    # the title stays its own size; only the verses are set at text-size
    return ('\\markup { \\override #(cons \'baseline-skip line-spacing) \\column {\n  ' + blocks_title +
            '\n  \\vspace #(* 0.5 verse-gap)\n' + text + '\n} }')


def title_line(doc, show_latin=True):
    return '\\psalmtitle %s %s' % (lystr(doc['title']), lystr(doc['latin'] if (show_latin and doc.get('latin')) else ''))


def title_markup(doc, show_latin=True):
    title = '\\psalmtitle %s %s' % (lystr(doc['title']), lystr(doc['latin'] if (show_latin and doc.get('latin')) else ''))
    return '\\markup { ' + title + ' }'


def psalm_markup(doc, first=None, last=None, title=True):
    """Markup blocks for a psalm, optionally limited to verses first..last."""
    blocks = [title_markup(doc)] if title else []
    for verse in doc['verses']:
        if (first is None or verse['n'] >= first) and (last is None or verse['n'] <= last):
            blocks.append(verse_markup(verse))
    return '\n'.join(blocks)
