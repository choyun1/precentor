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
            key, sep, value = re.sub(r'\s+#.*$', '', line).partition(':')
            if sep and key.strip() and not re.fullmatch(r'[A-Za-z]', key.strip()):   # C:\... is a path, not a key
                out[key.strip().lower()] = value.strip()
    return out


def settings():
    return _settings_file(os.path.join(DIR, 'library.txt'), {})


def _list(text, sep=r'[;,]'):
    return [x.strip() for x in re.split(sep, text or '') if x.strip()]


def catalog_file(config=None):
    config = settings() if config is None else config
    return os.path.expanduser(config['catalog']) if config.get('catalog') else os.path.join(DIR, 'catalog.csv')


def _folders(config, key):
    return [os.path.expanduser(folder) for folder in _list(config.get(key), r';')]


def score_folders(config=None):
    """The score folders this computer has (the organ folders too): list each computer's, and each uses its own."""
    config = settings() if config is None else config
    out = []
    for folder in _folders(config, 'score folders') + _folders(config, 'organ folders'):
        if os.path.isdir(folder) and folder not in out:
            out.append(folder)
    return out


def organ_folders(config=None):
    config = settings() if config is None else config
    return {os.path.realpath(folder) for folder in _folders(config, 'organ folders') if os.path.isdir(folder)}


def folder_seasons(config=None):
    """'Advent = advent, Christmas = christmas epiphany, General = any' -> {'advent': 'advent', ...} (first season)"""
    config = settings() if config is None else config
    out = {}
    for pair in _list(config.get('folder seasons'), r',|;'):
        folder, _, season = pair.partition('=')
        season = (season.split() or [''])[0].lower()
        out[folder.strip().lower()] = '' if season in ('any', 'all', '') else season
    return out


# ------------------------------------------------------------------ the catalog
def norm(text):
    text = unicodedata.normalize('NFKD', text or '').encode('ascii', 'ignore').decode()
    return re.sub(r'[^a-z0-9]', '', text.lower())


def surname(composer):
    name = re.sub(r'\(.*?\)', '', composer or '').strip()
    return norm(name.split()[-1]) if name else ''


def read(path=None):
    path = path or catalog_file()
    if not os.path.exists(path):
        return []
    with open(path, encoding='utf-8-sig', newline='') as file:
        rows = [{column: (row.get(column) or '').strip() for column in COLUMNS} | {key: (value or '').strip() for key, value in row.items() if key and key not in COLUMNS}
                for row in csv.DictReader(file)]
    return [row for row in rows if row['Title']]


def in_git(path):
    """Whether the catalog is in the parish's (git) folder, so Undo covers it."""
    import history
    full_path = os.path.abspath(path)
    return full_path.startswith(os.path.abspath(paths.HOME) + os.sep) and bool(history.repo_of(full_path))


def write(rows, path=None):
    """Write the catalog; a copy of the old one is kept (in backups/ beside it) when it isn't in git."""
    path = path or catalog_file()
    os.makedirs(os.path.dirname(path) or '.', exist_ok=True)
    if os.path.exists(path) and not in_git(path):
        backups = os.path.join(os.path.dirname(path), 'backups')
        os.makedirs(backups, exist_ok=True)
        shutil.copy2(path, os.path.join(backups, dt.datetime.now().strftime('catalog-%Y%m%d-%H%M%S.csv')))
    give_ids(rows)
    extra = [key for row in rows for key in row if key not in COLUMNS]
    cols = COLUMNS + list(dict.fromkeys(extra))
    with open(path, 'w', encoding='utf-8', newline='') as file:
        writer = csv.DictWriter(file, cols, extrasaction='ignore')
        writer.writeheader()
        writer.writerows(sorted(rows, key=lambda row: (surname(row['Composer']), norm(row['Title']))))
    return path


def give_ids(rows):
    """An ID (L0001, L0002…) for each row without one."""
    n = max([int(match.group(1)) for have_row in rows for match in [re.fullmatch(r'L(\d+)', have_row.get('ID') or '')] if match] + [0])
    for row in rows:
        if not row.get('ID'):
            n += 1
            row['ID'] = f'L{n:04d}'
    return rows


def by_id(rows, i):
    return next((row for row in rows if i and row.get('ID') == i), None)


# ------------------------------------------------------------------ what the record calls a piece
def links_file():
    return os.path.join(os.path.dirname(catalog_file()), 'links.csv')


def links(path=None):
    """{what the record calls it: ID}"""
    path = path or links_file()
    if not os.path.exists(path):
        return {}
    with open(path, encoding='utf-8-sig', newline='') as file:
        return {(row.get('Record') or '').strip(): (row.get('ID') or '').strip() for row in csv.DictReader(file)
                if (row.get('Record') or '').strip() and (row.get('ID') or '').strip()}


def write_links(got, path=None):
    path = path or links_file()
    os.makedirs(os.path.dirname(path) or '.', exist_ok=True)
    with open(path, 'w', encoding='utf-8', newline='') as file:
        writer = csv.writer(file)
        writer.writerow(['Record', 'ID'])
        writer.writerows(sorted(got.items(), key=lambda x: norm(x[0])))
    return path


def piece(row):
    """The planner's way of writing it: 'Title - Composer (dates)'."""
    comp = row['Composer'] + (f" ({row['Years']})" if row.get('Years') and row['Composer'] else '')
    return f"{row['Title']} - {comp}" if comp else row['Title']


def split_piece(value):
    value = value or ''
    match = re.search(r'\s*\(([^)]*\d[^)]*)\)\s*$', value)            # the dates first: '(1944 - 2013)' has a ' - '
    rest, years = (value[:match.start()], re.sub(r'\s+-\s+', '-', match.group(1))) if match else (value, '')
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
    hits = [row for row in rows if norm(row['Title']) == norm(title)]
    if composer:
        hits = [row for row in hits if surname(row['Composer']) == surname(composer)]
    return hits[0] if hits else None


def clean(row):
    """A row as the planner sent it, checked."""
    cleaned = {column: (row.get(column) if isinstance(row.get(column), str) else '').strip() for column in COLUMNS}
    if not cleaned['Title']:
        raise ValueError('a piece needs a title')
    if cleaned['Format'] and cleaned['Format'] not in FORMATS:
        raise ValueError('Format is PDF, Octavo, or Book')
    cleaned['Season'] = cleaned['Season'].lower().replace(' ', '_')
    cleaned['Used as'] = cleaned['Used as'].lower()
    if cleaned['Used as'] and cleaned['Used as'] not in USES:
        raise ValueError('Used as is ' + ', '.join(USES[:-1]) + ' or ' + USES[-1])
    if cleaned['Season'] and cleaned['Season'] not in SEASONS:
        raise ValueError('Season is one of ' + ', '.join(SEASONS) + ', or empty for any time')
    if cleaned['Copies'] and not cleaned['Copies'].isdigit():
        raise ValueError('Copies is a number')
    return cleaned


def save(row, rows=None):
    """The Add/Edit form's piece: the row with its ID changed (every field as sent, so a field can be emptied),
    or a new one. -> (rows, the row, new?)"""
    rows = read() if rows is None else rows
    new = clean(row)
    old = by_id(rows, new['ID'])
    if old:
        old.update({key: value for key, value in new.items() if key != 'File' or value})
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
        old.update({key: value for key, value in new.items() if value and not old.get(key)})
        return rows, old, False
    rows.append(new)
    return rows, new, True


# ------------------------------------------------------------------ starting from the record
def season_of(dates):
    """The season a piece belongs to, from the dates it was sung: one season for most of them, else '' (any time).
    The season after Pentecost is half the year, so a piece sung then is taken as for any time."""
    import lectionary
    seen = [lectionary.season(dt.date.fromisoformat(date[:10])) for date in dates if re.match(r'\d{4}-\d\d-\d\d', date)]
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
            rows.append({column: '' for column in COLUMNS} | {'Title': title, 'Composer': composer, 'Years': years,
                                                     'Season': season_of(dates), 'Voicing': voicing})
            n += 1
    return rows, n


# ------------------------------------------------------------------ what plugins add
def shown(rows):
    """The catalog as the planner shows it: what a parish's plugins make of it (plugin.py's library(rows), say
    from a music library kept elsewhere). The catalog itself is not changed."""
    import plugins
    for name, module in plugins.modules().items():
        if hasattr(module, 'library'):
            try:
                rows = module.library([dict(row) for row in rows])
            except Exception as error:                       # a broken plugin shouldn't stop the page
                sys.stderr.write(f'  plugin {name}: library() failed: {error}\n')
    return rows


def plugin_save(row, pdf):
    """A plugin that keeps pieces in a catalog of its own (plugin.py's library_save(row, pdf)) keeps this one there:
    -> (the row as it has it, with its ID and File, what it has to say) or None when no plugin takes it."""
    import plugins
    for module in plugins.modules().values():
        if hasattr(module, 'library_save'):
            got = module.library_save(dict(row), pdf)
            if got:
                return got
    return None


def plugin_files():
    """The PDFs a plugin looks after (plugin.py's library_files()), which Look for new PDFs leaves to it."""
    import plugins
    out = set()
    for module in plugins.modules().values():
        if hasattr(module, 'library_files'):
            try:
                out |= {os.path.basename(str(file).replace('\\', '/')).lower() for file in module.library_files()}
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
    regex = re.escape(pat)
    for key in ('composer', 'title', 'catalog', 'season'):
        regex = regex.replace(re.escape('{' + key + '}'), f'(?P<{key}>.+?)' if key != 'title' else f'(?P<{key}>.+)')
    match = re.fullmatch(regex, stem)
    got = {group: value for group, value in (match.groupdict() if match else {'title': stem}).items()}
    out = {'Composer': got.get('composer', ''), 'Title': got.get('title', stem), 'Catalog no.': got.get('catalog', '')}
    arranged = re.search(r'[-_]arr[._]+([^-]+)$', out['Title'])
    arranger = arranged.group(1) if arranged and arranged.start() else ''
    if arranger:
        out['Title'] = out['Title'][:arranged.start()]
    if not out['Catalog no.']:
        catalog_match = CATALOG_NO.match(out['Title'])
        if catalog_match:
            out['Catalog no.'], out['Title'] = catalog_match.group(1), catalog_match.group(2)
    if out['Catalog no.']:
        number_match = re.match(r'([A-Za-z]+)\.?_?0*(\d.*)$', out['Catalog no.'])
        if number_match:
            letters = number_match.group(1)
            out['Catalog no.'] = (letters.capitalize() + '.' if letters.lower() == 'op' else letters.upper()
                                  if len(letters) <= 3 else letters) + ' ' + number_match.group(2).replace('_', '/')
    for key in out:
        out[key] = re.sub(r'\s+', ' ', out[key].replace('_', ' ')).strip()
    out['Composer'] = re.sub(r'\s+([A-Z])$', r', \1', out['Composer'])        # Thomson_R -> Thomson, R
    if arranger:
        arr = re.sub(r'\s+([A-Z])$', r' (\1)', re.sub(r'\s+', ' ', arranger.replace('_', ' ')).strip())
        out['Composer'] = f"{out['Composer']}, arr. {arr}" if out['Composer'] else 'arr. ' + arr
    return out


def _found(config, skip):
    """(the PDF's path inside its score folder, whether that's an organ folder) for each PDF in the score folders"""
    organ = organ_folders(config)
    return [(file, os.path.realpath(folder) in organ) for folder in score_folders(config) for file in _files(folder, skip)]


def _files(folder, skip):
    for folder_path, subs, files in os.walk(folder):
        subs[:] = sorted(sub for sub in subs if sub.lower() not in skip and not sub.startswith(('.', '_')) and sub != 'backups')
        for name in sorted(files):
            if name.lower().endswith('.pdf'):
                yield os.path.relpath(os.path.join(folder_path, name), folder).replace(os.sep, '/')


def scan(rows=None, config=None):
    """What's in the score folders and not in the catalog, and the other way about.
    -> {'new': [draft rows], 'moved': [[row's file, where it is now]], 'missing': [files]}"""
    config = settings() if config is None else config
    rows = read() if rows is None else rows
    skip = {x.lower() for x in _list(config.get('skip folders'))}
    seasons, pattern = folder_seasons(config), config.get('names') or '{composer}-{title}'
    found_in = _found(config, skip)
    found, organ = [found_file for found_file, _ in found_in], {found_file for found_file, is_organ in found_in if is_organ}
    have = {have_row['File'] for have_row in rows if have_row['File']}
    by_name = {}
    for file in found:
        by_name.setdefault(os.path.basename(file).lower(), []).append(file)
    out = {'new': [], 'moved': [], 'missing': []}
    for row in rows:
        if row['File'] and row['File'] not in found:
            elsewhere = [found_file for found_file in by_name.get(os.path.basename(row['File']).lower(), []) if found_file not in have]
            (out['moved'].append([row['File'], elsewhere[0]]) if len(elsewhere) == 1 else out['missing'].append(row['File']))
    moved_to, theirs = {target for _, target in out['moved']}, plugin_files()
    for file in found:
        if file in have or file in moved_to or os.path.basename(file).lower() in theirs:      # a plugin looks after it
            continue
        top = file.split('/')[0].lower() if '/' in file else ''
        draft = {column: '' for column in COLUMNS} | parse_name(file, pattern) | {'Format': 'PDF', 'File': file, 'Season': seasons.get(top, ''),
                                                                     'Voicing': 'organ' if file in organ else ''}
        same = find(rows, piece(draft))
        out['new'].append(draft | ({'Matches': piece(same)} if same else {}))     # keeping it gives that row its PDF
    return out


def apply_moves(rows, moved):
    for old, new in moved:
        for row in rows:
            if row['File'] == old:
                row['File'] = new
    return rows


def _comps(composer):
    """The composer's surname and the arranger's: 'Gruber, arr. Paulus' -> {'gruber', 'paulus'}"""
    text = composer or ''
    arranger = re.search(r'\barr\.?\s+(.+)$', text)
    out = {_comp(text[:arranger.start()].rstrip(' ,('))} if arranger else {_comp(text)}
    if arranger:
        out.add(_comp(arranger.group(1)))
    return out - {''}


def _comp(composer):
    """'Thomas Tallis (c. 1505-1585)', 'Tallis', 'Thomson, R' -> the surname, for matching names to files."""
    name = re.sub(r'\(.*?\)', '', composer or '').strip()
    name = name.split(',')[0] if ',' in name else name
    return norm(name.split()[-1]) if name.split() else ''


def pdfs(rows=None, config=None):
    """The PDF on this computer for each piece: its File if that's there, else a PDF in the score folders whose
    name gives the same title (or the start of it) and composer. -> {piece: file}"""
    config = settings() if config is None else config
    rows = read() if rows is None else rows
    if not score_folders(config):
        return {}
    skip = {x.lower() for x in _list(config.get('skip folders'))}
    pattern = config.get('names') or '{composer}-{title}'
    found = [(found_file, parse_name(found_file, pattern), catalog_nos(os.path.basename(found_file))) for found_file, _ in _found(config, skip)]
    out = {}
    for row in rows:
        if row['File'] and score_path(row['File'], config):
            out[piece(row)] = row['File']
            continue
        title, composers = norm(row['Title']), _comps(row['Composer'])
        nos = catalog_nos(row['Catalog no.'] + ' ' + row['Title'])
        if len(title) < 4:
            continue
        for file, draft, fnos in found:
            file_title = norm(draft['Title'])
            if composers and draft['Composer'] and not composers & _comps(draft['Composer']):
                continue
            if nos and fnos and not nos & fnos:          # the same title, another work: BWV 553 is not BWV 531
                continue
            if file_title == title or (len(file_title) >= 8 and (title.startswith(file_title) or file_title.startswith(title))) or (
                    composers and nos & fnos):                   # Fugue in A minor, BWV 543/2: BWV 543's PDF
                out[piece(row)] = file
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
    name = lambda canticle: canticle if not rest else f'{canticle} {rest}' if re.match(r'(in|on|for)\b', rest, re.I) else f'{canticle} ({rest})'
    return {'magnificat': name('Magnificat'), 'nunc dimittis': name('Nunc dimittis')}


def is_organ(row):
    """Organ alone (used_for)."""
    return used_for(row) == 'organ'


def catalog_nos(text):
    """'Prelude in A minor, BWV 543/1' -> {'bwv543'}; 'Op. 122, No. 5' -> {'op122'}: the work, not its part.
    A file's 'Bach-BWV_0553-0560-8_Kleine...' is each of BWV 553 to 560."""
    out = set()
    for kind, first, last in re.findall(r'(?<![A-Za-z])(Op|BWV|HWV|SWV|SV|KV|K|RV|WAB|Hob|TWV|BuxWV|ZWV|Z|FW|MB|FVB|P)\.?[\s_]*(\d+)(?:-(\d+)(?=-))?',
                              text or '', re.I):
        low, high = int(first), int(last) if last else int(first)
        out |= {kind.lower() + str(n) for n in range(low, high + 1 if low <= high <= low + 50 else low + 1)}
    return out


def score_path(file, config=None):
    """The PDF a row's File names, on this computer; never anything outside a score folder, nor anything but a PDF
    (the launcher opens it with whatever program the computer uses for that kind of file)."""
    if not str(file).lower().endswith('.pdf'):
        return None
    for folder in score_folders(config):
        path = os.path.realpath(os.path.join(folder, file))
        if path.startswith(os.path.realpath(folder) + os.sep) and os.path.isfile(path):
            return path
    return None


def place_pdf(row, data, config=None):
    """Put a PDF added in the planner into the first score folder, named by the 'file new pdfs' rule (or as it
    came); organ music goes into the first organ folder, if there is one. -> its File path"""
    config = settings() if config is None else config
    folders = score_folders(config)
    organ = [folder for folder in folders if os.path.realpath(folder) in organ_folders(config)]
    if organ and is_organ(row):
        folders = organ + [folder for folder in folders if folder not in organ]
    if not folders:
        raise ValueError('no score folder is set: add "score folders:" to parish/library/library.txt')
    if not data.startswith(b'%PDF'):
        raise ValueError('that file is not a PDF')
    rule = config.get('file new pdfs') or '{composer}-{title}.pdf'
    underscored = lambda value: re.sub(r'[\\/:*?"<>|]', '', re.sub(r'\s+', '_', (value or '').strip()))
    vals = {'composer': underscored(row['Composer']) or 'Anonymous', 'title': underscored(row['Title']),
            'catalog': underscored(row['Catalog no.'].replace('.', '')), 'season': ''}
    # {season}: the folder that holds this season's music, as the person named it (folder seasons:), if there is one
    fs = folder_seasons(config)
    here = sorted(os.listdir(folders[0])) if os.path.isdir(folders[0]) else []
    vals['season'] = next((folder for folder in here if os.path.isdir(os.path.join(folders[0], folder))
                           and fs.get(folder.lower(), None) == row['Season']), '')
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
def folder_status(config=None):
    """Whether this computer has a score folder, or which listed ones it looked for. The page is built once and
    committed, so the launcher tells it again on each computer (serve.py's /api/ping)."""
    config = settings() if config is None else config
    found = score_folders(config)
    return {'folders': bool(found), 'pdfs': pdfs(shown(read()), config) if found else {},
            'unfound': [] if found else [os.path.expanduser(folder) for folder in _list(config.get('score folders'), r';')]}


def rows_for_page(rows=None):
    """The rows the page shows, each with _for (used_for's answer) and, for a canticle or responses, _slots
    (slot_titles'), so the page doesn't decide them again."""
    out = []
    for row in shown(read() if rows is None else rows):
        slots = slot_titles(row)
        out.append(dict(row, _for=used_for(row), **({'_slots': slots} if slots else {})))
    return out


def page_data():
    config = settings()
    return {'rows': rows_for_page(), **folder_status(config), 'pdfs': {}, 'seasons': list(SEASONS), 'formats': list(FORMATS),
            'links': links(), 'uses': list(USES), 'slots': list(SLOTS),
            'where': os.path.relpath(catalog_file(config), paths.HOME).replace(os.sep, '/')
            if catalog_file(config).startswith(paths.HOME) else catalog_file(config)}


def main():
    args = sys.argv[1:]
    if args and args[0] == 'from-record':
        rows, n = from_record()
        print(f'{n} pieces added from the record -> {write(rows)}')
    elif args and args[0] == 'scan':
        result = scan()
        for x in result['new']:
            print('new:    ', x['File'], '->', piece(x), f"({x['Season'] or 'any time'})")
        for old, new in result['moved']:
            print('moved:  ', old, '->', new)
        for file in result['missing']:
            print('missing:', file)
        if not score_folders():
            print('no score folders set on this computer (score folders: in parish/library/library.txt)')
    else:
        rows = read()
        for season in SEASONS + ('',):
            these = [season_row for season_row in rows if season_row['Season'] == season]
            if these:
                print(f'{season or "any time"} ({len(these)})')
                for result in these:
                    print('   ', piece(result), f"[{result['Format']}]" if result['Format'] else '')
        if not rows:
            print('no library yet:', catalog_file())


if __name__ == '__main__':
    main()
