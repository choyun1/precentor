#!/usr/bin/env python3
"""The music library: the anthems and organ music a parish has, so the planner can suggest them.

    python tools/library.py                  # what's in the library, by season
    python tools/library.py from-record      # start a library from every anthem and organ piece already done
    python tools/library.py scan             # look through the score folders for PDFs not in the library

The library is optional, and needs no particular way of keeping music. It is one spreadsheet,
parish/library/catalog.csv (UTF-8), one row per piece, and every column but Title may be left empty:

    ID                             the piece's own number (L0001), given when it's added; a parish plugin's
                                   catalog may use its own (P0123)
    Composer, Title, Catalog no.   who and what; Years (1852-1924) completes "Title - Composer (dates)"
    Format                         PDF, Octavo, or Book (a piece can be a PDF and have octavos too)
    Season, Occasion               when it fits: advent christmas epiphany lent holy_week easter pentecost,
                                   or empty for any time; Occasion is a day or feast, e.g. Ascension
    File                           a PDF's path inside a score folder (any folders, any depth)
    Location, Copies, Publisher no.  where the paper copies are, how many, and the number to order more by
    Voicing, Words, Notes          e.g. SATB, or organ (organ alone: offered for the prelude and postlude);
                                   Words names its file in parish/anthems/
    Used as                        where the planner offers it: choir (the anthem boxes), organ (the prelude
                                   and postlude), both (a choir piece played on the organ), canticle (the
                                   Magnificat and Nunc dimittis) or responses (the Preces); empty: from the
                                   Voicing, else the title

What the record calls a piece, when that isn't the library's "Title - Composer", is linked to its ID in
parish/library/links.csv (Record, ID), written when a piece is added or edited from a slot of the planner.

How someone keeps their scores goes in parish/library/library.txt, with the parish's other files. Every line
is optional:

    catalog:         D:/Music/catalog.csv                       # keep the catalog somewhere else
    score folders:   ~/Sync/Music/Sacred; D:/Music/Sacred       # where the PDFs are: ~ is your home folder on
                                                                # each computer, and a folder a computer
                                                                # doesn't have is passed over there
    organ folders:   ~/Sync/Music/Organ                         # score folders whose PDFs are all organ music
    names:           {composer}-{title}                         # how a PDF's name reads (_ for spaces)
    file new pdfs:   {season}/{composer}-{title}.pdf            # where a PDF added in the planner goes
    folder seasons:  Advent = advent, Christmas = christmas, General = any   # a folder suggests a season
    skip folders:    Hymns, Chant_resources

A parish plugin (see tools/plugins.py) can add to what the planner shows: plugin.py's library(rows) gets the
catalog's rows and returns them changed or added to (say, the seasons from a music library kept some other way),
and library_files() names the PDFs it looks after. Its library_save(row, pdf) may keep a piece somewhere else
too (its own catalog): it returns the row, with its ID and File there, and the planner's catalog keeps the rest.
"""
import csv, datetime as dt, os, re, shutil, sys, unicodedata

TOOLS = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, TOOLS)
import paths   # noqa: E402

COLUMNS = ['ID', 'Composer', 'Title', 'Catalog no.', 'Years', 'Format', 'Season', 'Occasion', 'Voicing', 'Used as',
           'File', 'Location', 'Copies', 'Publisher no.', 'Words', 'Notes']
USES = ('choir', 'organ', 'both', 'canticle', 'responses')
FORMATS = ('PDF', 'Octavo', 'Book')
SEASONS = ('advent', 'christmas', 'epiphany', 'lent', 'holy_week', 'easter', 'pentecost')
DIR = os.path.join(paths.HOME, 'library')


# ------------------------------------------------------------------ settings
def _settings_file(path, out):
    if os.path.exists(path):
        for line in paths.read(path).splitlines():
            if line.lstrip().startswith('#'):
                continue
            k, sep, v = re.sub(r'\s+#.*$', '', line).partition(':')
            if sep and k.strip() and not re.fullmatch(r'[A-Za-z]', k.strip()):   # C:\... is a path, not a key
                out[k.strip().lower()] = v.strip()
    return out


def settings():
    return _settings_file(os.path.join(DIR, 'library.txt'), {})


def _list(v, sep=r'[;,]'):
    return [x.strip() for x in re.split(sep, v or '') if x.strip()]


def catalog_file(s=None):
    s = settings() if s is None else s
    return os.path.expanduser(s['catalog']) if s.get('catalog') else os.path.join(DIR, 'catalog.csv')


def _folders(s, key):
    return [os.path.expanduser(f) for f in _list(s.get(key), r';')]


def score_folders(s=None):
    """The score folders this computer has (the organ folders too): list each computer's, and each uses its own."""
    s = settings() if s is None else s
    out = []
    for p in _folders(s, 'score folders') + _folders(s, 'organ folders'):
        if os.path.isdir(p) and p not in out:
            out.append(p)
    return out


def organ_folders(s=None):
    s = settings() if s is None else s
    return {os.path.realpath(p) for p in _folders(s, 'organ folders') if os.path.isdir(p)}


def folder_seasons(s=None):
    """'Advent = advent, Christmas = christmas epiphany, General = any' -> {'advent': 'advent', ...} (first season)"""
    s = settings() if s is None else s
    out = {}
    for pair in _list(s.get('folder seasons'), r',|;'):
        k, _, v = pair.partition('=')
        v = (v.split() or [''])[0].lower()
        out[k.strip().lower()] = '' if v in ('any', 'all', '') else v
    return out


# ------------------------------------------------------------------ the catalog
def norm(s):
    s = unicodedata.normalize('NFKD', s or '').encode('ascii', 'ignore').decode()
    return re.sub(r'[^a-z0-9]', '', s.lower())


def surname(composer):
    name = re.sub(r'\(.*?\)', '', composer or '').strip()
    return norm(name.split()[-1]) if name else ''


def read(path=None):
    path = path or catalog_file()
    if not os.path.exists(path):
        return []
    with open(path, encoding='utf-8-sig', newline='') as fh:
        rows = [{c: (r.get(c) or '').strip() for c in COLUMNS} | {k: (v or '').strip() for k, v in r.items() if k and k not in COLUMNS}
                for r in csv.DictReader(fh)]
    return [r for r in rows if r['Title']]


def in_git(path):
    """Whether the catalog is in the parish's (git) folder, so Undo covers it."""
    import history
    p = os.path.abspath(path)
    return p.startswith(os.path.abspath(paths.HOME) + os.sep) and bool(history.repo_of(p))


def write(rows, path=None):
    """Write the catalog; a copy of the old one is kept (in backups/ beside it) when it isn't in git."""
    path = path or catalog_file()
    os.makedirs(os.path.dirname(path) or '.', exist_ok=True)
    if os.path.exists(path) and not in_git(path):
        b = os.path.join(os.path.dirname(path), 'backups')
        os.makedirs(b, exist_ok=True)
        shutil.copy2(path, os.path.join(b, dt.datetime.now().strftime('catalog-%Y%m%d-%H%M%S.csv')))
    give_ids(rows)
    extra = [k for r in rows for k in r if k not in COLUMNS]
    cols = COLUMNS + list(dict.fromkeys(extra))
    with open(path, 'w', encoding='utf-8', newline='') as fh:
        w = csv.DictWriter(fh, cols, extrasaction='ignore')
        w.writeheader()
        w.writerows(sorted(rows, key=lambda r: (surname(r['Composer']), norm(r['Title']))))
    return path


def give_ids(rows):
    """An ID (L0001, L0002…) for each row without one."""
    n = max([int(m.group(1)) for r in rows for m in [re.fullmatch(r'L(\d+)', r.get('ID') or '')] if m] + [0])
    for r in rows:
        if not r.get('ID'):
            n += 1
            r['ID'] = f'L{n:04d}'
    return rows


def by_id(rows, i):
    return next((r for r in rows if i and r.get('ID') == i), None)


# ------------------------------------------------------------------ what the record calls a piece
def links_file():
    return os.path.join(os.path.dirname(catalog_file()), 'links.csv')


def links(path=None):
    """{what the record calls it: ID}"""
    path = path or links_file()
    if not os.path.exists(path):
        return {}
    with open(path, encoding='utf-8-sig', newline='') as fh:
        return {(r.get('Record') or '').strip(): (r.get('ID') or '').strip() for r in csv.DictReader(fh)
                if (r.get('Record') or '').strip() and (r.get('ID') or '').strip()}


def write_links(got, path=None):
    path = path or links_file()
    os.makedirs(os.path.dirname(path) or '.', exist_ok=True)
    with open(path, 'w', encoding='utf-8', newline='') as fh:
        w = csv.writer(fh)
        w.writerow(['Record', 'ID'])
        w.writerows(sorted(got.items(), key=lambda x: norm(x[0])))
    return path


def piece(r):
    """The planner's way of writing it: 'Title - Composer (dates)'."""
    comp = r['Composer'] + (f" ({r['Years']})" if r.get('Years') and r['Composer'] else '')
    return f"{r['Title']} - {comp}" if comp else r['Title']


def split_piece(value):
    value = value or ''
    m = re.search(r'\s*\(([^)]*\d[^)]*)\)\s*$', value)            # the dates first: '(1944 - 2013)' has a ' - '
    rest, years = (value[:m.start()], re.sub(r'\s+-\s+', '-', m.group(1))) if m else (value, '')
    title, sep, composer = rest.rpartition(' - ')
    if not sep:
        return value.strip(), '', ''
    return title.strip(), composer.strip(), years


def find(rows, value, linked=None):
    """The row for 'Title - Composer (dates)', or None. Byrd's Ave verum is not Mozart's. What the record calls
    it (links.csv, or linked) comes first."""
    hit = by_id(rows, (linked or {}).get((value or '').strip()))
    if hit:
        return hit
    title, composer, _ = split_piece(value)
    hits = [r for r in rows if norm(r['Title']) == norm(title)]
    if composer:
        hits = [r for r in hits if surname(r['Composer']) == surname(composer)]
    return hits[0] if hits else None


def clean(row):
    """A row as the planner sent it, checked."""
    r = {c: (row.get(c) if isinstance(row.get(c), str) else '').strip() for c in COLUMNS}
    if not r['Title']:
        raise ValueError('a piece needs a title')
    if r['Format'] and r['Format'] not in FORMATS:
        raise ValueError('Format is PDF, Octavo, or Book')
    r['Season'] = r['Season'].lower().replace(' ', '_')
    r['Used as'] = r['Used as'].lower()
    if r['Used as'] and r['Used as'] not in USES:
        raise ValueError('Used as is ' + ', '.join(USES[:-1]) + ' or ' + USES[-1])
    if r['Season'] and r['Season'] not in SEASONS:
        raise ValueError('Season is one of ' + ', '.join(SEASONS) + ', or empty for any time')
    if r['Copies'] and not r['Copies'].isdigit():
        raise ValueError('Copies is a number')
    return r


def save(row, rows=None):
    """The Add/Edit form's piece: the row with its ID changed (every field as sent, so a field can be emptied),
    or a new one. -> (rows, the row, new?)"""
    rows = read() if rows is None else rows
    new = clean(row)
    old = by_id(rows, new['ID'])
    if old:
        old.update({k: v for k, v in new.items() if k != 'File' or v})
        return rows, old, False
    if new['ID'] and not re.fullmatch(r'[A-Z]+\d+', new['ID']):
        raise ValueError('that ID is not one of the library\'s')
    rows.append(new)
    give_ids(rows)
    return rows, new, True


def add(row, rows=None):
    """Add a piece, or fill in the empty fields of the one already there (nothing written is replaced).
    -> (rows, the row, new?)"""
    rows = read() if rows is None else rows
    new = clean(row)
    old = find(rows, piece(new))
    if old:
        old.update({k: v for k, v in new.items() if v and not old.get(k)})
        return rows, old, False
    rows.append(new)
    return rows, new, True


# ------------------------------------------------------------------ starting from the record
def season_of(dates):
    """The season a piece belongs to, from the dates it was sung: one season for most of them, else '' (any time).
    The season after Pentecost is half the year, so a piece sung then is taken as for any time."""
    import lectionary
    seen = [lectionary.season(dt.date.fromisoformat(d[:10])) for d in dates if re.match(r'\d{4}-\d\d-\d\d', d)]
    if not seen:
        return ''
    best = max(set(seen), key=seen.count)
    return best if best != 'pentecost' and seen.count(best) / len(seen) >= 0.75 else ''


def unknown(title):
    """A placeholder such as '???' or 'TBD' (the anthem not yet chosen, or parish.txt's "not music:"), not a piece."""
    import service
    return service.placeholder(split_piece(title or '')[0])


def from_record(rows=None, repertoire=None):
    """A row for every anthem and organ piece (prelude, postlude) already done that isn't in the library; the
    organ pieces' Voicing is organ. -> (rows, how many added)"""
    import service
    rows = read() if rows is None else rows
    rep = service.repertoire() if repertoire is None else repertoire
    linked, n = links(), 0
    for family, voicing in (('anthem', ''), ('organ', 'organ')):
        for item, dates in rep.get(family, []):
            if service.hymns(item) or find(rows, item, linked) or unknown(item):
                continue
            title, composer, years = split_piece(item)
            rows.append({c: '' for c in COLUMNS} | {'Title': title, 'Composer': composer, 'Years': years,
                                                     'Season': season_of(dates), 'Voicing': voicing})
            n += 1
    return rows, n


# ------------------------------------------------------------------ what plugins add
def shown(rows):
    """The catalog as the planner shows it: what a parish's plugins make of it (plugin.py's library(rows), say
    from a music library kept elsewhere). The catalog itself is not changed."""
    import plugins
    for name, m in plugins.modules().items():
        if hasattr(m, 'library'):
            try:
                rows = m.library([dict(r) for r in rows])
            except Exception as e:                       # a broken plugin shouldn't stop the page
                sys.stderr.write(f'  plugin {name}: library() failed: {e}\n')
    return rows


def plugin_save(row, pdf):
    """A plugin that keeps pieces in a catalog of its own (plugin.py's library_save(row, pdf)) keeps this one there:
    -> (the row as it has it, with its ID and File, what it has to say) or None when no plugin takes it."""
    import plugins
    for m in plugins.modules().values():
        if hasattr(m, 'library_save'):
            got = m.library_save(dict(row), pdf)
            if got:
                return got
    return None


def plugin_files():
    """The PDFs a plugin looks after (plugin.py's library_files()), which Look for new PDFs leaves to it."""
    import plugins
    out = set()
    for m in plugins.modules().values():
        if hasattr(m, 'library_files'):
            try:
                out |= {os.path.basename(str(f).replace('\\', '/')).lower() for f in m.library_files()}
            except Exception:
                pass
    return out


# ------------------------------------------------------------------ PDFs in the score folders
CATALOG_NO = re.compile(r'^((?:Op|BWV|HWV|SWV|SSWV|SV|KV|K|RV|WAB|Hob|D|TWV|BuxWV|ZWV|Z|FVB|MWV)\.?_?\d+[a-z]?(?:_\d+)?)-(.+)$', re.I)


def parse_name(filename, pattern='{composer}-{title}'):
    """'Fauré-Op_048-Requiem.pdf' -> {Composer: Fauré, Catalog no.: Op. 48, Title: Requiem}. A name that doesn't
    fit the pattern becomes the title alone. An arranger after the title ('Gruber-Silent_Night-arr_Paulus.pdf')
    joins the composer: 'Gruber, arr. Paulus'."""
    stem = os.path.splitext(os.path.basename(filename))[0]
    pat = os.path.splitext(pattern)[0] if pattern.lower().endswith('.pdf') else pattern
    rx = re.escape(pat)
    for k in ('composer', 'title', 'catalog', 'season'):
        rx = rx.replace(re.escape('{' + k + '}'), f'(?P<{k}>.+?)' if k != 'title' else f'(?P<{k}>.+)')
    m = re.fullmatch(rx, stem)
    got = {k: v for k, v in (m.groupdict() if m else {'title': stem}).items()}
    out = {'Composer': got.get('composer', ''), 'Title': got.get('title', stem), 'Catalog no.': got.get('catalog', '')}
    a = re.search(r'[-_]arr[._]+([^-]+)$', out['Title'])
    arranger = a.group(1) if a and a.start() else ''
    if arranger:
        out['Title'] = out['Title'][:a.start()]
    if not out['Catalog no.']:
        c = CATALOG_NO.match(out['Title'])
        if c:
            out['Catalog no.'], out['Title'] = c.group(1), c.group(2)
    if out['Catalog no.']:
        p = re.match(r'([A-Za-z]+)\.?_?0*(\d.*)$', out['Catalog no.'])
        if p:
            letters = p.group(1)
            out['Catalog no.'] = (letters.capitalize() + '.' if letters.lower() == 'op' else letters.upper()
                                  if len(letters) <= 3 else letters) + ' ' + p.group(2).replace('_', '/')
    for k in out:
        out[k] = re.sub(r'\s+', ' ', out[k].replace('_', ' ')).strip()
    out['Composer'] = re.sub(r'\s+([A-Z])$', r', \1', out['Composer'])        # Thomson_R -> Thomson, R
    if arranger:
        arr = re.sub(r'\s+([A-Z])$', r' (\1)', re.sub(r'\s+', ' ', arranger.replace('_', ' ')).strip())
        out['Composer'] = f"{out['Composer']}, arr. {arr}" if out['Composer'] else 'arr. ' + arr
    return out


def _found(s, skip):
    """(the PDF's path inside its score folder, whether that's an organ folder) for each PDF in the score folders"""
    organ = organ_folders(s)
    return [(f, os.path.realpath(folder) in organ) for folder in score_folders(s) for f in _files(folder, skip)]


def _files(folder, skip):
    for d, subs, files in os.walk(folder):
        subs[:] = sorted(s for s in subs if s.lower() not in skip and not s.startswith(('.', '_')) and s != 'backups')
        for f in sorted(files):
            if f.lower().endswith('.pdf'):
                yield os.path.relpath(os.path.join(d, f), folder).replace(os.sep, '/')


def scan(rows=None, s=None):
    """What's in the score folders and not in the catalog, and the other way about.
    -> {'new': [draft rows], 'moved': [[row's file, where it is now]], 'missing': [files]}"""
    s = settings() if s is None else s
    rows = read() if rows is None else rows
    skip = {x.lower() for x in _list(s.get('skip folders'))}
    seasons, pattern = folder_seasons(s), s.get('names') or '{composer}-{title}'
    found_in = _found(s, skip)
    found, organ = [f for f, _ in found_in], {f for f, o in found_in if o}
    have = {r['File'] for r in rows if r['File']}
    by_name = {}
    for f in found:
        by_name.setdefault(os.path.basename(f).lower(), []).append(f)
    out = {'new': [], 'moved': [], 'missing': []}
    for r in rows:
        if r['File'] and r['File'] not in found:
            elsewhere = [f for f in by_name.get(os.path.basename(r['File']).lower(), []) if f not in have]
            (out['moved'].append([r['File'], elsewhere[0]]) if len(elsewhere) == 1 else out['missing'].append(r['File']))
    moved_to, theirs = {b for _, b in out['moved']}, plugin_files()
    for f in found:
        if f in have or f in moved_to or os.path.basename(f).lower() in theirs:      # a plugin looks after it
            continue
        top = f.split('/')[0].lower() if '/' in f else ''
        draft = {c: '' for c in COLUMNS} | parse_name(f, pattern) | {'Format': 'PDF', 'File': f, 'Season': seasons.get(top, ''),
                                                                     'Voicing': 'organ' if f in organ else ''}
        same = find(rows, piece(draft))
        out['new'].append(draft | ({'Matches': piece(same)} if same else {}))     # keeping it gives that row its PDF
    return out


def apply_moves(rows, moved):
    for old, new in moved:
        for r in rows:
            if r['File'] == old:
                r['File'] = new
    return rows


def _comps(composer):
    """The composer's surname and the arranger's: 'Gruber, arr. Paulus' -> {'gruber', 'paulus'}"""
    text = composer or ''
    a = re.search(r'\barr\.?\s+(.+)$', text)
    out = {_comp(text[:a.start()].rstrip(' ,('))} if a else {_comp(text)}
    if a:
        out.add(_comp(a.group(1)))
    return out - {''}


def _comp(composer):
    """'Thomas Tallis (c. 1505-1585)', 'Tallis', 'Thomson, R' -> the surname, for matching names to files."""
    name = re.sub(r'\(.*?\)', '', composer or '').strip()
    name = name.split(',')[0] if ',' in name else name
    return norm(name.split()[-1]) if name.split() else ''


def pdfs(rows=None, s=None):
    """The PDF on this computer for each piece: its File if that's there, else a PDF in the score folders whose
    name gives the same title (or the start of it) and composer. -> {piece: file}"""
    s = settings() if s is None else s
    rows = read() if rows is None else rows
    if not score_folders(s):
        return {}
    skip = {x.lower() for x in _list(s.get('skip folders'))}
    pattern = s.get('names') or '{composer}-{title}'
    found = [(f, parse_name(f, pattern), catalog_nos(os.path.basename(f))) for f, _ in _found(s, skip)]
    out = {}
    for r in rows:
        if r['File'] and score_path(r['File'], s):
            out[piece(r)] = r['File']
            continue
        t, c = norm(r['Title']), _comps(r['Composer'])
        nos = catalog_nos(r['Catalog no.'] + ' ' + r['Title'])
        if len(t) < 4:
            continue
        for f, d, fnos in found:
            ft = norm(d['Title'])
            if c and d['Composer'] and not c & _comps(d['Composer']):
                continue
            if nos and fnos and not nos & fnos:          # the same title, another work: BWV 553 is not BWV 531
                continue
            if ft == t or (len(ft) >= 8 and (t.startswith(ft) or ft.startswith(t))) or (
                    c and nos & fnos):                   # Fugue in A minor, BWV 543/2: BWV 543's PDF
                out[piece(r)] = f
                break
    return out


# Which slots a piece is offered for, when its "Used as" doesn't say: its Voicing, else its title. Organ music
# names an instrument and no voices; a title naming an organ form (voluntary, toccata, BWV 525-771: Bach's organ
# works) and no voices is taken as organ music. The page shows this answer (rows_for_page), so the planner's list
# and where an added PDF is filed always agree.
ORGAN_VOICING = re.compile(r'\b(organ|keyboard|piano|harpsichord)\b', re.I)
VOICES = re.compile(r'\b(s?a?t?b|satb|ssa|sab|ttbb|ttb|unison|choir|voices?|treble|soprano|alto|tenor|bass|cantor)\b', re.I)
ORGAN_TITLE = re.compile(r'\b(voluntary|prelude|fugue|toccata|invention|trio|improvisation|organ|fantasia|postlude|'
                         r'chorale prelude|trumpet tune|partita|sortie|offertoire|carillon|almain|pavan|galliard)\b|'
                         r'\bBWV\s*[5-7]\d\d\b', re.I)


def used_for(row):
    """'choir', 'organ', 'both', 'canticle', or 'responses': what the planner offers the piece for. Organ music
    (its Voicing, else its title) comes first, so organ versets on the Magnificat stay organ music."""
    said = (row.get('Used as') or '').strip().lower()
    if said in USES:
        return said
    voicing, title = row.get('Voicing') or '', row.get('Title') or ''
    if voicing and ORGAN_VOICING.search(voicing) and not VOICES.search(voicing):
        return 'organ'
    if CANTICLE_TITLE.search(title):
        return 'canticle'
    if RESPONSES_TITLE.search(title):
        return 'responses'
    if voicing:
        return 'choir'
    return 'organ' if ORGAN_TITLE.search(title) and not VOICES.search(title) else 'choir'


# The Evensong slots (services.txt) a canticle or a set of responses is offered in, by its title: a setting names
# the canticle it sets, in English, Latin, or German (Schütz's "Meine Seele erhebt den Herren" is a Magnificat,
# his "Canticum Simeonis" a Nunc dimittis); a title naming neither (an "Evening Service", or "Used as: canticle"
# on a title that says nothing) is taken as both, the way an evening service is usually sung.
MAGNIFICAT = re.compile(r'\b(magnificat|meine seele erhebt|canticle of mary|song of mary)\b', re.I)
NUNC = re.compile(r'\b(nunc dimittis|canticum simeonis|song of simeon)\b', re.I)
CANTICLE_TITLE = re.compile(MAGNIFICAT.pattern + '|' + NUNC.pattern + r'|\bevening (service|canticles)\b', re.I)
RESPONSES_TITLE = re.compile(r'\b(preces|responses)\b', re.I)
SLOTS = ('magnificat', 'nunc dimittis', 'preces')
# "Magnificat and Nunc dimittis in D major", "Magnificat & Nunc dimittis, Great Service": the two canticles named
# together, and what follows (the key or the service's name)
BOTH_NAMED = re.compile(r'^\s*magnificat\s*(?:and|&|,)?\s*nunc dimittis\b[\s,:]*(.*)$', re.I)


def slot_titles(row):
    """{slot: what the piece is called there} for a canticle setting or a set of responses, else {}. A setting of
    both canticles is named for each in its own slot, as a record of services writes them: "Magnificat and Nunc
    dimittis in D major" is "Magnificat in D major" and "Nunc dimittis in D major"; "... Great Service" is
    "Magnificat (Great Service)". A title that names neither canticle keeps its whole self, in brackets."""
    use, title = used_for(row), (row.get('Title') or '').strip()
    if use == 'responses':
        return {'preces': title}
    if use != 'canticle':
        return {}
    mag, nunc = bool(MAGNIFICAT.search(title)), bool(NUNC.search(title))
    if mag != nunc:
        return {'magnificat' if mag else 'nunc dimittis': title}
    both = BOTH_NAMED.match(title)
    rest = both.group(1).strip() if both else title
    name = lambda c: c if not rest else f'{c} {rest}' if re.match(r'(in|on|for)\b', rest, re.I) else f'{c} ({rest})'
    return {'magnificat': name('Magnificat'), 'nunc dimittis': name('Nunc dimittis')}


def is_organ(row):
    """Organ alone (used_for)."""
    return used_for(row) == 'organ'


def catalog_nos(text):
    """'Prelude in A minor, BWV 543/1' -> {'bwv543'}; 'Op. 122, No. 5' -> {'op122'}: the work, not its part.
    A file's 'Bach-BWV_0553-0560-8_Kleine...' is each of BWV 553 to 560."""
    out = set()
    for k, a, b in re.findall(r'(?<![A-Za-z])(Op|BWV|HWV|SWV|SV|KV|K|RV|WAB|Hob|TWV|BuxWV|ZWV|Z|FW|MB|FVB|P)\.?[\s_]*(\d+)(?:-(\d+)(?=-))?',
                              text or '', re.I):
        lo, hi = int(a), int(b) if b else int(a)
        out |= {k.lower() + str(n) for n in range(lo, hi + 1 if lo <= hi <= lo + 50 else lo + 1)}
    return out


def score_path(file, s=None):
    """The PDF a row's File names, on this computer; never anything outside a score folder, nor anything but a PDF
    (the launcher opens it with whatever program the computer uses for that kind of file)."""
    if not str(file).lower().endswith('.pdf'):
        return None
    for folder in score_folders(s):
        p = os.path.realpath(os.path.join(folder, file))
        if p.startswith(os.path.realpath(folder) + os.sep) and os.path.isfile(p):
            return p
    return None


def place_pdf(row, data, s=None):
    """Put a PDF added in the planner into the first score folder, named by the 'file new pdfs' rule (or as it
    came); organ music goes into the first organ folder, if there is one. -> its File path"""
    s = settings() if s is None else s
    folders = score_folders(s)
    organ = [f for f in folders if os.path.realpath(f) in organ_folders(s)]
    if organ and is_organ(row):
        folders = organ + [f for f in folders if f not in organ]
    if not folders:
        raise ValueError('no score folder is set: add "score folders:" to parish/library/library.txt')
    if not data.startswith(b'%PDF'):
        raise ValueError('that file is not a PDF')
    rule = s.get('file new pdfs') or '{composer}-{title}.pdf'
    us = lambda v: re.sub(r'[\\/:*?"<>|]', '', re.sub(r'\s+', '_', (v or '').strip()))
    vals = {'composer': us(row['Composer']) or 'Anonymous', 'title': us(row['Title']),
            'catalog': us(row['Catalog no.'].replace('.', '')), 'season': ''}
    # {season}: the folder that holds this season's music, as the person named it (folder seasons:), if there is one
    fs = folder_seasons(s)
    here = sorted(os.listdir(folders[0])) if os.path.isdir(folders[0]) else []
    vals['season'] = next((f for f in here if os.path.isdir(os.path.join(folders[0], f))
                           and fs.get(f.lower(), None) == row['Season']), '')
    rel = re.sub(r'/+', '/', rule.format(**vals)).strip('/')
    rel = re.sub(r'(^|/)[-_]+|[-_]+(?=\.pdf$)|(?<=-)-+', r'\1', rel)       # what an empty {catalog} leaves behind
    if not rel.lower().endswith('.pdf'):
        rel += '.pdf'
    dest = os.path.realpath(os.path.join(folders[0], rel))
    if not dest.startswith(os.path.realpath(folders[0]) + os.sep):
        raise ValueError('that name would go outside the score folder')
    if os.path.exists(dest):
        raise ValueError(f'there is already a {rel}')
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    open(dest, 'wb').write(data)
    return rel


# ------------------------------------------------------------------ for the page
def folder_status(s=None):
    """Whether this computer has a score folder, or which listed ones it looked for. The page is built once and
    committed, so the launcher tells it again on each computer (serve.py's /api/ping)."""
    s = settings() if s is None else s
    found = score_folders(s)
    return {'folders': bool(found), 'pdfs': pdfs(shown(read()), s) if found else {},
            'unfound': [] if found else [os.path.expanduser(f) for f in _list(s.get('score folders'), r';')]}


def rows_for_page(rows=None):
    """The rows the page shows, each with _for (used_for's answer) and, for a canticle or responses, _slots
    (slot_titles'), so the page doesn't decide them again."""
    out = []
    for r in shown(read() if rows is None else rows):
        slots = slot_titles(r)
        out.append(dict(r, _for=used_for(r), **({'_slots': slots} if slots else {})))
    return out


def page_data():
    s = settings()
    return {'rows': rows_for_page(), **folder_status(s), 'pdfs': {}, 'seasons': list(SEASONS), 'formats': list(FORMATS),
            'links': links(), 'uses': list(USES), 'slots': list(SLOTS),
            'where': os.path.relpath(catalog_file(s), paths.HOME).replace(os.sep, '/')
            if catalog_file(s).startswith(paths.HOME) else catalog_file(s)}


def main():
    a = sys.argv[1:]
    if a and a[0] == 'from-record':
        rows, n = from_record()
        print(f'{n} pieces added from the record -> {write(rows)}')
    elif a and a[0] == 'scan':
        r = scan()
        for x in r['new']:
            print('new:    ', x['File'], '->', piece(x), f"({x['Season'] or 'any time'})")
        for old, new in r['moved']:
            print('moved:  ', old, '->', new)
        for f in r['missing']:
            print('missing:', f)
        if not score_folders():
            print('no score folders set on this computer (score folders: in parish/library/library.txt)')
    else:
        rows = read()
        for season in SEASONS + ('',):
            these = [r for r in rows if r['Season'] == season]
            if these:
                print(f'{season or "any time"} ({len(these)})')
                for r in these:
                    print('   ', piece(r), f"[{r['Format']}]" if r['Format'] else '')
        if not rows:
            print('no library yet:', catalog_file())


if __name__ == '__main__':
    main()
