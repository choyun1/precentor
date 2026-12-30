#!/usr/bin/env python3
"""Build Precentor: site/index.html, opened straight from your folder (no server needed).

    python tools/browser.py            # refresh data; draw notation for new or changed chants
    python tools/browser.py --redraw   # redraw every chant's notation

Reads the chants and catalogs (chants/, parish/chants/), parish/chant_notes.csv, texts/, moods.txt,
parish/legacy/history.csv and parish/sundays/. Writes parish/site/ (or site/ without a parish folder).
"""
import argparse, csv, glob, json, os, re, shutil, subprocess, sys, tempfile, urllib.parse

TOOLS = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(TOOLS)
sys.path.insert(0, TOOLS)
import build, chantinfo, lectionary, paths, pointed       # noqa: E402
import datetime as dt
SITE = paths.SITE


def read_csv(path):
    if not os.path.exists(path):
        return []
    with open(path, encoding='utf-8', newline='') as file:
        return list(csv.DictReader(file))


def vocabulary():
    groups = []
    for line in paths.read(os.path.join(ROOT, 'moods.txt')).splitlines():
        line = line.split('#', 1)[0].strip()
        if ':' in line:
            group, tags = line.split(':', 1)
            groups.append({'group': group.strip(), 'tags': [tag.strip() for tag in tags.split(',') if tag.strip()]})
    return groups


def tags(text):
    return [tag.strip() for tag in re.split(r'[;,]', text or '') if tag.strip()]


# ------------------------------------------------------------- notation
def draw(exe, name, out_png, chant=None):
    """The picture of a chant for the browser (chant: the chant already read, e.g. edited or transposed)."""
    chant = chant or build.read_chant(name)
    defs, score = build.prefixed(chant, 'ch')
    match = re.search(r'\\score\s*\{', score)
    score = score[match.start():build._brace_block(score, match.end() - 1)]      # the bare score, without the centring markup
    tmp = tempfile.mkdtemp()
    ly = os.path.join(tmp, 'c.ly')
    open(ly, 'w', encoding='utf-8').write('\n'.join([
        '\\version "2.24.0"', '\\paper { indent = 0 paper-width = 320\\mm line-width = 300\\mm ragged-right = ##t }',
        '\\header { tagline = ##f }', defs, score]) + '\n')
    result = subprocess.run([exe, '--png', '-dcrop', '-dresolution=220', '-dno-point-and-click', '-o', os.path.join(tmp, 'c'), ly],
                       capture_output=True, text=True)
    src = os.path.join(tmp, 'c.cropped.png')
    ok = result.returncode == 0 and os.path.exists(src)
    if ok:
        shutil.copy(src, out_png)
    else:
        sys.stderr.write(f'  could not draw {name}\n{result.stderr[-600:]}\n')
    shutil.rmtree(tmp)
    return ok


PROGRESS_EVERY = 20      # chants drawn between two progress lines


def needs_drawing(name, redraw=False):
    """Whether a chant's picture is missing or older than its file (or every picture is asked for again)."""
    ly = paths.chant_file(name)
    img = os.path.join(SITE, 'notation', name + '.png')
    return bool(ly) and (redraw or not os.path.exists(img) or os.path.getmtime(img) < os.path.getmtime(ly))


# ------------------------------------------------------------- history
def verse_span(verses):
    """[1, 2, ..., 10, 22] -> '1-10, 22': the verses sung, gaps and all."""
    runs = []
    for n in verses:
        if runs and n == runs[-1][1] + 1:
            runs[-1][1] = n
        else:
            runs.append([n, n])
    return ', '.join(f'{first}-{last}' if first != last else str(first) for first, last in runs)


def history():
    rows, filed = [], set()                     # filed: the dates a Sunday file speaks for, sung or not
    for path in sorted(glob.glob(os.path.join(paths.SUNDAYS, '[!_]*.txt'))):
        try:
            sunday = build.parse_sunday(path)
            if sunday['date']:
                filed.add(sunday['date'][:10])
            if not sunday['sung'] or not sunday['date']:
                continue
            if not sunday['choir']:                      # no choir (or no music): the psalms, said, with no chant
                for item in sunday['items']:
                    for path_, take in build.resolve(item['spec']):
                        verses = take or [verse['n'] for verse in pointed.load(path_)['verses']]
                        rows.append({'date': sunday['date'], 'text': os.path.basename(path_)[:-4], 'chant': '', 'source': 'new',
                                     'verses': verse_span(verses), 'note': 'no music that week' if sunday['no_music'] else 'no choir that week'})
                continue
            for plan in build.plan(sunday):
                name = plan['id']
                for sec in plan['sections']:
                    if sec['chant'] in ('???', '?', ''):
                        continue
                    rows.append({'date': sunday['date'], 'text': name, 'verses': verse_span([verse['n'] for verse in sec['verses']]), 'chant': sec['chant'],
                                 'note': sunday['service'] if sunday['service'] != 'Eucharist' else '', 'source': 'new'})
        except SystemExit as error:
            sys.stderr.write(f'  skipped {os.path.basename(path)}: {error}\n')
    # a Sunday's file speaks for it: the old record (frozen on the day the files took over) and the imported
    # schedule fill in only the dates without one (an unsung file waits under "Past Sundays not yet confirmed")
    legacy = [dict(legacy_row, source='legacy') for legacy_row in read_csv(paths.LEGACY_HISTORY) if legacy_row['date'][:10] not in filed]
    rows = legacy + rows
    rows += schedule_history(filed | {legacy_row['date'][:10] for legacy_row in rows})
    for row in rows:                            # one name per chant: 'Turle-5' was Turle-2 a tone down
        chant = row.get('chant') or ''
        if chant and not chant.startswith('tone:') and chant not in ('?', '???'):
            base, shift = paths.split_chant(chant)
            if shift:
                row['shift'] = shift
            row['chant'] = base
    rows.sort(key=lambda row: row['date'])
    return rows


def acp_numbers():
    """{ACP number: (chant, the psalm the ACP sets it to)} from the catalogs: a Source of 'ACP 001, 107, 181'
    with ACP Psalm '1, 50, 80' gives 1 -> Psalm 1, 107 -> 50, 181 -> 80. The parts of one psalm count once
    ('37-1, 37-2'); where the numbers and psalms don't then pair up, only the first number is taken (no guessing)."""
    out = {}
    for row in paths.catalog() + [dict(alias, Chant=alias['Alias'], **{'ACP Psalm': ''}) for alias in paths.alias_rows()]:
        match = re.search(r'ACP\s*([\d,\s]+)', row.get('Source', ''))
        if not match:
            continue
        psalms = []
        for x in (row.get('ACP Psalm') or '').split(','):
            x = x.strip()
            if x and not (psalms and x.split('-')[0] == psalms[-1].split('-')[0]):
                psalms.append(x)
        numbers = [int(n) for n in re.findall(r'\d+', match.group(1))]
        pairs = zip(numbers, psalms) if len(numbers) == len(psalms) else zip(numbers[:1], psalms[:1] or [''])
        for n, psalm in pairs:
            out.setdefault(n, (row['Chant'], psalm))
    return out


def schedule_history(have):
    """Psalms from the imported record (parish/schedule/schedule.csv) on dates the history doesn't cover."""
    path = os.path.join(paths.HOME, 'schedule', 'schedule.csv')
    acp = acp_numbers()
    out, today = [], dt.date.today().isoformat()
    for row in read_csv(path):
        if row['slot'] != 'Psalm' or row['date'] in have or row['date'] > today:
            continue
        match = re.match(r'^(.*?)\s*\(([^)]*)\)\s*$', row['item'])
        spec, music = (match.group(1).strip(), match.group(2).strip()) if match else (row['item'].strip(), '')
        chant, note = '', 'from the imported record'
        if music.upper() == 'ACP' and spec.isdigit():           # an ACP number: chant and psalm from the catalog
            if int(spec) not in acp:
                continue
            chant, psalm = acp[int(spec)]
            psalm_match = re.match(r'(\d+)(?:-(\d+))?', psalm)
            spec = (psalm_match.group(1) + (f' Part {psalm_match.group(2)}' if psalm_match.group(2) else '')) if psalm_match else ''
        elif music.lower().startswith('tone'):
            chant = 'tone:' + music[4:].replace('.', '').replace(' ', '')
        elif music and music.upper() not in ('N/A', 'ACP'):
            chant = music
        try:
            segs = build.resolve(spec.replace(' ', '') if ':' in spec else spec)
        except SystemExit:
            continue
        for path_, take in segs:
            verses = take or [verse['n'] for verse in pointed.load(path_)['verses']]
            out.append({'date': row['date'], 'text': os.path.basename(path_)[:-4],
                        'verses': verse_span(verses),
                        'chant': chant, 'source': 'schedule',      # no chant: the psalm was said (no choir that week)
                        'note': note if chant else 'no chant setting (no choir that week), from the imported record'})
    return out


def gloria_body():
    path = paths.text_file('Gloria') or os.path.join(ROOT, 'texts', 'Gloria.txt')
    if not os.path.exists(path):
        return []
    doc = pointed.load(path)
    return [[verse['n'], 0, [[line['text'], line['half'], int(line['wrap'])] for line in verse['lines']]] for verse in doc['verses']]


def unconfirmed():
    """Sunday files whose date has passed but aren't marked sung yet."""
    out = []
    today = dt.date.today().isoformat()
    for path in sorted(glob.glob(os.path.join(paths.SUNDAYS, '[!_]*.txt'))):
        try:
            sunday = build.parse_sunday(path)
        except SystemExit:
            continue
        if sunday['date'] and not sunday['sung'] and sunday['date'] <= today:
            out.append({'name': os.path.basename(path)[:-4], 'date': sunday['date'],
                        'psalms': [item['spec'] for item in sunday['items']],
                        'chants': [chant for item in sunday['items'] for chant, _ in item['chants']]})
    return out


# ------------------------------------------------------------- texts
def changed_verses(name, doc):
    """{verse: its pointing before the browser first changed it} for the verses that differ now (paths.ORIGINALS)."""
    path = os.path.join(paths.ORIGINALS, name + '.txt')
    if not os.path.exists(path):
        return {}
    now = {verse['n']: verse for verse in doc['verses']}
    return {verse['n']: [verse['n'], int(verse['dagger']), [[line['text'], line['half'], int(line['wrap'])] for line in verse['lines']]]
            for verse in pointed.load(path)['verses'] if verse['n'] in now and (verse['lines'], verse['dagger']) != (now[verse['n']]['lines'], now[verse['n']]['dagger'])}


def texts():
    moods = {}
    for row in read_csv(os.path.join(ROOT, 'texts', 'moods.csv')):
        moods.setdefault(row['text'], []).append({'verses': row['verses'], 'mood': tags(row['mood']),
                                                'type': row.get('type', ''), 'note': row.get('note', '')})
    out = []
    for path in [paths.text_file(n) for n in paths.text_names()]:
        name = os.path.splitext(os.path.basename(path))[0]
        if name == 'Gloria':
            continue
        doc = pointed.load(path)
        nums = [verse['n'] for verse in doc['verses']]
        first = doc['verses'][0]['lines'][0]['text'] if doc['verses'] else ''
        first = re.sub(r'\s+[|.*]\s*|\s*\*\s*|=', ' ', first)
        first = re.sub(r'- -|-\s+-', '', first)
        first = re.sub(r'\s+', ' ', first).strip()
        out.append({'id': name, 'title': doc['title'], 'latin': doc.get('latin') or '',
                    'verses': [min(nums), max(nums)] if nums else None, 'first': first,
                    'draft': any('unpointed' in comment.lower() for comment in doc['comments']),
                    'noGloria': any(comment.lower().startswith('no gloria patri') for comment in doc['comments']),
                    'body': [[verse['n'], int(verse['dagger']), [[line['text'], line['half'], int(line['wrap'])] for line in verse['lines']]]
                             for verse in doc['verses']],
                    'sections': moods.get(name, []), 'orig': changed_verses(name, doc)})
    def order(text):
        match = re.match(r'(Psalm|Canticle)_(\d+)', text['id'])
        return (0 if match.group(1) == 'Psalm' else 1, int(match.group(2)), text['verses'][0] if text['verses'] else 0)
    out.sort(key=order)
    return out


# ------------------------------------------------------------- calendar
NOT_OBSERVED = {}       # key or date -> name of what calendar() left out (parish.txt "not observed:")


def calendar(weeks=110, today=None):
    """Sundays and principal feasts from two weeks ago to two years ahead, with the appointed psalms."""
    rows = lectionary.table()
    start = (today or dt.date.today()) - dt.timedelta(days=14)
    planned = {}
    for path in glob.glob(os.path.join(paths.SUNDAYS, '[!_]*.txt')):
        try:
            sunday = build.parse_sunday(path)
            planned.setdefault(sunday['date'], []).append({'name': os.path.basename(path)[:-4], 'sung': sunday['sung'], 'choir': sunday['choir'], 'noMusic': sunday['no_music'],
                'chants': [chant for item in sunday['items'] for chant, _ in item['chants'] if chant not in ('???', '?')],
                'psalms': [item['spec'] for item in sunday['items']]})
        except SystemExit:
            pass
    out, day = [], start
    feasts = {'christmas_eve', 'christmas_day', 'holy_name', 'epiphany', 'presentation', 'ash_wednesday',
              'maundy_thursday', 'good_friday', 'easter_vigil', 'ascension', 'transfiguration', 'all_saints'}
    if lectionary.PARISH.get('patronal'):
        feasts.add(lectionary.PARISH['patronal'].split()[1])       # the patronal feast, on whatever day
    skip = set(lectionary.not_observed())                          # feasts and days the parish removed
    while day < start + dt.timedelta(weeks=weeks):
        key, label = lectionary.day_of(day)
        weekday_feast = day.weekday() != 6 and key in feasts
        if day.isoformat() not in planned and (day.isoformat() in skip or (weekday_feast and key in skip)):
            if day.isoformat() in skip:
                NOT_OBSERVED[day.isoformat()] = f"{lectionary.appointed(day, rows)['label']} ({day.strftime('%b')} {day.day}, {day.year})"
            else:
                NOT_OBSERVED.setdefault(key, lectionary.appointed(day, rows)['label'])
        elif day.weekday() == 6 or key in feasts:
            appointed = lectionary.appointed(day, rows)
            specs = [(psalm_spec, '') for psalm_spec in ([appointed['psalm']] if appointed['psalm'] else []) + appointed['alt']]
            if (day.month, day.day) == (12, 24) and key != 'christmas_eve':       # Advent 4 in the morning, Christmas Eve at night
                christmas_eve = lectionary.appointed(day, rows, 'christmas_eve')
                specs += [(psalm_spec, 'Christmas Eve') for psalm_spec in ([christmas_eve['psalm']] if christmas_eve['psalm'] else []) + christmas_eve['alt']]
            opts = []
            for i, (spec, also) in enumerate(specs):
                spec = spec.replace('Ps. ', '').strip()
                try:
                    segs = build.resolve(spec)
                    texts = [os.path.basename(text_path)[:-4] for text_path, _ in segs]
                    verses = None if any(verse_list is None for _, verse_list in segs) else [verse for _, verse_list in segs for verse in verse_list]
                    err = ''
                except SystemExit as error:
                    texts, verses, err = [], None, str(error)
                track = also
                if not also and key and key.startswith('proper') and appointed['alt']:
                    track = 'Track 1' if i == 0 else ('Track 2' if i == 1 else '')
                opts.append({'spec': spec, 'texts': texts, 'verses': verses, 'track': track, 'error': err})
            out.append({'date': day.isoformat(), 'label': appointed['label'], 'year': appointed['year'], 'options': opts,
                        'remove': key if weekday_feast else day.isoformat(),    # what Remove leaves out: a feast every year, a Sunday once
                        'link': lectionary.link(day, key),
                        'planned': planned.get(day.isoformat(), [])})
        day += dt.timedelta(days=1)
    return out


# ------------------------------------------------------------- main
def page_signature():
    """A fingerprint of the code the page is built from (the tools, the page, a parish's plugins), so the launcher
    can tell when a page was built by other code than it now has (after a Sync brings in an update)."""
    import hashlib
    digest = hashlib.sha1()
    files = glob.glob(os.path.join(TOOLS, '*.py')) + glob.glob(os.path.join(PAGE, '**', '*'), recursive=True)
    if paths.PARISH:
        files += [plugin_file for plugin_file in glob.glob(os.path.join(paths.PARISH, 'plugins', '*', '*'))      # plugin.* and the modules
                  if plugin_file.endswith(('.py', '.js', '.txt'))]                                    # beside them (gmail.py)
    for file in sorted(files):
        if os.path.isfile(file):
            digest.update(os.path.relpath(file, ROOT).replace(os.sep, '/').encode())
            digest.update(open(file, 'rb').read().replace(b'\r\n', b'\n'))     # the same on Windows as elsewhere
    return digest.hexdigest()[:16]


def service_data():
    """Orders of service, hymnals, past repertoire, the music library, anthem texts, and every service on record,
    for the planner."""
    import service
    by_date = {}               # every service, by name: its file's name, or its date (and occasion, two in a day)
    for entry in service.all_services():
        by_date[entry['name']] = {'date': entry['date'], 'order': entry['order'], 'items': entry['items'], 'source': entry['source'],
                              'noMusic': entry.get('no_music', False),
                              'psalms': [spec + (f" ({', '.join(chant.replace('tone:', 'Tone ') for chant in chants)})" if chants else '')
                                         for spec, chants in entry.get('psalms', [])]}
    # which lectionary day each date was or will be, to find the same Sunday in earlier years
    lect, rows = {}, lectionary.table()
    days = {service_entry['date'] for service_entry in by_date.values()} | {record['date'][:10] for record in history() if record.get('date')} | \
        {(dt.date.today() + dt.timedelta(days=i)).isoformat() for i in range(-14, 800)}
    colors, seasons = {}, {}
    for date in sorted(days):
        try:
            seasons[date] = lectionary.season(dt.date.fromisoformat(date))
            appointed = lectionary.appointed(dt.date.fromisoformat(date), rows)
            colors[date] = lectionary.color(dt.date.fromisoformat(date), appointed.get('key'))
        except Exception:
            continue
        if appointed.get('key'):
            lect[date] = [appointed['key'], appointed['year'], appointed['label'], lectionary.link(dt.date.fromisoformat(date), appointed['key'])]
    import plugins, library
    return {'lect': lect, 'colors': colors, 'seasons': seasons, 'library': library.page_data(), 'shades': lectionary.shades(), 'orders': service.ORDERS, 'hymnals': service.hymnals(), 'repertoire': service.repertoire(), 'notMusic': service.not_music(),
            'hymnHistory': service.hymn_history(), 'anthems': service.anthems(), 'byDate': by_date,
            'lessons': service.lessons(), 'meta': service.META,
            'plugins': plugins.data(), 'pluginKeys': sorted(plugins.sunday_keys()),
            'linksSignature': lectionary.links_signature()}


# ------------------------------------------------------------- plainchant psalm tones
# the spirit of each mode ("Spirit of the Gregorian modes", from Singing the Gregorian Modes)
TONE_CHARACTER = {1: 'Gravis: peace, tranquility, equilibrium',
                  2: 'Tristis: gravity, somber (transposed up a fifth it may express a certain joy, as in Haec dies)',
                  3: 'Mysticus: humble dignity',
                  4: 'Harmonicus: well ordered, "the mode without an end"',
                  5: 'Laetus: trumpeting, firmness',
                  6: 'Devotus: simple joy, confidence, filial piety',
                  7: 'Angelicus: exaltation, triumphant joy, enthusiasm',
                  8: 'Perfectus: certitude, stability, affirmation'}


def tone_voices(tone):
    """The tone as notes for the browser's playback: intonation, reciting note, mediant | reciting note, ending."""
    import tones
    evs, time = [], 0.0
    for part in ('mediant', 'termination'):
        parts = tones.formula(tone[part])
        toks = (parts['intonation'] if part == 'mediant' else []) + [parts['tenor']] + parts['cadence']
        for i, note in enumerate(toks):
            for j, (letter, flat) in enumerate(note['notes']):
                midi = tones.to_pitch(letter, tone['clef']) - 12 - (1 if flat else 0)    # the C line sounds as middle C
                last = part == 'termination' and i == len(toks) - 1 and j == len(note['notes']) - 1
                duration = 0.62 if note is parts['tenor'] else (0.42 if last else 0.14)
                evs.append([midi, round(time, 3), duration])
                time += duration
        time += 0.18
    return {'chant': evs}


def draw_tone(exe, tone, out_png, parts=('mediant', 'termination')):
    import tones
    tmp = tempfile.mkdtemp()
    ly = os.path.join(tmp, 't.ly')
    open(ly, 'w', encoding='utf-8').write('\n'.join([
        '\\version "2.24.0"', '\\paper { indent = 0 paper-width = 320\\mm line-width = 300\\mm ragged-right = ##t }',
        '\\header { tagline = ##f }', tones.score_ly(tones.formula_score(tone, parts), clef=tone['clef'])]) + '\n')
    result = subprocess.run([exe, '--png', '-dcrop', '-dresolution=220', '-dno-point-and-click', '-o', os.path.join(tmp, 't'), ly],
                       capture_output=True, text=True)
    src = os.path.join(tmp, 't.cropped.png')
    ok = result.returncode == 0 and os.path.exists(src)
    if ok:
        shutil.copy(src, out_png)
    else:
        sys.stderr.write(f"  could not draw {tone['label']}\n{result.stderr[-600:]}\n")
    shutil.rmtree(tmp)
    return ok


ROMAN_NUM = ['', 'I', 'II', 'III', 'IV', 'V', 'VI', 'VII', 'VIII']
SINGLE_ENDING = {'2': 'D', '5': 'a', '6': 'F'}           # the Liber's letter for tones with one ending


def tone_groups():
    """Each tone of the psalm-tone table with its endings: [(key, label, mode, [(name, ending), ...])].
    name is what's typed in a chant box ("tone 1g2"); every ending of a tone shares its mediant."""
    import tones
    out = []
    for key, tone in tones.TONES.items():
        n = key.split('.')[0]
        if n == 'per':
            out.append((key, 'Tonus peregrinus', 0, [('per', '')]))
            continue
        alt = 'alt' in key
        terms = tone.get('terminations') or {SINGLE_ENDING.get(n, ''): tone['termination']}
        label = f'Tone {ROMAN_NUM[int(n)]}' + (' (alternative mediant)' if alt else '')
        names = []
        for ending in terms:
            name = '6alt' if alt and n == '6' else f'{n}{ending}'          # 4c, 4A* find Tone IV's alternative by themselves
            names.append((name, ending))
        out.append((key, label, int(n), names))
    return out


def tones_data(redraw=False):
    """-> (endings, groups): every tone-and-ending as typed, with its notes for playback and a picture of the
    ending; and every tone with a picture of its intonation and mediant, which its endings share."""
    import tones
    src = max(os.path.getmtime(os.path.join(ROOT, 'reference', 'psalm_tones.json')), os.path.getmtime(tones.__file__))
    endings, groups, exe, told = [], [], None, False

    def picture(file, tone, parts):
        nonlocal exe, told
        img = os.path.join(SITE, 'notation', file)
        if redraw or not os.path.exists(img) or os.path.getmtime(img) < src:
            if not told:
                print('drawing the psalm tones…', flush=True)
                told = True
            try:
                exe = exe or build.lilypond_exe()
                draw_tone(exe, tone, img, parts)
            except SystemExit:
                pass
        return file if os.path.exists(img) else ''

    for key, label, mode, names in tone_groups():
        good = []
        for name, ending in names:
            try:
                tone = tones.tone(name)
            except SystemExit:
                continue
            safe = re.sub(r'[^A-Za-z0-9]', '_', name)
            endings.append({'name': name, 'ending': ending or ('' if mode else 'peregrinus'), 'group': key, 'label': tone['label'],
                            'mode': mode, 'clef': tone['clef'], 'voices': tone_voices(tone),
                            'img': picture(f'tone_end_{safe}.png', tone, ('termination',) if mode else ('mediant', 'termination'))})
            good.append(name)
        if not good:
            continue
        first = tones.tone(good[0])
        groups.append({'key': key, 'label': label, 'mode': mode, 'endings': good,
                       'character': TONE_CHARACTER.get(mode, 'the pilgrim tone: a different reciting note in each half; '
                                                             'traditionally for Psalm 114, In exitu Israel'),
                       'img': picture('tone_med_' + re.sub(r'[^A-Za-z0-9]', '_', key) + '.png', first, ('mediant',)) if mode else ''})
    return endings, groups


PAGE = os.path.join(TOOLS, 'browser')       # the page: page.html, style.css, and js/*.js, put together into one file


def icon_href():
    """The browser-tab icon, docs/brand/icon-small.svg, as a data: address. Every # (the colors) must be
    percent-encoded: a bare one starts the fragment, so the browser would get the SVG only up to the first color."""
    svg = re.sub(r'<!--.*?-->', '', paths.read(os.path.join(ROOT, 'docs', 'brand', 'icon-small.svg')), flags=re.S)
    svg = re.sub(r'>\s+<', '><', svg.strip())
    return 'data:image/svg+xml,' + urllib.parse.quote(svg, safe=' /:=;,.()@-')


def page_html():
    """index.html: page.html with style.css, the scripts in js/ (in the order of their numbers; they share one
    scope, so a later file may use what an earlier one defines) and the parish's plugin scripts, inline."""
    import plugins
    read = lambda *parts: paths.read(os.path.join(PAGE, *parts))
    script = ''.join(f'\n// ===== {name} =====\n' + read('js', name) for name in sorted(os.listdir(os.path.join(PAGE, 'js'))) if name.endswith('.js'))
    fonts = os.path.relpath(os.path.join(ROOT, 'style', 'fonts'), SITE).replace(os.sep, '/')
    safe = lambda text: text.replace('</script', '<\\/script')
    return (read('page.html').replace('/*ICON*/', icon_href()).replace('/*STYLE*/', read('style.css').replace('../style/fonts', fonts))
            .replace('/*SCRIPT*/', safe(script)).replace('/*PLUGINS*/', safe(plugins.scripts())))


JUNIOR = re.compile(r'\(?\b(?:jr|jun|junior)\b\.?\)?', re.I)


def label_chants(chants):
    """How a chant is named on screen, as service sheets name them: 'Turle in D minor'; a number in brackets
    where one composer has two in the same key ('Goss in F (2)'), in the order of the file names."""
    def nat(chant):
        match = re.match(r'^(.*?)-?(\d+)$', chant['id'])
        return (match.group(1), int(match.group(2))) if match else (chant['id'], 0)
    full = {}
    for chant in chants:
        full.setdefault(chant['composer'].split(',')[0].strip(), set()).add(chant['composer'].strip())
    for chant in chants:
        last, _, first = chant['composer'].partition(',')
        who = last.strip() or nat(chant)[0]
        given = JUNIOR.sub(' ', first)
        if len(full.get(last.strip(), ())) > 1 and given.strip(' ,()'):   # G. Elvey and S. Elvey
            who = ' '.join(word[0] + '.' for word in given.replace('.', ' ').replace(',', ' ').split()) + ' ' + who
            if given != first: who += ' Jr.'                            # R. Woodward Jr., J. Camidge Jr.
        key = re.sub(r'([A-G])b', r'\1♭', chant['key'] or '').replace('#', '♯')
        mode = (chant['mode'] or '').lower()
        chant['label'] = f"{who} in {key}" + (' minor' if mode.startswith('min') else '') if key else who
    same = {}
    for chant in sorted(chants, key=nat):
        same.setdefault(chant['label'], []).append(chant)
    for group in same.values():
        if len(group) > 1:
            for i, chant in enumerate(group, 1):
                chant['label'] += f' ({i})'


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--redraw', action='store_true')
    args = parser.parse_args()
    os.makedirs(os.path.join(SITE, 'notation'), exist_ok=True)

    exe = None
    chants = []
    drawn = failed = 0
    rows = paths.catalog()
    to_draw = sum(1 for row in rows if needs_drawing(row['Chant'], args.redraw))
    if to_draw >= PROGRESS_EVERY:      # a first build draws every chant, a few minutes in all: say so as it goes,
        print(f'drawing the music of {to_draw} chants with LilyPond (a few minutes the first time)…', flush=True)
    for row in rows:                   # or it looks stuck (the launcher shows these lines while it waits)
        name = row['Chant']
        ly = paths.chant_file(name)
        if not ly:
            sys.stderr.write(f'  catalog lists {name}, but {name}.ly is missing\n')
            continue
        img = os.path.join(SITE, 'notation', name + '.png')
        if needs_drawing(name, args.redraw):
            exe = exe or build.lilypond_exe()
            if draw(exe, name, img):
                drawn += 1
            else:
                failed += 1
            done = drawn + failed
            if to_draw >= PROGRESS_EVERY and (done % PROGRESS_EVERY == 0 or done == to_draw):
                print(f'  {done} of {to_draw}', flush=True)
        info = chantinfo.info(ly)
        rating = row.get('Rating', '').strip()
        shape = row.get('Single/Double') or ('Quadruple' if info['quad'] else 'Double' if info['double'] else 'Single')
        chants.append({
            'id': name, 'composer': row.get('Composer', ''), 'years': row.get('Years', ''),
            'key': row.get('Key') or info['key'].replace('♯', '#').replace('♭', 'b'),
            'mode': row.get('Mode') or info['mode'].capitalize(),
            'double': shape in ('Double', 'Quadruple'), 'quad': shape == 'Quadruple',
            'range': info['range'], 'rating': int(rating) if rating.isdigit() else None,
            'mood': tags(row.get('Mood')), 'notes': row.get('Notes', ''), 'pins': ['favorite' if x == 'favourite' else x for x in tags(row.get('Pin'))],
            'source': row.get('Source', ''), 'acp': row.get('ACP Psalm', ''),
            'img': os.path.exists(img), 'voices': info['voices'], 'phrases': info['phrases'],
            'private': row['private'],
        })
    label_chants(chants)
    tone_endings, tone_groups_data = tones_data(args.redraw)
    data = {'aliases': paths.aliases(), 'vocabulary': vocabulary(), 'chants': chants, 'tones': tone_endings, 'toneGroups': tone_groups_data, 'texts': texts(), 'history': history(), 'calendar': calendar(),
            'unconfirmed': unconfirmed(), 'gloria': gloria_body(), 'service': service_data(),
            'parish': {'name': lectionary.PARISH.get('name', ''), 'track': lectionary.PARISH.get('track', '2'),
                       'optional': build.optional_default(),
                       'notObserved': [{'key': key, 'name': NOT_OBSERVED.get(key, key)} for key in lectionary.not_observed()
                                       if key in NOT_OBSERVED or not re.fullmatch(r'\d{4}-\d{2}-\d{2}', key)]},   # not a day gone by
            'demo': bool(os.environ.get('PRECENTOR_DEMO')),      # the copy on GitHub Pages (.github/workflows/pages.yml)
            'pageSignature': page_signature(),                  # the launcher rebuilds when the code changes
            'builtOn': dt.date.today().isoformat(),             # and on a new day (a Sunday passes: History, Coming up)
            }
    with open(os.path.join(SITE, 'data.js'), 'w', encoding='utf-8') as file:
        file.write('window.PRECENTOR = ' + json.dumps(data, ensure_ascii=False, separators=(',', ':')) + ';\n')
    open(os.path.join(SITE, 'index.html'), 'w', encoding='utf-8').write(page_html())
    tagged = sum(1 for chant in chants if chant['mood'])
    print(f'{len(chants)} chants ({tagged} with moods), {len(data["texts"])} texts, {len(data["history"])} history rows')
    if drawn or failed:
        print(f'notation drawn for {drawn} chant(s)' + (f', {failed} failed' if failed else ''))
    print('open ' + os.path.relpath(os.path.join(SITE, 'index.html'), os.getcwd()))


if __name__ == '__main__':
    main()
